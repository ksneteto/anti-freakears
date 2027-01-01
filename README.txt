# Discord AutoBan Bot

## Archivos
- `bot.py`: código del bot.
- `.github/workflows/bot.yml`: workflow de GitHub Actions.
- `blacklist.json` y `banlogs.json`: datos persistentes guardados en el repositorio mediante commits.

## Configuración
1. Crear una aplicación/bot en https://discord.com/developers/applications.
2. En Bot, activar **Server Members Intent**.
3. Invitarlo con los scopes `bot` y `applications.commands`, y permisos `Ban Members`.
4. En GitHub, crear un repositorio y subir estos archivos conservando la ruta `.github/workflows/bot.yml`.
5. En Settings > Secrets and variables > Actions, crear el secret `DISCORD_BOT_TOKEN` con el token del bot.
6. En Settings > Actions > General, permitir **Read and write permissions** para el token de Actions (el workflow también declara `contents: write`).
7. Ejecutar Actions > Discord AutoBan Bot > Run workflow.

## Uso
- `/blacklist agregar usuario_id:123456789012345678`
- `/blacklist quitar usuario_id:123456789012345678`
- `/blacklist lista`
- `/blacklist comprobar usuario_id:123456789012345678`
- `/banlogs`

Los comandos son solo para administradores y las respuestas son privadas (ephemeral).
Para obtener un ID: Discord > Ajustes > Avanzado > activar Modo desarrollador; luego mantener pulsado/clic derecho en el perfil > Copiar ID.

GitHub Actions limita cada ejecución a 6 horas; si se detiene, volver a iniciarla desde Actions.
