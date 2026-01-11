class ClientConfig:
    """Configuración por cliente - Aquí se personaliza el 20%"""
    
    def __init__(self, client_name):
        self.client_name = client_name
        self.config = self._get_config()
    
    def _get_config(self):
        """Retorna configuración según cliente"""
        configs = {
            'cliente_zapatos': {
                'name': 'Cliente Zapatos Premium',
                'scraper': 'mercadolibre',
                'urls': [
                    'https://listado.mercadolibre.com.ar/zapatos-hombre',
                    'https://listado.mercadolibre.com.ar/zapatillas-running'
                ],
                'filters': {
                    'categories': ['zapatos', 'zapatillas'],
                    'brands': ['Nike', 'Adidas', 'Puma'],
                    'min_price': 10000,
                    'max_price': 200000
                },
                'fields': ['producto', 'marca', 'precio', 'stock', 'vendedor', 'reviews', 'link'],
                'schedule': 'daily',
                'schedule_time': '08:00',
                'outputs': ['google_sheets', 'excel'],
                'email_report': True,
                'recipients': ['cliente@zapatos.com'],
                'max_products': 100
            },
            
            'cliente_tech': {
                'name': 'Cliente Tecnología',
                'scraper': 'mercadolibre',
                'urls': [
                    'https://listado.mercadolibre.com.ar/computacion/laptops-accesorios/notebooks'
                ],
                'filters': {
                    'categories': ['notebooks', 'laptops'],
                    'min_price': 300000
                },
                'fields': ['producto', 'precio', 'vendedor', 'stock', 'link'],
                'schedule': 'weekly',
                'schedule_time': '09:00',
                'schedule_day': 'monday',
                'outputs': ['csv', 'email'],
                'email_report': True,
                'recipients': ['tech@cliente.com'],
                'max_products': 50
            },
            
            'cliente_competencia': {
                'name': 'Monitoreo Competencia',
                'scraper': 'custom',
                'urls': ['https://ejemplo-competidor.com/productos'],
                'filters': {},
                'fields': ['producto', 'precio', 'stock'],
                'schedule': 'daily',
                'schedule_time': '06:00',
                'outputs': ['csv'],
                'email_report': True,
                'recipients': ['analisis@empresa.com'],
                'max_products': 200
            }
        }
        
        return configs.get(self.client_name, {})
    
    def get(self, key, default=None):
        return self.config.get(key, default)