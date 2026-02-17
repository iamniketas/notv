"""
REST API сервер для управления Divoom устройством

Предоставляет HTTP endpoints для отправки уведомлений,
управления режимами и получения статуса.
"""

import logging
from contextlib import asynccontextmanager
from typing import Optional, List, Dict, Any
from pathlib import Path

from fastapi import FastAPI, HTTPException, BackgroundTasks, Request
from fastapi.responses import JSONResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from src.config import Config
from src.divoom_device import DivoomDevice
from src.protocol import ClockStyle, WeatherType, LightType

logger = logging.getLogger(__name__)

# ==================== Pydantic Models ====================

class TextNotification(BaseModel):
    """Модель текстового уведомления"""
    type: str = "text"
    text: str = Field(..., min_length=1, max_length=100, description="Текст для отображения")
    color: str = Field("#FFFFFF", description="Цвет в HEX формате (#RRGGBB)")
    scroll: bool = Field(True, description="Прокручивать текст")
    speed: int = Field(50, ge=0, le=100, description="Скорость прокрутки")
    priority: str = Field("normal", description="Приоритет: low, normal, high")


class ImageNotification(BaseModel):
    """Модель уведомления с изображением"""
    type: str = "image"
    image: str = Field(..., description="Путь к изображению или base64 данные")
    priority: str = Field("normal", description="Приоритет: low, normal, high")


class ModeNotification(BaseModel):
    """Модель переключения режима"""
    type: str = "mode"
    mode: str = Field(..., description="Режим: clock, light, cloud, viz, scoreboard, off, metrics")
    params: Dict[str, Any] = Field(default_factory=dict, description="Дополнительные параметры")


class BrightnessRequest(BaseModel):
    """Запрос на изменение яркости"""
    brightness: int = Field(..., ge=0, le=100, description="Яркость 0-100")


class WeatherRequest(BaseModel):
    """Запрос на установку погоды"""
    temperature: int = Field(..., ge=-128, le=127, description="Температура")
    weather: int = Field(..., ge=1, le=255, description="Тип погоды (1=ясно, 3=облачно, 5=гроза, 6=дождь, 8=снег, 9=туман)")


class ScoreboardRequest(BaseModel):
    """Запрос на установку счёта"""
    red: int = Field(0, ge=0, le=999, description="Счёт красного")
    blue: int = Field(0, ge=0, le=999, description="Счёт синего")


class AlarmRequest(BaseModel):
    """Запрос на установку будильника"""
    alarm_id: int = Field(0, ge=0, le=4, description="ID будильника")
    enabled: bool = Field(True, description="Включить/выключить")
    hour: int = Field(..., ge=0, le=23, description="Час")
    minute: int = Field(..., ge=0, le=59, description="Минута")
    repeat_days: int = Field(0, ge=0, le=127, description="Битовая маска дней (Пн=1, Вт=2, Ср=4, ...)")


class CountdownRequest(BaseModel):
    """Запрос на запуск обратного отсчёта"""
    minutes: int = Field(0, ge=0, le=99, description="Минуты")
    seconds: int = Field(30, ge=0, le=59, description="Секунды")


class WebhookPayload(BaseModel):
    """Payload для webhook"""
    event: str = Field(..., description="Тип события")
    message: Optional[str] = Field(None, description="Сообщение")
    data: Dict[str, Any] = Field(default_factory=dict, description="Дополнительные данные")
    priority: str = Field("normal", description="Приоритет: low, normal, high")


class StatusResponse(BaseModel):
    """Ответ со статусом устройства"""
    connected: bool
    device_type: str
    screen_size: int
    mac_address: str
    last_error: Optional[str] = None


def hex_to_rgb(hex_color: str) -> tuple:
    """Преобразовать HEX цвет в RGB кортеж"""
    hex_color = hex_color.lstrip('#')
    return tuple(int(hex_color[i:i+2], 16) for i in (0, 2, 4))


