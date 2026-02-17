# NOTV - Notification Terminal for Divoom

**NOTV** — это standalone-сервис для управления устройствами Divoom (DitooMic, Ditoo, Pixoo и др.) через Bluetooth. Позволяет выводить уведомления, системные метрики, погоду и кастомные пиксель-арты.

## 🎯 Возможности

- 📟 **Управление Divoom устройствами** — полная поддержка протокола Divoom SPP
- 🔔 **Уведомления** — REST API для отправки сообщений из любых сервисов
- 📊 **Системный мониторинг** — CPU, RAM, температура, статус Docker
- 🎨 **Пиксель-арт редактор** — веб-интерфейс для создания анимаций
- 🔌 **Плагинная система** — легко добавлять новые источники данных
- 🌐 **Webhook интеграции** — приём событий от AI-ботов, Home Assistant, etc.

## 📋 Поддерживаемые устройства

| Устройство | Экран | Статус |
|------------|-------|--------|
| DitooMic | 16×16 | ✅ Тестируется |
| Ditoo / Ditoo Pro | 16×16 | ✅ Поддерживается |
| Pixoo | 16×16 | ✅ Поддерживается |
| Pixoo Max | 32×32 | ✅ Поддерживается |
| Timebox | 11×11 | ✅ Поддерживается |

## 🚀 Быстрый старт

### Требования

- Ubuntu 24.04 LTS (или другой Linux с Bluetooth)
- Python 3.11+
- Bluetooth адаптер (встроенный или USB)
- Устройство Divoom в режиме сопряжения

### Установка

```bash
# Клонируем репозиторий
git clone https://github.com/iamniketas/notv.git
cd notv

# Устанавливаем системные зависимости
sudo apt update
sudo apt install -y python3-pip python3-venv bluetooth bluez libbluetooth-dev

# Создаём виртуальное окружение
python3 -m venv venv
source venv/bin/activate

# Устанавливаем Python зависимости
pip install -r requirements.txt

# Копируем пример конфигурации
cp config.yaml.example config.yaml

# Редактируем конфигурацию
nano config.yaml
```

### Конфигурация

Отредактируйте `config.yaml`:

```yaml
# Bluetooth настройки
bluetooth:
  mac_address: "XX:XX:XX:XX:XX:XX"  # MAC адрес вашего DitooMic
  port: 2                           # Обычно 2 для аудио-устройств
  reconnect_interval: 5             # Секунды между попытками переподключения

# Устройство
device:
  type: "ditoomic"                  # ditoomic, ditoo, pixoo, etc.
  screen_size: 16                   # 16 или 32
  default_brightness: 70            # 0-100

# API сервер
server:
  host: "0.0.0.0"
  port: 8080

# Плагины
plugins:
  system_metrics:
    enabled: true
    interval: 30                    # Обновление каждые 30 секунд
  
  webhook_receiver:
    enabled: true
    secret: "your-webhook-secret"   # Для проверки подписи
```

### Поиск MAC адреса

```bash
# Включаем Bluetooth
sudo bluetoothctl

# Сканируем устройства
scan on

# Ищем устройство с именем "DitooMic" или "Ditoo"
# После нахождения:
pair XX:XX:XX:XX:XX:XX
trust XX:XX:XX:XX:XX:XX
quit
```

### Запуск

```bash
# Ручной запуск
python -m src.main

# Или через systemd
sudo cp systemd/notv.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable notv
sudo systemctl start notv
```

## 📡 API

### Отправить текст

```bash
curl -X POST http://localhost:8080/api/notify \
  -H "Content-Type: application/json" \
  -d '{
    "type": "text",
    "text": "Hello World!",
    "color": "#FF0000",
    "scroll": true
  }'
```

### Отправить изображение

```bash
curl -X POST http://localhost:8080/api/notify \
  -H "Content-Type: application/json" \
  -d '{
    "type": "image",
    "image": "pixelart/smile.png"
  }'
```

### Системные метрики

```bash
curl -X POST http://localhost:8080/api/notify \
  -H "Content-Type: application/json" \
  -d '{
    "type": "mode",
    "mode": "metrics"
  }'
```

### Webhook

```bash
curl -X POST http://localhost:8080/api/webhook/ai-bot \
  -H "Content-Type: application/json" \
  -H "X-Webhook-Secret: your-webhook-secret" \
  -d '{
    "event": "task_completed",
    "message": "Training finished!",
    "priority": "high"
  }'
```

## 🎮 Режимы отображения

| Режим | Описание |
|-------|----------|
| `clock` | Часы с погодой |
| `metrics` | Системные метрики (CPU/RAM) |
| `visualization` | Аудиовизуализация |
| `custom` | Пользовательский пиксель-арт |
| `off` | Выключить экран |

## 📁 Структура проекта

```
notv/
├── src/
│   ├── main.py              # Точка входа
│   ├── config.py            # Конфигурация
│   ├── bluetooth_manager.py # Управление Bluetooth
│   ├── divoom_device.py     # Класс устройства
│   ├── protocol.py          # Протокол Divoom
│   ├── api_server.py        # FastAPI сервер
│   └── plugins/             # Плагины
├── static/                  # Web UI
├── systemd/                 # Systemd конфиги
├── config.yaml.example      # Пример конфига
└── requirements.txt         # Зависимости
```

## 🔧 Устранение неполадок

### Не подключается по Bluetooth

```bash
# Проверяем статус Bluetooth
sudo systemctl status bluetooth

# Проверяем доступность устройства
sudo bluetoothctl devices

# Пробуем подключиться вручную
sudo rfcomm connect hci0 XX:XX:XX:XX:XX:XX 2
```

### Permission denied

```bash
# Добавляем пользователя в группу bluetooth
sudo usermod -a -G bluetooth $USER
# Перелогиниваемся
```

## 📚 Источники

- [hass-divoom](https://github.com/d03n3rfr1tz3/hass-divoom) — интеграция для Home Assistant
- [node-divoom-timebox-evo](https://github.com/RomRider/node-divoom-timebox-evo) — документация протокола
- [pixoo-client](https://github.com/virtualabs/pixoo-client) — Python клиент для Pixoo

## 📝 Лицензия

MIT License

## 🙏 Благодарности

Особая благодарность сообществу Divoom и авторам hass-divoom за реверс-инжиниринг протокола.
