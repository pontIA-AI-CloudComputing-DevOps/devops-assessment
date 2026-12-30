# Problemas encontrados y cómo se resolvieron

Registro técnico de las incidencias detectadas durante el desarrollo y el despliegue de `tasks-api`, agrupadas por ámbito.

## Seguridad y configuración

### Fichero `.env` expuesto en la imagen Docker
- **Problema:** `.gitignore` excluía `app/.env`, pero `.dockerignore` no, y el `Dockerfile` ejecuta `COPY app ./app`. En una construcción local, la contraseña quedaba incluida en la imagen.
- **Solución:** Añadir `**/.env` (y `credenciales.json`) a `.dockerignore`.

### Descoordinación entre `Settings` y `app/.env`
- **Problema:** `app/.env` contenía `AUTH_USER` y `AUTH_PASSWORD`, pero `Settings` solo leía variables de entorno, por lo que ignoraba el archivo y usaba los valores por defecto. Además, `pydantic-settings` busca `.env` en el directorio de trabajo, no en `app/`.
- **Solución:** Configurar `env_file=".env"` en `Settings`, mover el archivo a la raíz del proyecto y documentar las variables en `.env.example`.

### Conflicto de `DB_URL` entre `.env.example` y la imagen
- **Problema:** Al usar un `.env` copiado de `.env.example`, `docker run --env-file .env` fallaba al arrancar (`unable to open database file`): la plantilla definía `DB_URL=sqlite:///./tasks.db`, sobrescribiendo el `DB_URL` de la imagen y apuntando a `/srv`, donde `appuser` no tiene permisos de escritura.
- **Solución:** Dejar `DB_URL` comentada en `.env.example`. En local, `Settings` mantiene el mismo valor por defecto.

