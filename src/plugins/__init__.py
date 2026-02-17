"""Плагины для NOTV"""

from .base import Plugin, PluginManager
from .system_metrics import SystemMetricsPlugin
from .webhook_receiver import WebhookReceiverPlugin

__all__ = [
    "Plugin",
    "PluginManager",
    "SystemMetricsPlugin",
    "WebhookReceiverPlugin",
]
