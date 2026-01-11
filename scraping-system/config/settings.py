import os
import yaml
from pathlib import Path
from typing import Dict, Any, Optional
from dotenv import load_dotenv
from dataclasses import dataclass, field

load_dotenv()

@dataclass
class DatabaseConfig:
    """Configuración de base de datos"""
    host: str = os.getenv('DB_HOST', 'localhost')
    port: int = int(os.getenv('DB_PORT', 5432))
    name: str = os.getenv('DB_NAME', 'scraping_db')
    user: str = os.getenv('DB_USER', 'postgres')
    password: str = os.getenv('DB_PASSWORD', '')
    pool_size: int = int(os.getenv('DB_POOL_SIZE', 10))
    max_overflow: int = int(os.getenv('DB_MAX_OVERFLOW', 20))
    
    @property
    def url(self) -> str:
        return f"postgresql://{self.user}:{self.password}@{self.host}:{self.port}/{self.name}"

@dataclass
class RedisConfig:
    """Configuración de Redis"""
    host: str = os.getenv('REDIS_HOST', 'localhost')
    port: int = int(os.getenv('REDIS_PORT', 6379))
    db: int = int(os.getenv('REDIS_DB', 0))
    password: Optional[str] = os.getenv('REDIS_PASSWORD')
    
    @property
    def url(self) -> str:
        auth = f":{self.password}@" if self.password else ""
        return f"redis://{auth}{self.host}:{self.port}/{self.db}"

@dataclass
class ScrapingConfig:
    """Configuración de scraping"""
    request_timeout: int = int(os.getenv('REQUEST_TIMEOUT', 30))
    max_retries: int = int(os.getenv('MAX_RETRIES', 3))
    retry_delay: int = int(os.getenv('RETRY_DELAY', 2))
    concurrent_scrapers: int = int(os.getenv('CONCURRENT_SCRAPERS', 5))
    
    # Anti-Bot
    use_proxies: bool = os.getenv('USE_PROXIES', 'false').lower() == 'true'
    rotate_user_agent: bool = os.getenv('ROTATE_USER_AGENT', 'true').lower() == 'true'
    use_selenium_stealth: bool = os.getenv('USE_SELENIUM_STEALTH', 'true').lower() == 'true'
    
    # Cache
    cache_enabled: bool = os.getenv('CACHE_ENABLED', 'true').lower() == 'true'
    cache_ttl: int = int(os.getenv('CACHE_TTL', 3600))
    
    # Rate Limiting
    default_rate_limit: int = int(os.getenv('DEFAULT_RATE_LIMIT', 10))  # requests per minute
    slow_mode_delay: int = int(os.getenv('SLOW_MODE_DELAY', 5))
    aggressive_mode_delay: int = int(os.getenv('AGGRESSIVE_MODE_DELAY', 1))

@dataclass
class ProxyConfig:
    """Configuración de proxies"""
    enabled: bool = os.getenv('PROXY_ENABLED', 'false').lower() == 'true'
    provider: str = os.getenv('PROXY_PROVIDER', 'custom')  # custom, luminati, oxylabs
    
    # Custom proxies
    proxy_list: list = field(default_factory=lambda: 
        os.getenv('PROXY_LIST', '').split(',') if os.getenv('PROXY_LIST') else []
    )
    
    # Provider credentials
    api_key: Optional[str] = os.getenv('PROXY_API_KEY')
    username: Optional[str] = os.getenv('PROXY_USERNAME')
    password: Optional[str] = os.getenv('PROXY_PASSWORD')
    
    # Rotation
    rotate_on_failure: bool = True
    max_uses_per_proxy: int = int(os.getenv('MAX_USES_PER_PROXY', 100))

class Settings:
    """Configuración global del sistema"""
    
    # Paths
    BASE_DIR = Path(__file__).parent.parent
    CONFIG_DIR = BASE_DIR / 'config'
    DATA_DIR = BASE_DIR / 'data'
    LOGS_DIR = BASE_DIR / 'logs'
    OUTPUTS_DIR = BASE_DIR / 'outputs'
    CACHE_DIR = BASE_DIR / 'cache'
    RAW_DATA_DIR = DATA_DIR / 'raw'
    NORMALIZED_DATA_DIR = DATA_DIR / 'normalized'
    PROCESSED_DATA_DIR = DATA_DIR / 'processed'
    
    # Configs
    database = DatabaseConfig()
    redis = RedisConfig()
    scraping = ScrapingConfig()
    proxy = ProxyConfig()
    
    # Email
    EMAIL_USER = os.getenv('EMAIL_USER')
    EMAIL_PASSWORD = os.getenv('EMAIL_PASSWORD')
    SENDGRID_API_KEY = os.getenv('SENDGRID_API_KEY')
    
    # Google
    GOOGLE_CREDENTIALS_PATH = os.getenv('GOOGLE_CREDENTIALS_PATH')
    
    # Monitoring
    SENTRY_DSN = os.getenv('SENTRY_DSN')
    LOG_LEVEL = os.getenv('LOG_LEVEL', 'INFO')
    ENABLE_METRICS = os.getenv('ENABLE_METRICS', 'false').lower() == 'true'
    
    # Celery
    CELERY_BROKER_URL = redis.url
    CELERY_RESULT_BACKEND = redis.url
    
    @classmethod
    def create_directories(cls):
        """Crear estructura de directorios"""
        dirs = [
            cls.DATA_DIR, cls.LOGS_DIR, cls.OUTPUTS_DIR, cls.CACHE_DIR,
            cls.RAW_DATA_DIR, cls.NORMALIZED_DATA_DIR, cls.PROCESSED_DATA_DIR,
            cls.CONFIG_DIR / 'clients', cls.CONFIG_DIR / 'parsers'
        ]
        for directory in dirs:
            directory.mkdir(parents=True, exist_ok=True)
    
    @classmethod
    def load_client_config(cls, client_name: str) -> Dict[str, Any]:
        """Cargar configuración YAML del cliente"""
        config_file = cls.CONFIG_DIR / 'clients' / f'{client_name}.yaml'
        
        if not config_file.exists():
            raise FileNotFoundError(f"Client config not found: {config_file}")
        
        with open(config_file, 'r', encoding='utf-8') as f:
            config = yaml.safe_load(f)
        
        # Validar configuración
        cls._validate_client_config(config)
        
        return config
    
    @classmethod
    def _validate_client_config(cls, config: Dict[str, Any]):
        """Validar configuración del cliente"""
        required_keys = ['client', 'scraping', 'storage']
        
        for key in required_keys:
            if key not in config:
                raise ValueError(f"Missing required key in config: {key}")
        
        if not config['client'].get('name'):
            raise ValueError("Client name is required")
        
        if not config['scraping'].get('targets'):
            raise ValueError("At least one scraping target is required")

Settings.create_directories()