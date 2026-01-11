from fake_useragent import UserAgent
import random

class UserAgentManager:
    """Gestión de User Agents para rotación"""
    
    def __init__(self):
        self.ua = UserAgent()
        self.custom_agents = [
            'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:121.0) Gecko/20100101 Firefox/121.0',
            'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.1 Safari/605.1.15',
        ]
    
    def get_random(self) -> str:
        """Obtener User Agent aleatorio"""
        try:
            # 70% de probabilidad de usar fake-useragent
            if random.random() < 0.7:
                return self.ua.random
            else:
                return random.choice(self.custom_agents)
        except:
            return random.choice(self.custom_agents)
    
    def get_chrome(self) -> str:
        """Obtener User Agent de Chrome"""
        try:
            return self.ua.chrome
        except:
            return self.custom_agents[0]
    
    def get_firefox(self) -> str:
        """Obtener User Agent de Firefox"""
        try:
            return self.ua.firefox
        except:
            return self.custom_agents[3]