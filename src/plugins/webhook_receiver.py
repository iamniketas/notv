"""
Плагин для обработки webhook от внешних сервисов

Позволяет принимать уведомления от AI-ботов, CI/CD систем,
домашнего сервера и других сервисов.
"""

import asyncio
import logging
import hashlib
import hmac
from typing import Dict, Any, Optional, Callable
from datetime import datetime

from .base import Plugin, Notification

logger = logging.getLogger(__name__)


class WebhookReceiverPlugin(Plugin):
    """
    Плагин для обработки входящих webhook
    
    Поддерживает:
    - AI-боты (уведомления о завершении задач)
    - CI/CD (статус сборок)
    - Мониторинг (alerts)
    - Пользовательские события
    """
    
    def __init__(self, config: Dict[str, Any]):
        super().__init__("webhook_receiver", config)
        self.secret = config.get("secret", "")
        self.allowed_ips = config.get("allowed_ips", [])
        self._handlers: Dict[str, Callable[[Dict[str, Any]], Notification]] = {}
        self._register_default_handlers()
    
    def _register_default_handlers(self):
        """Зарегистрировать обработчики по умолчанию"""
        self._handlers["ai_task_complete"] = self._handle_ai_task
        self._handlers["ci_build"] = self._handle_ci_build
        self._handlers["alert"] = self._handle_alert
        self._handlers["info"] = self._handle_info
    
    async def start(self):
        """Запустить плагин (фактическая обработка происходит через API)"""
        self._running = True
        logger.info("Webhook receiver plugin started")
    
    async def stop(self):
        """Остановить плагин"""
        self._running = False
        logger.info("Webhook receiver plugin stopped")
    
    async def health_check(self) -> bool:
        """Проверить состояние плагина"""
        return self._running
    
    def verify_signature(self, payload: bytes, signature: str, secret: str) -> bool:
        """Проверить подпись webhook"""
        if not secret:
            return True  # Если секрет не настроен, пропускаем проверку
        
        expected = hmac.new(
            secret.encode(),
            payload,
            hashlib.sha256
        ).hexdigest()
        
        return hmac.compare_digest(f"sha256={expected}", signature)
    
    def check_ip(self, client_ip: str) -> bool:
        """Проверить IP адрес клиента"""
        if not self.allowed_ips:
            return True  # Если список пуст, разрешаем все
        return client_ip in self.allowed_ips
    
    async def process_webhook(
        self,
        source: str,
        event: str,
        data: Dict[str, Any],
        priority: str = "normal"
    ) -> bool:
        """
        Обработать входящий webhook
        
        Args:
            source: источник webhook (ai-bot, github, etc.)
            event: тип события
            data: данные события
            priority: приоритет уведомления
            
        Returns:
            True если обработано успешно
        """
        try:
            # Ищем обработчик
            handler = self._handlers.get(event)
            
            if handler:
                notification = handler(data)
            else:
                # Обработчик по умолчанию
                notification = self._default_handler(source, event, data)
            
            # Устанавливаем приоритет
            notification.priority = priority
            
            await self.send_notification(notification)
            return True
            
        except Exception as e:
            logger.error(f"Error processing webhook: {e}")
            return False
    
    def _handle_ai_task(self, data: Dict[str, Any]) -> Notification:
        """Обработать уведомление от AI-бота"""
        task_name = data.get("task", "Task")
        status = data.get("status", "completed")
        duration = data.get("duration", "")
        
        if status == "completed":
            text = f"✅ {task_name} done!"
        elif status == "failed":
            text = f"❌ {task_name} failed!"
        elif status == "started":
            text = f"🚀 {task_name} started"
        else:
            text = f"{task_name}: {status}"
        
        if duration:
            text += f" ({duration})"
        
        return Notification(
            text=text,
            priority="high" if status == "failed" else "normal",
            duration=8
        )
    
    def _handle_ci_build(self, data: Dict[str, Any]) -> Notification:
        """Обработать уведомление CI/CD"""
        project = data.get("project", "Project")
        branch = data.get("branch", "main")
        status = data.get("status", "unknown")
        
        if status == "success":
            icon = "✅"
        elif status == "failed":
            icon = "❌"
        elif status == "running":
            icon = "🔄"
        else:
            icon = "📦"
        
        text = f"{icon} {project}:{branch} {status}"
        
        return Notification(
            text=text,
            priority="high" if status == "failed" else "normal",
            duration=10
        )
    
    def _handle_alert(self, data: Dict[str, Any]) -> Notification:
        """Обработать alert мониторинга"""
        service = data.get("service", "Service")
        message = data.get("message", "Alert!")
        severity = data.get("severity", "warning")
        
        if severity == "critical":
            icon = "🔴"
        elif severity == "warning":
            icon = "🟡"
        else:
            icon = "🔵"
        
        text = f"{icon} {service}: {message}"
        
        return Notification(
            text=text,
            priority="high",
            duration=15
        )
    
    def _handle_info(self, data: Dict[str, Any]) -> Notification:
        """Обработать информационное уведомление"""
        message = data.get("message", "Info")
        icon = data.get("icon", "ℹ️")
        
        return Notification(
            text=f"{icon} {message}",
            priority="normal",
            duration=5
        )
    
    def _default_handler(
        self,
        source: str,
        event: str,
        data: Dict[str, Any]
    ) -> Notification:
        """Обработчик по умолчанию"""
        message = data.get("message", f"{source}: {event}")
        
        return Notification(
            text=message,
            priority="normal",
            duration=5
        )
    
    def register_handler(
        self,
        event_type: str,
        handler: Callable[[Dict[str, Any]], Notification]
    ):
        """
        Зарегистрировать кастомный обработчик события
        
        Args:
            event_type: тип события
            handler: функция-обработчик
        """
        self._handlers[event_type] = handler
        logger.info(f"Registered webhook handler for: {event_type}")
