import time
import random
import hashlib
import pickle
import logging
from pathlib import Path
from typing import Optional, Dict, Any, List
from datetime import datetime, timedelta
from collections import defaultdict

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
from fake_useragent import UserAgent
from tenacity import retry, stop_after_attempt, wait_exponential
import cloudscraper

from config.settings import Settings

logger = logging.getLogger(__name__)

class RateLimiter:
    """Rate limiter por dominio"""
    
    def __init__(self):
        self.requests = defaultdict(list)
        self.limits = {}  # dominio -> requests por minuto
    
    def set_limit(self, domain: str, limit: int):
        """Configurar límite para un dominio"""
        self.limits[domain] = limit
    
    def wait_if_needed(self, domain: str):
        """Esperar si se excede el rate limit"""
        limit = self.limits.get(domain, Settings.scraping.default_rate_limit)
        now = time.time()
        
        # Limpiar requests antiguos
        cutoff = now - 60
        self.requests[domain] = [t for t in self.requests[domain] if t > cutoff]
        
        # Verificar límite
        if len(self.requests[domain]) >= limit:
            wait_time = 60 - (now - self.requests[domain][0])
            if wait_time > 0:
                logger.debug(f"Rate limit reached for {domain}, waiting {wait_time:.2f}s")
                time.sleep(wait_time)
        
        self.requests[domain].append(now)

class ProxyRotator:
    """Rotador de proxies avanzado"""
    
    def __init__(self, config: 'ProxyConfig'):
        self.config = config
        self.proxies = self._load_proxies()
        self.current_index = 0
        self.failed_proxies = set()
        self.proxy_stats = defaultdict(lambda: {'uses': 0, 'failures': 0, 'last_used': None})
    
    def _load_proxies(self) -> List[str]:
        """Cargar lista de proxies"""
        if not self.config.enabled:
            return []
        
        if self.config.provider == 'custom':
            return [p.strip() for p in self.config.proxy_list if p.strip()]
        
        # Aquí se pueden agregar integraciones con providers comerciales
        # elif self.config.provider == 'luminati':
        #     return self._load_luminati_proxies()
        
        return []
    
    def get_next(self) -> Optional[Dict[str, str]]:
        """Obtener siguiente proxy disponible"""
        if not self.proxies:
            return None
        
        # Filtrar proxies fallidos y con muchos usos
        available = [
            p for p in self.proxies 
            if p not in self.failed_proxies 
            and self.proxy_stats[p]['uses'] < self.config.max_uses_per_proxy
        ]
        
        if not available:
            # Reset si todos fallaron
            logger.warning("All proxies exhausted, resetting...")
            self.failed_proxies.clear()
            for stats in self.proxy_stats.values():
                stats['uses'] = 0
            available = self.proxies
        
        # Seleccionar proxy con menos usos
        proxy = min(available, key=lambda p: self.proxy_stats[p]['uses'])
        
        self.proxy_stats[proxy]['uses'] += 1
        self.proxy_stats[proxy]['last_used'] = datetime.now()
        
        return {
            'http': proxy,
            'https': proxy
        }
    
    def mark_failed(self, proxy: str):
        """Marcar proxy como fallido"""
        self.failed_proxies.add(proxy)
        self.proxy_stats[proxy]['failures'] += 1
        logger.warning(f"Proxy marked as failed: {proxy}")
    
    def mark_success(self, proxy: str):
        """Marcar proxy como exitoso"""
        if proxy in self.failed_proxies:
            self.failed_proxies.remove(proxy)

class UserAgentRotator:
    """Rotador de User-Agents avanzado"""
    
    def __init__(self):
        self.ua = UserAgent()
        self.used_agents = []
        self.max_history = 50
        
        # User agents reales de browsers populares
        self.premium_agents = [
            # Chrome Windows
            'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.0.0 Safari/537.36',
            # Chrome Mac
            'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            # Firefox Windows
            'Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:121.0) Gecko/20100101 Firefox/121.0',
            # Firefox Mac
            'Mozilla/5.0 (Macintosh; Intel Mac OS X 10.15; rv:121.0) Gecko/20100101 Firefox/121.0',
            # Safari Mac
            'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.1 Safari/605.1.15',
            # Edge
            'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36 Edg/120.0.0.0',
        ]
    
    def get_random(self) -> str:
        """Obtener User-Agent aleatorio"""
        # 50% premium, 50% fake-useragent
        if random.random() < 0.5 and self.premium_agents:
            agent = random.choice(self.premium_agents)
        else:
            try:
                agent = self.ua.random
            except:
                agent = self.premium_agents[0]
        
        # Evitar repetir el mismo agente consecutivamente
        while agent in self.used_agents[-5:]:
            agent = random.choice(self.premium_agents)
        
        self.used_agents.append(agent)
        if len(self.used_agents) > self.max_history:
            self.used_agents.pop(0)
        
        return agent

