from celery import Celery
from config.settings import Settings

app = Celery(
    'scraping_workers',
    broker=Settings.CELERY_BROKER_URL,
    backend=Settings.CELERY_RESULT_BACKEND
)

app.conf.update(
    task_serializer='json',
    accept_content=['json'],
    result_serializer='json',
    timezone='America/Argentina/Buenos_Aires',
    enable_utc=True,
    task_track_started=True,
    task_time_limit=3600,  # 1 hora max por tarea
    task_soft_time_limit=3000,  # 50 minutos soft limit
)