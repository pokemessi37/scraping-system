from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger
from apscheduler.triggers.interval import IntervalTrigger
from datetime import datetime
import pytz
import logging

logger = logging.getLogger(__name__)

class ScrapingScheduler:
    """Scheduler robusto para ejecución de scraping"""
    
    def __init__(self):
        self.scheduler = BackgroundScheduler(
            timezone=pytz.timezone('America/Argentina/Buenos_Aires')
        )
    
    def add_client_job(self, client_name: str, schedule_config: Dict[str, Any]):
        """Agregar job para un cliente"""
        
        frequency = schedule_config.get('frequency', 'daily')
        time_str = schedule_config.get('time', '08:00')
        
        hour, minute = map(int, time_str.split(':'))
        
        if frequency == 'daily':
            trigger = CronTrigger(hour=hour, minute=minute)
        
        elif frequency == 'weekly':
            day = schedule_config.get('day', 'monday')
            day_of_week = {
                'monday': 0, 'tuesday': 1, 'wednesday': 2,
                'thursday': 3, 'friday': 4, 'saturday': 5, 'sunday': 6
            }.get(day.lower(), 0)
            
            trigger = CronTrigger(day_of_week=day_of_week, hour=hour, minute=minute)
        
        elif frequency == 'hourly':
            trigger = IntervalTrigger(hours=1)
        
        else:
            logger.warning(f"Unknown frequency: {frequency}, defaulting to daily")
            trigger = CronTrigger(hour=hour, minute=minute)
        
        # Agregar job
        job_id = f"scraping_{client_name}"
        
        self.scheduler.add_job(
            func=self._execute_scraping,
            trigger=trigger,
            args=[client_name],
            id=job_id,
            name=f"Scraping: {client_name}",
            replace_existing=True
        )
        
        logger.info(f"Scheduled job for {client_name}: {frequency} at {time_str}")
    
    def _execute_scraping(self, client_name: str):
        """Ejecutar scraping (wrapper para async)"""
        
        from workers.tasks import run_client_scraping
        
        try:
            logger.info(f"Triggering scraping for: {client_name}")
            
            # Ejecutar de forma asíncrona con Celery
            result = run_client_scraping.delay(client_name)
            
            logger.info(f"Scraping task queued: {result.id}")
            
        except Exception as e:
            logger.error(f"Error triggering scraping for {client_name}: {e}")
    
    def start(self):
        """Iniciar scheduler"""
        self.scheduler.start()
        logger.info("Scheduler started")
    
    def stop(self):
        """Detener scheduler"""
        self.scheduler.shutdown()
        logger.info("Scheduler stopped")
    
    def list_jobs(self):
        """Listar jobs programados"""
        return self.scheduler.get_jobs()