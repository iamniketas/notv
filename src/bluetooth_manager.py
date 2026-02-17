"""
Менеджер Bluetooth соединений для Divoom устройств

Использует PyBluez для Bluetooth Classic (RFCOMM) соединений.
"""

import asyncio
import logging
import socket
import time
from typing import Optional, Callable, Awaitable
from dataclasses import dataclass

from src.config import BluetoothConfig

logger = logging.getLogger(__name__)


@dataclass
class ConnectionState:
    """Состояние соединения"""
    connected: bool = False
    last_connected: Optional[float] = None
    last_error: Optional[str] = None
    reconnect_attempts: int = 0


class BluetoothManager:
    """
    Менеджер Bluetooth соединения с Divoom устройством
    
    Обеспечивает:
    - Установление RFCOMM соединения
    - Автоматическое переподключение
    - Потокобезопасную отправку данных
    """
    
    def __init__(self, config: BluetoothConfig):
        self.config = config
        self._socket: Optional[socket.socket] = None
        self._state = ConnectionState()
        self._lock = asyncio.Lock()
        self._shutdown = False
        self._connection_listeners: list[Callable[[bool], Awaitable[None]]] = []
    
    def add_connection_listener(self, callback: Callable[[bool], Awaitable[None]]):
        """Добавить слушатель изменений состояния соединения"""
        self._connection_listeners.append(callback)
    
    async def _notify_listeners(self, connected: bool):
        """Уведомить слушателей об изменении состояния"""
        for callback in self._connection_listeners:
            try:
                await callback(connected)
            except Exception as e:
                logger.error(f"Error in connection listener: {e}")
    
    @property
    def is_connected(self) -> bool:
        """Проверить, установлено ли соединение"""
        return self._state.connected and self._socket is not None
    
    @property
    def state(self) -> ConnectionState:
        """Получить текущее состояние соединения"""
        return self._state
    
    async def connect(self) -> bool:
        """
        Установить соединение с устройством
        
        Returns:
            True если соединение установлено
        """
        async with self._lock:
            if self.is_connected:
                return True
            
            if self._shutdown:
                logger.warning("Connection attempt while shutdown")
                return False
            
            try:
                logger.info(f"Connecting to {self.config.mac_address}:{self.config.port}...")
                
                # Создаём Bluetooth socket
                self._socket = socket.socket(socket.AF_BLUETOOTH, socket.SOCK_STREAM, socket.BTPROTO_RFCOMM)
                self._socket.settimeout(self.config.connection_timeout)
                
                # Подключаемся
                self._socket.connect((self.config.mac_address, self.config.port))
                
                # Устанавливаем неблокирующий режим для asyncio
                self._socket.setblocking(False)
                
                self._state.connected = True
                self._state.last_connected = time.time()
                self._state.reconnect_attempts = 0
                self._state.last_error = None
                
                logger.info(f"Connected to {self.config.mac_address}")
                await self._notify_listeners(True)
                return True
                
            except Exception as e:
                self._state.last_error = str(e)
                self._state.reconnect_attempts += 1
                logger.error(f"Connection failed: {e}")
                
                if self._socket:
                    try:
                        self._socket.close()
                    except:
                        pass
                    self._socket = None
                
                await self._notify_listeners(False)
                return False
    
    async def disconnect(self):
        """Разорвать соединение"""
        async with self._lock:
            if self._socket:
                try:
                    self._socket.close()
                except Exception as e:
                    logger.error(f"Error closing socket: {e}")
                finally:
                    self._socket = None
            
            if self._state.connected:
                self._state.connected = False
                await self._notify_listeners(False)
                logger.info("Disconnected")
    
    async def send(self, data: bytes) -> bool:
        """
        Отправить данные на устройство
        
        Args:
            data: байты для отправки
            
        Returns:
            True если отправка успешна
        """
        if not self.is_connected:
            logger.warning("Cannot send: not connected")
            return False
        
        async with self._lock:
            try:
                # Отправляем данные
                await asyncio.get_event_loop().sock_sendall(self._socket, data)
                return True
                
            except Exception as e:
                logger.error(f"Send failed: {e}")
                self._state.connected = False
                self._state.last_error = str(e)
                await self._notify_listeners(False)
                return False
    
    async def receive(self, buffer_size: int = 1024, timeout: Optional[float] = None) -> Optional[bytes]:
        """
        Получить данные от устройства
        
        Args:
            buffer_size: размер буфера
            timeout: таймаут в секундах
            
        Returns:
            Полученные байты или None
        """
        if not self.is_connected:
            return None
        
        try:
            if timeout:
                # Устанавливаем таймаут
                self._socket.settimeout(timeout)
            
            data = await asyncio.get_event_loop().sock_recv(self._socket, buffer_size)
            
            if timeout:
                self._socket.setblocking(False)
            
            return data if data else None
            
        except socket.timeout:
            return None
        except Exception as e:
            logger.error(f"Receive failed: {e}")
            self._state.connected = False
            await self._notify_listeners(False)
            return None
    
    async def send_with_retry(self, data: bytes, max_retries: Optional[int] = None) -> bool:
        """
        Отправить данные с автоматическим переподключением
        
        Args:
            data: байты для отправки
            max_retries: максимальное количество попыток
            
        Returns:
            True если отправка успешна
        """
        max_retries = max_retries or self.config.max_retries
        
        for attempt in range(max_retries):
            if not self.is_connected:
                logger.info(f"Not connected, attempting to connect (attempt {attempt + 1}/{max_retries})")
                if not await self.connect():
                    await asyncio.sleep(self.config.reconnect_interval)
                    continue
            
            if await self.send(data):
                return True
            
            # Если отправка не удалась, пробуем переподключиться
            await self.disconnect()
            await asyncio.sleep(self.config.reconnect_interval)
        
        logger.error(f"Failed to send after {max_retries} attempts")
        return False
    
    async def shutdown(self):
        """Завершить работу менеджера"""
        self._shutdown = True
        await self.disconnect()
    
    async def health_check(self) -> bool:
        """
        Проверить состояние соединения
        
        Returns:
            True если соединение активно
        """
        if not self.is_connected:
            return False
        
        # Пробуем отправить пустой пакет или запрос настроек
        from src.protocol import DivoomProtocol
        ping_data = DivoomProtocol.get_settings()
        
        if await self.send(ping_data):
            # Ждём ответ небольшое время
            response = await self.receive(timeout=2.0)
            return response is not None
        
        return False
