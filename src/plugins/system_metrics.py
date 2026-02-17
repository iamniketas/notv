"""
Плагин системных метрик

Отображает нагрузку CPU, использование памяти и другие метрики системы.
"""

import asyncio
import logging
from typing import Dict, Any
from datetime import datetime

import psutil

from .base import Plugin, Notification

logger = logging.getLogger(__name__)


class SystemMetricsPlugin(Plugin):
    """
    Плагин для отображения системных метрик на Divoom устройстве
    
    Показывает:
    - Загрузку CPU (в процентах)
    - Использование памяти (в процентах)
    - Температуру (если доступно)
    - Использование диска (опционально)
    """
    
    def __init__(self, config: Dict[str, Any]):
        super().__init__("system_metrics", config)
        self.interval = config.get("interval", 30)  # секунды
        self.show_cpu = config.get("show_cpu", True)
        self.show_memory = config.get("show_memory", True)
        self.show_disk = config.get("show_disk", False)
        self.show_temp = config.get("show_temp", True)
        self.alert_threshold_cpu = config.get("alert_threshold_cpu", 80)
        self.alert_threshold_memory = config.get("alert_threshold_memory", 90)
        self._last_alert_time = 0
        self._alert_cooldown = 300  # 5 минут между алертами
    
    async def start(self):
        """Запустить мониторинг метрик"""
        if self._running:
            return
        
        self._running = True
        self._task = asyncio.create_task(self._monitor_loop())
        logger.info("System metrics plugin started")
    
    async def stop(self):
        """Остановить мониторинг"""
        self._running = False
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
        logger.info("System metrics plugin stopped")
    
    async def _monitor_loop(self):
        """Основной цикл мониторинга"""
        while self._running:
            try:
                metrics = self._collect_metrics()
                
                # Проверяем алерты
                await self._check_alerts(metrics)
                
                # Формируем уведомление
                notification = self._format_notification(metrics)
                await self.send_notification(notification)
                
                await asyncio.sleep(self.interval)
                
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Error in metrics monitoring: {e}")
                await asyncio.sleep(5)
    
    def _collect_metrics(self) -> Dict[str, Any]:
        """Собрать метрики системы"""
        metrics = {
            "timestamp": datetime.now().isoformat(),
        }
        
        if self.show_cpu:
            metrics["cpu_percent"] = psutil.cpu_percent(interval=1)
            metrics["cpu_count"] = psutil.cpu_count()
        
        if self.show_memory:
            mem = psutil.virtual_memory()
            metrics["memory_percent"] = mem.percent
            metrics["memory_used_gb"] = round(mem.used / (1024**3), 1)
            metrics["memory_total_gb"] = round(mem.total / (1024**3), 1)
        
        if self.show_disk:
            disk = psutil.disk_usage('/')
            metrics["disk_percent"] = disk.percent
            metrics["disk_free_gb"] = round(disk.free / (1024**3), 1)
        
        if self.show_temp:
            try:
                temps = psutil.sensors_temperatures()
                if temps:
                    # Берём первый доступный датчик
                    for name, entries in temps.items():
                        if entries:
                            metrics["temperature"] = entries[0].current
                            metrics["temperature_sensor"] = name
                            break
            except Exception:
                pass
        
        return metrics
    
    async def _check_alerts(self, metrics: Dict[str, Any]):
        """Проверить метрики на превышение порогов"""
        import time
        
        current_time = time.time()
        if current_time - self._last_alert_time < self._alert_cooldown:
            return
        
        alerts = []
        
        cpu = metrics.get("cpu_percent", 0)
        if cpu > self.alert_threshold_cpu:
            alerts.append(f"CPU: {int(cpu)}%")
        
        mem = metrics.get("memory_percent", 0)
        if mem > self.alert_threshold_memory:
            alerts.append(f"RAM: {int(mem)}%")
        
        if alerts:
            self._last_alert_time = current_time
            alert_notification = Notification(
                text="⚠️ " + " ".join(alerts),
                priority="high",
                duration=10
            )
            await self.send_notification(alert_notification)
    
    def _format_notification(self, metrics: Dict[str, Any]) -> Notification:
        """Форматировать метрики в текст для отображения"""
        parts = []
        
        if self.show_cpu and "cpu_percent" in metrics:
            parts.append(f"CPU:{int(metrics['cpu_percent'])}%")
        
        if self.show_memory and "memory_percent" in metrics:
            parts.append(f"RAM:{int(metrics['memory_percent'])}%")
        
        if self.show_temp and "temperature" in metrics:
            parts.append(f"T:{int(metrics['temperature'])}C")
        
        if self.show_disk and "disk_percent" in metrics:
            parts.append(f"DISK:{int(metrics['disk_percent'])}%")
        
        text = " ".join(parts) if parts else "System OK"
        
        return Notification(
            text=text,
            priority="normal",
            duration=self.interval
        )
    
    async def health_check(self) -> bool:
        """Проверить состояние плагина"""
        try:
            # Пробуем собрать метрики
            self._collect_metrics()
            return True
        except Exception:
            return False
    
    def get_current_metrics(self) -> Dict[str, Any]:
        """Получить текущие метрики"""
        return self._collect_metrics()
