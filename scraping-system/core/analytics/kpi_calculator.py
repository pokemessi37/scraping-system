import pandas as pd
from typing import Dict, Any, List
from datetime import datetime, timedelta

class KPICalculator:
    """Calculador de KPIs y métricas"""
    
    def __init__(self, df: pd.DataFrame):
        self.df = df
    
    def calculate_all(self) -> Dict[str, Any]:
        """Calcular todos los KPIs"""
        
        return {
            'summary': self.get_summary(),
            'price_stats': self.get_price_statistics(),
            'top_products': self.get_top_products(),
            'brand_analysis': self.get_brand_analysis(),
            'price_distribution': self.get_price_distribution(),
            'temporal_analysis': self.get_temporal_analysis()
        }
    
    def get_summary(self) -> Dict[str, Any]:
        """Resumen general"""
        
        return {
            'total_products': len(self.df),
            'unique_products': self.df['product_hash'].nunique() if 'product_hash' in self.df.columns else len(self.df),
            'sources': self.df['source'].unique().tolist() if 'source' in self.df.columns else [],
            'date_range': {
                'from': self.df['scraped_at'].min() if 'scraped_at' in self.df.columns else None,
                'to': self.df['scraped_at'].max() if 'scraped_at' in self.df.columns else None
            }
        }
    
    def get_price_statistics(self) -> Dict[str, Any]:
        """Estadísticas de precios"""
        
        if 'price' not in self.df.columns:
            return {}
        
        prices = self.df['price'].dropna()
        
        return {
            'mean': float(prices.mean()),
            'median': float(prices.median()),
            'std': float(prices.std()),
            'min': float(prices.min()),
            'max': float(prices.max()),
            'q25': float(prices.quantile(0.25)),
            'q75': float(prices.quantile(0.75))
        }
    
    def get_top_products(self, n: int = 10) -> Dict[str, List[Dict]]:
        """Top productos por precio"""
        
        if 'price' not in self.df.columns:
            return {}
        
        df_sorted = self.df.sort_values('price')
        
        cheapest = df_sorted.head(n)[['name', 'price', 'brand', 'url']].to_dict('records')
        expensive = df_sorted.tail(n)[['name', 'price', 'brand', 'url']].to_dict('records')[::-1]
        
        return {
            'cheapest': cheapest,
            'most_expensive': expensive
        }
    
    def get_brand_analysis(self) -> Dict[str, Any]:
        """Análisis por marca"""
        
        if 'brand' not in self.df.columns:
            return {}
        
        brand_stats = self.df.groupby('brand').agg({
            'price': ['count', 'mean', 'min', 'max']
        }).round(2)
        
        brand_stats.columns = ['count', 'avg_price', 'min_price', 'max_price']
        
        return brand_stats.to_dict('index')
    
    def get_price_distribution(self, bins: int = 10) -> Dict[str, Any]:
        """Distribución de precios"""
        
        if 'price' not in self.df.columns:
            return {}
        
        hist, edges = pd.cut(self.df['price'], bins=bins, retbins=True)
        distribution = hist.value_counts().sort_index()
        
        return {
            'bins': [f"{edges[i]:.0f}-{edges[i+1]:.0f}" for i in range(len(edges)-1)],
            'counts': distribution.tolist()
        }
    
    def get_temporal_analysis(self) -> Dict[str, Any]:
        """Análisis temporal (si hay histórico)"""
        
        if 'scraped_at' not in self.df.columns:
            return {}
        
        self.df['scraped_date'] = pd.to_datetime(self.df['scraped_at']).dt.date
        
        daily_stats = self.df.groupby('scraped_date').agg({
            'price': ['mean', 'count']
        }).round(2)
        
        daily_stats.columns = ['avg_price', 'product_count']
        
        return {
            'daily': daily_stats.to_dict('index')
        }
