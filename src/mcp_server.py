import os
import sqlite3
import json
from mcp.server.fastmcp import FastMCP

mcp = FastMCP("SQLiteVentasServer")

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_PATH = os.path.join(BASE_DIR, "data", "ventas.db")


@mcp.tool()
def obtener_esquema_bd() -> str:
    """
    Inspecciona dinámicamente TODAS las tablas existentes en la base de datos SQLite,
    sus columnas, tipos de datos y 3 filas de muestra para entender los valores reales.
    Úsalo siempre antes de escribir consultas SQL.
    """
    if not os.path.exists(DB_PATH):
        return f"Error: No se encontró la base de datos en {DB_PATH}"

    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    try:
        cursor.execute(
            "SELECT name, sql FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%';"
        )
        tablas = cursor.fetchall()

        if not tablas:
            return json.dumps({"mensaje": "La base de datos no tiene tablas todavía."}, ensure_ascii=False)

        esquema_completo = {}
        for t in tablas:
            nombre_tabla = t["name"]
            cursor.execute(f'PRAGMA table_info("{nombre_tabla}");')
            columnas = [{"nombre": col["name"], "tipo": col["type"]} for col in cursor.fetchall()]

            cursor.execute(f'SELECT * FROM "{nombre_tabla}" LIMIT 3;')
            muestra = [dict(fila) for fila in cursor.fetchall()]

            cursor.execute(f'SELECT COUNT(*) FROM "{nombre_tabla}";')
            total = cursor.fetchone()[0]

            esquema_completo[nombre_tabla] = {
                "total_filas": total,
                "columnas": columnas,
                "filas_ejemplo": muestra,
            }

        return json.dumps(esquema_completo, ensure_ascii=False, indent=2)
    except Exception as e:
        return f"Error al obtener esquema: {str(e)}"
    finally:
        conn.close()


@mcp.tool()
def ejecutar_consulta_sql(query: str) -> str:
    """
    Ejecuta una consulta SQL de solo lectura (SELECT o WITH) sobre la base de datos SQLite
    y devuelve los resultados en formato JSON.
    
    Args:
        query: Consulta SQL válida para SQLite.
    """
    query_limpia = query.strip()
    inicio = query_limpia.upper()
    if not (inicio.startswith("SELECT") or inicio.startswith("WITH")):
        return json.dumps({
            "error": "Por seguridad, solo se permiten consultas de lectura (SELECT / WITH)."
        }, ensure_ascii=False)

    if not os.path.exists(DB_PATH):
        return json.dumps({
            "error": f"No se encontró la base de datos en {DB_PATH}"
        }, ensure_ascii=False)

    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    try:
        cursor.execute(query_limpia)
        filas = cursor.fetchall()
        resultados = [dict(fila) for fila in filas]

        return json.dumps({
            "total_filas": len(resultados),
            "datos": resultados
        }, ensure_ascii=False, indent=2)
    except sqlite3.Error as e:
        return json.dumps({
            "error_sql": str(e),
            "consulta_intentada": query_limpia
        }, ensure_ascii=False)
    finally:
        conn.close()


if __name__ == "__main__":
    mcp.run(transport="stdio")