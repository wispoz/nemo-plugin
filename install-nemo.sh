#!/bin/bash

# Nemo Actions directory
DIR_NEMO="$HOME/.local/share/nemo/actions"
BIN_DIR="$HOME/.local/bin"

# Create directories if they don't exist
mkdir -p "$DIR_NEMO"
mkdir -p "$BIN_DIR"

echo "Обновление плагина 'Отправить на сервер' для Nemo..."

# Copy action file to Nemo's actions folder
cp send-to-server.nemo_action "$DIR_NEMO/send-to-server.nemo_action"

# Copy python executable script
cp nemo-send-to-server.py "$BIN_DIR/nemo-send-to-server.py"
chmod +x "$BIN_DIR/nemo-send-to-server.py"

echo "Обновление успешно завершено!"
echo ""
echo "Важно: Если меню не появилось сразу, перезапустите Nemo:"
echo "nemo -q"
