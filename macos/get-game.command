#!/bin/bash
# Downloads the Windows version of Space Rangers HD from your Steam account.
# SteamCMD, Valve's official console client, asks for the password and the
# Steam Guard code itself; this script never sees them.
set -euo pipefail
steam="$(cd "$(dirname "$0")/.." && pwd)/.local/macos/steamcmd"
game="$HOME/Games/SpaceRangersHD"

echo "Игра (около 2,8 ГБ) скачается в $game"
echo "Она должна быть куплена на вашем аккаунте: https://store.steampowered.com/app/214730/"
read -r -p "Логин Steam: " login

if [ ! -x "$steam/steamcmd.sh" ]; then
  mkdir -p "$steam"
  curl -fsSL https://steamcdn-a.akamaihd.net/client/installer/steamcmd_osx.tar.gz | tar xz -C "$steam"
fi
"$steam/steamcmd.sh" +@sSteamCmdForcePlatformType windows +force_install_dir "$game" \
  +login "$login" +app_update 214730 validate +quit || true

if [ -f "$game/install.txt" ] && [ -d "$game/DATA" ] && [ -d "$game/CFG" ]; then
  echo "Готово. Запускайте Space Rangers HD.app"
else
  echo "Игра не скачалась, причина выше. Частые: неверный пароль или игра не куплена на этом аккаунте."
  exit 1
fi
