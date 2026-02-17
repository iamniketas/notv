"""
Протокол Divoom SPP (Serial Port Profile)

Адаптировано из:
- https://github.com/d03n3rfr1tz3/hass-divoom
- https://github.com/RomRider/node-divoom-timebox-evo/blob/master/PROTOCOL.md

Формат пакета:
    01 LLLL PAYLOAD CRC 02

Где:
    - 01: начало пакета
    - LLLL: длина payload + CRC (4 байта) в LSB
    - PAYLOAD: данные команды
    - CRC: контрольная сумма (LLLL + PAYLOAD) в LSB
    - 02: конец пакета
"""

import struct
from enum import IntEnum
from typing import List, Tuple, Optional


class Command(IntEnum):
    """Команды Divoom протокола"""
    # Системные
    SET_BRIGHTNESS = 0x74
    GET_SETTINGS = 0x46
    SET_TEMP_WEATHER = 0x5F
    
    # Каналы
    SET_CHANNEL = 0x45
    CHANNEL_TIME = 0x00
    CHANNEL_LIGHT = 0x01
    CHANNEL_CLOUD = 0x02
    CHANNEL_VJ = 0x03
    CHANNEL_VISUALIZATION = 0x04
    CHANNEL_ANIMATION = 0x05
    CHANNEL_SCOREBOARD = 0x06
    
    # Отображение
    SET_STATIC_IMAGE = 0x44
    SET_ANIMATION = 0x49
    SET_TEXT = 0x17
    
    # Игра/управление
    SET_GAME = 0x70
    CONTROL_GAME = 0x73
    
    # Будильники и таймеры
    SET_ALARM = 0x43
    SET_COUNTDOWN = 0x34
    SET_STOPWATCH = 0x35
    SET_SLEEP = 0x36
    
    # Громкость
    SET_VOLUME = 0x08
    GET_VOLUME = 0x09
    
    # Настройки
    SET_DATE_TIME = 0x18
    GET_DATE_TIME = 0x19
    SET_AUTO_BRIGHTNESS = 0x32


class ClockStyle(IntEnum):
    """Стили часов"""
    FULL_SCREEN = 0x00
    RAINBOW = 0x01
    WITH_BOX = 0x02
    ANALOG_SQUARE = 0x03
    FULL_SCREEN_NEGATIVE = 0x04
    ANALOG_ROUND = 0x05


class WeatherType(IntEnum):
    """Типы погоды"""
    CLEAR = 0x01
    CLOUDY = 0x03
    THUNDERSTORM = 0x05
    RAIN = 0x06
    SNOW = 0x08
    FOG = 0x09


class LightType(IntEnum):
    """Типы подсветки"""
    PLAIN = 0x00
    LOVE = 0x01
    PLANTS = 0x02
    NO_MOSQUITO = 0x03
    SLEEPING = 0x04


