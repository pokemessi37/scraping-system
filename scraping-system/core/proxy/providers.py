from abc import ABC, abstractmethod
from typing import Dict, List, Optional
import requests
import logging
from datetime import datetime, timedelta
from collections import defaultdict

logger = logging.getLogger(__name__)

class ProxyProvider(ABC):
    """Base class for proxy providers"""
    
    @abstractmethod
    def get_proxy(self, country: str = None, session_id: str = None) -> Dict[str, str]:
        """Get proxy from provider"""
        pass
    
    @abstractmethod
    def release_proxy(self, proxy: str):
        """Release proxy back to pool"""
        pass

class BrightDataProvider(ProxyProvider):
    """BrightData (Luminati) integration"""
    
    def __init__(self, username: str, password: str, zone: str = 'residential'):
        self.username = username
        self.password = password
        self.zone = zone
        self.host = 'brd.superproxy.io'
        self.port = 22225
    
    def get_proxy(self, country: str = None, session_id: str = None) -> Dict[str, str]:
        """
        BrightData format:
        username-zone-country-session
        """
        user_auth = f"{self.username}-zone-{self.zone}"
        
        if country:
            user_auth += f"-country-{country}"
        
        if session_id:
            user_auth += f"-session-{session_id}"
        
        proxy_url = f"http://{user_auth}:{self.password}@{self.host}:{self.port}"
        
        return {
            'http': proxy_url,
            'https': proxy_url
        }
    
    def release_proxy(self, proxy: str):
        pass  # BrightData manages sessions automatically

class OxylabsProvider(ProxyProvider):
    """Oxylabs integration"""
    
    def __init__(self, username: str, password: str):
        self.username = username
        self.password = password
        self.host = 'pr.oxylabs.io'
        self.port = 7777
    
    def get_proxy(self, country: str = None, session_id: str = None) -> Dict[str, str]:
        user_auth = f"customer-{self.username}"
        
        if country:
            user_auth += f"-cc-{country.lower()}"
        
        if session_id:
            user_auth += f"-sessid-{session_id}"
        
        proxy_url = f"http://{user_auth}:{self.password}@{self.host}:{self.port}"
        
        return {
            'http': proxy_url,
            'https': proxy_url
        }
    
    def release_proxy(self, proxy: str):
        pass

class SmartproxyProvider(ProxyProvider):
    """Smartproxy integration"""
    
    def __init__(self, username: str, password: str):
        self.username = username
        self.password = password
        self.host = 'gate.smartproxy.com'
        self.port = 7000
    
    def get_proxy(self, country: str = None, session_id: str = None) -> Dict[str, str]:
        user_auth = self.username
        
        if country:
            user_auth = f"user-{self.username}-country-{country.lower()}"
        
        if session_id:
            user_auth += f"-session-{session_id}"
        
        proxy_url = f"http://{user_auth}:{self.password}@{self.host}:{self.port}"
        
        return {
            'http': proxy_url,
            'https': proxy_url
        }
    
    def release_proxy(self, proxy: str):
        pass

class CustomProxyPool(ProxyProvider):
    """Custom proxy list with health monitoring"""
    
    def __init__(self, proxy_list: List[str]):
        self.proxy_list = proxy_list
        self.health = {proxy: {'failures': 0, 'last_check': None, 'healthy': True} 
                      for proxy in proxy_list}
        self.current_index = 0
    
    def get_proxy(self, country: str = None, session_id: str = None) -> Dict[str, str]:
        """Get next healthy proxy"""
        
        healthy_proxies = [p for p, h in self.health.items() if h['healthy']]
        
        if not healthy_proxies:
            # Reset all if none healthy
            for h in self.health.values():
                h['healthy'] = True
                h['failures'] = 0
            healthy_proxies = self.proxy_list
        
        proxy = healthy_proxies[self.current_index % len(healthy_proxies)]
        self.current_index += 1
        
        return {'http': proxy, 'https': proxy}
    
    def release_proxy(self, proxy: str):
        pass
    
    def mark_failure(self, proxy: str):
        """Mark proxy as failed"""
        if proxy in self.health:
            self.health[proxy]['failures'] += 1
            self.health[proxy]['last_check'] = datetime.now()
            
            if self.health[proxy]['failures'] >= 3:
                self.health[proxy]['healthy'] = False
                logger.warning(f"Proxy marked unhealthy: {proxy}")
    
    def check_health(self, proxy: str) -> bool:
        """Check if proxy is healthy"""
        try:
            response = requests.get(
                'https://api.ipify.org?format=json',
                proxies={'http': proxy, 'https': proxy},
                timeout=10
            )
            
            if response.status_code == 200:
                self.health[proxy]['healthy'] = True
                self.health[proxy]['failures'] = 0
                return True
        except:
            self.mark_failure(proxy)
        
        return False

class ProxyManager:
    """Advanced proxy manager with provider support"""
    
    def __init__(self, config: Dict):
        self.config = config
        self.provider = self._init_provider()
        self.sessions = {}  # domain -> session_id
        self.stats = defaultdict(lambda: {'requests': 0, 'failures': 0})
    
    def _init_provider(self) -> ProxyProvider:
        """Initialize proxy provider"""
        
        provider_type = self.config.get('provider', 'custom')
        
        if provider_type == 'brightdata':
            return BrightDataProvider(
                username=self.config['username'],
                password=self.config['password'],
                zone=self.config.get('zone', 'residential')
            )
        
        elif provider_type == 'oxylabs':
            return OxylabsProvider(
                username=self.config['username'],
                password=self.config['password']
            )
        
        elif provider_type == 'smartproxy':
            return SmartproxyProvider(
                username=self.config['username'],
                password=self.config['password']
            )
        
        else:  # custom
            return CustomProxyPool(self.config.get('proxy_list', []))
    
    def get_proxy(self, domain: str = None, country: str = None, 
                  sticky_session: bool = False) -> Dict[str, str]:
        """Get proxy with session management"""
        
        session_id = None
        
        # Sticky session for domain
        if sticky_session and domain:
            if domain not in self.sessions:
                self.sessions[domain] = f"session_{hash(domain)}"
            session_id = self.sessions[domain]
        
        proxy = self.provider.get_proxy(country=country, session_id=session_id)
        
        self.stats[str(proxy)]['requests'] += 1
        
        return proxy
    
    def mark_failure(self, proxy: Dict[str, str]):
        """Mark proxy as failed"""
        proxy_str = str(proxy)
        self.stats[proxy_str]['failures'] += 1
        
        if isinstance(self.provider, CustomProxyPool):
            self.provider.mark_failure(proxy['http'])
    
    def get_stats(self) -> Dict:
        """Get proxy usage statistics"""
        return dict(self.stats)