### Contraseña y `DB_URL` visibles en la configuración de Azure
- **Problema:** `deploy.yml` pasa `AUTH_PASSWORD` y `DB_URL` a la Container App como variables de entorno normales, no como secretos. Cualquiera que pueda ver la configuración de la app en Azure puede leer ambos valores, y `DB_URL` incluye la contraseña de la base de datos.
- **Estado:** Limitación aceptada para no depender de `az containerapp secret set`, que requiere un permiso adicional (ver [Permiso insuficiente para configurar la Container App](#permiso-insuficiente-para-configurar-la-container-app)). El comando de despliegue usa `--output none` para que su respuesta no muestre los valores en el *log* público ([Azure CLI, Output formats](https://learn.microsoft.com/en-us/cli/azure/format-output-azure-cli)).

## Base de datos y persistencia

### Pérdida de datos en Azure Container Apps
- **Problema:** La API guardaba las tareas en un archivo SQLite dentro del contenedor. En Azure Container Apps, ese almacenamiento es efímero y desaparece al detener o reiniciar el contenedor. Además, `deploy.yml` crea una revisión nueva en cada ejecución (`--revision-suffix`), y `destroy.yml` con `desactivar` detiene las revisiones activas, así que en ambos casos se perdían las tareas.
- **Solución:** En local, un volumen de Docker (`-v tasks-data:/srv/data`) conserva los datos. En Azure, las tareas se guardan en una base de datos PostgreSQL de Aiven, externa al contenedor, dada la restricción de no crear recursos en Azure. La API se conecta con psycopg 3 mediante `DB_URL`, que `deploy.yml` guardaba al principio como secreto de la Container App. Ahora la pasa como variable de entorno por falta de permisos en Azure (ver [Permiso insuficiente para configurar la Container App](#permiso-insuficiente-para-configurar-la-container-app)). Las limitaciones del plan gratuito se describen en el [README](README.md#azure).

### Permisos de escritura de `appuser` en el volumen
- **Problema:** El volumen debía montarse en una carpeta propia para no sobrescribir `/srv`. Si la carpeta no existe en la imagen, Docker crea el punto de montaje como `root`, impidiendo que `appuser` cree la base de datos (`Permission denied`).
- **Solución:** Crear `/srv/data` en el `Dockerfile` con propietario `appuser` y apuntar `DB_URL` a `sqlite:////srv/data/tasks.db`. Al montar un volumen vacío, Docker hereda su propietario.

### Base de datos compartida entre desarrollo y tests
- **Problema:** Los tests usaban la aplicación con su configuración real: `lifespan()` creaba tablas en `tasks.db` y `pytest` creaba y borraba tareas sobre la base de datos de desarrollo. Además, las credenciales de prueba (`admin` / `12345678`) estaban escritas a mano.
- **Solución:** Sobrescribir `get_db` con `app.dependency_overrides` para usar una SQLite en memoria en los tests, evitar el bloque `with` en `TestClient` para que no se ejecute `lifespan()` y leer las credenciales desde `settings`.

### Persistencia de la zona horaria
- **Problema:** `creation_date` se escribía en UTC, pero SQLite no conserva la zona horaria, por lo que la API la devolvía sin ella (por ejemplo, `2026-12-29T03:46:28.606189`). Un cliente que la interpretase como hora local la desplazaría una o dos horas en España. En PostgreSQL, además, se guardaba desplazada si la sesión no estaba en UTC.
- **Solución:** Crear el tipo de columna `UTCDateTime` en `app/models.py`, que guarda la fecha en UTC sin zona y se la vuelve a asignar al leerla ([SQLAlchemy, Store Timezone Aware Timestamps as Timezone Naive UTC](https://docs.sqlalchemy.org/en/21/core/custom_types.html#store-timezone-aware-timestamps-as-timezone-naive-utc)).

## Código y API

### Colisión de rutas entre `/tasks/stats` y `/tasks/{task_id}`
- **Problema:** En FastAPI las rutas se evalúan en orden de declaración. Si `GET /tasks/stats` se define después de `GET /tasks/{task_id}`, FastAPI intenta convertir `"stats"` a entero y devuelve un error `422`.
- **Solución:** Declarar el *endpoint* `GET /tasks/stats` antes de `GET /tasks/{task_id}` en `app/main.py`.

### Dependencias transitivas sin fijar
- **Problema:** Solo las dependencias directas tenían versión fija. Las transitivas se resolvían a la última disponible en cada instalación, provocando diferencias entre local, CI y Docker (por ejemplo, `anyio 4.15.0` introdujo un `DeprecationWarning` con `starlette 0.38.6`).
- **Solución:** Añadir `constraints.txt` generado con `pip freeze` en `python:3.12-slim` (con `anyio==4.14.2`) e incluirlo con `-c constraints.txt` en `requirements.txt`.

## CI/CD y despliegue

### Incoherencia en el nombre del *workflow* de despliegue
- **Problema:** El README referenciaba `deploy.yml`, pero el archivo real se llamaba `cd.yml`.
- **Solución:** Renombrar `cd.yml` a `deploy.yml`, añadir `destroy.yml` para parar o borrar la Container App y actualizar `README.md` y `AZURE.md`.

### Despliegue sin acceso al repositorio privado de Docker Hub
- **Problema:** La imagen está en un repositorio privado de Docker Hub, pero `deploy.yml` no daba a Azure ninguna credencial para descargarla.
- **Solución:** Registrar el acceso con `az containerapp registry set` antes de actualizar la Container App.

### Permiso insuficiente para configurar la Container App
- **Problema:** *Deploy* falló en `az containerapp secret set` con `LinkedAuthorizationFailed`, porque el *service principal* no tenía el permiso `Microsoft.App/managedEnvironments/join/action`. Ese comando reenvía la definición completa de la app (PUT), incluido el entorno al que pertenece.
- **Solución:** Eliminar ese paso y pasar los valores como variables de entorno con `az containerapp update`, que solo envía los cambios (PATCH).
- **Pendiente:** `az containerapp registry set`, que guarda las credenciales de Docker Hub, también usa PUT. El permiso se ha concedido de forma temporal, así que se espera que ese paso falle con el mismo error cuando se retire. Las alternativas son mantener el permiso, guardar las credenciales una vez y eliminar el paso, o hacer pública la imagen.

### Comprobación de salud contra la revisión anterior
- **Problema:** En modo de revisión única, la revisión anterior recibe el tráfico hasta que la nueva está lista, así que `/health` podía responder bien aunque la imagen nueva no arrancara.
- **Solución:** Esperar a que `latestReadyRevisionName` sea la revisión recién creada antes de comprobar `/health`.

### Publicación en Docker Hub sin ejecutar tests
- **Problema:** `build.yml` construía y publicaba la imagen en cada *push* a `main` sin pasar `pytest`, dependiendo únicamente de que CI hubiera terminado en verde en la PR.
- **Solución:** Añadir el *job* `test` en `build.yml` y hacer que `publish` dependa de él mediante `needs: test`.

### Ejecuciones redundantes y builds lentos en CI
- **Problema:** Varios *pushes* seguidos a una misma PR lanzaban ejecuciones paralelas innecesarias de `ci.yml`, y cada construcción de imagen partía sin caché entre ejecuciones.
- **Solución:** Añadir `concurrency` con `cancel-in-progress: true` en `ci.yml` y configurar la caché nativa de GitHub Actions (`type=gha`) en `docker/build-push-action@v6` en `ci.yml` y `build.yml`.
