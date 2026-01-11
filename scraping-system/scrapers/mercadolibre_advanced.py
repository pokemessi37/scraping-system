import re
from urllib.parse import urljoin, parse_qs, urlparse
from typing import List, Dict, Any, Optional

class MercadoLibreAdvancedScraper(AdvancedScraper):
    """Scraper industrial para MercadoLibre con fallbacks"""
    
    def __init__(self, config: Dict[str, Any]):
        super().__init__(config)
        self.base_url = "https://www.mercadolibre.com.ar"
        self.max_products = config.get('max_products', 100)
        self.filters = config.get('filters', {})
        
        # Cargar selectores versionados
        self.selectors = self._load_selectors()
    
    def _load_selectors(self) -> Dict[str, Any]:
        """Cargar selectores con override del cliente"""
        
        # Selectores base
        selectors = self.parser_manager.get_selectors(self.parser_version)
        
        # Override con config del cliente
        client_selectors = self.config.get('selector_overrides', {})
        if client_selectors:
            selectors.update(client_selectors)
        
        # Selectores por defecto si no hay guardados
        if not selectors:
            selectors = self._default_selectors()
        
        return selectors
    
    def _default_selectors(self) -> Dict[str, Any]:
        """Selectores por defecto para MercadoLibre"""
        return {
            'product_list': {
                'css': [
                    'li.ui-search-layout__item',
                    'div.ui-search-result',
                    'div.andes-card.ui-search-result'
                ]
            },
            'title': {
                'css': [
                    'h2.ui-search-item__title',
                    'a.ui-search-link h2',
                    'h2.ui-search-item__group__element'
                ],
                'xpath': [
                    '//h2[contains(@class, "ui-search-item__title")]',
                ],
                'heuristics': {
                    'keywords': ['producto', 'artículo']
                }
            },
            'price': {
                'css': [
                    'span.andes-money-amount__fraction',
                    'span.price-tag-fraction',
                    'div.ui-search-price__second-line span.andes-money-amount__fraction'
                ],
                'xpath': [
                    '//span[contains(@class, "andes-money-amount__fraction")]',
                ],
                'regex': [
                    r'\$\s*([\d,.]+)',
                ]
            },
            'link': {
                'css': [
                    'a.ui-search-link',
                    'a[href*="/MLA"]'
                ]
            },
            'original_price': {
                'css': [
                    's.andes-money-amount--previous',
                    'span.ui-search-price__original-value'
                ]
            },
            'shipping': {
                'css': [
                    'p.ui-search-item__shipping',
                    'span.ui-search-item__shipping-label'
                ]
            },
            'rating': {
                'css': [
                    'span.ui-search-reviews__rating-number',
                ],
                'xpath': [
                    '//span[contains(@class, "rating-number")]'
                ]
            },
            'reviews': {
                'css': [
                    'span.ui-search-reviews__amount'
                ],
                'regex': [
                    r'\((\d+)\)'
                ]
            }
        }
    
    def scrape_url(self, url: str) -> List[Dict[str, Any]]:
        """Scrapear con paginación y fallbacks"""
        products = []
        page = 1
        consecutive_failures = 0
        max_consecutive_failures = 3
        
        while len(products) < self.max_products:
            try:
                # URL con paginación
                page_url = self._build_page_url(url, page)
                
                logger.info(f"Fetching page {page}: {page_url}")
                
                # Request con anti-bot
                response = self.request_handler.get(page_url, use_cloudscraper=True)
                
                # Parsear
                soup = BeautifulSoup(response.content, 'lxml')
                
                # Extraer productos
                page_products = self._parse_products_page(soup)
                
                if not page_products:
                    consecutive_failures += 1
                    logger.warning(f"No products found on page {page}")
                    
                    if consecutive_failures >= max_consecutive_failures:
                        logger.info("Max consecutive failures reached, stopping")
                        break
                    
                    page += 1
                    continue
                
                # Reset failures
                consecutive_failures = 0
                
                # Aplicar filtros
                filtered = [p for p in page_products if self._apply_filters(p)]
                
                products.extend(filtered)
                logger.info(f"Page {page}: {len(filtered)}/{len(page_products)} after filters")
                
                # Limitar cantidad
                if len(products) >= self.max_products:
                    products = products[:self.max_products]
                    break
                
                # Siguiente página
                page += 1
                
                # Si encontramos menos de 50, probablemente es la última
                if len(page_products) < 50:
                    logger.info("Last page reached")
                    break
                
            except Exception as e:
                logger.error(f"Error on page {page}: {e}")
                consecutive_failures += 1
                
                if consecutive_failures >= max_consecutive_failures:
                    break
                
                page += 1
        
        logger.info(f"Total scraped: {len(products)} products")
        return products
    
    def _build_page_url(self, url: str, page: int) -> str:
        """Construir URL de página"""
        if page == 1:
            return url
        
        offset = (page - 1) * 50 + 1
        
        # Agregar offset
        if '?' in url:
            return f"{url}&_Desde_{offset}"
        else:
            return f"{url}_Desde_{offset}"
    
    def _parse_products_page(self, soup: BeautifulSoup) -> List[Dict[str, Any]]:
        """Parsear productos de una página con fallbacks"""
        
        products = []
        
        # Buscar contenedor de productos con fallback
        items = []
        for selector in self.selectors['product_list']['css']:
            items = soup.select(selector)
            if items:
                logger.debug(f"Found {len(items)} items with '{selector}'")
                break
        
        if not items:
            logger.warning("No product containers found with any selector")
            # Intentar detectar cambio en HTML
            self._detect_html_change(soup)
            return products
        
        # Parsear cada producto
        for item in items:
            try:
                product = self.parse_product(item)
                if product:
                    products.append(product)
            except Exception as e:
                logger.debug(f"Error parsing product: {e}")
                continue
        
        return products
    
    def parse_product(self, element: Any) -> Optional[Dict[str, Any]]:
        """Parsear producto con fallback parsers"""
        
        try:
            # Título (requerido)
            title_parser = FallbackParser(element, 'title')
            title = title_parser.parse(self.selectors['title'])
            
            if not title:
                return None
            
            # Precio (requerido)
            price_parser = FallbackParser(element, 'price')
            price_text = price_parser.parse(self.selectors['price'])
            price = self._parse_price(price_text) if price_text else None
            
            if not price:
                return None
            
            # Link
            link_parser = FallbackParser(element, 'link')
            link_elem = element.select_one(self.selectors['link']['css'][0])
            link = link_elem.get('href') if link_elem else None
            
            # ID del producto
            external_id = self._extract_id(link) if link else None
            
            # Precio original
            original_price_parser = FallbackParser(element, 'original_price')
            original_price_text = original_price_parser.parse(self.selectors['original_price'])
            original_price = self._parse_price(original_price_text) if original_price_text else None
            
            # Envío gratis
            shipping_parser = FallbackParser(element, 'shipping')
            shipping_text = shipping_parser.parse(self.selectors['shipping'])
            free_shipping = 'gratis' in shipping_text.lower() if shipping_text else False
            
            # Rating
            rating_parser = FallbackParser(element, 'rating')
            rating_text = rating_parser.parse(self.selectors.get('rating', {}))
            rating = float(rating_text) if rating_text and rating_text.replace('.', '').isdigit() else None
            
            # Reviews
            reviews_parser = FallbackParser(element, 'reviews')
            reviews_text = reviews_parser.parse(self.selectors.get('reviews', {}))
            review_count = self._extract_number(reviews_text) if reviews_text else None
            
            # Construir producto
            product = {
                'external_id': external_id,
                'source': 'mercadolibre',
                'url': link or '',
                'name': title,
                'price': price,
                'currency': 'ARS',
                'original_price': original_price,
                'discount_percentage': self._calculate_discount(price, original_price),
                'free_shipping': free_shipping,
                'rating': rating,
                'review_count': review_count,
                'scraped_at': datetime.utcnow().isoformat(),
                'parser_version': self.parser_version
            }
            
            return product
            
        except Exception as e:
            logger.warning(f"Error parsing product: {e}")
            return None
    
    def _parse_price(self, price_text: str) -> Optional[float]:
        """Parsear precio de texto"""
        try:
            # Remover símbolos
            clean = re.sub(r'[^\d,.]', '', price_text)
            # Argentina usa . para miles y , para decimales
            clean = clean.replace('.', '').replace(',', '.')
            return float(clean)
        except:
            return None
    
    def _extract_number(self, text: str) -> Optional[int]:
        """Extraer número de texto"""
        match = re.search(r'(\d+)', text)
        return int(match.group(1)) if match else None
    
    def _extract_id(self, url: str) -> Optional[str]:
        """Extraer ID de producto"""
        if not url:
            return None
        match = re.search(r'MLA-?\d+', url)
        return match.group(0) if match else None
    
    def _calculate_discount(self, price: float, original_price: Optional[float]) -> Optional[float]:
        """Calcular descuento"""
        if original_price and original_price > price:
            return round(((original_price - price) / original_price) * 100, 2)
        return None
    
    def _apply_filters(self, product: Dict[str, Any]) -> bool:
        """Aplicar filtros configurados"""
        
        # Precio
        min_price = self.filters.get('min_price', 0)
        max_price = self.filters.get('max_price', float('inf'))
        
        price = product.get('price', 0)
        if not (min_price <= price <= max_price):
            return False
        
        # Marcas
        brands = self.filters.get('brands', [])
        if brands:
            name_lower = product.get('name', '').lower()
            if not any(brand.lower() in name_lower for brand in brands):
                return False
        
        return True
    
    def _detect_html_change(self, soup: BeautifulSoup):
        """Detectar cambios en HTML y alertar"""
        
        html_sample = soup.prettify()[:5000]
        
        # Guardar sample para análisis
        change_file = self.raw_data_dir / f'html_change_{datetime.now().strftime("%Y%m%d_%H%M%S")}.html'
        
        with open(change_file, 'w', encoding='utf-8') as f:
            f.write(html_sample)
        
        logger.error(f"⚠️  HTML STRUCTURE CHANGED - Sample saved to: {change_file}")
        logger.error(f"⚠️  Parser version {self.parser_version} may need update")
        
        # TODO: Enviar alerta por email/webhook