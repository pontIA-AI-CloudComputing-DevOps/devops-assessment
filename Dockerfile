FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /srv
COPY requirements.txt constraints.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY app ./app
# Un volumen vacío montado aquí hereda su propietario, `appuser`. Sin la carpeta, sería de `root`:
# [Docker, Mounting a volume over existing data](https://docs.docker.com/engine/storage/volumes/#mounting-a-volume-over-existing-data).
RUN useradd -r appuser && mkdir /srv/data && chown appuser /srv/data
ENV DB_URL=sqlite:////srv/data/tasks.db
USER appuser
EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