class DivoomProtocol:
    """Генератор команд протокола Divoom"""
    
    @staticmethod
    def _int_to_lsb(value: int) -> bytes:
        """Преобразовать число в 2 байта LSB"""
        return struct.pack('<H', value)
    
    @staticmethod
    def _lsb_to_int(data: bytes) -> int:
        """Преобразовать 2 байта LSB в число"""
        return struct.unpack('<H', data)[0]
    
    @staticmethod
    def _calculate_crc(data: bytes) -> bytes:
        """Вычислить CRC16 для данных"""
        crc = sum(data) & 0xFFFF
        return struct.pack('<H', crc)
    
    @staticmethod
    def _pack_message(payload: bytes) -> bytes:
        """Упаковать сообщение в полный пакет"""
        # Длина = payload + CRC (2 байта)
        length = len(payload) + 2
        length_bytes = DivoomProtocol._int_to_lsb(length)
        
        # CRC считается для length + payload
        crc_data = length_bytes + payload
        crc = DivoomProtocol._calculate_crc(crc_data)
        
        # Формируем пакет: 01 + length + payload + crc + 02
        return b'\x01' + length_bytes + payload + crc + b'\x02'
    
    # ==================== Системные команды ====================
    
    @staticmethod
    def set_brightness(brightness: int) -> bytes:
        """
        Установить яркость экрана
        
        Args:
            brightness: 0-100
        """
        brightness = max(0, min(100, brightness))
        payload = bytes([Command.SET_BRIGHTNESS, brightness])
        return DivoomProtocol._pack_message(payload)
    
    @staticmethod
    def set_temperature_weather(temperature: int, weather: WeatherType) -> bytes:
        """
        Установить температуру и погоду
        
        Args:
            temperature: температура в градусах (-128 до 127)
            weather: тип погоды из WeatherType
        """
        if temperature >= 0:
            temp_byte = temperature
        else:
            temp_byte = 256 + temperature
        
        payload = bytes([Command.SET_TEMP_WEATHER, temp_byte, weather])
        return DivoomProtocol._pack_message(payload)
    
    @staticmethod
    def get_settings() -> bytes:
        """Запросить текущие настройки устройства"""
        payload = bytes([Command.GET_SETTINGS])
        return DivoomProtocol._pack_message(payload)
    
    # ==================== Каналы ====================
    
    @staticmethod
    def set_channel_clock(
        style: ClockStyle = ClockStyle.FULL_SCREEN,
        show_time: bool = True,
        show_weather: bool = False,
        show_temp: bool = False,
        show_calendar: bool = False,
        color: Tuple[int, int, int] = (255, 255, 255)
    ) -> bytes:
        """
        Включить режим часов
        
        Args:
            style: стиль часов
            show_time: показывать время
            show_weather: показывать погоду
            show_temp: показывать температуру
            show_calendar: показывать календарь
            color: RGB цвет часов
        """
        payload = bytes([
            Command.SET_CHANNEL,
            Command.CHANNEL_TIME,
            style,
            1 if show_time else 0,
            1 if show_weather else 0,
            1 if show_temp else 0,
            1 if show_calendar else 0,
            color[0], color[1], color[2]
        ])
        return DivoomProtocol._pack_message(payload)
    
    @staticmethod
    def set_channel_light(
        color: Tuple[int, int, int],
        brightness: int = 100,
        light_type: LightType = LightType.PLAIN,
        power: bool = True
    ) -> bytes:
        """
        Включить режим подсветки
        
        Args:
            color: RGB цвет
            brightness: яркость 0-100
            light_type: тип подсветки
            power: включить/выключить
        """
        brightness = max(0, min(100, brightness))
        payload = bytes([
            Command.SET_CHANNEL,
            Command.CHANNEL_LIGHT,
            color[0], color[1], color[2],
            brightness,
            light_type,
            1 if power else 0,
            0x00, 0x00, 0x00
        ])
        return DivoomProtocol._pack_message(payload)
    
    @staticmethod
    def set_channel_visualization(vis_type: int) -> bytes:
        """
        Включить визуализацию
        
        Args:
            vis_type: тип визуализации (0-255)
        """
        payload = bytes([Command.SET_CHANNEL, Command.CHANNEL_VISUALIZATION, vis_type])
        return DivoomProtocol._pack_message(payload)
    
    @staticmethod
    def set_channel_scoreboard(red: int, blue: int) -> bytes:
        """
        Включить табло со счётом
        
        Args:
            red: счёт красного (0-999)
            blue: счёт синего (0-999)
        """
        red = min(999, max(0, red))
        blue = min(999, max(0, blue))
        
        red_lsb = struct.pack('<H', red)
        blue_lsb = struct.pack('<H', blue)
        
        payload = bytes([Command.SET_CHANNEL, Command.CHANNEL_SCOREBOARD, 0x00])
        payload += red_lsb + blue_lsb
        return DivoomProtocol._pack_message(payload)
    
    @staticmethod
    def set_channel_cloud() -> bytes:
        """Включить облачный канал (анимации из приложения)"""
        payload = bytes([Command.SET_CHANNEL, Command.CHANNEL_CLOUD])
        return DivoomProtocol._pack_message(payload)
    
    @staticmethod
    def set_channel_vj(vj_type: int) -> bytes:
        """
        Включить VJ эффекты
        
        Args:
            vj_type: тип эффекта (0-255)
        """
        payload = bytes([Command.SET_CHANNEL, Command.CHANNEL_VJ, vj_type])
        return DivoomProtocol._pack_message(payload)
    
    # ==================== Изображения ====================
    
    @staticmethod
    def _encode_image_data(pixels: List[Tuple[int, int, int]], screen_size: int = 16) -> Tuple[bytes, bytes]:
        """
        Кодировать изображение в формат Divoom
        
        Args:
            pixels: список RGB кортежей (256 для 16x16)
            screen_size: размер экрана (16 или 32)
        
        Returns:
            (color_data, pixel_data) - закодированные данные
        """
        # Создаём палитру
        color_palette = []
        pixel_indices = []
        
        for pixel in pixels:
            # RGB -> 24-bit int
            color = (pixel[0] << 16) | (pixel[1] << 8) | pixel[2]
            
            if color not in color_palette:
                color_palette.append(color)
            
            pixel_indices.append(color_palette.index(color))
        
        # Формируем color_data
        color_data = b''
        for color in color_palette:
            color_data += bytes([(color >> 16) & 0xFF, (color >> 8) & 0xFF, color & 0xFF])
        
        # Вычисляем битность для пикселей
        num_colors = len(color_palette)
        bits_per_pixel = max(1, (num_colors - 1).bit_length())
        
        # Кодируем пиксели
        bit_string = ''
        for idx in pixel_indices:
            # Переворачиваем биты (LSB first)
            bits = format(idx, f'0{bits_per_pixel}b')[::-1]
            bit_string += bits
        
        # Дополняем до кратности 8
        while len(bit_string) % 8 != 0:
            bit_string += '0'
        
        # Преобразуем в байты (с переворотом каждого байта)
        pixel_data = b''
        for i in range(0, len(bit_string), 8):
            byte_bits = bit_string[i:i+8][::-1]  # Переворачиваем обратно
            pixel_data += bytes([int(byte_bits, 2)])
        
        return color_data, pixel_data
    
    @staticmethod
    def send_static_image(
        pixels: List[Tuple[int, int, int]],
        screen_size: int = 16
    ) -> bytes:
        """
        Отправить статичное изображение
        
        Args:
            pixels: список RGB кортежей
            screen_size: размер экрана
        """
        color_data, pixel_data = DivoomProtocol._encode_image_data(pixels, screen_size)
        
        # Формируем кадр анимации с одним кадром
        num_colors = len(color_data) // 3
        frame_length = 7 + len(color_data) + len(pixel_data)
        
        frame = b'\xAA'  # Frame start
        frame += struct.pack('<H', frame_length)  # Frame length
        frame += struct.pack('<H', 0)  # Duration (0 = forever)
        frame += b'\x00'  # Reset palette
        frame += bytes([num_colors])  # Number of colors
        frame += color_data
        frame += pixel_data
        frame += b'\xAA'  # Frame end
        
        # Формируем полное сообщение
        payload = bytes([Command.SET_ANIMATION])
        payload += frame
        
        return DivoomProtocol._pack_message(payload)
    
    @staticmethod
    def send_text(
        text: str,
        color: Tuple[int, int, int] = (255, 255, 255),
        scroll: bool = True,
        speed: int = 50
    ) -> bytes:
        """
        Отправить текст (бегущая строка)
        
        Args:
            text: текст для отображения
            color: RGB цвет
            scroll: прокручивать текст
            speed: скорость прокрутки (0-100)
        """
        # Ограничиваем текст
        text = text[:50]  # Максимум ~50 символов
        text_bytes = text.encode('utf-8')
        
        payload = bytes([
            Command.SET_TEXT,
            0x00,  # Text ID
            color[0], color[1], color[2],
            1 if scroll else 0,
            speed,
            len(text_bytes)
        ])
        payload += text_bytes
        
        return DivoomProtocol._pack_message(payload)
    
    # ==================== Дата и время ====================
    
    @staticmethod
    def set_datetime(
        year: int,
        month: int,
        day: int,
        hour: int,
        minute: int,
        second: int
    ) -> bytes:
        """
        Установить дату и время на устройстве
        """
        payload = bytes([
            Command.SET_DATE_TIME,
            year & 0xFF, (year >> 8) & 0xFF,  # Year LSB
            month,
            day,
            hour,
            minute,
            second
        ])
        return DivoomProtocol._pack_message(payload)
    
    @staticmethod
    def get_datetime() -> bytes:
        """Запросить текущее время с устройства"""
        payload = bytes([Command.GET_DATE_TIME])
        return DivoomProtocol._pack_message(payload)
    
    # ==================== Будильники ====================
    
    @staticmethod
    def set_alarm(
        alarm_id: int,
        enabled: bool,
        hour: int,
        minute: int,
        repeat_days: int = 0
    ) -> bytes:
        """
        Установить будильник
        
        Args:
            alarm_id: ID будильника (обычно 0-4)
            enabled: включить/выключить
            hour: час (0-23)
            minute: минута (0-59)
            repeat_days: битовая маска дней (Пн=1, Вт=2, Ср=4, и т.д.)
        """
        payload = bytes([
            Command.SET_ALARM,
            alarm_id,
            1 if enabled else 0,
            hour,
            minute,
            repeat_days
        ])
        return DivoomProtocol._pack_message(payload)
    
    # ==================== Таймер и секундомер ====================
    
    @staticmethod
    def set_countdown(minutes: int, seconds: int, enabled: bool = True) -> bytes:
        """
        Установить обратный отсчёт
        
        Args:
            minutes: минуты (0-99)
            seconds: секунды (0-59)
            enabled: запустить/остановить
        """
        payload = bytes([
            Command.SET_COUNTDOWN,
            1 if enabled else 0,
            minutes,
            seconds
        ])
        return DivoomProtocol._pack_message(payload)
    
    @staticmethod
    def set_stopwatch(enabled: bool) -> bytes:
        """Запустить/остановить секундомер"""
        payload = bytes([Command.SET_STOPWATCH, 1 if enabled else 0])
        return DivoomProtocol._pack_message(payload)
    
    # ==================== Громкость ====================
    
    @staticmethod
    def set_volume(volume: int) -> bytes:
        """
        Установить громкость (для моделей с динамиком)
        
        Args:
            volume: 0-100
        """
        volume = max(0, min(100, volume))
        payload = bytes([Command.SET_VOLUME, volume])
        return DivoomProtocol._pack_message(payload)
    
    @staticmethod
    def get_volume() -> bytes:
        """Запросить текущую громкость"""
        payload = bytes([Command.GET_VOLUME])
        return DivoomProtocol._pack_message(payload)
    
    # ==================== Игры ====================
    
    @staticmethod
    def set_game(game_id: int) -> bytes:
        """
        Запустить игру
        
        Args:
            game_id: ID игры (зависит от модели)
        """
        payload = bytes([Command.SET_GAME, game_id])
        return DivoomProtocol._pack_message(payload)
    
    @staticmethod
    def control_game(action: int) -> bytes:
        """
        Управление игрой (кнопки)
        
        Args:
            action: код действия
        """
        payload = bytes([Command.CONTROL_GAME, action])
        return DivoomProtocol._pack_message(payload)