def create_api_server(config: Config, device: DivoomDevice) -> FastAPI:
    """Создать FastAPI приложение"""
    
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        """Управление жизненным циклом приложения"""
        # Startup
        logger.info("Starting API server...")
        await device.connect()
        yield
        # Shutdown
        logger.info("Shutting down API server...")
        await device.disconnect()
    
    app = FastAPI(
        title="NOTV API",
        description="API для управления устройством Divoom",
        version="0.1.0",
        lifespan=lifespan
    )
    
    # CORS middleware
    app.add_middleware(
        CORSMiddleware,
        allow_origins=config.server.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    
    # ==================== Status Endpoints ====================
    
    @app.get("/", response_class=JSONResponse)
    async def root():
        """Корневой endpoint с информацией об API"""
        return {
            "name": "NOTV - Notification Terminal for Divoom",
            "version": "0.1.0",
            "docs": "/docs",
            "status": "/api/status"
        }
    
    @app.get("/api/status", response_model=StatusResponse)
    async def get_status():
        """Получить статус соединения с устройством"""
        return StatusResponse(
            connected=device.is_connected,
            device_type=config.device.type,
            screen_size=config.device.screen_size,
            mac_address=config.bluetooth.mac_address,
            last_error=device.bt_manager.state.last_error
        )
    
    @app.post("/api/connect")
    async def connect_device():
        """Принудительно подключиться к устройству"""
        success = await device.connect()
        if not success:
            raise HTTPException(status_code=503, detail="Failed to connect to device")
        return {"status": "connected"}
    
    @app.post("/api/disconnect")
    async def disconnect_device():
        """Отключиться от устройства"""
        await device.disconnect()
        return {"status": "disconnected"}
    
    @app.post("/api/reconnect")
    async def reconnect_device():
        """Переподключиться к устройству"""
        success = await device.reconnect()
        if not success:
            raise HTTPException(status_code=503, detail="Failed to reconnect to device")
        return {"status": "reconnected"}
    
    # ==================== Notification Endpoints ====================
    
    @app.post("/api/notify")
    async def send_notification(
        notification: Dict[str, Any],
        background_tasks: BackgroundTasks
    ):
        """
        Отправить уведомление на устройство
        
        Поддерживаемые типы:
        - text: текстовое сообщение (бегущая строка)
        - image: изображение
        - mode: переключение режима
        """
        notif_type = notification.get("type")
        
        if notif_type == "text":
            text_notif = TextNotification(**notification)
            color = hex_to_rgb(text_notif.color)
            success = await device.show_text(
                text_notif.text,
                color=color,
                scroll=text_notif.scroll,
                speed=text_notif.speed
            )
        
        elif notif_type == "image":
            img_notif = ImageNotification(**notification)
            success = await device.show_image(img_notif.image)
        
        elif notif_type == "mode":
            mode_notif = ModeNotification(**notification)
            success = await _handle_mode_change(device, mode_notif)
        
        else:
            raise HTTPException(status_code=400, detail=f"Unknown notification type: {notif_type}")
        
        if not success:
            raise HTTPException(status_code=503, detail="Failed to send notification")
        
        return {"status": "sent", "type": notif_type}
    
    @app.post("/api/notify/text")
    async def notify_text(notification: TextNotification):
        """Отправить текстовое уведомление"""
        color = hex_to_rgb(notification.color)
        success = await device.show_text(
            notification.text,
            color=color,
            scroll=notification.scroll,
            speed=notification.speed
        )
        if not success:
            raise HTTPException(status_code=503, detail="Failed to send text")
        return {"status": "sent", "text": notification.text}
    
    @app.post("/api/notify/image")
    async def notify_image(notification: ImageNotification):
        """Отправить изображение"""
        success = await device.show_image(notification.image)
        if not success:
            raise HTTPException(status_code=503, detail="Failed to send image")
        return {"status": "sent", "image": notification.image}
    
    # ==================== Control Endpoints ====================
    
    @app.post("/api/brightness")
    async def set_brightness(request: BrightnessRequest):
        """Установить яркость экрана"""
        success = await device.set_brightness(request.brightness)
        if not success:
            raise HTTPException(status_code=503, detail="Failed to set brightness")
        return {"status": "ok", "brightness": request.brightness}
    
    @app.post("/api/weather")
    async def set_weather(request: WeatherRequest):
        """Установить температуру и погоду"""
        success = await device.set_temperature_weather(
            request.temperature,
            request.weather
        )
        if not success:
            raise HTTPException(status_code=503, detail="Failed to set weather")
        return {"status": "ok", "temperature": request.temperature, "weather": request.weather}
    
    @app.post("/api/scoreboard")
    async def set_scoreboard(request: ScoreboardRequest):
        """Установить счёт на табло"""
        success = await device.show_scoreboard(request.red, request.blue)
        if not success:
            raise HTTPException(status_code=503, detail="Failed to set scoreboard")
        return {"status": "ok", "red": request.red, "blue": request.blue}
    
    @app.post("/api/alarm")
    async def set_alarm(request: AlarmRequest):
        """Установить будильник"""
        success = await device.set_alarm(
            request.alarm_id,
            request.enabled,
            request.hour,
            request.minute,
            request.repeat_days
        )
        if not success:
            raise HTTPException(status_code=503, detail="Failed to set alarm")
        return {"status": "ok", "alarm_id": request.alarm_id}
    
    @app.post("/api/countdown/start")
    async def start_countdown(request: CountdownRequest):
        """Запустить обратный отсчёт"""
        success = await device.start_countdown(request.minutes, request.seconds)
        if not success:
            raise HTTPException(status_code=503, detail="Failed to start countdown")
        return {"status": "ok", "minutes": request.minutes, "seconds": request.seconds}
    
    @app.post("/api/countdown/stop")
    async def stop_countdown():
        """Остановить обратный отсчёт"""
        success = await device.stop_countdown()
        if not success:
            raise HTTPException(status_code=503, detail="Failed to stop countdown")
        return {"status": "ok"}
    
    @app.post("/api/stopwatch/start")
    async def start_stopwatch():
        """Запустить секундомер"""
        success = await device.start_stopwatch()
        if not success:
            raise HTTPException(status_code=503, detail="Failed to start stopwatch")
        return {"status": "ok"}
    
    @app.post("/api/stopwatch/stop")
    async def stop_stopwatch():
        """Остановить секундомер"""
        success = await device.stop_stopwatch()
        if not success:
            raise HTTPException(status_code=503, detail="Failed to stop stopwatch")
        return {"status": "ok"}
    
    @app.post("/api/sync-time")
    async def sync_time():
        """Синхронизировать время с устройством"""
        success = await device.sync_time()
        if not success:
            raise HTTPException(status_code=503, detail="Failed to sync time")
        return {"status": "ok"}
    
    @app.post("/api/off")
    async def turn_off():
        """Выключить экран"""
        success = await device.turn_off_screen()
        if not success:
            raise HTTPException(status_code=503, detail="Failed to turn off")
        return {"status": "ok"}
    
    @app.post("/api/on")
    async def turn_on():
        """Включить экран"""
        success = await device.turn_on_screen()
        if not success:
            raise HTTPException(status_code=503, detail="Failed to turn on")
        return {"status": "ok"}
    
    # ==================== Mode Endpoints ====================
    
    @app.post("/api/mode/clock")
    async def mode_clock(
        style: int = 0,
        show_time: bool = True,
        show_weather: bool = False,
        color: str = "#FFFFFF"
    ):
        """Переключиться в режим часов"""
        rgb_color = hex_to_rgb(color)
        success = await device.show_clock(
            style=ClockStyle(style),
            show_time=show_time,
            show_weather=show_weather,
            color=rgb_color
        )
        if not success:
            raise HTTPException(status_code=503, detail="Failed to set clock mode")
        return {"status": "ok", "mode": "clock"}
    
    @app.post("/api/mode/light")
    async def mode_light(
        color: str = "#FFFFFF",
        brightness: int = 100,
        light_type: int = 0
    ):
        """Переключиться в режим подсветки"""
        rgb_color = hex_to_rgb(color)
        success = await device.show_light(
            color=rgb_color,
            brightness=brightness,
            light_type=LightType(light_type)
        )
        if not success:
            raise HTTPException(status_code=503, detail="Failed to set light mode")
        return {"status": "ok", "mode": "light"}
    
    @app.post("/api/mode/cloud")
    async def mode_cloud():
        """Переключиться на облачный канал"""
        success = await device.show_cloud()
        if not success:
            raise HTTPException(status_code=503, detail="Failed to set cloud mode")
        return {"status": "ok", "mode": "cloud"}
    
    @app.post("/api/mode/visualization")
    async def mode_visualization(vis_type: int = 0):
        """Переключиться в режим визуализации"""
        success = await device.show_visualization(vis_type)
        if not success:
            raise HTTPException(status_code=503, detail="Failed to set visualization mode")
        return {"status": "ok", "mode": "visualization"}
    
    # ==================== Webhook Endpoint ====================
    
    @app.post("/api/webhook/{source}")
    async def webhook(source: str, payload: WebhookPayload, request: Request):
        """
        Принять webhook от внешнего сервиса
        
        Примеры источников: ai-bot, homeassistant, docker, github
        """
        # Здесь можно добавить проверку секрета
        logger.info(f"Webhook from {source}: {payload.event}")
        
        # Обрабатываем разные типы событий
        if payload.priority == "high":
            # Для высокого приоритета мигаем или показываем срочно
            pass
        
        # Показываем уведомление
        if payload.message:
            await device.show_text(payload.message, scroll=True)
        
        return {"status": "received", "source": source, "event": payload.event}
    
    # ==================== Static Files ====================
    
    # Монтируем статические файлы для веб-интерфейса
    static_dir = Path(__file__).parent.parent / "static"
    if static_dir.exists():
        app.mount("/static", StaticFiles(directory=str(static_dir)), name="static")
    
    @app.get("/dashboard")
    async def dashboard():
        """Веб-интерфейс дашборда"""
        dashboard_file = static_dir / "index.html"
        if dashboard_file.exists():
            return FileResponse(str(dashboard_file))
        return {"message": "Dashboard not yet implemented. Use /docs for API documentation."}
    
    return app


async def _handle_mode_change(device: DivoomDevice, notification: ModeNotification) -> bool:
    """Обработать смену режима"""
    mode = notification.mode.lower()
    params = notification.params
    
    if mode == "clock":
        style = ClockStyle(params.get("style", 0))
        return await device.show_clock(style=style)
    
    elif mode == "light":
        color = params.get("color", (255, 255, 255))
        brightness = params.get("brightness", 100)
        return await device.show_light(color=color, brightness=brightness)
    
    elif mode == "cloud":
        return await device.show_cloud()
    
    elif mode in ["viz", "visualization"]:
        vis_type = params.get("type", 0)
        return await device.show_visualization(vis_type)
    
    elif mode == "scoreboard":
        red = params.get("red", 0)
        blue = params.get("blue", 0)
        return await device.show_scoreboard(red, blue)
    
    elif mode == "off":
        return await device.turn_off_screen()
    
    elif mode == "on":
        return await device.turn_on_screen()
    
    elif mode == "metrics":
        # Это будет обработано плагином
        return True
    
    else:
        raise ValueError(f"Unknown mode: {mode}")
