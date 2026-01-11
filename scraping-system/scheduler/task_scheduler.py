import schedule
import time
from datetime import datetime

class TaskScheduler:
    """Scheduler para ejecutar tareas"""
    
    def __init__(self, config):
        self.config = config
        self.jobs = []
    
    def add_job(self, func, job_config):
        """Agrega un job al scheduler"""
        schedule_type = job_config.get('schedule', 'daily')
        schedule_time = job_config.get('schedule_time', '08:00')
        
        if schedule_type == 'daily':
            schedule.every().day.at(schedule_time).do(func)
            logger.info(f"Job programado: Diario a las {schedule_time}")
            
        elif schedule_type == 'weekly':
            day = job_config.get('schedule_day', 'monday')
            getattr(schedule.every(), day).at(schedule_time).do(func)
            logger.info(f"Job programado: Semanal {day} a las {schedule_time}")
            
        elif schedule_type == 'monthly':
            # Ejecutar el primer día de cada mes
            schedule.every().day.at(schedule_time).do(self._check_monthly, func)
            logger.info(f"Job programado: Mensual día 1 a las {schedule_time}")
    
    def _check_monthly(self, func):
        """Ejecuta solo si es día 1 del mes"""
        if datetime.now().day == 1:
            func()
    
    def run(self):
        """Ejecuta el scheduler"""
        logger.info("Scheduler iniciado. Presiona Ctrl+C para detener.")
        
        try:
            while True:
                schedule.run_pending()
                time.sleep(60)
        except KeyboardInterrupt:
            logger.info("Scheduler detenido")