"""
NOTV - Notification Terminal for Divoom

Главный файл приложения. Запускает API сервер и плагины.
"""

import asyncio
import logging
import signal
import sys
from pathlib import Path

import uvicorn

from src.config import load_config, get_config, Config
from src.divoom_device import DivoomDevice
from src.api_server import create_api_server
from src.plugins import PluginManager, SystemMetricsPlugin, WebhookReceiverPlugin
from src.plugins.base import Notification

# Настройка логирования
def setup_logging(log_level: str = "INFO"):
    """Настроить логирование"""
    logging.basicConfig(
        level=getattr(logging, log_level.upper()),
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
        handlers=[
            logging.StreamHandler(sys.stdout),
        ]
    )


class NotvApplication:
    """Главное приложение NOTV"""
    
    def __init__(self):
        self.config: Config = None
        self.device: DivoomDevice = None
        self.plugin_manager = PluginManager()
        self._shutdown_event = asyncio.Event()
        self._current_mode = "clock"  # Текущий режим отображения
    
    async def initialize(self, config_path: str = None):
        """Инициализировать приложение"""
        # Загружаем конфигурацию
        if config_path:
            self.config = load_config(config_path)
        else:
            # Ищем config.yaml в стандартных местах
            paths = ["config.yaml", "/etc/notv/config.yaml", "~/.config/notv/config.yaml"]
            for path in paths:
                if Path(path).expanduser().exists():
                    self.config = load_config(str(Path(path).expanduser()))
                    break
            else:
                # Используем конфигурацию из окружения
                self.config = load_config()
        
        setup_logging(self.config.log_level)
        self.logger = logging.getLogger("notv")
        self.logger.info("NOTV starting...")
        self.logger.info(f"Device type: {self.config.device.type}")
        self.logger.info(f"MAC address: {self.config.bluetooth.mac_address}")
        
        # Создаём устройство
        self.device = DivoomDevice(self.config)
        
        # Настраиваем callback для уведомлений от плагинов
        self.plugin_manager.set_notification_callback(self._handle_plugin_notification)
        
        # Регистрируем плагины
        await self._register_plugins()
    
    async def _register_plugins(self):
        """Зарегистрировать все плагины"""
        # System Metrics Plugin
        if self.config.plugins.system_metrics.get("enabled", True):
            metrics_plugin = SystemMetricsPlugin(self.config.plugins.system_metrics)
            self.plugin_manager.register_plugin(metrics_plugin)
            self.logger.info("Registered system metrics plugin")
        
        # Webhook Receiver Plugin
        if self.config.plugins.webhook_receiver.get("enabled", True):
            webhook_plugin = WebhookReceiverPlugin(self.config.plugins.webhook_receiver)
            self.plugin_manager.register_plugin(webhook_plugin)
            self.logger.info("Registered webhook receiver plugin")
    
    async def _handle_plugin_notification(self, notification: Notification):
        """Обработать уведомление от плагина"""
        try:
            if notification.text:
                await self.device.show_text(
                    notification.text,
                    priority=notification.priority
                )
            elif notification.image_path:
                await self.device.show_image(notification.image_path)
            elif notification.mode:
                # Обработка режимов
                await self._set_mode(notification.mode)
                
        except Exception as e:
            self.logger.error(f"Error handling plugin notification: {e}")
    
    async def _set_mode(self, mode: str):
        """Установить режим отображения"""
        self._current_mode = mode
        
        if mode == "clock":
            await self.device.show_clock()
        elif mode == "light":
            await self.device.show_light()
        elif mode == "cloud":
            await self.device.show_cloud()
        elif mode == "viz":
            await self.device.show_visualization()
        elif mode == "off":
            await self.device.turn_off_screen()
        elif mode == "on":
            await self.device.turn_on_screen()
        elif mode == "metrics":
            # Специальный режим метрик обрабатывается отдельно
            pass
    
    async def run(self):
        """Запустить приложение"""
        # Подключаемся к устройству
        self.logger.info("Connecting to device...")
        if not await self.device.connect():
            self.logger.warning("Could not connect to device immediately, will retry...")
        
        # Запускаем плагины
        await self.plugin_manager.start_all()
        
        # Создаём API сервер
        app = create_api_server(self.config, self.device)
        
        # Настраиваем graceful shutdown
        loop = asyncio.get_event_loop()
        for sig in (signal.SIGINT, signal.SIGTERM):
            loop.add_signal_handler(sig, lambda: asyncio.create_task(self.shutdown()))
        
        # Запускаем сервер
        self.logger.info(f"Starting API server on {self.config.server.host}:{self.config.server.port}")
        config = uvicorn.Config(
            app,
            host=self.config.server.host,
            port=self.config.server.port,
            log_level=self.config.log_level.lower(),
            access_log=False
        )
        server = uvicorn.Server(config)
        
        # Запускаем в фоне
        server_task = asyncio.create_task(server.serve())
        
        # Ждём сигнала завершения
        await self._shutdown_event.wait()
        
        # Graceful shutdown
        self.logger.info("Shutting down...")
        await self.plugin_manager.stop_all()
        await self.device.disconnect()
        server.should_exit = True
        await server_task
        
        self.logger.info("NOTV stopped")
    
    async def shutdown(self):
        """Завершить работу приложения"""
        self._shutdown_event.set()


def main():
    """Точка входа"""
    import argparse
    
    parser = argparse.ArgumentParser(description="NOTV - Notification Terminal for Divoom")
    parser.add_argument("-c", "--config", help="Path to config file")
    parser.add_argument("-v", "--version", action="version", version="%(prog)s 0.1.0")
    args = parser.parse_args()
    
    app = NotvApplication()
    
    async def run_app():
        await app.initialize(args.config)
        await app.run()
    
    try:
        asyncio.run(run_app())
    except KeyboardInterrupt:
        print("\nInterrupted by user")
    except Exception as e:
        logging.error(f"Fatal error: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
