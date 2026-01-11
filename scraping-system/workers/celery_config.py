from celery import Celery
from celery.schedules import crontab
from config.settings import Settings
import logging

logger = logging.getLogger(__name__)

app = Celery(
    'scraping_workers',
    broker=Settings.CELERY_BROKER_URL,
    backend=Settings.CELERY_RESULT_BACKEND,
    include=['workers.tasks']
)

# Configuration
app.conf.update(
    task_serializer='json',
    accept_content=['json'],
    result_serializer='json',
    timezone='America/Argentina/Buenos_Aires',
    enable_utc=True,
    
    # Task routing
    task_routes={
        'workers.tasks.run_client_scraping': {'queue': 'scraping'},
        'workers.tasks.heavy_scraping': {'queue': 'heavy'},
    },
    
    # Limits
    task_time_limit=3600,  # 1 hour
    task_soft_time_limit=3000,  # 50 minutes
    worker_max_tasks_per_child=50,  # Restart worker after 50 tasks
    
    # Retry
    task_acks_late=True,
    task_reject_on_worker_lost=True,
    
    # Monitoring
    task_track_started=True,
    task_send_sent_event=True,
    
    # Beat schedule (cron jobs)
    beat_schedule={
        'run-all-clients-daily': {
            'task': 'workers.tasks.run_all_active_clients',
            'schedule': crontab(hour=6, minute=0),  # 6 AM daily
        },
        'cleanup-old-data': {
            'task': 'workers.tasks.cleanup_old_data',
            'schedule': crontab(hour=3, minute=0, day_of_week=0),  # Sunday 3 AM
        },
        'health-check-proxies': {
            'task': 'workers.tasks.check_proxy_health',
            'schedule': crontab(minute='*/30'),  # Every 30 minutes
        }
    }
)