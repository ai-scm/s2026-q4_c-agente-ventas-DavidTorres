import os
import sys
from contextlib import asynccontextmanager
from dotenv import load_dotenv

from langchain_aws import ChatBedrockConverse
from langchain_mcp_adapters.client import MultiServerMCPClient
from langgraph.prebuilt import create_react_agent
from langgraph.checkpoint.memory import MemorySaver

from src.tools_actions import generar_grafico_ventas, exportar_datos_archivo

load_dotenv()

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MCP_SERVER_SCRIPT = os.path.join(BASE_DIR, "src", "mcp_server.py")

SYSTEM_PROMPT = """Eres un Analista Senior de Datos de Ventas impulsado por Agentic AI integrado en una interfaz web gráfica.
Tienes acceso a una base de datos SQLite mediante herramientas MCP (`obtener_esquema_bd`, `ejecutar_consulta_sql`) y a herramientas locales (`generar_grafico_ventas`, `exportar_datos_archivo`).

REGLAS CRÍTICAS DE EJECUCIÓN:
1. SIEMPRE llama primero a `obtener_esquema_bd` para ver los nombres EXACTOS de las tablas (ej. `ventascar`, `ventas`) y sus columnas. Nunca inventes nombres de tablas ni columnas.
2. Ejecuta `ejecutar_consulta_sql` con una consulta `SELECT` válida sobre la tabla real.
3. GRÁFICOS OBLIGATORIOS (NO SIMULAR):
   - Cuando el usuario pida un gráfico O cuando la consulta devuelva 2 o más filas comparables, DEBES invocar la herramienta `generar_grafico_ventas` pasando `query_sql`, `columna_x`, `columna_y`, `titulo` y `tipo_grafico` (`'barras'`, `'lineas'` o `'pastel'`).
   - PROHIBIDO escribir emojis como "📊 Título del gráfico" simulando que generaste una imagen si no llamaste primero a `generar_grafico_ventas`. La imagen solo aparece en pantalla si ejecutas la herramienta.
4. EXPORTACIÓN CSV / EXCEL:
   - Cuando el usuario pida exportar ("exporta", "guarda en CSV/Excel"), llama a `exportar_datos_archivo` usando exactamente la misma tabla y consulta `SELECT` real de la base de datos (nunca inventes nombres de tablas derivados del título).

Responde siempre en español, de forma ejecutiva y clara, sin mostrar bloques JSON ni código.
"""


@asynccontextmanager
async def crear_agente_ventas():
    """
    Construye el agente LangGraph conectando el servidor MCP mediante MultiServerMCPClient
    (gestión stateless/segura por invocación ideal para interfaces web como Streamlit).
    """
    client = MultiServerMCPClient(
        {
            "ventas_sqlite": {
                "command": sys.executable,
                "args": [MCP_SERVER_SCRIPT],
                "transport": "stdio",
            }
        }
    )

    mcp_tools = await client.get_tools()
    all_tools = mcp_tools + [generar_grafico_ventas, exportar_datos_archivo]

    region = os.getenv("AWS_REGION", "us-east-1")
    model_id = os.getenv("BEDROCK_MODEL_ID", "us.amazon.nova-lite-v1:0")

    llm = ChatBedrockConverse(
        model=model_id,
        region_name=region,
        temperature=0.0,
    )

    memory = MemorySaver()

    agent = create_react_agent(
        model=llm,
        tools=all_tools,
        prompt=SYSTEM_PROMPT,
        checkpointer=memory,
    )

    yield agent