import os
import json
import ast
import re
import sqlite3
from datetime import datetime
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from langchain_core.tools import tool

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EXPORTS_DIR = os.path.join(BASE_DIR, "exports")
DB_PATH = os.path.join(BASE_DIR, "data", "ventas.db")
os.makedirs(EXPORTS_DIR, exist_ok=True)


def _sanitizar_nombre(nombre: str, extension: str) -> str:
    """Limpia el nombre de archivo y asegura la extensión correcta."""
    base = os.path.splitext(nombre.strip())[0]
    base = re.sub(r"[^a-zA-Z0-9_\-]", "_", base)
    if not base:
        base = f"reporte_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
    return f"{base}.{extension.lstrip('.')}"


def _construir_dataframe(datos_json) -> pd.DataFrame:
    if isinstance(datos_json, (list, dict)):
        parsed = datos_json
    else:
        texto = str(datos_json).strip()
        match_md = re.search(r"```(?:json)?\s*([\s\S]*?)\s*```", texto)
        if match_md:
            texto = match_md.group(1).strip()
        try:
            parsed = json.loads(texto)
        except json.JSONDecodeError:
            parsed = ast.literal_eval(texto)

    if isinstance(parsed, dict) and "datos" in parsed:
        parsed = parsed["datos"]
    if isinstance(parsed, list):
        return pd.DataFrame(parsed)
    if isinstance(parsed, dict):
        if not parsed:
            return pd.DataFrame()
        primer_valor = next(iter(parsed.values()))
        if isinstance(primer_valor, (list, tuple)):
            return pd.DataFrame(parsed)
        return pd.DataFrame([parsed])
    raise ValueError("No se pudo interpretar la estructura de datos recibida.")


@tool
def generar_grafico_ventas(
    columna_x: str,
    columna_y: str,
    titulo: str,
    tipo_grafico: str = "barras",
    nombre_archivo: str = "",
    query_sql: str = "",
    datos_json: str = ""
) -> str:
    """
    Genera un gráfico estadístico y lo guarda como imagen PNG en exports/.
    Se recomienda pasar `query_sql` (consulta SELECT) directamente junto con `columna_x` y `columna_y`.
    
    Args:
        columna_x: Nombre exacto de la columna para el eje X o categorías (ej. 'producto', 'vendedor', 'sede', 'mes').
        columna_y: Nombre exacto de la columna numérica para el eje Y o valores (ej. 'total_vendido', 'ingresos').
        titulo: Título descriptivo del gráfico.
        tipo_grafico: Elige el tipo más adecuado:
                      - 'barras': para rankings, top N y comparaciones entre categorías.
                      - 'lineas': para evolución temporal (fechas, meses, días).
                      - 'pastel': para participación porcentual o proporciones (hasta 6 categorías).
        nombre_archivo: Nombre opcional para el archivo PNG (sin ruta).
        query_sql: Consulta SQL SELECT que devuelve los datos a graficar (preferido).
        datos_json: Cadena JSON con los datos (opcional si se pasa query_sql).
    """
    try:
        if query_sql and query_sql.strip():
            q = query_sql.strip()
            if not q.upper().startswith("SELECT"):
                return "Error: query_sql debe iniciar con SELECT."
            conn = sqlite3.connect(DB_PATH)
            try:
                df = pd.read_sql_query(q, conn)
            finally:
                conn.close()
        elif datos_json and str(datos_json).strip():
            df = _construir_dataframe(datos_json)
        else:
            return "Error: Debes proporcionar 'query_sql' o 'datos_json'."

        if df.empty:
            return "Error: No hay datos disponibles para graficar."

        cols_map = {c.lower().strip(): c for c in df.columns}
        col_x_real = cols_map.get(columna_x.lower().strip())
        col_y_real = cols_map.get(columna_y.lower().strip())

        if not col_x_real or not col_y_real:
            return (
                f"Error: Columnas no encontradas. Disponibles: {list(df.columns)}. "
                f"Solicitadas: x='{columna_x}', y='{columna_y}'."
            )

        df[col_y_real] = pd.to_numeric(df[col_y_real], errors="coerce")
        df = df.dropna(subset=[col_y_real])

        fig, ax = plt.subplots(figsize=(10, 6))
        tipo = tipo_grafico.lower().strip()

        if tipo in ["pastel", "pie", "torta", "circular"]:
            ax.pie(
                df[col_y_real],
                labels=df[col_x_real],
                autopct="%1.1f%%",
                startangle=140
            )
            ax.axis("equal")
        elif tipo in ["lineas", "linea", "line", "tendencia"]:
            ax.plot(df[col_x_real].astype(str), df[col_y_real], marker="o", linewidth=2.5, color="#2563EB")
            ax.grid(True, linestyle="--", alpha=0.5)
            plt.xticks(rotation=30, ha="right")
        else:
            bars = ax.bar(df[col_x_real].astype(str), df[col_y_real], color="#1D4ED8")
            ax.grid(axis="y", linestyle="--", alpha=0.5)
            plt.xticks(rotation=30, ha="right")
            for bar in bars:
                yval = bar.get_height()
                ax.text(
                    bar.get_x() + bar.get_width() / 2.0,
                    yval,
                    f"{yval:,.0f}",
                    va="bottom",
                    ha="center",
                    fontsize=9
                )

        ax.set_title(titulo, fontsize=13, fontweight="bold", pad=15)
        if tipo not in ["pastel", "pie", "torta", "circular"]:
            ax.set_xlabel(col_x_real.replace("_", " ").capitalize(), fontsize=11)
            ax.set_ylabel(col_y_real.replace("_", " ").capitalize(), fontsize=11)

        plt.tight_layout()

        archivo_final = _sanitizar_nombre(nombre_archivo or titulo.lower(), "png")
        ruta_completa = os.path.join(EXPORTS_DIR, archivo_final)
        plt.savefig(ruta_completa, dpi=150)
        plt.close(fig)

        return f"✅ Gráfico generado exitosamente y guardado en: exports/{archivo_final}"
    except Exception as e:
        return f"Error al generar el gráfico: {str(e)}"


