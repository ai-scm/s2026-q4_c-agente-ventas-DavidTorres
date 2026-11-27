import os
import re
import unicodedata
import sqlite3
import pandas as pd

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_PATH = os.path.join(BASE_DIR, "data", "ventas.db")


def _normalizar_nombre_sql(texto: str) -> str:
    """Convierte cualquier encabezado o nombre de archivo en un identificador SQL limpio (snake_case sin tildes)."""
    texto = unicodedata.normalize("NFKD", str(texto)).encode("ascii", "ignore").decode("ascii")
    texto = re.sub(r"[^a-zA-Z0-9_]", "_", texto.strip().lower())
    texto = re.sub(r"_+", "_", texto).strip("_")
    if not texto or texto[0].isdigit():
        texto = f"col_{texto}"
    return texto


def importar_archivo_a_bd(
    uploaded_file,
    modo: str = "replace",
    nombre_tabla: str = "ventas"
) -> tuple[bool, str, pd.DataFrame | None]:
    """
    Lee cualquier archivo CSV o Excel sin exigir columnas predefinidas,
    detecta automáticamente separadores/codificación y lo carga en SQLite.

    Args:
        uploaded_file: Objeto UploadedFile de Streamlit.
        modo: 'replace' para reemplazar la tabla, 'append' para agregar registros.
        nombre_tabla: Nombre de la tabla destino en SQLite (por defecto 'ventas').

    Returns:
        (exito, mensaje, dataframe_vista_previa)
    """
    try:
        nombre = uploaded_file.name.lower()
        if nombre.endswith(".csv"):
            # Detección automática de separador (, ; \t) y codificación
            try:
                df = pd.read_csv(uploaded_file, sep=None, engine="python", encoding="utf-8-sig")
            except UnicodeDecodeError:
                uploaded_file.seek(0)
                df = pd.read_csv(uploaded_file, sep=None, engine="python", encoding="latin-1")
        elif nombre.endswith((".xlsx", ".xls")):
            df = pd.read_excel(uploaded_file, engine="openpyxl")
        else:
            return False, "Formato no soportado. Sube un archivo .csv, .xlsx o .xls.", None

        if df.empty:
            return False, "El archivo subido está vacío.", None

        # Normalizar nombres de columnas para evitar errores de sintaxis en SQLite
        columnas_limpias = []
        vistas = set()
        for col in df.columns:
            c_norm = _normalizar_nombre_sql(col)
            base = c_norm
            contador = 2
            while c_norm in vistas:
                c_norm = f"{base}_{contador}"
                contador += 1
            vistas.add(c_norm)
            columnas_limpias.append(c_norm)

        df.columns = columnas_limpias
        tabla_sql = _normalizar_nombre_sql(nombre_tabla or "ventas")

        conn = sqlite3.connect(DB_PATH)
        try:
            if_exists_mode = "replace" if modo == "replace" else "append"
            df.to_sql(tabla_sql, conn, if_exists=if_exists_mode, index=False)

            total_actual = conn.execute(f'SELECT COUNT(*) FROM "{tabla_sql}"').fetchone()[0]
        finally:
            conn.close()

        accion_txt = "reemplazó" if modo == "replace" else "actualizó"
        return (
            True,
            f"✅ Tabla '{tabla_sql}' se {accion_txt} con {len(df)} filas y {len(df.columns)} columnas "
            f"({', '.join(df.columns)}). Total en tabla: {total_actual}.",
            df.head(5),
        )
    except Exception as e:
        return False, f"❌ Error al procesar el archivo: {str(e)}", None