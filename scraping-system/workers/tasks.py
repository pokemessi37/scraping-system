from workers.celery_config import app
from core.pipeline.industrial_pipeline import IndustrialPipeline
from config.settings import Settings
from core.database.models import SessionLocal, ScrapingRun, Product
from datetime import datetime, timedelta
import logging

logger = logging.getLogger(__name__)

@app.task(bind=True, name='workers.tasks.run_client_scraping', 
         max_retries=3, default_retry_delay=300)
def run_client_scraping(self, client_name: str):
    """Run scraping for a client with retry logic"""
    
    try:
        logger.info(f"Starting scraping task for: {client_name}")
        
        config = Settings.load_client_config(client_name)
        
        pipeline = IndustrialPipeline(config)
        pipeline.run()
        
        return {
            'status': 'success',
            'client': client_name,
            'stats': pipeline.stats,
            'timestamp': datetime.now().isoformat()
        }
        
    except Exception as e:
        logger.error(f"Scraping task failed for {client_name}: {e}")
        
        # Retry with exponential backoff
        raise self.retry(exc=e, countdown=2 ** self.request.retries * 60)

@app.task(name='workers.tasks.run_all_active_clients')
def run_all_active_clients():
    """Run scraping for all active clients"""
    
    from pathlib import Path
    
    config_dir = Settings.CONFIG_DIR / 'clients'
    results = []
    
    for config_file in config_dir.glob('*.yaml'):
        try:
            client_name = config_file.stem
            config = Settings.load_client_config(client_name)
            
            if config.get('client', {}).get('active', True):
                # Queue task
                task = run_client_scraping.delay(client_name)
                results.append({
                    'client': client_name,
                    'task_id': task.id,
                    'status': 'queued'
                })
                
        except Exception as e:
            logger.error(f"Error queuing {client_name}: {e}")
            results.append({
                'client': client_name,
                'status': 'error',
                'error': str(e)
            })
    
    return results

@app.task(name='workers.tasks.cleanup_old_data')
def cleanup_old_data():
    """Cleanup old data based on retention policies"""
    
    session = SessionLocal()
    
    try:
        # Get retention from env (default 90 days)
        retention_days = int(os.getenv('DATA_RETENTION_DAYS', 90))
        cutoff = datetime.now() - timedelta(days=retention_days)
        
        # Delete old products
        deleted_products = session.query(Product)\
            .filter(Product.scraped_at < cutoff)\
            .delete()
        
        # Delete old runs
        deleted_runs = session.query(ScrapingRun)\
            .filter(ScrapingRun.started_at < cutoff)\
            .delete()
        
        session.commit()
        
        logger.info(f"Cleanup: {deleted_products} products, {deleted_runs} runs deleted")
        
        return {
            'deleted_products': deleted_products,
            'deleted_runs': deleted_runs,
            'cutoff_date': cutoff.isoformat()
        }
        
    except Exception as e:
        session.rollback()
        logger.error(f"Cleanup failed: {e}")
        raise
    
    finally:
        session.close()

@app.task(name='workers.tasks.check_proxy_health')
def check_proxy_health():
    """Check health of all proxies"""
    
    from core.proxy.providers import CustomProxyPool
    
    proxy_config = Settings.proxy
    
    if proxy_config.enabled and proxy_config.provider == 'custom':
        pool = CustomProxyPool(proxy_config.proxy_list)
        
        health_results = {}
        
        for proxy in pool.proxy_list:
            is_healthy = pool.check_health(proxy)
            health_results[proxy] = is_healthy
        
        return health_results
    
    return {'message': 'No custom proxies configured'}