@tool
def exportar_datos_archivo(
    query_sql: str,
    nombre_archivo: str,
    formato: str = "csv"
) -> str:
    """
    Ejecuta una consulta SQL SELECT sobre la base de datos de ventas y exporta directamente
    los resultados a un archivo CSV o Excel (.xlsx) dentro de la carpeta exports/.
    
    Args:
        query_sql: Consulta SQL válida que inicie con SELECT.
        nombre_archivo: Nombre del archivo destino sin ruta (ej. 'ventas_por_vendedor').
        formato: Formato del archivo: 'csv' o 'excel' (o 'xlsx'). Por defecto 'csv'.
    """
    try:
        q = query_sql.strip()
        if not q.upper().startswith("SELECT"):
            return "Error: La consulta debe ser de solo lectura (SELECT)."

        conn = sqlite3.connect(DB_PATH)
        try:
            df = pd.read_sql_query(q, conn)
        finally:
            conn.close()

        if df.empty:
            return "Error: La consulta no devolvió registros para exportar."

        fmt = formato.lower().strip()
        if fmt in ["excel", "xlsx"]:
            archivo_final = _sanitizar_nombre(nombre_archivo, "xlsx")
            ruta_completa = os.path.join(EXPORTS_DIR, archivo_final)
            df.to_excel(ruta_completa, index=False, engine="openpyxl")
        else:
            archivo_final = _sanitizar_nombre(nombre_archivo, "csv")
            ruta_completa = os.path.join(EXPORTS_DIR, archivo_final)
            df.to_csv(ruta_completa, index=False, encoding="utf-8-sig")

        return f"✅ Archivo exportado correctamente ({len(df)} filas) en: exports/{archivo_final}"
    except Exception as e:
        return f"Error al exportar archivo: {str(e)}"