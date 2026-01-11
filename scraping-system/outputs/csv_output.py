import pandas as pd
from pathlib import Path
from config.settings import Settings

class CSVOutput:
    """Exportar a CSV"""
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.output_dir = Settings.OUTPUTS_DIR
    
    def export(self, df: pd.DataFrame, filename: str) -> str:
        """Exportar DataFrame a CSV"""
        
        filepath = self.output_dir / f"{filename}.csv"
        
        df.to_csv(filepath, index=False, encoding='utf-8-sig')
        
        logger.info(f"CSV exported: {filepath}")
        
        return str(filepath)