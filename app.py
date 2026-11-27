import os
import re
import uuid
import asyncio
import sqlite3
import traceback
from concurrent.futures import ThreadPoolExecutor
import pandas as pd
import streamlit as st
from langchain_core.messages import HumanMessage, AIMessage, ToolMessage

from src.agent import crear_agente_ventas
from src.db_importer import importar_archivo_a_bd, DB_PATH
from src.tools_actions import generar_grafico_ventas
from src.chat_storage import (
    init_chat_db,
    guardar_mensaje_persistente,
    cargar_historial_sesion,
    listar_sesiones,
    eliminar_sesion,
)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
EXPORTS_DIR = os.path.join(BASE_DIR, "exports")
os.makedirs(EXPORTS_DIR, exist_ok=True)
init_chat_db()

st.set_page_config(
    page_title="Agente de Análisis de Datos | Agentic AI + MCP",
    layout="wide",
)

MENSAJE_BIENVENIDA = {
    "role": "assistant",
    "content": (
        "Hola. Soy tu **Agente de Análisis de Datos**. Puedo consultar cualquier tabla cargada en SQLite "
        "mediante MCP, explicarte hallazgos, generar automáticamente el gráfico más adecuado "
        "para cada consulta y exportar reportes en CSV o Excel.\n\n"
        "¿Qué deseas analizar hoy?"
    ),
    "imagenes": [],
    "archivos": [],
    "herramientas": [],
}


def obtener_resumen_bd() -> tuple[list[str], int, pd.DataFrame]:
    """Consulta las tablas disponibles en SQLite y devuelve una vista previa de la tabla principal."""
    if not os.path.exists(DB_PATH):
        return [], 0, pd.DataFrame()
    conn = sqlite3.connect(DB_PATH)
    try:
        tablas = [
            r[0]
            for r in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%';"
            ).fetchall()
        ]
        if not tablas:
            return [], 0, pd.DataFrame()
        tabla_activa = "ventas" if "ventas" in tablas else tablas[0]
        total = conn.execute(f'SELECT COUNT(*) FROM "{tabla_activa}"').fetchone()[0]
        df_preview = pd.read_sql_query(f'SELECT * FROM "{tabla_activa}" LIMIT 5', conn)
        return tablas, total, df_preview
    finally:
        conn.close()


def extraer_texto_respuesta(content) -> str:
    """Normaliza la respuesta textual de Amazon Bedrock (string o lista de bloques)."""
    if isinstance(content, list):
        return "".join(
            bloque.get("text", "")
            for bloque in content
            if isinstance(bloque, dict)
        )
    return str(content)


def extraer_artefactos_turno(mensajes_nuevos: list) -> dict:
    """
    Revisa las respuestas de herramientas en el turno actual para identificar
    gráficos (.png) y archivos (.csv / .xlsx) generados en exports/.
    """
    artefactos = {"imagenes": [], "archivos": [], "herramientas": []}

    for msg in mensajes_nuevos:
        if isinstance(msg, AIMessage) and getattr(msg, "tool_calls", None):
            for tc in msg.tool_calls:
                artefactos["herramientas"].append(f"{tc['name']}({tc['args']})")

        if isinstance(msg, ToolMessage):
            contenido = str(msg.content)
            matches = re.findall(r"exports/([a-zA-Z0-9_\-\.]+\.(?:png|csv|xlsx))", contenido)
            for archivo in matches:
                ruta_completa = os.path.join(EXPORTS_DIR, archivo)
                if os.path.exists(ruta_completa):
                    if archivo.endswith(".png") and ruta_completa not in artefactos["imagenes"]:
                        artefactos["imagenes"].append(ruta_completa)
                    elif archivo.endswith((".csv", ".xlsx")) and ruta_completa not in artefactos["archivos"]:
                        artefactos["archivos"].append(ruta_completa)

    return artefactos


