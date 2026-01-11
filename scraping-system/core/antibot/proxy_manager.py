import requests
from typing import Optional, List
import logging
from tenacity import retry, stop_after_attempt, wait_exponential

logger = logging.getLogger(__name__)

class ProxyManager:
    """Gestión de proxies con rotación y validación"""
    
    def __init__(self, proxy_list: List[str] = None):
        self.proxy_list = proxy_list or Settings.PROXY_LIST
        self.current_index = 0
        self.failed_proxies = set()
    
    def get_next(self) -> Optional[dict]:
        """Obtener siguiente proxy disponible"""
        if not self.proxy_list:
            return None
        
        available_proxies = [p for p in self.proxy_list if p not in self.failed_proxies]
        
        if not available_proxies:
            # Reset failed proxies si todos fallaron
            self.failed_proxies.clear()
            available_proxies = self.proxy_list
        
        proxy = available_proxies[self.current_index % len(available_proxies)]
        self.current_index += 1
        
        return {
            'http': proxy,
            'https': proxy
        }
    
    def mark_failed(self, proxy: str):
        """Marcar proxy como fallido"""
        self.failed_proxies.add(proxy)
        logger.warning(f"Proxy marcado como fallido: {proxy}")
    
    @retry(stop=stop_after_attempt(3), wait=wait_exponential(min=1, max=10))
    def validate_proxy(self, proxy: dict) -> bool:
        """Validar que un proxy funciona"""
        try:
            response = requests.get(
                'https://api.ipify.org?format=json',
                proxies=proxy,
                timeout=10
            )
            return response.status_code == 200
        except:
            return False