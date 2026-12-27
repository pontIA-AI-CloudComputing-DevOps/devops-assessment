# Problemas encontrados y cómo se resolvieron

## Los workflows no estaban en la raíz del repositorio

Estaban en `devops/.github/workflows/`. GitHub Actions solo detecta los de
`.github/workflows/` en la raíz, así que no se habría ejecutado ninguno.

**Solución:** moverlos a la raíz del proyecto.

## El fichero `.env` podía acabar dentro de la imagen Docker

`.gitignore` excluía `app/.env`, pero `.dockerignore` no, y el `Dockerfile` hace
`COPY app ./app`. En una construcción local, la contraseña quedaba en la imagen.

**Solución:** añadir `**/.env` a `.dockerignore`.

## El nombre del workflow de despliegue no coincidía con la documentación

El README hablaba de `deploy.yml` y el fichero era `cd.yml`.

**Solución:** renombrarlo a `deploy.yml` y actualizar `AZURE.md`.
