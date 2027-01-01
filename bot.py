import os
import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path

import discord
from discord import app_commands
from discord.ext import commands

BASE_DIR = Path(__file__).parent
BLACKLIST_FILE = BASE_DIR / "blacklist.json"
BANLOG_FILE = BASE_DIR / "banlogs.json"

# Usuarios que deben ser baneados automáticamente si entran.
INITIAL_BLACKLIST = {
    "1314320862681501761": "Modded",
    "1468361706953773248": "Hope",
    "1502428719782822000": "Deo",
}

def load_json(path, default):
    try:
        with path.open("r", encoding="utf-8") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return default

loaded_blacklist = load_json(BLACKLIST_FILE, {})
# Guardar siempre los IDs como texto: así funcionan igual antes y después de reiniciar.
blacklist = {str(uid): info for uid, info in loaded_blacklist.items()}
for user_id, display_name in INITIAL_BLACKLIST.items():
    blacklist.setdefault(user_id, {
        "name": display_name,
        "added_by": "configured",
        "added_at": "preconfigured"
    })

banlogs = load_json(BANLOG_FILE, [])

def save_json(path, data):
    with path.open("w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

def persist_to_github():
    if not os.getenv("GITHUB_ACTIONS"):
        return
    try:
        subprocess.run(["git", "config", "user.name", "github-actions[bot]"], check=True)
        subprocess.run(["git", "config", "user.email", "41898282+github-actions[bot]@users.noreply.github.com"], check=True)
        subprocess.run(["git", "add", "blacklist.json", "banlogs.json"], check=True)
        diff = subprocess.run(["git", "diff", "--cached", "--quiet"])
        if diff.returncode == 0:
            return
        subprocess.run(["git", "commit", "-m", "Update Anti-Freakears data"], check=True,
                       stdout=subprocess.DEVNULL)
        result = subprocess.run(["git", "push"], capture_output=True, text=True)
        if result.returncode != 0:
            subprocess.run(["git", "pull", "--rebase"], check=True)
            subprocess.run(["git", "push"], check=True)
    except Exception as exc:
        print(f"[WARN] No se pudo guardar en GitHub: {exc}")

def save_all():
    save_json(BLACKLIST_FILE, blacklist)
    save_json(BANLOG_FILE, banlogs)
    persist_to_github()

def is_admin(interaction: discord.Interaction) -> bool:
    if not interaction.guild or not isinstance(interaction.user, discord.Member):
        return False
    perms = interaction.user.guild_permissions
    return perms.administrator or perms.manage_guild

admin_only = app_commands.check(is_admin)

intents = discord.Intents.default()
intents.members = True
bot = commands.Bot(command_prefix="!", intents=intents)

blacklist_group = app_commands.Group(
    name="blacklist",
    description="Administra la lista de usuarios que serán baneados al entrar."
)

@blacklist_group.command(name="agregar", description="Agrega un ID a la lista negra.")
@admin_only
@app_commands.describe(usuario_id="ID numérico de Discord")
async def blacklist_add(interaction: discord.Interaction, usuario_id: str):
    if not usuario_id.isdigit():
        await interaction.response.send_message("Ingresá un ID numérico válido.", ephemeral=True)
        return
    user_id = str(int(usuario_id))
    if user_id in blacklist:
        await interaction.response.send_message("Ese usuario ya está en la lista negra.", ephemeral=True)
        return
    blacklist[user_id] = {
        "added_by": str(interaction.user.id),
        "added_at": datetime.now(timezone.utc).isoformat()
    }
    save_all()
    await interaction.response.send_message(
        f"`{user_id}` agregado. Será baneado automáticamente si entra.", ephemeral=True
    )

@blacklist_group.command(name="quitar", description="Quita un ID de la lista negra.")
@admin_only
@app_commands.describe(usuario_id="ID numérico de Discord")
async def blacklist_remove(interaction: discord.Interaction, usuario_id: str):
    if not usuario_id.isdigit():
        await interaction.response.send_message("Ingresá un ID numérico válido.", ephemeral=True)
        return
    user_id = str(int(usuario_id))
    if user_id not in blacklist:
        await interaction.response.send_message("Ese usuario no está en la lista negra.", ephemeral=True)
        return
    del blacklist[user_id]
    save_all()
    await interaction.response.send_message(f"`{user_id}` eliminado de la lista negra.", ephemeral=True)

@blacklist_group.command(name="lista", description="Muestra los IDs de la lista negra (solo admins).")
@admin_only
async def blacklist_list(interaction: discord.Interaction):
    if not blacklist:
        await interaction.response.send_message("La lista negra está vacía.", ephemeral=True)
        return
    lines = [f"• `{uid}`" for uid in list(blacklist.keys())[:40]]
    extra = len(blacklist) - len(lines)
    message = "**Usuarios en la lista negra:**\n" + "\n".join(lines)
    if extra:
        message += f"\n… y {extra} más."
    await interaction.response.send_message(message, ephemeral=True)

@blacklist_group.command(name="comprobar", description="Comprueba si un ID está en la lista negra.")
@admin_only
@app_commands.describe(usuario_id="ID numérico de Discord")
async def blacklist_check(interaction: discord.Interaction, usuario_id: str):
    if not usuario_id.isdigit():
        await interaction.response.send_message("Ingresá un ID numérico válido.", ephemeral=True)
        return
    user_id = str(int(usuario_id))
    status = "SÍ está en la lista negra." if user_id in blacklist else "NO está en la lista negra."
    await interaction.response.send_message(f"`{user_id}` {status}", ephemeral=True)

bot.tree.add_command(blacklist_group)

@bot.tree.command(name="banlogs", description="Muestra los baneos automáticos recientes (solo admins).")
@admin_only
async def banlogs_command(interaction: discord.Interaction):
    if not banlogs:
        await interaction.response.send_message("Todavía no hay baneos automáticos registrados.", ephemeral=True)
        return
    lines = [
        f"• Usuario `{entry.get('user_id', 'desconocido')}` — {entry.get('time', 'fecha desconocida')}"
        for entry in banlogs[-15:][::-1]
    ]
    await interaction.response.send_message("**Últimos baneos automáticos:**\n" + "\n".join(lines), ephemeral=True)

@bot.event
async def on_ready():
    try:
        synced = await bot.tree.sync()
        print(f"Conectado como {bot.user}. Comandos sincronizados: {len(synced)}")
        # Persistir la lista inicial para que quede visible en blacklist.json.
        save_all()
    except Exception as exc:
        print(f"Error sincronizando comandos/guardando datos: {exc}")

@bot.event
async def on_member_join(member: discord.Member):
    if str(member.id) not in blacklist:
        return
    try:
        await member.ban(reason="AutoBan de Anti-Freakears: usuario incluido en la lista negra.")
        banlogs.append({
            "user_id": member.id,
            "guild_id": member.guild.id,
            "time": datetime.now(timezone.utc).isoformat(),
            "reason": "Incluido en la lista negra"
        })
        save_all()
        print(f"AutoBan aplicado a {member.id} en {member.guild.name}")
    except discord.Forbidden:
        print(f"No tengo permiso para banear a {member.id}. Revisá Ban Members y la posición del rol.")
    except discord.HTTPException as exc:
        print(f"Discord no permitió banear a {member.id}: {exc}")

@bot.tree.error
async def on_app_command_error(interaction: discord.Interaction, error: app_commands.AppCommandError):
    if isinstance(error, app_commands.CheckFailure):
        message = "No tenés permiso para usar este comando. Solo administradores o personas con Manage Server."
    else:
        message = "Ocurrió un error al ejecutar el comando."
        print(f"Error de comando: {error}")
    if interaction.response.is_done():
        await interaction.followup.send(message, ephemeral=True)
    else:
        await interaction.response.send_message(message, ephemeral=True)

token = os.getenv("DISCORD_BOT_TOKEN")
if not token:
    raise RuntimeError("Falta la variable DISCORD_BOT_TOKEN.")
bot.run(token)
