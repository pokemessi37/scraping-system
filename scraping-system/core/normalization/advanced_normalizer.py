import re
from typing import Dict, Any, Optional, List
from datetime import datetime
from decimal import Decimal
import hashlib
from fuzzywuzzy import fuzz
import logging

from price_parser import Price

logger = logging.getLogger(__name__)

class CurrencyConverter:
    """Convertidor de monedas"""
    
    # Tasas estáticas (en producción usar API)
    RATES = {
        'ARS': 1.0,
        'USD': 350.0,  # ARS por USD
        'EUR': 380.0,  # ARS por EUR
        'BRL': 70.0,   # ARS por BRL
    }
    
    @classmethod
    def convert(cls, amount: float, from_currency: str, to_currency: str = 'ARS') -> float:
        """Convertir entre monedas"""
        if from_currency == to_currency:
            return amount
        
        # Convertir a ARS primero, luego a target
        ars_amount = amount * cls.RATES.get(from_currency, 1.0)
        return ars_amount / cls.RATES.get(to_currency, 1.0)

class PriceNormalizer:
    """Normalizador de precios"""
    
    @staticmethod
    def normalize(price_text: str, currency: str = 'ARS') -> Optional[Dict[str, Any]]:
        """Normalizar precio de texto"""
        
        if not price_text:
            return None
        
        try:
            # Usar price-parser para extracción robusta
            parsed = Price.fromstring(price_text)
            
            if parsed.amount is None:
                return None
            
            amount = float(parsed.amount)
            detected_currency = parsed.currency or currency
            
            return {
                'amount': amount,
                'currency': detected_currency,
                'amount_ars': CurrencyConverter.convert(amount, detected_currency, 'ARS'),
                'formatted': f"{detected_currency} {amount:,.2f}"
            }
            
        except Exception as e:
            logger.debug(f"Price normalization failed: {e}")
            return None

class ProductNameNormalizer:
    """Normalizador de nombres de productos"""
    
    # Palabras a remover
    STOP_WORDS = {
        'nuevo', 'usado', 'original', 'importado', 'nacional',
        'oferta', 'promo', 'promocion', 'descuento',
        'envio', 'gratis', 'rapido'
    }
    
    # Abreviaciones comunes
    ABBREVIATIONS = {
        'nba': 'national basketball association',
        'usb': 'universal serial bus',
        'led': 'light emitting diode',
        'hdmi': 'high definition multimedia interface',
    }
    
    @classmethod
    def normalize(cls, name: str) -> str:
        """Normalizar nombre de producto"""
        
        if not name:
            return ''
        
        # Lowercase
        name = name.lower()
        
        # Remover caracteres especiales
        name = re.sub(r'[^\w\s-]', ' ', name)
        
        # Normalizar espacios
        name = ' '.join(name.split())
        
        # Remover stop words
        words = name.split()
        words = [w for w in words if w not in cls.STOP_WORDS]
        
        # Expandir abreviaciones
        words = [cls.ABBREVIATIONS.get(w, w) for w in words]
        
        return ' '.join(words)
    
    @classmethod
    def extract_brand(cls, name: str) -> Optional[str]:
        """Extraer marca del nombre"""
        
        # Lista de marcas conocidas (expandir según necesidad)
        KNOWN_BRANDS = [
            'nike', 'adidas', 'puma', 'reebok', 'new balance', 'asics',
            'samsung', 'apple', 'lg', 'sony', 'hp', 'dell', 'lenovo',
            'zara', 'h&m', 'gap', 'levis',
            'xiaomi', 'huawei', 'motorola', 'nokia'
        ]
        
        name_lower = name.lower()
        
        for brand in KNOWN_BRANDS:
            if brand in name_lower:
                return brand.title()
        
        # Primera palabra como fallback
        words = name.split()
        return words[0].title() if words else None
    
    @classmethod
    def extract_model(cls, name: str) -> Optional[str]:
        """Extraer modelo/SKU del nombre"""
        
        # Patrones comunes de modelos
        patterns = [
            r'[A-Z]{2,}\d{2,}',  # ABC123
            r'\d{3,}[A-Z]{1,3}',  # 123ABC
            r'[A-Z]\d{4}',        # A1234
        ]
        
        for pattern in patterns:
            match = re.search(pattern, name.upper())
            if match:
                return match.group(0)
        
        return None

