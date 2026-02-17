# NOTV API Documentation

REST API для управления устройством Divoom.

## Базовый URL

```
http://localhost:8080/api
```

## Endpoints

### Статус

#### GET /status
Получить текущий статус соединения.

**Response:**
```json
{
  "connected": true,
  "device_type": "ditoomic",
  "screen_size": 16,
  "mac_address": "XX:XX:XX:XX:XX:XX",
  "last_error": null
}
```

### Управление соединением

#### POST /connect
Принудительно подключиться к устройству.

#### POST /disconnect
Отключиться от устройства.

#### POST /reconnect
Переподключиться к устройству.

### Уведомления

#### POST /notify
Универсальный endpoint для отправки уведомлений.

**Body:**
```json
{
  "type": "text",
  "text": "Hello World!",
  "color": "#FF0000",
  "scroll": true,
  "speed": 50,
  "priority": "normal"
}
```

Типы уведомлений:

**text:**
```json
{
  "type": "text",
  "text": "Текст сообщения",
  "color": "#FFFFFF",
  "scroll": true,
  "speed": 50
}
```

**image:**
```json
{
  "type": "image",
  "image": "pixelart/smile.png"
}
```

**mode:**
```json
{
  "type": "mode",
  "mode": "clock",
  "params": {"style": 0}
}
```

Режимы: `clock`, `light`, `cloud`, `viz`, `scoreboard`, `off`, `metrics`

#### POST /notify/text
Быстрая отправка текста.

**Body:**
```json
{
  "text": "Hello!",
  "color": "#00FF00",
  "scroll": true,
  "speed": 60
}
```

#### POST /notify/image
Отправить изображение.

**Body:**
```json
{
  "image": "path/to/image.png"
}
```

### Управление

#### POST /brightness
Установить яркость.

**Body:**
```json
{
  "brightness": 75
}
```

#### POST /weather
Установить погоду.

**Body:**
```json
{
  "temperature": 25,
  "weather": 1
}
```

Типы погоды:
- 1: Ясно
- 3: Облачно
- 5: Гроза
- 6: Дождь
- 8: Снег
- 9: Туман

#### POST /scoreboard
Установить счёт.

**Body:**
```json
{
  "red": 5,
  "blue": 3
}
```

#### POST /alarm
Установить будильник.

**Body:**
```json
{
  "alarm_id": 0,
  "enabled": true,
  "hour": 8,
  "minute": 30,
  "repeat_days": 31
}
```

`repeat_days` — битовая маска:
- Пн = 1
- Вт = 2
- Ср = 4
- Чт = 8
- Пт = 16
- Сб = 32
- Вс = 64

### Режимы

#### POST /mode/clock
Показать часы.

**Query params:**
- `style` — стиль часов (0-5)
- `show_time` — показывать время (true/false)
- `show_weather` — показывать погоду (true/false)
- `color` — цвет в HEX (#RRGGBB)

#### POST /mode/light
Включить подсветку.

**Query params:**
- `color` — цвет в HEX
- `brightness` — яркость (0-100)
- `light_type` — тип подсветки (0-4)

#### POST /mode/cloud
Облачный канал (анимации из приложения).

#### POST /mode/visualization
Аудиовизуализация.

**Query params:**
- `vis_type` — тип визуализации (0-255)

### Таймеры

#### POST /countdown/start
Запустить обратный отсчёт.

**Body:**
```json
{
  "minutes": 5,
  "seconds": 0
}
```

#### POST /countdown/stop
Остановить обратный отсчёт.

#### POST /stopwatch/start
Запустить секундомер.

#### POST /stopwatch/stop
Остановить секундомер.

### Разное

#### POST /sync-time
Синхронизировать время с устройством.

#### POST /off
Выключить экран.

#### POST /on
Включить экран.

### Webhook

#### POST /webhook/{source}
Принять webhook от внешнего сервиса.

**Sources:** `ai-bot`, `github`, `docker`, `homeassistant`, etc.

**Headers:**
- `X-Webhook-Secret` — секрет для проверки (опционально)

**Body:**
```json
{
  "event": "task_completed",
  "message": "Training finished!",
  "data": {},
  "priority": "high"
}
```

## Примеры

### cURL

```bash
# Отправить текст
curl -X POST http://localhost:8080/api/notify/text \
  -H "Content-Type: application/json" \
  -d '{"text":"Hello!","color":"#FF0000"}'

# Установить яркость
curl -X POST http://localhost:8080/api/brightness \
  -H "Content-Type: application/json" \
  -d '{"brightness":50}'

# Показать часы
curl -X POST "http://localhost:8080/api/mode/clock?style=1&color=#00FF00"

# Webhook от AI-бота
curl -X POST http://localhost:8080/api/webhook/ai-bot \
  -H "Content-Type: application/json" \
  -H "X-Webhook-Secret: mysecret" \
  -d '{
    "event": "task_complete",
    "message": "Model training complete!",
    "priority": "normal"
  }'
```

### Python

```python
import requests

API_URL = "http://localhost:8080/api"

# Отправить текст
requests.post(f"{API_URL}/notify/text", json={
    "text": "Hello from Python!",
    "color": "#00FF00"
})

# Проверить статус
response = requests.get(f"{API_URL}/status")
print(response.json())
```

### JavaScript

```javascript
// Отправить текст
fetch('http://localhost:8080/api/notify/text', {
  method: 'POST',
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify({
    text: 'Hello from JS!',
    color: '#0000FF'
  })
});
```

## Коды ошибок

| Код | Описание |
|-----|----------|
| 200 | OK |
| 400 | Bad Request — неверные параметры |
| 503 | Service Unavailable — устройство не подключено |
