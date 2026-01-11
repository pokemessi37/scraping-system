import click
from pathlib import Path
from config.settings import Settings
from core.pipeline.scraping_pipeline import ScrapingPipeline
from workers.tasks import run_client_scraping, run_all_clients
from scheduler.apscheduler_config import ScrapingScheduler
import logging

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

@click.group()
def cli():
    """Sistema de Scraping Industrial"""
    pass

@cli.command()
@click.argument('client_name')
@click.option('--async', 'use_async', is_flag=True, help='Ejecutar con Celery')
def run(client_name: str, use_async: bool):
    """Ejecutar scraping para un cliente"""
    
    if use_async:
        result = run_client_scraping.delay(client_name)
        click.echo(f"Task queued: {result.id}")
    else:
        config = Settings.load_client_config(client_name)
        pipeline = ScrapingPipeline(config)
        pipeline.run()

@cli.command()
def run_all():
    """Ejecutar scraping para todos los clientes"""
    
    results = run_all_clients.delay()
    click.echo(f"Tasks queued: {results.id}")

@cli.command()
def start_scheduler():
    """Iniciar scheduler"""
    
    scheduler = ScrapingScheduler()
    
    # Cargar todos los clientes
    config_dir = Settings.CONFIG_DIR / 'clients'
    
    for config_file in config_dir.glob('*.yaml'):
        try:
            client_name = config_file.stem
            config = Settings.load_client_config(client_name)
            
            if config.get('client', {}).get('active', True):
                schedule_config = config.get('scraping', {}).get('schedule', {})
                scheduler.add_client_job(client_name, schedule_config)
        except Exception as e:
            click.echo(f"Error loading {config_file}: {e}")
    
    scheduler.start()
    
    click.echo("Scheduler started. Press Ctrl+C to stop.")
    
    try:
        import time
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        scheduler.stop()
        click.echo("Scheduler stopped.")

@cli.command()
def list_jobs():
    """Listar jobs programados"""
    
    scheduler = ScrapingScheduler()
    scheduler.start()
    
    jobs = scheduler.list_jobs()
    
    if not jobs:
        click.echo("No jobs scheduled")
        return
    
    click.echo("\nScheduled Jobs:")
    click.echo("=" * 80)
    
    for job in jobs:
        click.echo(f"ID: {job.id}")
        click.echo(f"Name: {job.name}")
        click.echo(f"Next Run: {job.next_run_time}")
        click.echo("-" * 80)

@cli.command()
@click.argument('client_name')
def create_client(client_name: str):
    """Crear configuración para nuevo cliente"""
    
    template = """
# Cliente: {name}
client:
  name: "{name}"
  contact: "email@cliente.com"
  active: true

scraping:
  schedule:
    frequency: "daily"
    time: "08:00"
  
  targets:
    - site: "mercadolibre"
      urls:
        - "https://listado.mercadolibre.com.ar/productos"
      max_products: 100
      filters:
        min_price: 1000
        max_price: 100000

  anti_bot:
    use_proxy: false
    rotate_user_agent: true
    min_delay: 2
    max_delay: 5

processing:
  normalization:
    currency: "ARS"
    remove_duplicates: true
  
  validation:
    required_fields: ["producto", "precio", "link"]

storage:
  database:
    enabled: true
  
  exports:
    - type: "csv"
      filename_template: "{name}_{{date}}.csv"

notifications:
  email:
    enabled: true
    recipients: ["cliente@email.com"]
    send_on: ["success", "error"]
"""
    
    config_file = Settings.CONFIG_DIR / 'clients' / f'{client_name}.yaml'
    
    if config_file.exists():
        click.echo(f"Client config already exists: {config_file}")
        return
    
    config_file.parent.mkdir(exist_ok=True)
    
    with open(config_file, 'w') as f:
        f.write(template.format(name=client_name))
    
    click.echo(f"✓ Client config created: {config_file}")
    click.echo(f"Edit the file to customize settings.")

@cli.command()
def init_db():
    """Inicializar base de datos"""
    
    from core.database.models import Base, engine
    
    Base.metadata.create_all(engine)
    
    click.echo("✓ Database initialized")

@cli.command()
@click.argument('client_name')
def test_scraper(client_name: str):
    """Testear scraper sin guardar datos"""
    
    config = Settings.load_client_config(client_name)
    
    from scrapers.factory import ScraperFactory
    
    for target in config['scraping']['targets']:
        scraper = ScraperFactory.create(target, config)
        urls = target.get('urls', [])[:1]  # Solo primera URL
        
        click.echo(f"Testing scraper for {target['site']}...")
        
        products = scraper.scrape_all(urls)
        
        click.echo(f"\n✓ Found {len(products)} products")
        
        if products:
            click.echo("\nFirst product:")
            import json
            click.echo(json.dumps(products[0], indent=2, ensure_ascii=False))

if __name__ == '__main__':
    cli()