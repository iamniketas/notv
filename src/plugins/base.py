"""
Базовый класс для плагинов NOTV

Плагины позволяют расширять функциональность системы,
добавляя новые источники данных и действия.
"""

import asyncio
import logging
from abc import ABC, abstractmethod
from typing import Dict, Any, List, Optional, Callable
from dataclasses import dataclass
from datetime import datetime

logger = logging.getLogger(__name__)


@dataclass
class Notification:
    """Уведомление для отображения на устройстве"""
    text: Optional[str] = None
    image_path: Optional[str] = None
    mode: Optional[str] = None
    priority: str = "normal"  # low, normal, high
    duration: int = 5  # секунд
    timestamp: datetime = None
    
    def __post_init__(self):
        if self.timestamp is None:
            self.timestamp = datetime.now()


class Plugin(ABC):
    """Базовый класс плагина"""
    
    def __init__(self, name: str, config: Dict[str, Any]):
        self.name = name
        self.config = config
        self.enabled = config.get("enabled", True)
        self._running = False
        self._task: Optional[asyncio.Task] = None
        self._notification_callback: Optional[Callable[[Notification], None]] = None
    
    def set_notification_callback(self, callback: Callable[[Notification], None]):
        """Установить callback для отправки уведомлений"""
        self._notification_callback = callback
    
    async def send_notification(self, notification: Notification):
        """Отправить уведомление через callback"""
        if self._notification_callback:
            try:
                await self._notification_callback(notification)
            except Exception as e:
                logger.error(f"Error sending notification from {self.name}: {e}")
    
    @abstractmethod
    async def start(self):
        """Запустить плагин"""
        pass
    
    @abstractmethod
    async def stop(self):
        """Остановить плагин"""
        pass
    
    @abstractmethod
    async def health_check(self) -> bool:
        """Проверить состояние плагина"""
        pass


class PluginManager:
    """Менеджер плагинов"""
    
    def __init__(self):
        self._plugins: Dict[str, Plugin] = {}
        self._notification_callback: Optional[Callable[[Notification], None]] = None
    
    def register_plugin(self, plugin: Plugin):
        """Зарегистрировать плагин"""
        self._plugins[plugin.name] = plugin
        if self._notification_callback:
            plugin.set_notification_callback(self._notification_callback)
        logger.info(f"Registered plugin: {plugin.name}")
    
    def set_notification_callback(self, callback: Callable[[Notification], None]):
        """Установить глобальный callback для уведомлений"""
        self._notification_callback = callback
        for plugin in self._plugins.values():
            plugin.set_notification_callback(callback)
    
    async def start_all(self):
        """Запустить все включённые плагины"""
        for name, plugin in self._plugins.items():
            if plugin.enabled:
                try:
                    await plugin.start()
                    logger.info(f"Started plugin: {name}")
                except Exception as e:
                    logger.error(f"Failed to start plugin {name}: {e}")
    
    async def stop_all(self):
        """Остановить все плагины"""
        for name, plugin in self._plugins.items():
            try:
                await plugin.stop()
                logger.info(f"Stopped plugin: {name}")
            except Exception as e:
                logger.error(f"Error stopping plugin {name}: {e}")
    
    def get_plugin(self, name: str) -> Optional[Plugin]:
        """Получить плагин по имени"""
        return self._plugins.get(name)
    
    def list_plugins(self) -> List[str]:
        """Получить список всех плагинов"""
        return list(self._plugins.keys())
    
    async def health_check_all(self) -> Dict[str, bool]:
        """Проверить состояние всех плагинов"""
        results = {}
        for name, plugin in self._plugins.items():
            try:
                results[name] = await plugin.health_check()
            except Exception as e:
                logger.error(f"Health check failed for {name}: {e}")
                results[name] = False
        return results
