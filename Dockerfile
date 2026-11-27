FROM python:3.12-slim

# Evitar archivos .pyc y habilitar logs sin buffer en consola
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

# Instalar dependencias del sistema mínimas
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Instalar dependencias de Python primero (aprovecha caché de capas de Docker)
COPY requirements.txt .
RUN pip install --upgrade pip && pip install -r requirements.txt

# Copiar el código fuente del proyecto
COPY . .

# Asegurar directorios persistentes
RUN mkdir -p data exports

# Exponer puerto por defecto de Streamlit
EXPOSE 8501

# Inicializar la BD de ejemplo si no existe y arrancar Streamlit
CMD ["sh", "-c", "if [ ! -f data/ventas.db ]; then python src/db_setup.py; fi && streamlit run app.py --server.port=8501 --server.address=0.0.0.0"]