class AdvancedRequestHandler:
    """Handler de requests anti-bot industrial"""
    
    def __init__(self, config: Dict[str, Any], mode: str = 'normal'):
        """
        mode: 'slow', 'normal', 'aggressive'
        """
        self.config = config
        self.mode = mode
        
        # Components
        self.ua_rotator = UserAgentRotator()
        self.proxy_rotator = ProxyRotator(Settings.proxy) if Settings.proxy.enabled else None
        self.rate_limiter = RateLimiter()
        
        # Sessions
        self.session = self._create_session()
        self.cloudscraper_session = cloudscraper.create_scraper()
        
        # Cache
        self.cache_dir = Settings.CACHE_DIR / 'responses'
        self.cache_dir.mkdir(exist_ok=True)
        
        # Throttling
        self.last_request_time = defaultdict(float)
        self.min_delay, self.max_delay = self._get_delays()
        
        # Stats
        self.stats = {
            'total_requests': 0,
            'cached_hits': 0,
            'failures': 0,
            'retries': 0,
            'blocked': 0
        }
    
    def _get_delays(self) -> tuple:
        """Obtener delays según modo"""
        delays = {
            'slow': (Settings.scraping.slow_mode_delay, Settings.scraping.slow_mode_delay + 3),
            'normal': (2, 5),
            'aggressive': (Settings.scraping.aggressive_mode_delay, Settings.scraping.aggressive_mode_delay + 1)
        }
        return delays.get(self.mode, (2, 5))
    
    def _create_session(self) -> requests.Session:
        """Crear sesión con retry strategy"""
        session = requests.Session()
        
        retry_strategy = Retry(
            total=Settings.scraping.max_retries,
            backoff_factor=Settings.scraping.retry_delay,
            status_forcelist=[429, 500, 502, 503, 504],
            allowed_methods=["HEAD", "GET", "OPTIONS", "POST"]
        )
        
        adapter = HTTPAdapter(
            max_retries=retry_strategy,
            pool_connections=Settings.scraping.concurrent_scrapers * 2,
            pool_maxsize=Settings.scraping.concurrent_scrapers * 4
        )
        
        session.mount("http://", adapter)
        session.mount("https://", adapter)
        
        return session
    
    def _get_domain(self, url: str) -> str:
        """Extraer dominio de URL"""
        from urllib.parse import urlparse
        return urlparse(url).netloc
    
    def _get_cache_key(self, url: str, params: dict = None) -> str:
        """Generar clave de cache"""
        cache_str = f"{url}_{sorted(params.items()) if params else ''}"
        return hashlib.md5(cache_str.encode()).hexdigest()
    
    def _get_from_cache(self, cache_key: str) -> Optional[requests.Response]:
        """Obtener desde cache"""
        if not Settings.scraping.cache_enabled:
            return None
        
        cache_file = self.cache_dir / f"{cache_key}.pkl"
        
        if cache_file.exists():
            cache_age = time.time() - cache_file.stat().st_mtime
            
            if cache_age < Settings.scraping.cache_ttl:
                try:
                    with open(cache_file, 'rb') as f:
                        self.stats['cached_hits'] += 1
                        logger.debug(f"Cache HIT: {cache_key}")
                        return pickle.load(f)
                except Exception as e:
                    logger.warning(f"Cache read error: {e}")
        
        return None
    
    def _save_to_cache(self, cache_key: str, response: requests.Response):
        """Guardar en cache"""
        if not Settings.scraping.cache_enabled:
            return
        
        cache_file = self.cache_dir / f"{cache_key}.pkl"
        
        try:
            with open(cache_file, 'wb') as f:
                pickle.dump(response, f)
        except Exception as e:
            logger.warning(f"Cache write error: {e}")
    
    def _apply_throttle(self, domain: str):
        """Aplicar throttling"""
        # Rate limiting
        self.rate_limiter.wait_if_needed(domain)
        
        # Random delay
        elapsed = time.time() - self.last_request_time[domain]
        delay = random.uniform(self.min_delay, self.max_delay)
        
        if elapsed < delay:
            sleep_time = delay - elapsed
            logger.debug(f"Throttling {domain}: {sleep_time:.2f}s")
            time.sleep(sleep_time)
        
        self.last_request_time[domain] = time.time()
    
    def _build_headers(self, custom_headers: dict = None) -> dict:
        """Construir headers dinámicos"""
        headers = {
            'User-Agent': self.ua_rotator.get_random(),
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8',
            'Accept-Language': 'es-ES,es;q=0.9,en;q=0.8',
            'Accept-Encoding': 'gzip, deflate, br',
            'DNT': '1',
            'Connection': 'keep-alive',
            'Upgrade-Insecure-Requests': '1',
            'Sec-Fetch-Dest': 'document',
            'Sec-Fetch-Mode': 'navigate',
            'Sec-Fetch-Site': 'none',
            'Sec-Fetch-User': '?1',
            'Cache-Control': 'max-age=0',
            'sec-ch-ua': '"Not_A Brand";v="8", "Chromium";v="120", "Google Chrome";v="120"',
            'sec-ch-ua-mobile': '?0',
            'sec-ch-ua-platform': '"Windows"'
        }
        
        if custom_headers:
            headers.update(custom_headers)
        
        return headers
    
    def _is_blocked(self, response: requests.Response) -> bool:
        """Detectar si fuimos bloqueados"""
        
        # Status codes
        if response.status_code in [403, 429, 503]:
            return True
        
        # Palabras clave
        block_keywords = [
            'captcha',
            'recaptcha',
            'bot detection',
            'access denied',
            'blocked',
            'too many requests',
            'rate limit',
            'cloudflare',
            'security check',
            'unusual activity',
            'verify you are human'
        ]
        
        content_lower = response.text.lower()
        
        for keyword in block_keywords:
            if keyword in content_lower:
                logger.warning(f"Block detected: {keyword} in response")
                self.stats['blocked'] += 1
                return True
        
        # Respuesta vacía o muy pequeña
        if len(response.content) < 100:
            logger.warning("Suspicious response: content too small")
            return True
        
        return False
    
    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=2, min=4, max=30)
    )
    def get(self, url: str, params: dict = None, headers: dict = None, 
            use_cache: bool = True, use_cloudscraper: bool = False) -> requests.Response:
        """GET request con anti-bot completo"""
        
        domain = self._get_domain(url)
        
        # Cache
        if use_cache:
            cache_key = self._get_cache_key(url, params)
            cached = self._get_from_cache(cache_key)
            if cached:
                return cached
        
        # Throttling
        self._apply_throttle(domain)
        
        # Headers
        request_headers = self._build_headers(headers)
        
        # Proxy
        proxies = None
        current_proxy = None
        if self.proxy_rotator:
            proxies = self.proxy_rotator.get_next()
            current_proxy = proxies['http'] if proxies else None
        
        try:
            logger.info(f"GET: {url}")
            self.stats['total_requests'] += 1
            
            # Seleccionar session
            session = self.cloudscraper_session if use_cloudscraper else self.session
            
            response = session.get(
                url,
                params=params,
                headers=request_headers,
                proxies=proxies,
                timeout=Settings.scraping.request_timeout,
                allow_redirects=True
            )
            
            # Detectar bloqueo
            if self._is_blocked(response):
                if current_proxy and self.proxy_rotator:
                    self.proxy_rotator.mark_failed(current_proxy)
                raise requests.RequestException("Blocked by anti-bot")
            
            response.raise_for_status()
            
            # Success
            if current_proxy and self.proxy_rotator:
                self.proxy_rotator.mark_success(current_proxy)
            
            # Cache
            if use_cache:
                self._save_to_cache(cache_key, response)
            
            return response
            
        except requests.RequestException as e:
            self.stats['failures'] += 1
            if current_proxy and self.proxy_rotator:
                self.proxy_rotator.mark_failed(current_proxy)
            logger.error(f"Request failed: {e}")
            raise
    
    def post(self, url: str, data: dict = None, json: dict = None, 
             headers: dict = None) -> requests.Response:
        """POST request"""
        
        domain = self._get_domain(url)
        self._apply_throttle(domain)
        
        request_headers = self._build_headers(headers)
        proxies = self.proxy_rotator.get_next() if self.proxy_rotator else None
        
        try:
            response = self.session.post(
                url,
                data=data,
                json=json,
                headers=request_headers,
                proxies=proxies,
                timeout=Settings.scraping.request_timeout
            )
            
            response.raise_for_status()
            return response
            
        except requests.RequestException as e:
            logger.error(f"POST request failed: {e}")
            raise
    
    def get_stats(self) -> dict:
        """Obtener estadísticas"""
        return self.stats.copy()