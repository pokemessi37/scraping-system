from abc import ABC, abstractmethod
from typing import List, Dict, Any, Optional
import logging
from datetime import datetime
from bs4 import BeautifulSoup
import json
from pathlib import Path

from core.antibot.advanced_request_handler import AdvancedRequestHandler
from core.database.models import SessionLocal, ScrapingRun
from config.settings import Settings

logger = logging.getLogger(__name__)

class ParserVersionManager:
    """Gestor de versiones de parsers"""
    
    def __init__(self, site_name: str):
        self.site_name = site_name
        self.versions_dir = Settings.CONFIG_DIR / 'parsers' / site_name
        self.versions_dir.mkdir(parents=True, exist_ok=True)
        self.current_version = self._load_current_version()
    
    def _load_current_version(self) -> str:
        """Cargar versión actual del parser"""
        version_file = self.versions_dir / 'current_version.txt'
        
        if version_file.exists():
            return version_file.read_text().strip()
        
        return 'v1'
    
    def get_selectors(self, version: str = None) -> Dict[str, Any]:
        """Cargar selectores de una versión"""
        version = version or self.current_version
        selector_file = self.versions_dir / f'{version}.yaml'
        
        if selector_file.exists():
            import yaml
            with open(selector_file, 'r') as f:
                return yaml.safe_load(f)
        
        return {}
    
    def save_version(self, version: str, selectors: Dict[str, Any]):
        """Guardar nueva versión de selectores"""
        import yaml
        
        selector_file = self.versions_dir / f'{version}.yaml'
        
        with open(selector_file, 'w') as f:
            yaml.dump(selectors, f, default_flow_style=False)
        
        # Actualizar versión actual
        version_file = self.versions_dir / 'current_version.txt'
        version_file.write_text(version)

class FallbackParser:
    """Parser con múltiples estrategias de fallback"""
    
    def __init__(self, element, field_name: str):
        self.element = element
        self.field_name = field_name
        self.soup = element if isinstance(element, BeautifulSoup) else BeautifulSoup(str(element), 'lxml')
    
    def parse(self, selectors: Dict[str, Any]) -> Optional[str]:
        """
        Parsear con fallbacks:
        1. CSS selectors
        2. XPath
        3. Regex
        4. Heuristics
        """
        
        # Strategy 1: CSS Selectors
        for selector in selectors.get('css', []):
            result = self._try_css(selector)
            if result:
                logger.debug(f"{self.field_name}: Found with CSS '{selector}'")
                return result
        
        # Strategy 2: XPath
        for xpath in selectors.get('xpath', []):
            result = self._try_xpath(xpath)
            if result:
                logger.debug(f"{self.field_name}: Found with XPath '{xpath}'")
                return result
        
        # Strategy 3: Regex
        for pattern in selectors.get('regex', []):
            result = self._try_regex(pattern)
            if result:
                logger.debug(f"{self.field_name}: Found with Regex")
                return result
        
        # Strategy 4: Heuristics
        if selectors.get('heuristics'):
            result = self._try_heuristics(selectors['heuristics'])
            if result:
                logger.debug(f"{self.field_name}: Found with heuristics")
                return result
        
        logger.warning(f"{self.field_name}: All strategies failed")
        return None
    
    def _try_css(self, selector: str) -> Optional[str]:
        """Intentar con CSS selector"""
        try:
            elem = self.soup.select_one(selector)
            if elem:
                return elem.get_text(strip=True)
        except Exception as e:
            logger.debug(f"CSS failed: {e}")
        return None
    
    def _try_xpath(self, xpath: str) -> Optional[str]:
        """Intentar con XPath"""
        try:
            from lxml import etree
            
            # Convertir a lxml
            tree = etree.HTML(str(self.soup))
            results = tree.xpath(xpath)
            
            if results:
                if isinstance(results[0], str):
                    return results[0].strip()
                else:
                    return results[0].text.strip() if results[0].text else None
        except Exception as e:
            logger.debug(f"XPath failed: {e}")
        return None
    
    def _try_regex(self, pattern: str) -> Optional[str]:
        """Intentar con Regex"""
        try:
            import re
            text = self.soup.get_text()
            match = re.search(pattern, text)
            if match:
                return match.group(1) if match.groups() else match.group(0)
        except Exception as e:
            logger.debug(f"Regex failed: {e}")
        return None
    
    def _try_heuristics(self, config: Dict[str, Any]) -> Optional[str]:
        """Intentar con heurísticas de texto"""
        try:
            text = self.soup.get_text()
            
            # Buscar por keywords
            if 'keywords' in config:
                for keyword in config['keywords']:
                    if keyword.lower() in text.lower():
                        # Extraer texto cercano
                        index = text.lower().find(keyword.lower())
                        context = text[max(0, index-50):index+100]
                        return context.strip()
            
        except Exception as e:
            logger.debug(f"Heuristics failed: {e}")
        return None

class AdvancedScraper(ABC):
    """Scraper base industrial con todas las features"""
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.site_name = config.get('site', 'unknown')
        self.client_name = config.get('client_name', 'unknown')
        
        # Request handler
        mode = config.get('scraping_mode', 'normal')  # slow, normal, aggressive
        self.request_handler = AdvancedRequestHandler(config, mode=mode)
        
        # Parser version manager
        self.parser_manager = ParserVersionManager(self.site_name)
        self.parser_version = config.get('parser_version', self.parser_manager.current_version)
        
        # Database
        self.session = SessionLocal()
        self.run = None
        
        # Data storage
        self.raw_data_dir = Settings.RAW_DATA_DIR / self.site_name
        self.raw_data_dir.mkdir(exist_ok=True)
    
    def scrape_all(self, urls: List[str]) -> List[Dict[str, Any]]:
        """Scrapear todas las URLs"""
        
        # Crear registro de ejecución
        self.run = ScrapingRun(
            client_name=self.client_name,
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
                    
                    # Guardar datos crudos
                    self._save_raw_data(url, products)
                    
                    all_products.extend(products)
                    logger.info(f"✓ {len(products)} products from {url}")
                    
                except Exception as e:
                    error_msg = f"Error scraping {url}: {str(e)}"
                    logger.error(error_msg, exc_info=True)
                    errors.append(error_msg)
            
            # Actualizar registro
            self.run.status = 'success' if not errors else 'partial'
            self.run.products_found = len(all_products)
            self.run.completed_at = datetime.utcnow()
            
            if errors:
                self.run.errors = '\n'.join(errors)
            
        except Exception as e:
            logger.error(f"Critical error: {e}", exc_info=True)
            self.run.status = 'failed'
            self.run.errors = str(e)
            self.run.completed_at = datetime.utcnow()
        
        finally:
            self.session.commit()
            self.session.close()
        
        return all_products
    
    def _save_raw_data(self, url: str, products: List[Dict[str, Any]]):
        """Guardar datos crudos para data lake"""
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        filename = f"{self.client_name}_{timestamp}.json"
        filepath = self.raw_data_dir / filename
        
        data = {
            'url': url,
            'timestamp': timestamp,
            'parser_version': self.parser_version,
            'products': products,
            'metadata': {
                'client': self.client_name,
                'site': self.site_name,
                'run_id': self.run.id if self.run else None
            }
        }
        
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        
        logger.debug(f"Raw data saved: {filepath}")
    
    @abstractmethod
    def scrape_url(self, url: str) -> List[Dict[str, Any]]:
        """Scrapear una URL - implementar en subclases"""
        pass
    
    @abstractmethod
    def parse_product(self, element: Any) -> Optional[Dict[str, Any]]:
        """Parsear producto - implementar en subclases"""
        pass