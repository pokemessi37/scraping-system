from selenium.webdriver.chrome.options import Options
from selenium_stealth import stealth
import undetected_chromedriver as uc
import random

class StealthBrowser:
    """Ultra-stealth browser configuration"""
    
    def __init__(self, config: Dict = None):
        self.config = config or {}
        self.driver = None
    
    def create_driver(self):
        """Create stealth driver"""
        
        options = uc.ChromeOptions()
        
        # Headless
        if self.config.get('headless', True):
            options.add_argument('--headless=new')
        
        # Random viewport
        viewports = [
            (1920, 1080), (1366, 768), (1440, 900), (1536, 864), (1280, 720)
        ]
        width, height = random.choice(viewports)
        options.add_argument(f'--window-size={width},{height}')
        
        # Anti-detection
        options.add_argument('--no-sandbox')
        options.add_argument('--disable-dev-shm-usage')
        options.add_argument('--disable-blink-features=AutomationControlled')
        options.add_experimental_option("excludeSwitches", ["enable-automation"])
        options.add_experimental_option('useAutomationExtension', False)
        
        # Random user agent
        from fake_useragent import UserAgent
        ua = UserAgent()
        options.add_argument(f'user-agent={ua.random}')
        
        # Create driver
        driver = uc.Chrome(options=options)
        
        # Apply stealth.js
        stealth(driver,
            languages=["en-US", "en"],
            vendor="Google Inc.",
            platform="Win32",
            webgl_vendor="Intel Inc.",
            renderer="Intel Iris OpenGL Engine",
            fix_hairline=True,
        )
        
        # Override properties
        driver.execute_cdp_cmd('Page.addScriptToEvaluateOnNewDocument', {
            'source': '''
                // Override navigator.webdriver
                Object.defineProperty(navigator, 'webdriver', {
                    get: () => undefined
                });
                
                // Override navigator.plugins
                Object.defineProperty(navigator, 'plugins', {
                    get: () => [1, 2, 3, 4, 5]
                });
                
                // Override navigator.languages
                Object.defineProperty(navigator, 'languages', {
                    get: () => ['en-US', 'en']
                });
                
                // Chrome runtime
                window.chrome = {
                    runtime: {}
                };
                
                // Permissions
                const originalQuery = window.navigator.permissions.query;
                window.navigator.permissions.query = (parameters) => (
                    parameters.name === 'notifications' ?
                        Promise.resolve({ state: Notification.permission }) :
                        originalQuery(parameters)
                );
            '''
        })
        
        # Random mouse movements
        if self.config.get('simulate_human', True):
            self._simulate_human_behavior(driver)
        
        self.driver = driver
        return driver
    
    def _simulate_human_behavior(self, driver):
        """Simulate human-like behavior"""
        
        # Random sleep before first action
        time.sleep(random.uniform(0.5, 2.0))
        
        # Could add mouse movements, scrolling, etc.
    
    def __del__(self):
        if self.driver:
            self.driver.quit()