# API y app web del nodo de niebla - Proyecto integrador Tema 2 - Pareja 2
# Imagen ligera de Python 3.12 (sin TensorFlow completo, solo el interprete de LiteRT)
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    MODELO=""

WORKDIR /api

# primero las dependencias, asi Docker reutiliza esta capa si solo cambia el codigo
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# despues el codigo y el modelo (los mismos archivos de modelos/despliegue)
COPY app/ app/
COPY modelo/ modelo/

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
