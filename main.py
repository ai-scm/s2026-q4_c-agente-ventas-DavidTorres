import asyncio
import uuid
from src.agent import crear_agente_ventas


async def main():
    print("=" * 65)
    print("AGENTE DE ANÁLISIS DE VENTAS (LangGraph + MCP + Amazon Bedrock)")
    print("=" * 65)
    print("Ejemplos de lo que puedes pedir:")
    print("  • Top 5 productos más vendidos en Medellín con gráfico de barras")
    print("  • ¿Quién fue el vendedor con más ventas en Bogotá?")
    print("  • Guarda las ventas por vendedor en un archivo CSV")
    print("  • Exporta el resumen por sede a Excel")
    print("\nEscribe 'salir' o 'exit' para terminar.\n")

    thread_id = f"sesion-{uuid.uuid4().hex[:8]}"
    config = {"configurable": {"thread_id": thread_id}}

    async with crear_agente_ventas() as agent:
        while True:
            try:
                user_input = input("👤 Tú: ").strip()
            except (EOFError, KeyboardInterrupt):
                print("\nCerrando sesión...")
                break

            if not user_input:
                continue
            if user_input.lower() in {"salir", "exit", "quit"}:
                print("¡Hasta luego!")
                break

            print("\nAnalizando consulta y ejecutando herramientas...\n")

            try:
                # Ejecutar el grafo del agente y mostrar trazabilidad de herramientas
                async for event in agent.astream(
                    {"messages": [("user", user_input)]},
                    config=config,
                    stream_mode="updates",
                ):
                    for node_name, node_data in event.items():
                        if node_name == "agent":
                            msg = node_data["messages"][-1]
                            if hasattr(msg, "tool_calls") and msg.tool_calls:
                                for tc in msg.tool_calls:
                                    print(f"   🔧 Invocando herramienta: {tc['name']}({tc['args']})")
                            elif msg.content:
                                # Extraer texto limpio si Bedrock devuelve lista de bloques o string
                                if isinstance(msg.content, list):
                                    texto = "".join(
                                        bloque.get("text", "")
                                        for bloque in msg.content
                                        if isinstance(bloque, dict)
                                    )
                                else:
                                    texto = str(msg.content)
                                print(f"\n🤖 Agente:\n{texto}\n")
            except Exception as e:
                print(f"\nOcurrió un error al procesar la solicitud: {e}\n")


if __name__ == "__main__":
    asyncio.run(main())