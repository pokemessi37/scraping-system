class OutputFactory:
    """Factory para crear exportadores"""
    
    @staticmethod
    def create(output_type: str, config: Dict[str, Any]):
        """Crear output según tipo"""
        
        from outputs.csv_output import CSVOutput
        from outputs.excel_output import ExcelOutput
        from outputs.google_sheets_output import GoogleSheetsOutput
        
        outputs = {
            'csv': CSVOutput,
            'excel': ExcelOutput,
            'google_sheets': GoogleSheetsOutput
        }
        
        output_class = outputs.get(output_type)
        
        if not output_class:
            raise ValueError(f"Unknown output type: {output_type}")
        
        return output_class(config)