def generar_respaldo_si_falta_grafico(prompt_usuario: str, mensajes_turno: list, artefactos: dict):
    """
    Si el usuario pidió explícitamente un gráfico pero el LLM olvidó invocar `generar_grafico_ventas`,
    extrae la última consulta SELECT ejecutada en el turno y genera el gráfico automáticamente.
    """
    palabras_grafico = (
        "grafic",
        "gráfic",
        "diagrama",
        "visual",
        "barras",
        "pastel",
        "circular",
        "tendencia",
        "lineas",
        "líneas",
    )
    if artefactos["imagenes"] or not any(p in prompt_usuario.lower() for p in palabras_grafico):
        return

    ultima_query = None
    for msg in mensajes_turno:
        if isinstance(msg, AIMessage) and getattr(msg, "tool_calls", None):
            for tc in msg.tool_calls:
                if tc["name"] == "ejecutar_consulta_sql" and "query" in tc["args"]:
                    ultima_query = tc["args"]["query"]

    if not ultima_query:
        return

    try:
        conn = sqlite3.connect(DB_PATH)
        try:
            df = pd.read_sql_query(ultima_query, conn)
        finally:
            conn.close()

        if len(df) >= 2 and len(df.columns) >= 2:
            col_x = df.columns[0]
            col_y = df.columns[1]
            p_lower = prompt_usuario.lower()
            if any(w in p_lower for w in ("pastel", "circular", "porcent")):
                tipo = "pastel"
            elif any(w in p_lower for w in ("linea", "línea", "tendencia", "evoluc", "mes")):
                tipo = "lineas"
            else:
                tipo = "barras"

            titulo_auto = f"{col_y.replace('_', ' ').title()} por {col_x.replace('_', ' ').title()}"
            res = generar_grafico_ventas.invoke({
                "query_sql": ultima_query,
                "columna_x": col_x,
                "columna_y": col_y,
                "titulo": titulo_auto,
                "tipo_grafico": tipo,
            })
            match = re.search(r"exports/([a-zA-Z0-9_\-\.]+\.png)", res)
            if match:
                ruta = os.path.join(EXPORTS_DIR, match.group(1))
                if os.path.exists(ruta):
                    artefactos["imagenes"].append(ruta)
                    artefactos["herramientas"].append(
                        f"generar_grafico_ventas(respaldo_auto: '{titulo_auto}', tipo='{tipo}')"
                    )
    except Exception:
        pass


async def consultar_agente(historial_mensajes: list, thread_id: str) -> tuple[str, dict]:
    """
    Ejecuta un turno completo contra el agente LangGraph + MCP.
    Se pasa el historial acumulado asegurando que inicie siempre con un mensaje de usuario
    (requisito estricto de Amazon Bedrock Converse).
    """
    config = {"configurable": {"thread_id": thread_id}}
    lc_messages = []
    for m in historial_mensajes:
        if not lc_messages and m["role"] != "user":
            continue
        if m["role"] == "user":
            lc_messages.append(HumanMessage(content=m["content"]))
        elif m["role"] == "assistant":
            lc_messages.append(AIMessage(content=m["content"]))

    async with crear_agente_ventas() as agent:
        resultado = await agent.ainvoke({"messages": lc_messages}, config=config)
        todos_mensajes = resultado["messages"]

        idx_ultimo_user = 0
        for i, m in enumerate(todos_mensajes):
            if isinstance(m, HumanMessage):
                idx_ultimo_user = i

        mensajes_turno = todos_mensajes[idx_ultimo_user + 1 :]
        respuesta_final = extraer_texto_respuesta(todos_mensajes[-1].content)
        artefactos = extraer_artefactos_turno(mensajes_turno)

        ultimo_texto_usuario = historial_mensajes[-1]["content"]
        generar_respaldo_si_falta_grafico(ultimo_texto_usuario, mensajes_turno, artefactos)

        return respuesta_final, artefactos


def ejecutar_consulta_segura(historial_mensajes: list, thread_id: str) -> tuple[str, dict]:
    """Ejecuta el event loop de MCP en un hilo aislado para evitar conflictos con el loop de Streamlit."""
    with ThreadPoolExecutor(max_workers=1) as executor:
        future = executor.submit(asyncio.run, consultar_agente(historial_mensajes, thread_id))
        return future.result()


def iniciar_nueva_sesion():
    nuevo_id = f"chat-{uuid.uuid4().hex[:8]}"
    st.session_state.thread_id = nuevo_id
    st.session_state.chat_history = [MENSAJE_BIENVENIDA.copy()]


