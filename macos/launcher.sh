#!/bin/bash
# Starts the game with the remembered data folder, or the one get-game.command
# downloads to. Asks for the folder when neither of them contains the game.
here="$(cd "$(dirname "$0")" && pwd)"
settings="$HOME/Library/Application Support/SpaceRangersHD"
saved="$settings/game-folder.txt"

is_game_folder() {
  [ -f "$1/install.txt" ] && [ -d "$1/DATA" ] && [ -d "$1/CFG" ]
}

game="$(cat "$saved" 2>/dev/null)"
is_game_folder "$game" || game="$HOME/Games/SpaceRangersHD"
message="Выберите папку установленной игры Space Rangers HD, в которой лежат DATA и CFG."
until is_game_folder "$game"; do
  game="$(osascript - "$message" <<'APPLESCRIPT'
on run {message}
  activate
  return POSIX path of (choose folder with prompt message)
end run
APPLESCRIPT
)" || exit 0
  game="${game%/}"
  message="В этой папке нет install.txt, DATA и CFG. Выберите папку, куда установлена Space Rangers HD."
done
mkdir -p "$settings"
printf '%s\n' "$game" > "$saved"

exec "$here/Rangers" "--game-dir=$game" "$@"
