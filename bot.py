import os
import json
import asyncio
import subprocess
from datetime import datetime, timezone
from pathlib import Path

import discord
from discord import app_commands
from discord.ext import commands

BASE_DIR = Path(__file__).parent
BLACKLIST_FILE = BASE_DIR / "blacklist.json"
BANLOG_FILE = BASE_DIR / "banlogs.json"

def load_json(path, default):
    try:
        with path.open("r", encoding="utf-8") as f:
            data = json.load(f)
            return data
    except (FileNotFoundError, json.JSONDecodeError):
        return default

blacklist = load_json(BLACKLIST_FILE, {})
banlogs = load_json(BANLOG_FILE, [])

def save_json(path, data):
    with path.open("w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

def persist_to_github():
    """Commit JSON changes so they survive a GitHub Actions runner restart."""
    if not os.getenv("GITHUB_ACTIONS"):
        return
    try:
        subprocess.run(["git", "config", "user.name", "github-actions[bot]"], check=True)
        subprocess.run(["git", "config", "user.email", "41898282+github-actions[bot]@users.noreply.github.com"], check=True)
        subprocess.run(["git", "add", "blacklist.json", "banlogs.json"], check=True)
        diff = subprocess.run(["git", "diff", "--cached", "--quiet"])
        if diff.returncode == 0:
            return
        subprocess.run(
            ["git", "commit", "-m", "Update AutoBan data"],
            check=True,
            stdout=subprocess.DEVNULL,
        )
        # Retry once after rebasing in case another update reached the repo.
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
    # Administrator or Manage Server permission can manage the blacklist.
    return perms.administrator or perms.manage_guild

admin_only = app_commands.check(is_admin)

intents = discord.Intents.default()
intents.members = True

bot = commands.Bot(command_prefix="!", intents=intents)

blacklist_group = app_commands.Group(
    name="blacklist",
    description="Administra la lista de usuarios que serán baneados al entrar."
)

@blacklist_group.command(name="agregar", description="Agrega un ID de usuario a la lista negra.")
@admin_only
@app_commands.describe(usuario_id="ID numérico de Discord del usuario")
async def blacklist_add(interaction: discord.Interaction, usuario_id: str):
    if not usuario_id.isdigit():
        await interaction.response.send_message("Ingresá un ID numérico válido de Discord.", ephemeral=True)
        return
    user_id = int(usuario_id)
    if str(user_id) in blacklist:
        await interaction.response.send_message("Ese usuario ya está en la lista negra.", ephemeral=True)
        return

    blacklist[str(user_id)] = {
        "added_by": interaction.user.id,
        "added_at": datetime.now(timezone.utc).isoformat()
    }
    save_all()
    await interaction.response.send_message(
        f"Usuario `{user_id}` agregado. Si entra al servidor, será baneado automáticamente.",
        ephemeral=True
    )

@blacklist_group.command(name="quitar", description="Quita un ID de la lista negra.")
@admin_only
@app_commands.describe(usuario_id="ID numérico de Discord del usuario")
async def blacklist_remove(interaction: discord.Interaction, usuario_id: str):
    if not usuario_id.isdigit():
        await interaction.response.send_message("Ingresá un ID numérico válido de Discord.", ephemeral=True)
        return
    user_id = int(usuario_id)
    if str(user_id) not in blacklist:
        await interaction.response.send_message("Ese usuario no está en la lista negra.", ephemeral=True)
        return
    del blacklist[str(user_id)]
    save_all()
    await interaction.response.send_message(f"Usuario `{user_id}` eliminado de la lista negra.", ephemeral=True)

@blacklist_group.command(name="lista", description="Muestra los IDs de la lista negra (solo admins).")
@admin_only
async def blacklist_list(interaction: discord.Interaction):
    if not blacklist:
        await interaction.response.send_message("La lista negra está vacía.", ephemeral=True)
        return
    lines = [f"• `{uid}`" for uid in list(blacklist.keys())[:40]]
    extra = len(blacklist) - len(lines)
    message = "**Usuarios en la lista negra:**\n" + "\n".join(lines)
    if extra > 0:
        message += f"\n… y {extra} más."
    await interaction.response.send_message(message, ephemeral=True)

@blacklist_group.command(name="comprobar", description="Comprueba si un ID está en la lista negra.")
@admin_only
@app_commands.describe(usuario_id="ID numérico de Discord del usuario")
async def blacklist_check(interaction: discord.Interaction, usuario_id: str):
    if not usuario_id.isdigit():
        await interaction.response.send_message("Ingresá un ID numérico válido de Discord.", ephemeral=True)
        return
    user_id = int(usuario_id)
    status = "SÍ está en la lista negra." if str(user_id) in blacklist else "NO está en la lista negra."
    await interaction.response.send_message(f"`{user_id}` {status}", ephemeral=True)

bot.tree.add_command(blacklist_group)

@bot.tree.command(name="banlogs", description="Muestra los baneos automáticos recientes (solo admins).")
@admin_only
async def banlogs_command(interaction: discord.Interaction):
    if not banlogs:
        await interaction.response.send_message("Todavía no hay baneos automáticos registrados.", ephemeral=True)
        return
    recent = banlogs[-15:][::-1]
    lines = []
    for entry in recent:
        when = entry.get("time", "fecha desconocida")
        uid = entry.get("user_id", "desconocido")
        lines.append(f"• Usuario `{uid}` — {when}")
    await interaction.response.send_message("**Últimos baneos automáticos:**\n" + "\n".join(lines), ephemeral=True)

@bot.event
async def on_ready():
    try:
        synced = await bot.tree.sync()
        print(f"Conectado como {bot.user}. Comandos sincronizados: {len(synced)}")
    except Exception as exc:
        print(f"Error sincronizando comandos: {exc}")

@bot.event
async def on_member_join(member: discord.Member):
    if str(member.id) not in blacklist:
        return
    try:
        await member.ban(reason="AutoBan: usuario incluido en la lista negra.")
        banlogs.append({
            "user_id": member.id,
            "guild_id": member.guild.id,
            "time": datetime.now(timezone.utc).isoformat(),
            "reason": "Incluido en la lista negra"
        })
        save_all()
        print(f"AutoBan aplicado a {member.id} en {member.guild.name}")
    except discord.Forbidden:
        print(f"No tengo permiso para banear a {member.id}. Revisá el rol y el permiso Ban Members.")
    except discord.HTTPException as exc:
        print(f"Discord no permitió banear a {member.id}: {exc}")

@bot.tree.error
async def on_app_command_error(interaction: discord.Interaction, error: app_commands.AppCommandError):
    if isinstance(error, app_commands.CheckFailure):
        message = "No tenés permiso para usar este comando. Solo administradores."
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
