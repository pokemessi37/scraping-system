from typing import List, Dict, Any
import logging
from datetime import datetime
import pandas as pd

from core.database.models import SessionLocal, Product, PriceHistory, Alert
from core.normalization.advanced_normalizer import DataNormalizer
from core.datalake.storage_manager import DataLakeManager
from core.analytics.kpi_calculator import KPICalculator
from scrapers.factory import ScraperFactory
from outputs.factory import OutputFactory
from notifications.advanced_notifier import AdvancedNotifier

logger = logging.getLogger(__name__)

class IndustrialPipeline:
    """
    Pipeline industrial completo:
    Scrape → Parse → Validate → Normalize → Save (3 niveles) → Track → Alert → Export → Notify
    """
    
    def __init__(self, client_config: Dict[str, Any]):
        self.config = client_config
        self.client_name = client_config['client']['name']
        
        # Components
        self.normalizer = DataNormalizer(
            client_config.get('processing', {}).get('normalization', {})
        )
        self.session = SessionLocal()
        
        # Stats
        self.stats = {
            'scraped': 0,
            'validated': 0,
            'normalized': 0,
            'saved': 0,
            'alerts': 0,
            'errors': [],
            'start_time': datetime.now(),
            'end_time': None
        }
    
    def run(self):
        """Ejecutar pipeline completo"""
        
        logger.info(f"{'='*80}")
        logger.info(f"Industrial Pipeline: {self.client_name}")
        logger.info(f"{'='*80}")
        
        try:
            # PHASE 1: SCRAPE
            raw_products = self._scrape_phase()
            
            if not raw_products:
                logger.warning("No products scraped")
                return
            
            # PHASE 2: VALIDATE
            valid_products = self._validate_phase(raw_products)
            
            # PHASE 3: NORMALIZE
            normalized_products = self._normalize_phase(valid_products)
            
            # PHASE 4: SAVE TO DATALAKE (3 levels)
            self._save_to_datalake(raw_products, normalized_products)
            
            # PHASE 5: SAVE TO DATABASE
            saved_products = self._save_to_database(normalized_products)
            
            # PHASE 6: TRACK PRICES
            self._track_prices(saved_products)
            
            # PHASE 7: CALCULATE KPIs
            kpis = self._calculate_kpis(saved_products)
            
            # PHASE 8: DETECT ALERTS
            alerts = self._detect_alerts(saved_products, kpis)
            
            # PHASE 9: EXPORT
            export_files = self._export_phase(saved_products, kpis)
            
            # PHASE 10: NOTIFY
            self._notify_phase(saved_products, kpis, alerts, export_files)
            
            # Finalizar
            self.stats['end_time'] = datetime.now()
            duration = (self.stats['end_time'] - self.stats['start_time']).total_seconds()
            
            logger.info(f"{'='*80}")
            logger.info(f"Pipeline completed in {duration:.2f}s")
            logger.info(f"Stats: {self.stats}")
            logger.info(f"{'='*80}")
            
        except Exception as e:
            logger.error(f"Pipeline failed: {e}", exc_info=True)
            self._handle_error(e)
        
        finally:
            self.session.close()
    
    def _scrape_phase(self) -> List[Dict[str, Any]]:
        """PHASE 1: Scraping con anti-bot"""
        
        logger.info("PHASE 1: SCRAPING")
        
        all_products = []
        
        for target in self.config['scraping']['targets']:
            try:
                scraper = ScraperFactory.create(target, self.config)
                urls = target.get('urls', [])
                
                products = scraper.scrape_all(urls)
                all_products.extend(products)
                
                logger.info(f"✓ {len(products)} products from {target['site']}")
                
            except Exception as e:
                logger.error(f"Scraping error for {target['site']}: {e}")
                self.stats['errors'].append(str(e))
        
        self.stats['scraped'] = len(all_products)
        logger.info(f"Total scraped: {len(all_products)}")
        
        return all_products
    
    def _validate_phase(self, products: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """PHASE 2: Validación"""
        
        logger.info("PHASE 2: VALIDATION")
        
        validation_config = self.config.get('processing', {}).get('validation', {})
        required_fields = validation_config.get('required_fields', ['name', 'price'])
        price_range = validation_config.get('price_range', [0, float('inf')])
        
        valid_products = []
        
        for product in products:
            # Required fields
            if not all(product.get(field) for field in required_fields):
                continue
            
            # Price range
            price = product.get('price', 0)
            if not (price_range[0] <= price <= price_range[1]):
                continue
            
            valid_products.append(product)
        
        self.stats['validated'] = len(valid_products)
        logger.info(f"Validated: {len(valid_products)}/{len(products)}")
        
        return valid_products
    
    def _normalize_phase(self, products: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """PHASE 3: Normalización"""
        
        logger.info("PHASE 3: NORMALIZATION")
        
        normalized = []
        
        for product in products:
            try:
                normalized_product = self.normalizer.normalize_product(product)
                normalized.append(normalized_product)
            except Exception as e:
                logger.warning(f"Normalization error: {e}")
        
        # Deduplication
        if self.config.get('processing', {}).get('normalization', {}).get('remove_duplicates', True):
            normalized = self.normalizer.find_duplicates(normalized)
        
        # Cross-source matching (opcional)
        if self.config.get('processing', {}).get('normalization', {}).get('fuzzy_matching', False):
            matches = self.normalizer.match_products_across_sources(normalized)
            logger.info(f"Found {len(matches)} cross-source matches")
        
        self.stats['normalized'] = len(normalized)
        logger.info(f"Normalized: {len(normalized)}")
        
        return normalized
    
    def _save_to_datalake(self, raw_products: List[Dict[str, Any]], 
                          normalized_products: List[Dict[str, Any]]):
        """PHASE 4: Guardar en Data Lake (3 niveles)"""
        
        logger.info("PHASE 4: SAVING TO DATA LAKE")
        
        # Determinar site_name (puede haber múltiples)
        site_name = 'multi' if len(self.config['scraping']['targets']) > 1 else \
                    self.config['scraping']['targets'][0]['site']
        
        datalake = DataLakeManager(self.client_name, site_name)
        
        metadata = {
            'timestamp': datetime.now().isoformat(),
            'client': self.client_name,
            'parser_version': 'v1'
        }
        
        # Level 1: Raw
        datalake.save_raw(raw_products, metadata)
        
        # Level 2: Normalized
        datalake.save_normalized(normalized_products, metadata)
        
        logger.info("✓ Data lake saved (raw + normalized)")
    
    def _save_to_database(self, products: List[Dict[str, Any]]) -> List[Product]:
        """PHASE 5: Guardar en base de datos"""
        
        logger.info("PHASE 5: SAVING TO DATABASE")
        
        saved_products = []
        
        for product_data in products:
            try:
                product = Product(
                    external_id=product_data.get('external_id'),
                    source=product_data.get('source'),
                    url=product_data.get('url'),
                    name=product_data.get('name'),
                    brand=product_data.get('brand'),
                    price=product_data.get('price_normalized', product_data.get('price')),
                    currency=product_data.get('currency_normalized', product_data.get('currency')),
                    original_price=product_data.get('original_price'),
                    discount_percentage=product_data.get('discount_percentage'),
                    rating=product_data.get('rating'),
                    review_count=product_data.get('review_count'),
                    free_shipping=product_data.get('free_shipping', False),
                    normalized_name=product_data.get('name_normalized'),
                    product_hash=product_data.get('product_hash'),
                    raw_data=product_data
                )
                
                self.session.add(product)
                saved_products.append(product)
                
            except Exception as e:
                logger.error(f"DB save error: {e}")
        
        self.session.commit()
        
        self.stats['saved'] = len(saved_products)
        logger.info(f"Saved to DB: {len(saved_products)}")
        
        return saved_products
    
    def _track_prices(self, products: List[Product]):
        """PHASE 6: Price tracking"""
        
        logger.info("PHASE 6: PRICE TRACKING")
        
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
                    logger.debug(f"Price tracking error: {e}")
        
        self.session.commit()
        logger.info(f"✓ Tracked {len(products)} prices")
    
    def _calculate_kpis(self, products: List[Product]) -> Dict[str, Any]:
        """PHASE 7: Calculate KPIs"""
        
        logger.info("PHASE 7: KPI CALCULATION")
        
        # Convertir a DataFrame
        df = pd.DataFrame([
            {
                'name': p.name,
                'brand': p.brand,
                'price': p.price,
                'source': p.source,
                'scraped_at': p.scraped_at,
                'product_hash': p.product_hash,
                'url': p.url
            }
            for p in products
        ])
        
        calculator = KPICalculator(df)
        kpis = calculator.calculate_all()
        
        # Guardar KPIs en data lake
        site_name = products[0].source if products else 'unknown'
        datalake = DataLakeManager(self.client_name, site_name)
        datalake.save_processed(kpis, 'kpi')
        
        logger.info("✓ KPIs calculated and saved")
        
        return kpis
    
    def _detect_alerts(self, products: List[Product], kpis: Dict[str, Any]) -> List[Alert]:
        """PHASE 8: Detect alerts"""
        
        logger.info("PHASE 8: ALERT DETECTION")
        
        alerts = []
        alert_config = self.config.get('kpis', {}).get('alerts', [])
        
        for alert_rule in alert_config:
            alert_type = alert_rule.get('type')
            
            if alert_type == 'price_drop':
                threshold = alert_rule.get('threshold', 15)
                price_alerts = self._detect_price_drops(products, threshold)
                alerts.extend(price_alerts)
            
            elif alert_type == 'low_stock':
                stock_alerts = self._detect_low_stock(products)
                alerts.extend(stock_alerts)
        
        # Save alerts
        for alert in alerts:
            self.session.add(alert)
        
        self.session.commit()
        
        self.stats['alerts'] = len(alerts)
        logger.info(f"✓ {len(alerts)} alerts generated")
        
        return alerts
    
    def _detect_price_drops(self, products: List[Product], threshold: float) -> List[Alert]:
        """Detectar caídas de precio"""
        alerts = []
        
        for product in products:
            if not product.external_id:
                continue
            
            prev = self.session.query(PriceHistory)\
                .filter(PriceHistory.product_external_id == product.external_id)\
                .order_by(PriceHistory.recorded_at.desc())\
                .offset(1).first()
            
            if prev and prev.price > product.price:
                drop_pct = ((prev.price - product.price) / prev.price) * 100
                
                if drop_pct >= threshold:
                    alert = Alert(
                        client_name=self.client_name,
                        alert_type='price_drop',
                        product_id=product.id,
                        message=f"Price dropped {drop_pct:.1f}%",
                        data={'previous': prev.price, 'current': product.price}
                    )
                    alerts.append(alert)
        
        return alerts
    
    def _detect_low_stock(self, products: List[Product]) -> List[Alert]:
        """Detectar stock bajo"""
        alerts = []
        
        for product in products:
            if product.stock_status and 'bajo' in product.stock_status.lower():
                alert = Alert(
                    client_name=self.client_name,
                    alert_type='low_stock',
                    product_id=product.id,
                    message=f"Low stock: {product.name}",
                    data={'stock_status': product.stock_status}
                )
                alerts.append(alert)
        
        return alerts
    
    def _export_phase(self, products: List[Product], kpis: Dict[str, Any]) -> List[str]:
        """PHASE 9: Export"""
        
        logger.info("PHASE 9: EXPORTING")
        
        export_files = []
        exports_config = self.config.get('storage', {}).get('exports', [])
        
        # DataFrame
        df = pd.DataFrame([
            {
                'Producto': p.name,
                'Marca': p.brand,
                'Precio': p.price,
                'Descuento %': p.discount_percentage,
                'Rating': p.rating,
                'Reviews': p.review_count,
                'Envío Gratis': p.free_shipping,
                'Link': p.url,
                'Fecha': p.scraped_at
            }
            for p in products
        ])
        
        for export_config in exports_config:
            try:
                exporter = OutputFactory.create(export_config['type'], self.config)
                
                filename = export_config.get('filename_template', 'export_{date}')
                filename = filename.format(date=datetime.now().strftime('%Y%m%d_%H%M%S'))
                
                output_file = exporter.export(df, filename, kpis=kpis)
                export_files.append(output_file)
                
                logger.info(f"✓ Exported: {export_config['type']}")
                
            except Exception as e:
                logger.error(f"Export error ({export_config['type']}): {e}")
        
        return export_files
    
    def _notify_phase(self, products: List[Product], kpis: Dict[str, Any], 
                     alerts: List[Alert], export_files: List[str]):
        """PHASE 10: Notify"""
        
        logger.info("PHASE 10: NOTIFICATIONS")
        
        notification_config = self.config.get('notifications', {})
        
        if notification_config.get('email', {}).get('enabled'):
            try:
                notifier = AdvancedNotifier(notification_config)
                
                notifier.send_email_report(
                    client_name=self.client_name,
                    kpis=kpis,
                    alerts=alerts,
                    products=products[:10],  # Top 10
                    attachments=export_files
                )
                
                logger.info("✓ Email sent")
                
            except Exception as e:
                logger.error(f"Email error: {e}")
        
        # Webhooks
        webhooks = notification_config.get('webhooks', [])
        for webhook in webhooks:
            try:
                notifier.send_webhook(webhook, kpis, alerts)
                logger.info(f"✓ Webhook sent: {webhook['url']}")
            except Exception as e:
                logger.error(f"Webhook error: {e}")
    
    def _handle_error(self, error: Exception):
        """Handle pipeline errors"""
        logger.error(f"Pipeline error: {error}")
        
        # Send error notification
        try:
            notifier = AdvancedNotifier(self.config.get('notifications', {}))
            notifier.send_error_notification(self.client_name, str(error))
        except:
            pass
