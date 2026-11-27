import os
import json
import sqlite3
from datetime import datetime

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CHAT_DB_PATH = os.path.join(BASE_DIR, "data", "chat_history.db")
os.makedirs(os.path.dirname(CHAT_DB_PATH), exist_ok=True)


def init_chat_db():
    conn = sqlite3.connect(CHAT_DB_PATH)
    cursor = conn.cursor()
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS sesiones (
        thread_id TEXT PRIMARY KEY,
        titulo TEXT NOT NULL,
        actualizado_en TEXT NOT NULL
    )
    """)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS mensajes (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        thread_id TEXT NOT NULL,
        role TEXT NOT NULL,
        content TEXT NOT NULL,
        imagenes TEXT NOT NULL DEFAULT '[]',
        archivos TEXT NOT NULL DEFAULT '[]',
        herramientas TEXT NOT NULL DEFAULT '[]',
        creado_en TEXT NOT NULL,
        FOREIGN KEY (thread_id) REFERENCES sesiones(thread_id)
    )
    """)
    conn.commit()
    conn.close()


def guardar_mensaje_persistente(
    thread_id: str,
    role: str,
    content: str,
    imagenes: list = None,
    archivos: list = None,
    herramientas: list = None,
):
    init_chat_db()
    conn = sqlite3.connect(CHAT_DB_PATH)
    cursor = conn.cursor()
    ahora = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    # Crear sesión si no existe (usando el primer mensaje del usuario como título)
    cursor.execute("SELECT titulo FROM sesiones WHERE thread_id = ?", (thread_id,))
    fila = cursor.fetchone()
    if not fila:
        titulo = content[:45] + ("..." if len(content) > 45 else "") if role == "user" else "Nueva conversación"
        cursor.execute(
            "INSERT INTO sesiones (thread_id, titulo, actualizado_en) VALUES (?, ?, ?)",
            (thread_id, titulo, ahora),
        )
    else:
        if fila[0] == "Nueva conversación" and role == "user":
            titulo = content[:45] + ("..." if len(content) > 45 else "")
            cursor.execute(
                "UPDATE sesiones SET titulo = ?, actualizado_en = ? WHERE thread_id = ?",
                (titulo, ahora, thread_id),
            )
        else:
            cursor.execute(
                "UPDATE sesiones SET actualizado_en = ? WHERE thread_id = ?",
                (ahora, thread_id),
            )

    cursor.execute(
        """
        INSERT INTO mensajes (thread_id, role, content, imagenes, archivos, herramientas, creado_en)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (
            thread_id,
            role,
            content,
            json.dumps(imagenes or [], ensure_ascii=False),
            json.dumps(archivos or [], ensure_ascii=False),
            json.dumps(herramientas or [], ensure_ascii=False),
            ahora,
        ),
    )
    conn.commit()
    conn.close()


def cargar_historial_sesion(thread_id: str) -> list:
    init_chat_db()
    conn = sqlite3.connect(CHAT_DB_PATH)
    cursor = conn.cursor()
    cursor.execute(
        """
        SELECT role, content, imagenes, archivos, herramientas
        FROM mensajes
        WHERE thread_id = ?
        ORDER BY id ASC
        """,
        (thread_id,),
    )
    filas = cursor.fetchall()
    conn.close()

    historial = []
    for role, content, imgs, archs, tools in filas:
        historial.append({
            "role": role,
            "content": content,
            "imagenes": json.loads(imgs),
            "archivos": json.loads(archs),
            "herramientas": json.loads(tools),
        })
    return historial


def listar_sesiones() -> list[tuple[str, str, str]]:
    init_chat_db()
    conn = sqlite3.connect(CHAT_DB_PATH)
    cursor = conn.cursor()
    cursor.execute(
        "SELECT thread_id, titulo, actualizado_en FROM sesiones ORDER BY actualizado_en DESC LIMIT 15"
    )
    sesiones = cursor.fetchall()
    conn.close()
    return sesiones


def eliminar_sesion(thread_id: str):
    init_chat_db()
    conn = sqlite3.connect(CHAT_DB_PATH)
    cursor = conn.cursor()
    cursor.execute("DELETE FROM mensajes WHERE thread_id = ?", (thread_id,))
    cursor.execute("DELETE FROM sesiones WHERE thread_id = ?", (thread_id,))
    conn.commit()
    conn.close()