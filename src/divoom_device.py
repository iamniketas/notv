"""
Класс для управления устройством Divoom

Высокоуровневый API поверх BluetoothManager и Protocol.
"""

import asyncio
import logging
from pathlib import Path
from typing import Optional, List, Tuple, Union
from PIL import Image

from src.config import Config, DeviceConfig
from src.bluetooth_manager import BluetoothManager
from src.protocol import DivoomProtocol, ClockStyle, WeatherType, LightType

logger = logging.getLogger(__name__)


class DivoomDevice:
    """
    Высокоуровневый контроллер устройства Divoom
    
    Пример использования:
        device = DivoomDevice(config)
        await device.connect()
        await device.show_clock()
        await device.show_text("Hello!")
        await device.set_brightness(50)
    """
    
    def __init__(self, config: Config):
        self.config = config
        self.device_config = config.device
        self.bt_manager = BluetoothManager(config.bluetooth)
        self.protocol = DivoomProtocol()
        self._connected = False
        
        # Подписываемся на изменения состояния соединения
        self.bt_manager.add_connection_listener(self._on_connection_changed)
    
    async def _on_connection_changed(self, connected: bool):
        """Обработчик изменения состояния соединения"""
        self._connected = connected
        if connected:
            logger.info("Device connected")
            # При подключении устанавливаем яркость по умолчанию
            await self.set_brightness(self.device_config.default_brightness)
        else:
            logger.info("Device disconnected")
    
    @property
    def is_connected(self) -> bool:
        """Проверить подключение к устройству"""
        return self._connected
    
    async def connect(self) -> bool:
        """Подключиться к устройству"""
        return await self.bt_manager.connect()
    
    async def disconnect(self):
        """Отключиться от устройства"""
        await self.bt_manager.disconnect()
    
    async def _send_command(self, data: bytes) -> bool:
        """Отправить команду на устройство"""
        return await self.bt_manager.send_with_retry(data)
    
    # ==================== Системные команды ====================
    
    async def set_brightness(self, brightness: int) -> bool:
        """
        Установить яркость экрана
        
        Args:
            brightness: 0-100
        """
        data = self.protocol.set_brightness(brightness)
        return await self._send_command(data)
    
    async def set_temperature_weather(self, temperature: int, weather: Union[WeatherType, int]) -> bool:
        """
        Установить температуру и погоду
        
        Args:
            temperature: температура в градусах
            weather: тип погоды (WeatherType или int)
        """
        if isinstance(weather, int):
            weather = WeatherType(weather)
        data = self.protocol.set_temperature_weather(temperature, weather)
        return await self._send_command(data)
    
    # ==================== Режимы отображения ====================
    
    async def show_clock(
        self,
        style: ClockStyle = ClockStyle.FULL_SCREEN,
        show_time: bool = True,
        show_weather: bool = False,
        show_temp: bool = False,
        show_calendar: bool = False,
        color: Tuple[int, int, int] = (255, 255, 255)
    ) -> bool:
        """
        Показать часы
        
        Args:
            style: стиль часов
            show_time: показывать время
            show_weather: показывать погоду
            show_temp: показывать температуру
            show_calendar: показывать календарь
            color: RGB цвет
        """
        data = self.protocol.set_channel_clock(
            style, show_time, show_weather, show_temp, show_calendar, color
        )
        return await self._send_command(data)
    
    async def show_light(
        self,
        color: Tuple[int, int, int] = (255, 255, 255),
        brightness: int = 100,
        light_type: LightType = LightType.PLAIN
    ) -> bool:
        """
        Включить режим подсветки
        
        Args:
            color: RGB цвет
            brightness: яркость 0-100
            light_type: тип подсветки
        """
        data = self.protocol.set_channel_light(color, brightness, light_type)
        return await self._send_command(data)
    
    async def show_visualization(self, vis_type: int = 0) -> bool:
        """
        Включить визуализацию аудио
        
        Args:
            vis_type: тип визуализации
        """
        data = self.protocol.set_channel_visualization(vis_type)
        return await self._send_command(data)
    
    async def show_scoreboard(self, red: int = 0, blue: int = 0) -> bool:
        """
        Показать табло со счётом
        
        Args:
            red: счёт красного (0-999)
            blue: счёт синего (0-999)
        """
        data = self.protocol.set_channel_scoreboard(red, blue)
        return await self._send_command(data)
    
    async def show_cloud(self) -> bool:
        """Переключиться на облачный канал (анимации из приложения)"""
        data = self.protocol.set_channel_cloud()
        return await self._send_command(data)
    
    async def show_vj(self, vj_type: int = 0) -> bool:
        """
        Показать VJ эффекты
        
        Args:
            vj_type: тип эффекта
        """
        data = self.protocol.set_channel_vj(vj_type)
        return await self._send_command(data)
    
    async def turn_off_screen(self) -> bool:
        """Выключить экран (установить яркость 0)"""
        return await self.set_brightness(0)
    
    async def turn_on_screen(self) -> bool:
        """Включить экран (установить яркость по умолчанию)"""
        return await self.set_brightness(self.device_config.default_brightness)
    
    # ==================== Текст и изображения ====================
    
    async def show_text(
        self,
        text: str,
        color: Tuple[int, int, int] = (255, 255, 255),
        scroll: bool = True,
        speed: int = 50
    ) -> bool:
        """
        Показать текст (бегущая строка)
        
        Args:
            text: текст для отображения
            color: RGB цвет
            scroll: прокручивать текст
            speed: скорость прокрутки
        """
        data = self.protocol.send_text(text, color, scroll, speed)
        return await self._send_command(data)
    
    async def show_image(self, image_path: Union[str, Path]) -> bool:
        """
        Показать изображение
        
        Args:
            image_path: путь к файлу изображения
        """
        try:
            pixels = self._load_image_pixels(image_path)
            data = self.protocol.send_static_image(pixels, self.device_config.screen_size)
            return await self._send_command(data)
        except Exception as e:
            logger.error(f"Failed to show image: {e}")
            return False
    
    async def show_pixels(self, pixels: List[Tuple[int, int, int]]) -> bool:
        """
        Показать пиксели напрямую
        
        Args:
            pixels: список RGB кортежей (256 для 16x16)
        """
        if len(pixels) != self.device_config.screen_size ** 2:
            logger.error(f"Invalid pixel count: {len(pixels)}, expected {self.device_config.screen_size ** 2}")
            return False
        
        data = self.protocol.send_static_image(pixels, self.device_config.screen_size)
        return await self._send_command(data)
    
    def _load_image_pixels(self, image_path: Union[str, Path]) -> List[Tuple[int, int, int]]:
        """
        Загрузить изображение и преобразовать в пиксели
        
        Args:
            image_path: путь к файлу
            
        Returns:
            Список RGB кортежей
        """
        path = Path(image_path)
        
        if not path.exists():
            # Ищем в media_directory
            path = Path(self.config.media_directory) / path
        
        if not path.exists():
            raise FileNotFoundError(f"Image not found: {image_path}")
        
        # Открываем и конвертируем изображение
        with Image.open(path) as img:
            # Конвертируем в RGB
            img = img.convert('RGB')
            
            # Масштабируем до нужного размера
            img = img.resize((self.device_config.screen_size, self.device_config.screen_size), Image.Resampling.LANCZOS)
            
            # Получаем пиксели
            pixels = list(img.getdata())
        
        return pixels
    
    # ==================== Время и будильники ====================
    
    async def sync_time(self) -> bool:
        """Синхронизировать время на устройстве с системным"""
        from datetime import datetime
        now = datetime.now()
        data = self.protocol.set_datetime(
            now.year, now.month, now.day,
            now.hour, now.minute, now.second
        )
        return await self._send_command(data)
    
    async def set_alarm(
        self,
        alarm_id: int,
        enabled: bool,
        hour: int,
        minute: int,
        repeat_days: int = 0
    ) -> bool:
        """
        Установить будильник
        
        Args:
            alarm_id: ID будильника (0-4)
            enabled: включить/выключить
            hour: час (0-23)
            minute: минута (0-59)
            repeat_days: битовая маска дней (Пн=1, Вт=2, Ср=4, и т.д.)
        """
        data = self.protocol.set_alarm(alarm_id, enabled, hour, minute, repeat_days)
        return await self._send_command(data)
    
    async def start_countdown(self, minutes: int = 0, seconds: int = 30) -> bool:
        """
        Запустить обратный отсчёт
        
        Args:
            minutes: минуты
            seconds: секунды
        """
        data = self.protocol.set_countdown(minutes, seconds, enabled=True)
        return await self._send_command(data)
    
    async def stop_countdown(self) -> bool:
        """Остановить обратный отсчёт"""
        data = self.protocol.set_countdown(0, 0, enabled=False)
        return await self._send_command(data)
    
    async def start_stopwatch(self) -> bool:
        """Запустить секундомер"""
        data = self.protocol.set_stopwatch(enabled=True)
        return await self._send_command(data)
    
    async def stop_stopwatch(self) -> bool:
        """Остановить секундомер"""
        data = self.protocol.set_stopwatch(enabled=False)
        return await self._send_command(data)
    
    # ==================== Громкость (для устройств со звуком) ====================
    
    async def set_volume(self, volume: int) -> bool:
        """
        Установить громкость (DitooMic, Ditoo и др. с динамиком)
        
        Args:
            volume: 0-100
        """
        data = self.protocol.set_volume(volume)
        return await self._send_command(data)
    
    # ==================== Игры (для Ditoo/DitooMic) ====================
    
    async def start_game(self, game_id: int) -> bool:
        """
        Запустить встроенную игру
        
        Игры на Ditoo/DitooMic:
        - 0: Tetris
        - 1: Snake
        - 2: ... (зависит от версии прошивки)
        
        Args:
            game_id: ID игры
        """
        data = self.protocol.set_game(game_id)
        return await self._send_command(data)
    
    async def send_game_control(self, action: int) -> bool:
        """
        Отправить команду управления игрой
        
        Args:
            action: код действия (зависит от игры)
        """
        data = self.protocol.control_game(action)
        return await self._send_command(data)
    
    # ==================== Утилиты ====================
    
    async def health_check(self) -> bool:
        """Проверить состояние соединения"""
        return await self.bt_manager.health_check()
    
    async def reconnect(self) -> bool:
        """Переподключиться к устройству"""
        await self.disconnect()
        await asyncio.sleep(1)
        return await self.connect()
