import pytest
from bs4 import BeautifulSoup
from scrapers.advanced_scraper import FallbackParser

class TestFallbackParser:
    
    def test_css_selector_success(self):
        html = '<div><h2 class="title">Test Product</h2></div>'
        soup = BeautifulSoup(html, 'lxml')
        
        selectors = {
            'css': ['h2.title'],
        }
        
        parser = FallbackParser(soup, 'title')
        result = parser.parse(selectors)
        
        assert result == 'Test Product'
    
    def test_css_fallback_to_xpath(self):
        html = '<div><h2 id="product-title">Test Product</h2></div>'
        soup = BeautifulSoup(html, 'lxml')
        
        selectors = {
            'css': ['h2.nonexistent'],
            'xpath': ['//h2[@id="product-title"]'],
        }
        
        parser = FallbackParser(soup, 'title')
        result = parser.parse(selectors)
        
        assert result == 'Test Product'
    
    def test_regex_fallback(self):
        html = '<div>Price: $1,234.56</div>'
        soup = BeautifulSoup(html, 'lxml')
        
        selectors = {
            'css': ['span.price'],
            'regex': [r'\$\s*([\d,.]+)'],
        }
        
        parser = FallbackParser(soup, 'price')
        result = parser.parse(selectors)
        
        assert result == '1,234.56'
    
    def test_all_strategies_fail(self):
        html = '<div>Nothing here</div>'
        soup = BeautifulSoup(html, 'lxml')
        
        selectors = {
            'css': ['h2.title'],
            'xpath': ['//h2[@class="title"]'],
            'regex': [r'Title:\s*(.+)'],
        }
        
        parser = FallbackParser(soup, 'title')
        result = parser.parse(selectors)
        
        assert result is None