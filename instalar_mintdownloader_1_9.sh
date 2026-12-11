#!/usr/bin/env bash
set -e

APP_DIR="$HOME/.local/share/mintdownloader"
BIN_DIR="$HOME/.local/bin"
DESKTOP_DIR="$HOME/.local/share/applications"
ICON_DIR="$HOME/.local/share/icons"
SOURCE_DIR="$(cd "$(dirname "$0")" && pwd)"
SOURCE_FILE="$SOURCE_DIR/MintDownloader_1_9.py"
SOURCE_ICON="$SOURCE_DIR/mintdownloader.svg"

if [ ! -f "$SOURCE_FILE" ]; then
    echo "Falta MintDownloader_1_9.py en la carpeta del instalador."
    read -r -p "Presioná Enter para salir..."
    exit 1
fi

if ! command -v python3 >/dev/null 2>&1; then
    echo "Python 3 no está instalado."
    read -r -p "Presioná Enter para salir..."
    exit 1
fi

if ! python3 -c "import tkinter" >/dev/null 2>&1; then
    echo "Falta Tkinter. Instalalo con: sudo apt install python3-tk"
    read -r -p "Presioná Enter para salir..."
    exit 1
fi

mkdir -p "$APP_DIR" "$BIN_DIR" "$DESKTOP_DIR" "$ICON_DIR"

if [ -f "$APP_DIR/MintDownloader.py" ]; then
    cp -p "$APP_DIR/MintDownloader.py" "$APP_DIR/MintDownloader.py.backup"
fi
if [ -f "$DESKTOP_DIR/mintdownloader.desktop" ]; then
    cp -p "$DESKTOP_DIR/mintdownloader.desktop" "$DESKTOP_DIR/mintdownloader.desktop.backup"
fi

cp "$SOURCE_FILE" "$APP_DIR/MintDownloader.py"
chmod 644 "$APP_DIR/MintDownloader.py"
if [ -f "$SOURCE_ICON" ]; then
    cp "$SOURCE_ICON" "$ICON_DIR/mintdownloader.svg"
    chmod 644 "$ICON_DIR/mintdownloader.svg"
    APP_ICON="$ICON_DIR/mintdownloader.svg"
else
    APP_ICON="applications-multimedia"
fi

cat > "$BIN_DIR/mintdownloader" <<'LAUNCHER'
#!/usr/bin/env bash
exec python3 "$HOME/.local/share/mintdownloader/MintDownloader.py" "$@"
LAUNCHER
chmod +x "$BIN_DIR/mintdownloader"

cat > "$DESKTOP_DIR/mintdownloader.desktop" <<DESKTOP
[Desktop Entry]
Version=1.0
Type=Application
Name=MintDownloader
Comment=Gestor de descargas multimedia
Exec=$BIN_DIR/mintdownloader
Icon=$APP_ICON
Terminal=false
Categories=Network;AudioVideo;
StartupNotify=true
DESKTOP
chmod 644 "$DESKTOP_DIR/mintdownloader.desktop"

if command -v xdg-user-dir >/dev/null 2>&1; then
    USER_DESKTOP="$(xdg-user-dir DESKTOP 2>/dev/null || true)"
else
    USER_DESKTOP=""
fi
if [ -z "$USER_DESKTOP" ] || [ "$USER_DESKTOP" = "$HOME" ]; then
    if [ -d "$HOME/Escritorio" ]; then
        USER_DESKTOP="$HOME/Escritorio"
    else
        USER_DESKTOP="$HOME/Desktop"
    fi
fi
mkdir -p "$USER_DESKTOP"
cp "$DESKTOP_DIR/mintdownloader.desktop" "$USER_DESKTOP/mintdownloader.desktop"
chmod +x "$USER_DESKTOP/mintdownloader.desktop"

echo
echo "MintDownloader 1.9.1 quedó instalado."
echo "Icono configurado en el menú y en el escritorio."
echo "La configuración y el historial se conservaron."
if ! command -v yt-dlp >/dev/null 2>&1 && [ ! -x /usr/local/bin/yt-dlp ]; then
    echo "Aviso: no se detectó yt-dlp. La aplicación lo necesita para descargar."
fi
echo