# --- INICIALIZACIÓN DE SESIÓN PERSISTENTE ---
if "thread_id" not in st.session_state:
    sesiones_existentes = listar_sesiones()
    if sesiones_existentes:
        ultimo_thread = sesiones_existentes[0][0]
        st.session_state.thread_id = ultimo_thread
        msgs_guardados = cargar_historial_sesion(ultimo_thread)
        st.session_state.chat_history = [MENSAJE_BIENVENIDA.copy()] + msgs_guardados
    else:
        iniciar_nueva_sesion()


# --- BARRA LATERAL CON SUBMENÚS DESPLEGABLES ---
with st.sidebar:
    st.title("Panel de Control")

    # 1. SUBMENÚ: CONVERSACIONES
    with st.expander("Conversaciones", expanded=True):
        if st.button("Nueva conversación", type="primary", use_container_width=True):
            iniciar_nueva_sesion()
            st.rerun()

        sesiones_guardadas = listar_sesiones()
        if sesiones_guardadas:
            st.caption("Historial guardado en SQLite:")
            for s_id, s_titulo, s_fecha in sesiones_guardadas:
                col_s1, col_s2 = st.columns([0.82, 0.18])
                marca = "[Activa] " if s_id == st.session_state.thread_id else ""
                if col_s1.button(f"{marca}{s_titulo}", key=f"sel_{s_id}", use_container_width=True):
                    st.session_state.thread_id = s_id
                    msgs = cargar_historial_sesion(s_id)
                    st.session_state.chat_history = [MENSAJE_BIENVENIDA.copy()] + msgs
                    st.rerun()
                if col_s2.button("X", key=f"del_{s_id}", help="Eliminar conversación"):
                    eliminar_sesion(s_id)
                    if s_id == st.session_state.thread_id:
                        iniciar_nueva_sesion()
                    st.rerun()
        else:
            st.caption("No hay conversaciones guardadas aún.")

    # 2. SUBMENÚ: BASE DE DATOS SQLITE
    with st.expander("Base de Datos SQLite", expanded=False):
        tablas_bd, total_filas, df_ultimos = obtener_resumen_bd()
        st.metric("Registros en tabla activa", f"{total_filas:,}")
        if tablas_bd:
            st.caption(f"Tablas disponibles: `{', '.join(tablas_bd)}`")

        if st.checkbox("Ver muestra de datos (5 filas)", key="chk_muestra_bd"):
            if not df_ultimos.empty:
                st.dataframe(df_ultimos, use_container_width=True, hide_index=True)
            else:
                st.info("No hay registros disponibles.")

    # 3. SUBMENÚ: IMPORTAR CSV / EXCEL
    with st.expander("Importar CSV / Excel", expanded=False):
        st.caption("Sin columnas obligatorias: detecta automáticamente cualquier estructura.")

        archivo_subido = st.file_uploader("Sube tu archivo CSV o Excel", type=["csv", "xlsx", "xls"])
        if archivo_subido is not None:
            nombre_tabla_dest = st.text_input(
                "Nombre de tabla en SQLite:",
                value="ventas",
                help="Usa 'ventas' para reemplazar/actualizar la tabla principal, o escribe otro nombre para tener múltiples tablas.",
            )
            modo_carga = st.radio(
                "Modo de carga:",
                options=["replace", "append"],
                format_func=lambda x: "Reemplazar tabla con este archivo" if x == "replace" else "Agregar filas a la tabla",
            )
            if st.button("Cargar a BD", type="primary", use_container_width=True):
                exito, msg_import, _ = importar_archivo_a_bd(
                    archivo_subido, modo=modo_carga, nombre_tabla=nombre_tabla_dest
                )
                if exito:
                    st.success(msg_import)
                    st.rerun()
                else:
                    st.error(msg_import)

    # 4. SUBMENÚ: ARCHIVOS Y GRÁFICOS GENERADOS
    with st.expander("Archivos y Gráficos", expanded=False):
        archivos_exportados = sorted(
            [f for f in os.listdir(EXPORTS_DIR) if not f.startswith(".")],
            key=lambda x: os.path.getmtime(os.path.join(EXPORTS_DIR, x)),
            reverse=True,
        )
        if not archivos_exportados:
            st.caption("Aún no se han generado reportes ni gráficos.")
        else:
            for nombre_arch in archivos_exportados:
                ruta_arch = os.path.join(EXPORTS_DIR, nombre_arch)
                with open(ruta_arch, "rb") as f:
                    st.download_button(
                        label=f"Descargar {nombre_arch}",
                        data=f.read(),
                        file_name=nombre_arch,
                        key=f"sidebar_dl_{nombre_arch}",
                        use_container_width=True,
                    )


