class ScraperFactory:
    """Factory para instanciar scrapers según configuración"""
    
    @staticmethod
    def create(target_config: Dict[str, Any], client_config: Dict[str, Any]):
        """Crear scraper según tipo"""
        
        site = target_config.get('site', 'unknown')
        
        # Preparar config completa
        scraper_config = {
            'site': site,
            'client_name': client_config['client']['name'],
            'max_products': target_config.get('max_products', 100),
            'filters': target_config.get('filters', {}),
            'anti_bot': client_config.get('scraping', {}).get('anti_bot', {}),
            'parser_version': target_config.get('parser_version', 'v1')
        }
        
        # Importar scrapers
        from scrapers.mercadolibre_advanced import MercadoLibreScraper
        from scrapers.selenium_scraper import SeleniumScraper
        
        scrapers = {
            'mercadolibre': MercadoLibreScraper,
            'selenium': SeleniumScraper,
            'custom': SeleniumScraper  # Default para custom
        }
        
        scraper_class = scrapers.get(site, MercadoLibreScraper)
        
        return scraper_class(scraper_config)
