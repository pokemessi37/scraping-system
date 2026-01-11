from abc import ABC, abstractmethod
from typing import List, Dict, Any, Optional
import logging
from datetime import datetime
from bs4 import BeautifulSoup
from core.antibot.advanced_request_handler import AntiBotRequestHandler
from core.database.models import SessionLocal, ScrapingRun

logger = logging.getLogger(__name__)

class BaseScraper(ABC):
    """Scraper base con capacidades industriales"""
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.site_name = config.get('site', 'unknown')
        self.request_handler = AntiBotRequestHandler(config.get('anti_bot', {}))
        self.run = None
        self.session = SessionLocal()
    
    def scrape_all(self, urls: List[str]) -> List[Dict[str, Any]]:
        """Scrapear todas las URLs configuradas"""
        
        # Crear registro de ejecución
        self.run = ScrapingRun(
            client_name=self.config.get('client_name', 'unknown'),
            site=self.site_name,
            status='running',
            config_snapshot=self.config
        )
        self.session.add(self.run)
        self.session.commit()
        
        all_products = []
        errors = []
        
        try:
            for url in urls:
                try:
                    logger.info(f"Scraping URL: {url}")
                    products = self.scrape_url(url)
                    all_products.extend(products)
                    logger.info(f"✓ Found {len(products)} products from {url}")
                    
                except Exception as e:
                    error_msg = f"Error scraping {url}: {str(e)}"
                    logger.error(error_msg)
                    errors.append(error_msg)
            
            # Actualizar registro
            self.run.status = 'success' if not errors else 'partial'
            self.run.products_found = len(all_products)
            self.run.completed_at = datetime.utcnow()
            
            if errors:
                self.run.errors = '\n'.join(errors)
            
        except Exception as e:
            logger.error(f"Critical error in scraping: {e}")
            self.run.status = 'failed'
            self.run.errors = str(e)
            self.run.completed_at = datetime.utcnow()
        
        finally:
            self.session.commit()
            self.session.close()
        
        return all_products
    
    @abstractmethod
    def scrape_url(self, url: str) -> List[Dict[str, Any]]:
        """Scrapear una URL específica - implementar en subclases"""
        pass
    
    @abstractmethod
    def parse_product(self, element: Any) -> Optional[Dict[str, Any]]:
        """Parsear un producto - implementar en subclases"""
        pass