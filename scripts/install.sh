#!/bin/bash
#
# Скрипт установки NOTV на Ubuntu/Debian
# Запускать с sudo
#

set -e

INSTALL_DIR="/opt/notv"
CONFIG_DIR="/etc/notv"
DATA_DIR="/var/lib/notv"
LOG_DIR="/var/log/notv"
USER="notv"
SERVICE_NAME="notv"

echo "=== NOTV Installation Script ==="
echo

# Проверяем, что запущено от root
if [ "$EUID" -ne 0 ]; then
    echo "Пожалуйста, запустите скрипт с sudo"
    exit 1
fi

# Устанавливаем системные зависимости
echo "[1/8] Installing system dependencies..."
apt-get update
apt-get install -y \
    python3 \
    python3-pip \
    python3-venv \
    bluetooth \
    bluez \
    libbluetooth-dev \
    libffi-dev \
    libssl-dev \
    pkg-config \
    git

# Создаём пользователя
echo "[2/8] Creating user..."
if ! id "$USER" &>/dev/null; then
    useradd --system --no-create-home --home-dir "$INSTALL_DIR" "$USER"
fi

# Создаём директории
echo "[3/8] Creating directories..."
mkdir -p "$INSTALL_DIR"
mkdir -p "$CONFIG_DIR"
mkdir -p "$DATA_DIR"
mkdir -p "$LOG_DIR"
mkdir -p "$INSTALL_DIR/pixelart"

# Копируем файлы (предполагается, что скрипт запущен из корня проекта)
echo "[4/8] Copying files..."
if [ -d "src" ]; then
    cp -r src "$INSTALL_DIR/"
    cp -r pixelart "$INSTALL_DIR/"
    cp requirements.txt "$INSTALL_DIR/"
    cp setup.py "$INSTALL_DIR/" 2>/dev/null || true
else
    echo "Ошибка: не найдена директория src"
    echo "Запустите скрипт из корневой директории проекта"
    exit 1
fi

# Устанавливаем права
echo "[5/8] Setting permissions..."
chown -R "$USER:$USER" "$INSTALL_DIR"
chown -R "$USER:$USER" "$DATA_DIR"
chown -R "$USER:$USER" "$LOG_DIR"
chmod 755 "$INSTALL_DIR"

# Создаём виртуальное окружение
echo "[6/8] Creating virtual environment..."
cd "$INSTALL_DIR"
python3 -m venv venv
source venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt

# Копируем пример конфигурации
echo "[7/8] Setting up configuration..."
if [ ! -f "$CONFIG_DIR/config.yaml" ]; then
    if [ -f "config.yaml.example" ]; then
        cp config.yaml.example "$CONFIG_DIR/config.yaml"
    fi
    echo "⚠️  Не забудьте отредактировать $CONFIG_DIR/config.yaml"
    echo "   Укажите MAC адрес вашего устройства!"
fi

chown -R "$USER:$USER" "$CONFIG_DIR"
chmod 644 "$CONFIG_DIR/config.yaml"

# Устанавливаем systemd сервис
echo "[8/8] Installing systemd service..."
if [ -f "systemd/notv.service" ]; then
    cp systemd/notv.service /etc/systemd/system/
    systemctl daemon-reload
    systemctl enable notv
    echo "✓ Service installed: notv"
else
    echo "⚠️  Service file not found"
fi

echo
echo "=== Installation Complete ==="
echo
echo "Дальнейшие шаги:"
echo "1. Отредактируйте конфигурацию: sudo nano $CONFIG_DIR/config.yaml"
echo "2. Найдите MAC адрес: sudo bluetoothctl scan on"
echo "3. Запустите сервис: sudo systemctl start notv"
echo "4. Проверьте статус: sudo systemctl status notv"
echo "5. Логи: sudo journalctl -u notv -f"
echo
echo "API будет доступен на http://localhost:8080"
echo
echo "Примеры команд:"
echo "  curl -X POST http://localhost:8080/api/notify/text \\"
echo "    -H 'Content-Type: application/json' \\"
echo "    -d '{\"text\":\"Hello!\",\"color\":\"#FF0000\"}'"
