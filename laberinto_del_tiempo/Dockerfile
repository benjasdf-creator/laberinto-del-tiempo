FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /api

# Primero las dependencias (así Docker las cachea si no cambian)
COPY requirements.txt .
RUN pip install -r requirements.txt

COPY . .

EXPOSE 8000

# El comando real lo define docker-compose.yml (migrar, poblar héroes y arrancar)
CMD ["sh", "-c", "python manage.py migrate --noinput && python manage.py poblar_personajes && python manage.py runserver 0.0.0.0:8000"]