class DataNormalizer:
    """Normalizador completo de datos"""
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.currency = config.get('currency', 'ARS')
        self.price_precision = config.get('price_precision', 2)
        self.fuzzy_threshold = config.get('fuzzy_threshold', 85)
    
    def normalize_product(self, product: Dict[str, Any]) -> Dict[str, Any]:
        """Normalizar producto completo"""
        
        normalized = product.copy()
        
        # Normalizar nombre
        if 'name' in product:
            normalized['name_normalized'] = ProductNameNormalizer.normalize(product['name'])
            
            # Extraer brand si no existe
            if not normalized.get('brand'):
                normalized['brand'] = ProductNameNormalizer.extract_brand(product['name'])
            
            # Extraer modelo
            normalized['model'] = ProductNameNormalizer.extract_model(product['name'])
        
        # Normalizar precio
        if 'price' in product:
            price_data = PriceNormalizer.normalize(
                str(product['price']),
                product.get('currency', self.currency)
            )
            
            if price_data:
                normalized['price_normalized'] = round(price_data['amount'], self.price_precision)
                normalized['currency_normalized'] = price_data['currency']
                normalized['price_ars'] = round(price_data['amount_ars'], self.price_precision)
        
        # Normalizar fecha
        if 'scraped_at' in product:
            normalized['scraped_at_normalized'] = self._normalize_date(product['scraped_at'])
        
        # Generar hash único
        normalized['product_hash'] = self._generate_hash(normalized)
        
        # Generar SKU si no existe
        if not normalized.get('sku'):
            normalized['sku'] = self._generate_sku(normalized)
        
        return normalized
    
    def _normalize_date(self, date_str: str) -> str:
        """Normalizar fecha a formato ISO"""
        try:
            if isinstance(date_str, datetime):
                return date_str.isoformat()
            
            # Intentar parsear
            from dateutil import parser
            dt = parser.parse(date_str)
            return dt.isoformat()
        except:
            return datetime.utcnow().isoformat()
    
    def _generate_hash(self, product: Dict[str, Any]) -> str:
        """Generar hash único para deduplicación"""
        
        # Usar external_id si existe
        if product.get('external_id'):
            hash_str = f"{product['source']}_{product['external_id']}"
        else:
            # Usar combinación de campos normalizados
            hash_str = f"{product.get('source', '')}_{product.get('name_normalized', '')}_{product.get('brand', '')}"
        
        return hashlib.sha256(hash_str.encode()).hexdigest()
    
    def _generate_sku(self, product: Dict[str, Any]) -> str:
        """Generar SKU artificial"""
        
        # Formato: BRAND-MODEL-HASH[8]
        brand = (product.get('brand') or 'UNKNOWN')[:4].upper()
        model = (product.get('model') or product.get('external_id') or '')[:10].upper()
        hash_suffix = product['product_hash'][:8].upper()
        
        return f"{brand}-{model}-{hash_suffix}" if model else f"{brand}-{hash_suffix}"
    
    def find_duplicates(self, products: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Encontrar y remover duplicados"""
        
        seen_hashes = set()
        unique_products = []
        
        for product in products:
            product_hash = product.get('product_hash')
            
            if product_hash and product_hash not in seen_hashes:
                seen_hashes.add(product_hash)
                unique_products.append(product)
        
        removed = len(products) - len(unique_products)
        if removed > 0:
            logger.info(f"Removed {removed} duplicates")
        
        return unique_products
    
    def match_products_across_sources(self, products: List[Dict[str, Any]]) -> List[List[Dict[str, Any]]]:
        """Agrupar productos iguales de diferentes fuentes (fuzzy matching)"""
        
        groups = []
        processed = set()
        
        for i, product1 in enumerate(products):
            if i in processed:
                continue
            
            group = [product1]
            processed.add(i)
            
            name1 = product1.get('name_normalized', '')
            brand1 = product1.get('brand', '')
            
            # Comparar con resto
            for j, product2 in enumerate(products[i+1:], start=i+1):
                if j in processed:
                    continue
                
                name2 = product2.get('name_normalized', '')
                brand2 = product2.get('brand', '')
                
                # Mismo brand
                if brand1 and brand2 and brand1.lower() != brand2.lower():
                    continue
                
                # Fuzzy match en nombres
                similarity = fuzz.ratio(name1, name2)
                
                if similarity >= self.fuzzy_threshold:
                    group.append(product2)
                    processed.add(j)
            
            if len(group) > 1:
                groups.append(group)
                logger.info(f"Matched {len(group)} products: {product1.get('name', '')[:50]}")
        
        return groups