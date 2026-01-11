import pandas as pd
from datetime import datetime

class DataParser:
    """Parser para estandarizar y limpiar datos"""
    
    def __init__(self, config):
        self.config = config
        self.fields = config.get('fields', [])
    
    def parse(self, raw_data):
        """Parsea y limpia datos"""
        logger.info(f"Parseando {len(raw_data)} items")
        
        df = pd.DataFrame(raw_data)
        
        # Seleccionar solo campos configurados
        available_fields = [f for f in self.fields if f in df.columns]
        df = df[available_fields]
        
        # Limpiar datos
        df = self._clean_data(df)
        
        # Agregar metadatos
        df = self._add_metadata(df)
        
        logger.info(f"Parsing completado: {len(df)} items válidos")
        return df
    
    def _clean_data(self, df):
        """Limpia datos"""
        # Eliminar duplicados
        df = df.drop_duplicates(subset=['producto', 'precio'], keep='first')
        
        # Eliminar nulos críticos
        df = df.dropna(subset=['producto'])
        
        # Limpiar texto
        if 'producto' in df.columns:
            df['producto'] = df['producto'].str.strip()
        
        # Convertir precios a numérico
        if 'precio' in df.columns:
            df['precio'] = pd.to_numeric(df['precio'], errors='coerce')
            df = df[df['precio'] > 0]
        
        return df
    
    def _add_metadata(self, df):
        """Agrega metadatos"""
        df['cliente'] = self.config.get('name', 'N/A')
        df['scraping_id'] = datetime.now().strftime('%Y%m%d_%H%M%S')
        
        return df
    
    def get_summary(self, df):
        """Genera resumen estadístico"""
        summary = {
            'total_productos': len(df),
            'precio_promedio': df['precio'].mean() if 'precio' in df.columns else 0,
            'precio_min': df['precio'].min() if 'precio' in df.columns else 0,
            'precio_max': df['precio'].max() if 'precio' in df.columns else 0,
            'fecha': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        }
        
        return summary