# --- ÁREA PRINCIPAL: CHAT CON EL AGENTE ---
st.title("Agente Inteligente de Análisis de Datos")
st.caption("Agentic AI | LangGraph + MCP + Amazon Bedrock | Historial Persistente y Gráficos Automáticos")

cols_sug = st.columns(3)
sugerencias = [
    "¿Cuáles son las tablas y columnas disponibles en la base de datos?",
    "Muéstrame un resumen general con los principales indicadores y su gráfico",
    "Exporta un resumen agrupado de los datos a un archivo Excel",
]
prompt_seleccionado = None
for idx, texto_sug in enumerate(sugerencias):
    if cols_sug[idx].button(texto_sug, use_container_width=True):
        prompt_seleccionado = texto_sug

for i, mensaje in enumerate(st.session_state.chat_history):
    with st.chat_message(mensaje["role"]):
        st.markdown(mensaje["content"])

        if mensaje.get("herramientas"):
            with st.expander("Ver trazabilidad de herramientas (MCP & Acciones)"):
                for h in mensaje["herramientas"]:
                    st.code(h, language="python")

        for img_path in mensaje.get("imagenes", []):
            if os.path.exists(img_path):
                st.image(img_path, caption=os.path.basename(img_path), use_container_width=True)

        for file_path in mensaje.get("archivos", []):
            if os.path.exists(file_path):
                nombre_f = os.path.basename(file_path)
                with open(file_path, "rb") as f:
                    st.download_button(
                        label=f"Descargar reporte generado: {nombre_f}",
                        data=f.read(),
                        file_name=nombre_f,
                        key=f"chat_dl_{i}_{nombre_f}",
                    )

user_prompt = st.chat_input("Haz cualquier pregunta sobre los datos cargados...")
prompt_final = prompt_seleccionado or user_prompt

if prompt_final:
    st.session_state.chat_history.append({
        "role": "user",
        "content": prompt_final,
        "imagenes": [],
        "archivos": [],
        "herramientas": [],
    })
    guardar_mensaje_persistente(st.session_state.thread_id, "user", prompt_final)

    with st.chat_message("user"):
        st.markdown(prompt_final)

    with st.chat_message("assistant"):
        with st.spinner("Analizando datos vía MCP y generando visualización..."):
            try:
                respuesta_txt, artefactos = ejecutar_consulta_segura(
                    st.session_state.chat_history, st.session_state.thread_id
                )

                st.markdown(respuesta_txt)

                if artefactos["herramientas"]:
                    with st.expander("Ver trazabilidad de herramientas (MCP & Acciones)"):
                        for h in artefactos["herramientas"]:
                            st.code(h, language="python")

                for img_path in artefactos["imagenes"]:
                    st.image(img_path, caption=os.path.basename(img_path), use_container_width=True)

                for file_path in artefactos["archivos"]:
                    nombre_f = os.path.basename(file_path)
                    with open(file_path, "rb") as f:
                        st.download_button(
                            label=f"Descargar reporte generado: {nombre_f}",
                            data=f.read(),
                            file_name=nombre_f,
                            key=f"new_dl_{uuid.uuid4().hex[:6]}_{nombre_f}",
                        )

                st.session_state.chat_history.append({
                    "role": "assistant",
                    "content": respuesta_txt,
                    "imagenes": artefactos["imagenes"],
                    "archivos": artefactos["archivos"],
                    "herramientas": artefactos["herramientas"],
                })
                guardar_mensaje_persistente(
                    thread_id=st.session_state.thread_id,
                    role="assistant",
                    content=respuesta_txt,
                    imagenes=artefactos["imagenes"],
                    archivos=artefactos["archivos"],
                    herramientas=artefactos["herramientas"],
                )
            except Exception as e:
                if hasattr(e, "exceptions"):
                    detalles = "\n".join(f"- {type(sub).__name__}: {sub}" for sub in e.exceptions)
                    st.error(f"Error en subproceso MCP:\n{detalles}")
                else:
                    st.error(f"Error al ejecutar el agente: {str(e)}")
                with st.expander("Ver traza técnica"):
                    st.code(traceback.format_exc())
                st.stop()

    st.rerun()