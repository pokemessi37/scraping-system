from typing import List, Dict, Any
import logging
from datetime import datetime
from core.database.models import SessionLocal, Product, PriceHistory, Alert
from core.parsers.normalizer import DataNormalizer
from scrapers.factory import ScraperFactory
from outputs.factory import OutputFactory
from notifications.email_notifier import EmailNotifier

logger = logging.getLogger(__name__)

class ScrapingPipeline:
    """Pipeline completo: Scrape → Parse → Validate → Normalize → Save → Export → Notify"""
    
    def __init__(self, client_config: Dict[str, Any]):
        self.config = client_config
        self.client_name = client_config['client']['name']
        self.normalizer = DataNormalizer(client_config.get('processing', {}).get('normalization', {}))
        self.session = SessionLocal()
        self.stats = {
            'scraped': 0,
            'validated': 0,
            'saved': 0,
            'alerts': 0,
            'errors': []
        }
    
    def run(self):
        """Ejecutar pipeline completo"""
        
        logger.info(f"{'='*80}")
        logger.info(f"Starting pipeline for: {self.client_name}")
        logger.info(f"{'='*80}")
        
        try:
            # 1. SCRAPE
            raw_products = self._scrape_phase()
            
            if not raw_products:
                logger.warning("No products found in scraping phase")
                return
            
            # 2. PARSE & NORMALIZE
            normalized_products = self._normalize_phase(raw_products)
            
            # 3. VALIDATE
            valid_products = self._validate_phase(normalized_products)
            
            # 4. SAVE TO DATABASE
            saved_products = self._save_phase(valid_products)
            
            # 5. TRACK PRICES
            self._track_prices(saved_products)
            
            # 6. DETECT ALERTS
            alerts = self._detect_alerts(saved_products)
            
            # 7. EXPORT
            export_files = self._export_phase(saved_products)
            
            # 8. NOTIFY
            self._notify_phase(saved_products, alerts, export_files)
            
            logger.info(f"{'='*80}")
            logger.info(f"Pipeline completed successfully")
            logger.info(f"Stats: {self.stats}")
            logger.info(f"{'='*80}")
            
        except Exception as e:
            logger.error(f"Pipeline failed: {e}", exc_info=True)
            self._handle_error(e)
        
        finally:
            self.session.close()
    
    def _scrape_phase(self) -> List[Dict[str, Any]]:
        """Fase 1: Scraping"""
        
        logger.info("Phase 1: SCRAPING")
        
        all_products = []
        
        for target in self.config['scraping']['targets']:
            try:
                scraper = ScraperFactory.create(target, self.config)
                urls = target.get('urls', [])
                
                products = scraper.scrape_all(urls)
                all_products.extend(products)
                
                logger.info(f"✓ Scraped {len(products)} products from {target['site']}")
                
            except Exception as e:
                logger.error(f"Error scraping {target['site']}: {e}")
                self.stats['errors'].append(str(e))
        
        self.stats['scraped'] = len(all_products)
        logger.info(f"Total products scraped: {len(all_products)}")
        
        return all_products
    
    def _normalize_phase(self, products: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Fase 2: Normalización"""
        
        logger.info("Phase 2: NORMALIZATION")
        
        normalized = []
        
        for product in products:
            try:
                normalized_product = self.normalizer.normalize_product(product)
                normalized.append(normalized_product)
            except Exception as e:
                logger.warning(f"Error normalizing product: {e}")
        
        # Remover duplicados
        if self.config.get('processing', {}).get('normalization', {}).get('remove_duplicates', True):
            normalized = self.normalizer.find_duplicates(normalized)
        
        logger.info(f"Normalized: {len(normalized)} products")
        return normalized
    
    def _validate_phase(self, products: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Fase 3: Validación"""
        
        logger.info("Phase 3: VALIDATION")
        
        validation_config = self.config.get('processing', {}).get('validation', {})
        required_fields = validation_config.get('required_fields', ['producto', 'precio'])
        price_range = validation_config.get('price_range', [0, float('inf')])
        
        valid_products = []
        
        for product in products:
            # Validar campos requeridos
            if not all(product.get(field) for field in required_fields):
                logger.debug(f"Product missing required fields: {product.get('name', 'Unknown')}")
                continue
            
            # Validar rango de precio
            price = product.get('price', 0)
            if not (price_range[0] <= price <= price_range[1]):
                logger.debug(f"Product price out of range: {product.get('name', 'Unknown')}")
                continue
            
            valid_products.append(product)
        
        self.stats['validated'] = len(valid_products)
        logger.info(f"Validated: {len(valid_products)} products")
        
        return valid_products
    
    def _save_phase(self, products: List[Dict[str, Any]]) -> List[Product]:
        """Fase 4: Guardar en base de datos"""
        
        logger.info("Phase 4: SAVING TO DATABASE")
        
        saved_products = []
        
        for product_data in products:
            try:
                product = Product(
                    external_id=product_data.get('external_id'),
                    source=product_data.get('source'),
                    url=product_data.get('url'),
                    name=product_data.get('name'),
                    brand=product_data.get('brand'),
                    category=product_data.get('category'),
                    price=product_data.get('price'),
                    currency=product_data.get('currency', 'ARS'),
                    original_price=product_data.get('original_price'),
                    discount_percentage=product_data.get('discount_percentage'),
                    stock_status=product_data.get('stock_status'),
                    available=product_data.get('available', True),
                    seller=product_data.get('seller'),
                    rating=product_data.get('rating'),
                    review_count=product_data.get('review_count'),
                    free_shipping=product_data.get('free_shipping', False),
                    normalized_name=product_data.get('normalized_name'),
                    product_hash=product_data.get('product_hash'),
                    raw_data=product_data
                )
                
                self.session.add(product)
                saved_products.append(product)
                
            except Exception as e:
                logger.error(f"Error saving product: {e}")
        
        self.session.commit()
        
        self.stats['saved'] = len(saved_products)
        logger.info(f"Saved: {len(saved_products)} products to database")
        
        return saved_products
    
    def _track_prices(self, products: List[Product]):
        """Fase 5: Tracking de precios"""
        
        logger.info("Phase 5: PRICE TRACKING")
        
        for product in products:
            if product.external_id:
                try:
                    price_history = PriceHistory(
                        product_external_id=product.external_id,
                        source=product.source,
                        price=product.price,
                        available=product.available
                    )
                    
                    self.session.add(price_history)
                    
                except Exception as e:
                    logger.warning(f"Error tracking price: {e}")
        
        self.session.commit()
        logger.info(f"Tracked prices for {len(products)} products")
    
    def _detect_alerts(self, products: List[Product]) -> List[Alert]:
        """Fase 6: Detección de alertas"""
        
        logger.info("Phase 6: ALERT DETECTION")
        
        alerts = []
        alert_config = self.config.get('kpis', {}).get('alerts', [])
        
        for alert_rule in alert_config:
            alert_type = alert_rule.get('type')
            
            if alert_type == 'price_drop':
                threshold = alert_rule.get('threshold', 15)
                price_alerts = self._detect_price_drops(products, threshold)
                alerts.extend(price_alerts)
            
            elif alert_type == 'new_product':
                new_product_alerts = self._detect_new_products(products)
                alerts.extend(new_product_alerts)
        
        # Guardar alertas
        for alert in alerts:
            self.session.add(alert)
        
        self.session.commit()
        
        self.stats['alerts'] = len(alerts)
        logger.info(f"Generated {len(alerts)} alerts")
        
        return alerts
    
    def _detect_price_drops(self, products: List[Product], threshold: float) -> List[Alert]:
        """Detectar caídas de precio"""
        
        alerts = []
        
        for product in products:
            if not product.external_id:
                continue
            
            # Buscar precio anterior
            previous_price = self.session.query(PriceHistory)\
                .filter(PriceHistory.product_external_id == product.external_id)\
                .order_by(PriceHistory.recorded_at.desc())\
                .offset(1)\
                .first()
            
            if previous_price and previous_price.price > product.price:
                drop_percentage = ((previous_price.price - product.price) / previous_price.price) * 100
                
                if drop_percentage >= threshold:
                    alert = Alert(
                        client_name=self.client_name,
                        alert_type='price_drop',
                        product_id=product.id,
                        message=f"Price dropped {drop_percentage:.1f}%: {product.name}",
                        data={
                            'previous_price': previous_price.price,
                            'current_price': product.price,
                            'drop_percentage': drop_percentage
                        }
                    )
                    alerts.append(alert)
        
        return alerts
    
    def _detect_new_products(self, products: List[Product]) -> List[Alert]:
        """Detectar productos nuevos"""
        
        alerts = []
        
        for product in products:
            if not product.external_id:
                continue
            
            # Verificar si existe en histórico
            exists = self.session.query(Product)\
                .filter(Product.external_id == product.external_id)\
                .filter(Product.id != product.id)\
                .count()
            
            if exists == 0:
                alert = Alert(
                    client_name=self.client_name,
                    alert_type='new_product',
                    product_id=product.id,
                    message=f"New product found: {product.name}",
                    data={
                        'price': product.price,
                        'url': product.url
                    }
                )
                alerts.append(alert)
        
        return alerts
    
    def _export_phase(self, products: List[Product]) -> List[str]:
        """Fase 7: Exportación"""
        
        logger.info("Phase 7: EXPORTING")
        
        export_files = []
        exports_config = self.config.get('storage', {}).get('exports', [])
        
        # Convertir productos a DataFrame
        import pandas as pd
        
        products_data = [
            {
                'Producto': p.name,
                'Marca': p.brand,
                'Precio': p.price,
                'Precio Original': p.original_price,
                'Descuento %': p.discount_percentage,
                'Rating': p.rating,
                'Reviews': p.review_count,
                'Envío Gratis': p.free_shipping,
                'Vendedor': p.seller,
                'Link': p.url,
                'Fecha': p.scraped_at
            }
            for p in products
        ]
        
        df = pd.DataFrame(products_data)
        
        # Generar exports
        for export_config in exports_config:
            try:
                exporter = OutputFactory.create(export_config['type'], self.config)
                
                filename = export_config.get('filename_template', 'export_{date}')
                filename = filename.format(date=datetime.now().strftime('%Y%m%d_%H%M%S'))
                
                output_file = exporter.export(df, filename)
                export_files.append(output_file)
                
                logger.info(f"✓ Exported to {export_config['type']}: {output_file}")
                
            except Exception as e:
                logger.error(f"Error exporting to {export_config['type']}: {e}")
        
        return export_files
    
    def _notify_phase(self, products: List[Product], alerts: List[Alert], export_files: List[str]):
        """Fase 8: Notificaciones"""
        
        logger.info("Phase 8: NOTIFICATIONS")
        
        notification_config = self.config.get('notifications', {})
        
        # Email
        if notification_config.get('email', {}).get('enabled'):
            try:
                notifier = EmailNotifier(notification_config['email'])
                
                summary = self._generate_summary(products, alerts)
                
                notifier.send(
                    subject=f"Reporte de Scraping - {self.client_name}",
                    summary=summary,
                    attachments=export_files
                )
                
                logger.info("✓ Email notification sent")
                
            except Exception as e:
                logger.error(f"Error sending email: {e}")
        
        # Webhooks
        webhooks = notification_config.get('webhooks', [])
        for webhook in webhooks:
            try:
                self._send_webhook(webhook, products, alerts)
                logger.info(f"✓ Webhook sent to {webhook['url']}")
            except Exception as e:
                logger.error(f"Error sending webhook: {e}")
    
    def _generate_summary(self, products: List[Product], alerts: List[Alert]) -> Dict[str, Any]:
        """Generar resumen para notificaciones"""
        
        import pandas as pd
        
        prices = [p.price for p in products if p.price]
        
        summary = {
            'total_products': len(products),
            'price_average': pd.Series(prices).mean() if prices else 0,
            'price_min': min(prices) if prices else 0,
            'price_max': max(prices) if prices else 0,
            'alerts_count': len(alerts),
            'timestamp': datetime.now().isoformat()
        }
        
        # Top 5 más baratos
        sorted_products = sorted(products, key=lambda p: p.price or float('inf'))
        summary['top_cheapest'] = [
            {'name': p.name, 'price': p.price}
            for p in sorted_products[:5]
        ]
        
        # Top 5 más caros
        summary['top_expensive'] = [
            {'name': p.name, 'price': p.price}
            for p in sorted_products[-5:][::-1]
        ]
        
        return summary
    
    def _send_webhook(self, webhook_config: Dict, products: List[Product], alerts: List[Alert]):
        """Enviar webhook"""
        
        import requests
        
        data = {
            'client': self.client_name,
            'timestamp': datetime.now().isoformat(),
            'products_count': len(products),
            'alerts_count': len(alerts),
            'stats': self.stats
        }
        
        requests.post(webhook_config['url'], json=data, timeout=10)
    
    def _handle_error(self, error: Exception):
        """Manejar errores del pipeline"""
        
        logger.error(f"Pipeline error: {error}")
        
        # Enviar notificación de error si está configurado
        notification_config = self.config.get('notifications', {})
        
        if notification_config.get('email', {}).get('send_on') and 'error' in notification_config['email']['send_on']:
            try:
                notifier = EmailNotifier(notification_config['email'])
                notifier.send_error(self.client_name, str(error))
            except:
                pass