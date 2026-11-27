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

```

### Glosario sencillo de tecnologías utilizadas

* **Amazon Bedrock (Amazon Nova):** Es el motor de inteligencia artificial en la nube de AWS que comprende las preguntas del usuario, razona qué pasos seguir y redacta las respuestas.
* **LangGraph:** Es el coordinador del flujo de trabajo. Decide cuándo el agente debe consultar la base de datos, cuándo debe crear un gráfico y cuándo está listo para responder.
* **MCP (Model Context Protocol):** Es un protocolo estándar que conecta de forma segura al modelo de inteligencia artificial con fuentes de datos externas (en este caso, SQLite), asegurando que el agente solo pueda **leer** información y nunca borrar o alterar registros por accidente.
* **SQLite:** Base de datos ligera almacenada en archivos locales dentro de la carpeta `data/`, ideal para análisis rápidos sin necesidad de instalar servidores complejos.
* **Docker:** Tecnología de contenedores que empaqueta el código, Python y todas sus librerías en una unidad aislada lista para ejecutarse con un único comando.

---

## Estructura del Proyecto

```text
s2026q4c-agente-ventas/
├── app.py                   # Aplicación web principal (interfaz Streamlit)
├── Dockerfile               # Instrucciones para construir la imagen del contenedor
├── docker-compose.yml       # Configuración de servicios, puertos y volúmenes persistentes
├── requirements.txt         # Lista de dependencias y librerías de Python
├── .env                     # Variables de entorno y credenciales de AWS (no se sube a Git)
├── .dockerignore            # Exclusiones para optimizar la construcción de Docker
├── data/                    # Almacenamiento persistente de bases de datos SQLite
│   ├── ventas.db            # Base de datos principal con las tablas de análisis
│   └── chat_history.db      # Historial persistente de conversaciones
├── exports/                 # Carpeta donde se guardan gráficos (.png) y reportes (.csv/.xlsx)
└── src/                     # Código fuente modular del sistema
    ├── agent.py             # Configuración del agente LangGraph, Amazon Bedrock y cliente MCP
    ├── mcp_server.py        # Servidor MCP de solo lectura e inspección dinámica de esquemas
    ├── tools_actions.py     # Herramientas para generación de gráficos y exportación de archivos
    ├── db_importer.py       # Motor universal de importación de archivos CSV y Excel
    ├── db_setup.py          # Script generador de datos iniciales de demostración
    └── chat_storage.py      # Gestión de sesiones e historial de chat en SQLite

```

---

## Requisitos Previos

Antes de iniciar el proyecto, asegúrate de contar con:

1. **Cuenta de AWS con acceso a Amazon Bedrock:**
* Tener habilitado el modelo **Amazon Nova** (`us.amazon.nova-lite-v1:0`) en la región configurada (por defecto `us-east-1`).
* Contar con credenciales de acceso válidas (`AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY` y opcionalmente `AWS_SESSION_TOKEN` si usas credenciales temporales).


2. **Docker y Docker Compose** instalados en el equipo (para la ejecución recomendada), o **Python 3.12+** si se desea ejecutar de forma local.

---

## Instalación y Ejecución con Docker (Recomendado)

### 1. Clonar o descargar el repositorio

```bash
git clone <URL_DEL_REPOSITORIO>
cd s2026q4c-agente-ventas

```

### 2. Configurar las variables de entorno

Crea un archivo llamado `.env` en la raíz del proyecto con tus credenciales de AWS:

```env
AWS_REGION=us-east-1
BEDROCK_MODEL_ID=us.amazon.nova-lite-v1:0
AWS_ACCESS_KEY_ID=tu_access_key_aqui
AWS_SECRET_ACCESS_KEY=tu_secret_key_aqui
# Si usas credenciales temporales de AWS SSO / Academy, descomenta la siguiente línea:
# AWS_SESSION_TOKEN=tu_session_token_aqui

```

### 3. Construir y levantar el contenedor

Ejecuta el siguiente comando en la terminal desde la carpeta raíz del proyecto:

```bash
docker compose up --build -d

```

* `--build`: Construye la imagen con todas las dependencias necesarias.
* `-d`: Ejecuta el contenedor en segundo plano.

### 4. Acceder a la aplicación

Abre tu navegador web y entra a:

```text
http://localhost:8501

```

### Comandos útiles de Docker

* **Ver el estado del contenedor:**
```bash
docker compose ps

```


* **Ver los registros (logs) en tiempo real:**
```bash
docker compose logs -f

```


* **Detener la aplicación (conservando tus datos y conversaciones):**
```bash
docker compose down

```



---

## Instalación y Ejecución Local (Sin Docker)

Si prefieres ejecutar la aplicación directamente en tu entorno local de Python:

1. **Crear y activar un entorno virtual:**
```bash
python3 -m venv .venv
source .venv/bin/activate   # En Windows: .venv\Scripts\activate

```


2. **Instalar las dependencias:**
```bash
pip install -r requirements.txt

```


3. **Inicializar la base de datos de ejemplo:**
```bash
python src/db_setup.py

```


4. **Iniciar la interfaz web:**
```bash
streamlit run app.py

```



---

## Guía de Uso de la Interfaz Web

### Panel Lateral Izquierdo (Panel de Control)

El panel lateral está organizado en cuatro submenús desplegables:

1. **Conversaciones:** Permite crear un chat nuevo, cambiar entre conversaciones anteriores guardadas en SQLite o eliminar sesiones antiguas.
2. **Base de Datos SQLite:** Muestra el número total de registros activos, las tablas disponibles y permite previsualizar una muestra de 5 filas.
3. **Importar CSV / Excel:** Permite subir cualquier archivo `.csv`, `.xlsx` o `.xls`, elegir el nombre de la tabla destino y decidir si se reemplaza la tabla actual o se agregan nuevas filas.
4. **Archivos y Gráficos:** Lista todos los gráficos (`.png`) y reportes (`.csv`, `.xlsx`) generados para descargarlos en cualquier momento.

### Ejemplos de Consultas en el Chat

* *"¿Cuáles son las tablas y columnas disponibles en la base de datos?"*
* *"Muestra los 5 productos más vendidos en Medellín con su gráfico de barras."*
* *"¿Qué porcentaje de ingresos aporta cada sede?"*
* *"Guarda las ventas totales por vendedor en un archivo Excel."*
* *"Exporta los resultados anteriores a un archivo CSV."*

---

## Seguridad y Buenas Prácticas

* **Consultas de Solo Lectura:** El servidor MCP bloquea cualquier instrucción SQL que intente modificar, insertar o eliminar datos (`DROP`, `DELETE`, `UPDATE`, `INSERT`), permitiendo únicamente consultas `SELECT` y `WITH`.
* **Protección de Credenciales:** El archivo `.env` está excluido tanto en `.gitignore` como en `.dockerignore` para evitar exponer claves de AWS en repositorios o imágenes compartidas.
* **Persistencia Garantizada:** Mediante los volúmenes `./data:/app/data` y `./exports:/app/exports` definidos en `docker-compose.yml`, toda la información permanece intacta en el disco local incluso si se reconstruye o reinicia el contenedor.

```

```
