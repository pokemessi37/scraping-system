from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.chrome.options import Options
import undetected_chromedriver as uc

class SeleniumScraper(BaseScraper):
    """Scraper para sitios que requieren JavaScript"""
    
    def __init__(self, config: Dict[str, Any]):
        super().__init__(config)
        self.driver = None
        self.headless = config.get('headless', True)
    
    def _init_driver(self):
        """Inicializar driver con anti-detección"""
        
        options = uc.ChromeOptions()
        
        if self.headless:
            options.add_argument('--headless=new')
        
        options.add_argument('--no-sandbox')
        options.add_argument('--disable-dev-shm-usage')
        options.add_argument('--disable-blink-features=AutomationControlled')
        options.add_argument(f'user-agent={self.request_handler.ua_manager.get_chrome()}')
        
        # Deshabilitar webdriver flag
        options.add_experimental_option("excludeSwitches", ["enable-automation"])
        options.add_experimental_option('useAutomationExtension', False)
        
        self.driver = uc.Chrome(options=options)
        
        # Eliminar navigator.webdriver
        self.driver.execute_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined})")
    
    def scrape_url(self, url: str) -> List[Dict[str, Any]]:
        """Scrape con Selenium"""
        
        if not self.driver:
            self._init_driver()
        
        products = []
        
        try:
            logger.info(f"Loading page with Selenium: {url}")
            self.driver.get(url)
            
            # Esperar a que cargue el contenido
            wait = WebDriverWait(self.driver, 10)
            wait.until(EC.presence_of_element_located((By.CLASS_NAME, "product-item")))
            
            # Scroll para cargar lazy content
            self._scroll_page()
            
            # Extraer HTML y parsear con BeautifulSoup
            soup = BeautifulSoup(self.driver.page_source, 'html.parser')
            
            # Parsear productos
            items = soup.select('.product-item')
            
            for item in items:
                product = self.parse_product(item)
                if product:
                    products.append(product)
            
        except Exception as e:
            logger.error(f"Selenium scraping error: {e}")
        
        return products
    
    def _scroll_page(self):
        """Scroll para cargar contenido lazy"""
        
        last_height = self.driver.execute_script("return document.body.scrollHeight")
        
        while True:
            # Scroll down
            self.driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
            
            # Wait to load
            time.sleep(2)
            
            # Calculate new height
            new_height = self.driver.execute_script("return document.body.scrollHeight")
            
            if new_height == last_height:
                break
            
            last_height = new_height
    
    def parse_product(self, element: Any) -> Optional[Dict[str, Any]]:
        """Implementar según sitio específico"""
        # Placeholder - implementar según estructura del sitio
        pass
    
    def __del__(self):
        """Cerrar driver al destruir objeto"""
        if self.driver:
            self.driver.quit()