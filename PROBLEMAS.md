# Problemas encontrados y cómo se resolvieron

## Fichero `.env` expuesto

😖 `.gitignore` excluía `app/.env`, pero `.dockerignore` no, y el `Dockerfile` hace `COPY app ./app`. En una construcción local, la contraseña quedaba en la imagen.

👍 **Solución:** añadir `**/.env` a `.dockerignore`.

## Incoherencia en el nombre del *workflow* de despliegue

😖 El README hablaba de `deploy.yml` y el fichero era `cd.yml`.

👍 **Solución:** sustituir `cd.yml` por `deploy.yml`, añadir `destroy.yml` para parar o borrar la Container App, y actualizar el README y `AZURE.md`.

## La BD se pierde en Azure

😖 La API guarda las tareas en un archivo SQLite dentro del contenedor. En Azure Container Apps, ese almacenamiento es efímero: desaparece cuando el contenedor se detiene o se reinicia. Además, `deploy.yml` crea una revisión nueva en cada ejecución (`--revision-suffix`), y `destroy.yml` con `desactivar` detiene las revisiones activas, así que en ambos casos la base de datos se vacía.

👍 **Solución:** en local, un volumen de Docker (`-v tasks-data:/srv/data`) conserva la base de datos. En Azure, por ahora, se acepta la pérdida de datos, y el README lo advierte. Una solución viable es sustituir SQLite por una base de datos gestionada externa, como las que ofrece Aiven: la API se conectaría a ella a través de `DB_URL`, añadiendo el controlador correspondiente a las dependencias. Aún no se ha aplicado.

## BD de desarrollo y prueba compartida

😖 Los tests usaban la aplicación con su propia configuración: `lifespan()` creaba las tablas en `tasks.db` y cada petición abría una sesión sobre ese mismo archivo, de modo que `pytest` creaba y borraba tareas en la base de datos de desarrollo. Además, las credenciales de prueba, `admin` y `12345678`, estaban escritas en el código, en lugar de leerse de la configuración.

👍 **Solución:** los tests sustituyen `get_db` mediante `app.dependency_overrides` por una sesión sobre una base de datos SQLite en memoria, en la que crean las tablas. `TestClient` no se usa dentro de un bloque `with`, para que `lifespan()` no se ejecute, y las credenciales se leen de `settings`.

## Publicación sin tests

😖 `build.yml` construía y publicaba la imagen en Docker Hub en cada *push* a `main` sin ejecutar pytest. Que la imagen publicada funcionara dependía de que CI hubiera pasado en la *pull request*, algo que GitHub solo garantiza si la protección de `main` lo exige.

👍 **Solución:** añadir a `build.yml` un *job* `test` y hacer que `publish` dependa de él con `needs: test`.

## Dependencias transitivas sin fijar

😖 Solo las dependencias directas tenían versión fija. El resto (pydantic, anyio…) se resolvía a la última versión disponible en cada instalación, así que el entorno local, CI y la imagen podían acabar con versiones distintas. De hecho, anyio 4.15.0 declaró obsoleto `anyio.abc.BlockingPortal`, que usa starlette 0.38.6, y pytest empezó a mostrar un `DeprecationWarning`.

👍 **Solución:** `constraints.txt`, generado con `pip freeze` en `python:3.12-slim`, fija todas las versiones, con anyio en 4.14.2. `requirements.txt` lo incluye con `-c constraints.txt`, de modo que el entorno local, CI y Docker instalan el mismo conjunto.

## Persistencia de la zona horaria

😖 `creation_date` se escribe en UTC, pero SQLite no guarda la zona horaria, así que la API la devuelve sin ella (por ejemplo, `2026-12-29T03:46:28.606189`). Un cliente que la interprete como hora local la desplazaría una o dos horas en España.

👍 **Solución:** no se ha aplicado. Ningún cliente de la API interpreta hoy esa fecha. La corrección consiste en un tipo de columna que la guarde en UTC sin zona y se la vuelva a asignar al leerla ([SQLAlchemy, Store Timezone Aware Timestamps as Timezone Naive UTC](https://docs.sqlalchemy.org/en/21/core/custom_types.html#store-timezone-aware-timestamps-as-timezone-naive-utc)).

## Permisos de escritura de `appuser` en el volumen

😖 Para conservar la base de datos con un volumen, este debe montarse en una carpeta propia: si se montara en `/srv`, Docker copiaría el código en el volumen y las imágenes nuevas seguirían usando esa copia. Pero si la carpeta no existe en la imagen, Docker crea el punto de montaje como `root`, y `appuser`, el usuario no root que ejecuta la API, no puede crear en él la base de datos (`Permission denied`).

👍 **Solución:** crear `/srv/data` en la imagen, propiedad de `appuser`, y apuntar `DB_URL` a `sqlite:////srv/data/tasks.db`. Al montar un volumen vacío, Docker copia en él el contenido de la carpeta y, según comprobamos, también su propietario, aunque su documentación solo menciona el contenido. Como `appuser` ya no necesita escribir en `/srv`, deja de ser su propietario.

## Descoordinación entre `Settings` y `app/.env`

😖 `app/.env` contenía `AUTH_USER` y `AUTH_PASSWORD`, pero `Settings` solo leía variables de entorno, así que la API ignoraba el archivo y usaba los valores por defecto. Además, pydantic-settings busca `.env` en el directorio de trabajo, no en `app/`.

👍 **Solución:** indicar `env_file=".env"` en `Settings` y mover el archivo a la raíz del proyecto. `.env.example` documenta todas las variables con sus valores por defecto.

## Conflicto de `DB_URL` entre `.env.example` y la imagen

😖 Con un `.env` copiado de `.env.example`, `docker run --env-file .env` fallaba al arrancar (`unable to open database file`): la plantilla definía `DB_URL=sqlite:///./tasks.db`, que sustituía al `DB_URL` de la imagen y apuntaba a `/srv`, donde `appuser` ya no puede escribir.

👍 **Solución:** dejar `DB_URL` comentada en `.env.example`. En local, `Settings` usa el mismo valor por defecto.
