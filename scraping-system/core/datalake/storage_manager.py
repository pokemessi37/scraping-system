import json
from pathlib import Path
from typing import Dict, Any, List
from datetime import datetime
import pandas as pd

from config.settings import Settings

class DataLakeManager:
    """Gestión de data lake con 3 niveles: Raw, Normalized, Processed"""
    
    def __init__(self, client_name: str, site_name: str):
        self.client_name = client_name
        self.site_name = site_name
        
        # Directorios por nivel
        self.raw_dir = Settings.RAW_DATA_DIR / client_name / site_name
        self.normalized_dir = Settings.NORMALIZED_DATA_DIR / client_name / site_name
        self.processed_dir = Settings.PROCESSED_DATA_DIR / client_name / site_name
        
        # Crear estructura
        for dir in [self.raw_dir, self.normalized_dir, self.processed_dir]:
            dir.mkdir(parents=True, exist_ok=True)
    
    def save_raw(self, data: List[Dict[str, Any]], metadata: Dict[str, Any]) -> str:
        """
        Nivel 1: Guardar datos crudos (HTML/JSON sin procesar)
        
        Propósito: Auditoría, debugging, reprocessing
        """
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        filename = f"raw_{timestamp}.json"
        filepath = self.raw_dir / filename
        
        payload = {
            'metadata': {
                'timestamp': timestamp,
                'client': self.client_name,
                'site': self.site_name,
                'parser_version': metadata.get('parser_version'),
                'run_id': metadata.get('run_id'),
                'count': len(data)
            },
            'data': data
        }
        
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(payload, f, ensure_ascii=False, indent=2, default=str)
        
        logger.info(f"Raw data saved: {filepath}")
        return str(filepath)
    
    def save_normalized(self, data: List[Dict[str, Any]], metadata: Dict[str, Any]) -> str:
        """
        Nivel 2: Guardar datos normalizados
        
        Propósito: Datos limpios y estandarizados, listos para análisis
        """
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        filename = f"normalized_{timestamp}.json"
        filepath = self.normalized_dir / filename
        
        payload = {
            'metadata': {
                'timestamp': timestamp,
                'client': self.client_name,
                'site': self.site_name,
                'normalization_version': metadata.get('normalization_version', '1.0'),
                'count': len(data)
            },
            'data': data
        }
        
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(payload, f, ensure_ascii=False, indent=2, default=str)
        
        # También guardar como CSV para fácil consulta
        df = pd.DataFrame(data)
        csv_filepath = filepath.with_suffix('.csv')
        df.to_csv(csv_filepath, index=False, encoding='utf-8-sig')
        
        logger.info(f"Normalized data saved: {filepath}")
        return str(filepath)
    
    def save_processed(self, data: Dict[str, Any], data_type: str = 'kpi') -> str:
        """
        Nivel 3: Guardar datos procesados (KPIs, agregaciones, métricas)
        
        Propósito: Reportes, dashboards, BI
        """
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        filename = f"{data_type}_{timestamp}.json"
        filepath = self.processed_dir / filename
        
        payload = {
            'metadata': {
                'timestamp': timestamp,
                'client': self.client_name,
                'site': self.site_name,
                'data_type': data_type
            },
            'data': data
        }
        
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(payload, f, ensure_ascii=False, indent=2, default=str)
        
        logger.info(f"Processed data saved: {filepath}")
        return str(filepath)
    
    def load_latest_normalized(self) -> Optional[pd.DataFrame]:
        """Cargar último dataset normalizado"""
        
        files = sorted(self.normalized_dir.glob('normalized_*.csv'), reverse=True)
        
        if files:
            return pd.read_csv(files[0])
        
        return None
    
    def get_historical_data(self, days: int = 30) -> pd.DataFrame:
        """Obtener datos históricos de N días"""
        
        from datetime import timedelta
        
        cutoff = datetime.now() - timedelta(days=days)
        
        all_data = []
        
        for csv_file in self.normalized_dir.glob('normalized_*.csv'):
            # Extraer timestamp del filename
            try:
                timestamp_str = csv_file.stem.split('_')[1]  # normalized_YYYYMMDD_HHMMSS
                file_date = datetime.strptime(timestamp_str, '%Y%m%d')
                
                if file_date >= cutoff:
                    df = pd.read_csv(csv_file)
                    all_data.append(df)
            except:
                continue
        
        if all_data:
            return pd.concat(all_data, ignore_index=True)
        
        return pd.DataFrame()