"""Конфигурация NOTV"""

import os
import yaml
from dataclasses import dataclass, field
from typing import Optional, Dict, Any
from pathlib import Path


@dataclass
class BluetoothConfig:
    """Настройки Bluetooth соединения"""
    mac_address: str = ""
    port: int = 2
    reconnect_interval: int = 5
    connection_timeout: int = 10
    max_retries: int = 3


@dataclass
class DeviceConfig:
    """Настройки устройства Divoom"""
    type: str = "ditoomic"  # ditoomic, ditoo, pixoo, pixoomax, timebox, etc.
    screen_size: int = 16   # 16 или 32
    default_brightness: int = 70
    auto_brightness: bool = False


@dataclass
class ServerConfig:
    """Настройки API сервера"""
    host: str = "0.0.0.0"
    port: int = 8080
    debug: bool = False
    cors_origins: list = field(default_factory=lambda: ["*"])


@dataclass
class PluginsConfig:
    """Настройки плагинов"""
    system_metrics: Dict[str, Any] = field(default_factory=lambda: {
        "enabled": True,
        "interval": 30,
        "show_cpu": True,
        "show_memory": True,
        "show_disk": False,
        "alert_threshold_cpu": 80,
        "alert_threshold_memory": 90,
    })
    webhook_receiver: Dict[str, Any] = field(default_factory=lambda: {
        "enabled": True,
        "secret": "",
        "allowed_ips": [],
    })
    weather: Dict[str, Any] = field(default_factory=lambda: {
        "enabled": False,
        "api_key": "",
        "city": "",
        "interval": 300,
    })


@dataclass
class Config:
    """Главный класс конфигурации"""
    bluetooth: BluetoothConfig = field(default_factory=BluetoothConfig)
    device: DeviceConfig = field(default_factory=DeviceConfig)
    server: ServerConfig = field(default_factory=ServerConfig)
    plugins: PluginsConfig = field(default_factory=PluginsConfig)
    media_directory: str = "pixelart"
    log_level: str = "INFO"

    @classmethod
    def from_yaml(cls, path: str) -> "Config":
        """Загрузить конфигурацию из YAML файла"""
        config_path = Path(path)
        
        if not config_path.exists():
            raise FileNotFoundError(f"Config file not found: {path}")
        
        with open(config_path, 'r', encoding='utf-8') as f:
            data = yaml.safe_load(f) or {}
        
        return cls._from_dict(data)
    
    @classmethod
    def from_env(cls) -> "Config":
        """Загрузить конфигурацию из переменных окружения"""
        config = cls()
        
        # Bluetooth
        if mac := os.getenv("NOTV_BLUETOOTH_MAC"):
            config.bluetooth.mac_address = mac
        if port := os.getenv("NOTV_BLUETOOTH_PORT"):
            config.bluetooth.port = int(port)
        
        # Device
        if device_type := os.getenv("NOTV_DEVICE_TYPE"):
            config.device.type = device_type
        if brightness := os.getenv("NOTV_DEVICE_BRIGHTNESS"):
            config.device.default_brightness = int(brightness)
        
        # Server
        if host := os.getenv("NOTV_SERVER_HOST"):
            config.server.host = host
        if port := os.getenv("NOTV_SERVER_PORT"):
            config.server.port = int(port)
        
        return config
    
    @classmethod
    def _from_dict(cls, data: Dict[str, Any]) -> "Config":
        """Создать конфигурацию из словаря"""
        config = cls()
        
        if "bluetooth" in data:
            config.bluetooth = BluetoothConfig(**data["bluetooth"])
        
        if "device" in data:
            config.device = DeviceConfig(**data["device"])
        
        if "server" in data:
            config.server = ServerConfig(**data["server"])
        
        if "plugins" in data:
            config.plugins = PluginsConfig(**data["plugins"])
        
        if "media_directory" in data:
            config.media_directory = data["media_directory"]
        
        if "log_level" in data:
            config.log_level = data["log_level"]
        
        return config
    
    def validate(self) -> bool:
        """Проверить конфигурацию на корректность"""
        if not self.bluetooth.mac_address:
            raise ValueError("Bluetooth MAC address is required")
        
        if self.device.screen_size not in [16, 32, 64]:
            raise ValueError("Screen size must be 16, 32 or 64")
        
        return True


# Глобальный экземпляр конфигурации
_config: Optional[Config] = None


def load_config(path: Optional[str] = None) -> Config:
    """Загрузить или получить конфигурацию"""
    global _config
    
    if _config is None:
        if path:
            _config = Config.from_yaml(path)
        else:
            _config = Config.from_env()
        _config.validate()
    
    return _config


def get_config() -> Config:
    """Получить текущую конфигурацию"""
    if _config is None:
        raise RuntimeError("Configuration not loaded. Call load_config() first.")
    return _config
