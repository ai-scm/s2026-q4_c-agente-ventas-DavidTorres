import sqlite3
import os
from datetime import datetime, timedelta
import random

DB_PATH = os.path.join("data", "ventas.db")

def init_db():
    os.makedirs("data", exist_ok=True)
    os.makedirs("exports", exist_ok=True)
    
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    # Crear tabla según requisitos técnicos
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS ventas (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        vendedor TEXT NOT NULL,
        sede TEXT NOT NULL,
        producto TEXT NOT NULL,
        cantidad INTEGER NOT NULL,
        precio REAL NOT NULL,
        fecha TEXT NOT NULL
    )
    """)

    # Limpiar datos previos si se re-ejecuta el script
    cursor.execute("DELETE FROM ventas")

    vendedores_sede = {
        "Bogotá": ["Carlos Ruiz", "Ana María Gómez", "Andrés Castro"],
        "Medellín": ["Sofía Martínez", "Mateo López", "Valentina Ríos"],
        "Cali": ["Juan Pablo Díaz", "Camila Herrera"],
        "Barranquilla": ["Luis Fernando Morales", "Daniela Ortiz"]
    }

    productos = [
        ("Laptop Pro 15", 4500000),
        ("Monitor UltraWide 29", 1200000),
        ("Teclado Mecánico RGB", 350000),
        ("Mouse Ergonómico", 180000),
        ("Audífonos Noise Cancelling", 850000),
        ("Docking Station USB-C", 420000),
        ("Silla Ergonómica", 1100000)
    ]

    random.seed(42)
    registros = []
    fecha_base = datetime(2026, 1, 1)

    for _ in range(150):
        sede = random.choice(list(vendedores_sede.keys()))
        vendedor = random.choice(vendedores_sede[sede])
        producto, precio = random.choice(productos)
        cantidad = random.randint(1, 10)
        dias_offset = random.randint(0, 300)
        fecha = (fecha_base + timedelta(days=dias_offset)).strftime("%Y-%m-%d")
        
        registros.append((vendedor, sede, producto, cantidad, precio, fecha))

    cursor.executemany("""
    INSERT INTO ventas (vendedor, sede, producto, cantidad, precio, fecha)
    VALUES (?, ?, ?, ?, ?, ?)
    """, registros)

    conn.commit()
    
    # Verificación rápida
    cursor.execute("SELECT COUNT(*) FROM ventas")
    total = cursor.fetchone()[0]
    print(f"Base de datos inicializada en '{DB_PATH}' con {total} registros.")
    
    conn.close()

if __name__ == "__main__":
    init_db()