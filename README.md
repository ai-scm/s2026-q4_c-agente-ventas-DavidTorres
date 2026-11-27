# Agente Inteligente de Análisis de Datos

Asistente conversacional de inteligencia artificial diseñado para consultar bases de datos, analizar información, generar gráficos estadísticos de forma automática y exportar reportes en formatos CSV y Excel mediante lenguaje natural.

El proyecto permite que cualquier usuario realice preguntas en español sobre sus datos (por ejemplo: *"¿Cuáles son los 5 productos más vendidos?"* o *"Muéstrame la distribución porcentual de ingresos por sede"*) sin necesidad de saber programación ni lenguaje SQL.

---

## Tabla de Contenidos

1. [¿Qué problema resuelve este proyecto?](#qué-problema-resuelve-este-proyecto)
2. [Características Principales](#características-principales)
3. [¿Cómo funciona internamente? (Arquitectura)](#cómo-funciona-internamente-arquitectura)
4. [Estructura del Proyecto](#estructura-del-proyecto)
5. [Requisitos Previos](#requisitos-previos)
6. [Instalación y Ejecución con Docker (Recomendado)](#instalación-y-ejecución-con-docker-recomendado)
7. [Instalación y Ejecución Local (Sin Docker)](#instalación-y-ejecución-local-sin-docker)
8. [Guía de Uso de la Interfaz Web](#guía-de-uso-de-la-interfaz-web)
9. [Seguridad y Buenas Prácticas](#seguridad-y-buenas-prácticas)

---

## ¿Qué problema resuelve este proyecto?

En muchas organizaciones, analizar hojas de cálculo o bases de datos requiere conocimientos técnicos en SQL, Python o herramientas de inteligencia de negocios. Este sistema actúa como un **analista de datos virtual**:

* **Entiende preguntas en lenguaje cotidiano:** Traduce automáticamente lo que el usuario escribe a consultas estructuradas sobre la base de datos.
* **Visualiza la información sin esfuerzo:** Cuando detecta comparaciones, rankings o tendencias, elige y dibuja automáticamente el gráfico más adecuado (barras, líneas o circular) y lo muestra en pantalla.
* **Acepta cualquier archivo de datos:** Permite subir archivos `.csv`, `.xlsx` o `.xls` con cualquier estructura de columnas, detectando automáticamente su formato y cargándolos en la base de datos.
* **Genera entregables descargables:** Exporta resultados limpios a CSV o Excel listos para compartir.

---

## Características Principales

* **Interfaz Web Interactiva (Streamlit):** Chat conversacional con submenús desplegables en el panel lateral para gestionar sesiones, explorar tablas, importar archivos y descargar reportes.
* **Historial Persistente:** Todas las conversaciones, tablas generadas y gráficos creados se almacenan en una base de datos local (`data/chat_history.db`), permitiendo retomar análisis anteriores en cualquier momento.
* **Importación Universal de Archivos:** Carga archivos CSV o Excel sin exigir nombres de columnas obligatorios. Detecta automáticamente separadores (coma, punto y coma, tabulación) y codificaciones de texto.
* **Visualización Proactiva:** Generación automática de gráficos en alta resolución (PNG) adaptados al tipo de pregunta realizada.
* **Exportación Directa:** Creación de reportes en formato `.csv` y `.xlsx` con un solo clic o mediante instrucción en el chat.
* **Despliegue Contenerizado:** Empaquetado con Docker y Docker Compose para garantizar que funcione exactamente igual en cualquier computadora o servidor.

---

## ¿Cómo funciona internamente? (Arquitectura)

Para que el asistente sea preciso y seguro, el sistema divide su trabajo en cuatro componentes especializados que colaboran entre sí:

```text
+-------------------------------------------------------------------+
|                     Usuario (Navegador Web)                       |
|                  Interfaz Gráfica en Streamlit                    |
+---------------------------------+---------------------------------+
                                  |
                                  v
+-------------------------------------------------------------------+
|                 Orquestador Cognitivo (LangGraph)                 |
|             Modelo de Lenguaje: Amazon Bedrock (Nova)             |
+----------------+---------------------------------+----------------+
                 |                                 |
                 v (Protocolo MCP)                 v (Herramientas Locales)
+---------------------------------+ +-------------------------------+
|    Servidor de Datos (FastMCP)  | |     Módulo de Acciones        |
|  - Inspección dinámica de BD    | |  - Gráficos (Matplotlib)      |
|  - Consultas SQL (Solo Lectura) | |  - Exportación (Pandas/Excel) |
+----------------+----------------+ +---------------+---------------+
                 |                                  |
                 v                                  v
+---------------------------------+ +-------------------------------+
|     Base de Datos SQLite        | |     Carpeta de Salida         |
|  - data/ventas.db               | |  - exports/*.png              |
|  - data/chat_history.db         | |  - exports/*.csv / *.xlsx     |
+---------------------------------+ +-------------------------------+
