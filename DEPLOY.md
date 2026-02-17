# Deployment Guide

Инструкция по развёртыванию NOTV на вашем ThinkCentre M900.

## Подготовка на Windows (текущий ПК)

```powershell
# Добавьте удалённый репозиторий
git remote add origin https://github.com/iamniketas/notv.git

# Push на GitHub
git branch -M main
git push -u origin main
```

## Установка на ThinkCentre M900 (Ubuntu 24.04)

### 1. Клонирование репозитория

```bash
cd ~
git clone https://github.com/iamniketas/notv.git
cd notv
```

### 2. Установка системных зависимостей

```bash
sudo apt update
sudo apt install -y \
    python3-pip \
    python3-venv \
    bluetooth \
    bluez \
    libbluetooth-dev \
    libffi-dev \
    libssl-dev
```

### 3. Настройка Bluetooth

```bash
# Включите Bluetooth адаптер
sudo systemctl enable bluetooth
sudo systemctl start bluetooth

# Проверьте статус
sudo systemctl status bluetooth
```

### 4. Поиск и сопряжение устройства

```bash
# Запустите bluetoothctl
sudo bluetoothctl

# Внутри bluetoothctl:
power on
agent on
default-agent
scan on

# Дождитесь появления устройства (обычно "DitooMic" или "Ditoo")
# Запишите MAC адрес (вида XX:XX:XX:XX:XX:XX)

# Сопряжение
pair XX:XX:XX:XX:XX:XX
trust XX:XX:XX:XX:XX:XX
quit
```

### 5. Настройка приложения

```bash
# Копируем пример конфигурации
cp config.yaml.example config.yaml

# Редактируем
nano config.yaml
```

Укажите в `config.yaml`:
```yaml
bluetooth:
  mac_address: "XX:XX:XX:XX:XX:XX"  # Ваш MAC адрес
  port: 2                           # Обычно 2 для DitooMic

device:
  type: "ditoomic"
  screen_size: 16
```

### 6. Создание виртуального окружения

```bash
python3 -m venv venv
source venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
```

### 7. Тестовый запуск

```bash
# Запуск вручную для проверки
python -m src.main

# Должно появиться:
# - Сообщение о подключении к устройству
# - Запуск API сервера на порту 8080
```

### 8. Тестирование API

В другом терминале:

```bash
# Проверка статуса
curl http://localhost:8080/api/status

# Отправка текста
curl -X POST http://localhost:8080/api/notify/text \
  -H "Content-Type: application/json" \
  -d '{"text":"Hello DitooMic!"}'

# Установка яркости
curl -X POST http://localhost:8080/api/brightness \
  -H "Content-Type: application/json" \
  -d '{"brightness":80}'

# Режим часов
curl -X POST http://localhost:8080/api/mode/clock
```

### 9. Установка как systemd сервис (опционально)

Для автоматического запуска при загрузке:

```bash
# Используем скрипт установки
sudo bash scripts/install.sh

# Или вручную:
sudo cp systemd/notv.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable notv
sudo systemctl start notv

# Проверка статуса
sudo systemctl status notv

# Просмотр логов
sudo journalctl -u notv -f
```

### 10. Открытие порта (если нужен доступ извне)

```bash
# Если нужен доступ с других устройств в сети
sudo ufw allow 8080/tcp

# Или ограничить по IP
sudo ufw allow from 192.168.1.0/24 to any port 8080
```

## Устранение неполадок

### Ошибка подключения Bluetooth

```bash
# Проверьте, что устройство сопряжено
bluetoothctl devices

# Попробуйте подключиться вручную
sudo rfcomm connect hci0 XX:XX:XX:XX:XX:XX 2

# Проверьте права доступа
sudo usermod -a -G bluetooth $USER
# Перелогиньтесь после этого
```

### Permission denied на RFCOMM

```bash
# Создайте правило udev для доступа к Bluetooth
sudo nano /etc/udev/rules.d/50-bluetooth.rules

# Добавьте:
KERNEL=="rfcomm[0-9]*", MODE="0666"

# Перезагрузите правила
sudo udevadm control --reload-rules
```

### Устройство не отвечает

1. Выключите/включите DitooMic
2. Убедитесь, что устройство не подключено к телефону
3. Попробуйте изменить порт в конфиге (1 или 2)
4. Проверьте логи: `sudo journalctl -u notv -f`

## Обновление

```bash
cd ~/notv
git pull
source venv/bin/activate
pip install -r requirements.txt
sudo systemctl restart notv
```
