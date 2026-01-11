import pytest
from core.normalization.advanced_normalizer import (
    ProductNameNormalizer,
    PriceNormalizer,
    DataNormalizer
)

class TestProductNameNormalizer:
    
    def test_normalize_basic(self):
        name = "ZAPATILLAS NIKE AIR MAX  2024!!"
        result = ProductNameNormalizer.normalize(name)
        assert result == "zapatillas nike air max 2024"
    
    def test_extract_brand(self):
        name = "Zapatillas Nike Air Max Running"
        brand = ProductNameNormalizer.extract_brand(name)
        assert brand == "Nike"
    
    def test_extract_model(self):
        name = "Samsung Galaxy S23 Ultra 256GB"
        model = ProductNameNormalizer.extract_model(name)
        assert model in name.upper()

class TestPriceNormalizer:
    
    def test_parse_price_ars(self):
        result = PriceNormalizer.normalize("$45.999,99", "ARS")
        assert result['amount'] == 45999.99
        assert result['currency'] == "ARS"
    
    def test_parse_price_usd(self):
        result = PriceNormalizer.normalize("USD 1,234.56", "USD")
        assert result['amount'] == 1234.56

class TestDataNormalizer:
    
    def test_normalize_product(self):
        normalizer = DataNormalizer({'currency': 'ARS'})
        
        product = {
            'name': 'Nike Air Max 2024',
            'price': 45999.99,
            'source': 'mercadolibre'
        }
        
        result = normalizer.normalize_product(product)
        
        assert 'name_normalized' in result
        assert 'product_hash' in result
        assert 'brand' in result
    
    def test_find_duplicates(self):
        normalizer = DataNormalizer({})
        
        products = [
            {'product_hash': 'hash1', 'name': 'Product A'},
            {'product_hash': 'hash1', 'name': 'Product A duplicate'},
            {'product_hash': 'hash2', 'name': 'Product B'},
        ]
        
        unique = normalizer.find_duplicates(products)
        
        assert len(unique) == 2