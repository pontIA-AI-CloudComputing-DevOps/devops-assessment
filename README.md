# Introducción a DevOps (PontIA)

## Integrantes

| Nombre y apellidos |


## Qué es

API REST en FastAPI para gestionar tareas (en memoria), con CI/CD en GitHub Actions: tests → imagen en Docker Hub → despliegue en Azure Container Apps.

## Estructura

```
app/main.py                  API (CRUD /tasks y /health)
tests/test_api.py            Tests con pytest
Dockerfile                   Imagen (python:3.12-slim, usuario no root)
requirements*.txt            Dependencias de ejecución / desarrollo
.github/workflows/ci.yml     Integración: PR a main → tests + build Docker
.github/workflows/build.yml  Construcción: push a main → publica en Docker Hub
.github/workflows/deploy.yml Despliegue: solo manual → Azure Container Apps
.github/workflows/destroy.yml Parada o borrado: solo manual
AZURE.md                     Login en Azure y gestión de secretos
PROBLEMAS.md                 Problemas encontrados y cómo se resolvieron
```

## Uso local

```bash
pip install -r requirements-dev.txt
pytest
uvicorn app.main:app --reload     # http://localhost:8000/docs
docker build -t tasks-api . && docker run -p 8000:8000 tasks-api
```

Endpoints: `GET /health`, `GET/POST /tasks`, `GET/PUT/DELETE /tasks/{id}`.

## Pipelines

1. **CI** (`pull_request` a `main`): ejecuta pytest y comprueba que la imagen construye.
2. **Build** (`push` a `main`): publica `tasks-api:latest` y `tasks-api:<sha>` en Docker Hub.
3. **Deploy** (`workflow_dispatch`): actualiza la Container App con el tag indicado, comprueba `/health` y muestra la URL en el resumen de la ejecución.
4. **Destroy** (`workflow_dispatch`): pide escribir el nombre de la app. `desactivar` (por defecto) la para y se recupera lanzando Deploy. `eliminar` la borra: Deploy no puede volver a crearla.

### Secretos y variables

Los valores **no están en el repositorio**: se configuran en GitHub, en
**Settings → Secrets and variables → Actions**. Los workflows los leen como
`${{ secrets.NOMBRE }}` y `${{ vars.NOMBRE }}`. Si falta alguno obligatorio,
GitHub lo sustituye por una cadena vacía y el paso correspondiente falla.

**Pestaña `Secrets` → New repository secret** (valores sensibles, no se pueden volver a leer):

| Nombre | Contenido | Usado en |
|---|---|---|
| `DOCKERHUB_USERNAME` | Usuario de Docker Hub | `build.yml`, `deploy.yml` |
| `DOCKERHUB_TOKEN` | Access token de Docker Hub con permiso de escritura (Docker Hub → Account Settings → Personal access tokens) | `build.yml` |
| `AZURE_CREDENTIALS` | JSON del service principal facilitado por el profesor | `deploy.yml`, `destroy.yml` |
| `AUTH_PASSWORD` | Contraseña de la API; se guarda como secreto de la Container App. Usar una distinta de la de desarrollo | `deploy.yml` |

**Pestaña `Variables` → New repository variable** (valores no sensibles):

| Nombre | Contenido | Obligatoria | Usado en |
|---|---|---|---|
| `AZURE_CONTAINER_APP` | Nombre de la Container App (lo da el profesor) | Sí | `deploy.yml`, `destroy.yml` |
| `AZURE_RESOURCE_GROUP` | Resource group de Azure (lo da el profesor) | Sí | `deploy.yml`, `destroy.yml` |
| `AUTH_USER` | Usuario de la API | No (por defecto `admin`) | `deploy.yml` |
| `CORS_ORIGINS` | Orígenes CORS separados por comas | No (por defecto `*`) | `deploy.yml` |

`ci.yml` no necesita ninguno. `build.yml` solo necesita los dos de Docker Hub, y
debe tenerlos creados antes del primer merge a `main`.

Alternativa por terminal con GitHub CLI, dentro del repo:

```bash
gh secret set DOCKERHUB_USERNAME
gh secret set DOCKERHUB_TOKEN
gh secret set AZURE_CREDENTIALS < credenciales.json
gh secret set AUTH_PASSWORD
gh variable set AZURE_CONTAINER_APP --body "<nombre-app>"
gh variable set AZURE_RESOURCE_GROUP --body "<resource-group>"
```

La API protege `/tasks` con autenticación básica; `/health` es público. En local, sin variables, el usuario es `admin` y la contraseña `12345678`.

## Flujo de trabajo Git

Ramas `feature/*` → Pull Request a `main` (CI en verde obligatorio) → merge → build automático.