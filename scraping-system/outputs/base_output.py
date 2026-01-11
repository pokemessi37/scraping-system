from abc import ABC, abstractmethod
from pathlib import Path
from config.base_config import BaseConfig

class BaseOutput(ABC):
    """Clase base para outputs"""
    
    def __init__(self, config):
        self.config = config
        self.output_dir = BaseConfig.OUTPUTS_DIR
    
    @abstractmethod
    def export(self, df, filename):
        """Método a implementar por cada output"""
        pass