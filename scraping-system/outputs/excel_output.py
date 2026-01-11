class ExcelOutput:
    """Exportar a Excel con formato"""
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.output_dir = Settings.OUTPUTS_DIR
    
    def export(self, df: pd.DataFrame, filename: str) -> str:
        """Exportar DataFrame a Excel"""
        
        filepath = self.output_dir / f"{filename}.xlsx"
        
        with pd.ExcelWriter(filepath, engine='openpyxl') as writer:
            df.to_excel(writer, sheet_name='Productos', index=False)
            
            # Formatear
            workbook = writer.book
            worksheet = writer.sheets['Productos']
            
            # Auto-ajustar columnas
            for idx, col in enumerate(df.columns):
                max_length = max(
                    df[col].astype(str).map(len).max(),
                    len(col)
                )
                worksheet.column_dimensions[chr(65 + idx)].width = min(max_length + 2, 50)
            
            # Crear gráfico si está configurado
            if self.config.get('include_charts', False):
                self._add_chart(workbook, worksheet, df)
        
        logger.info(f"Excel exported: {filepath}")
        
        return str(filepath)
    
    def _add_chart(self, workbook, worksheet, df):
        """Agregar gráfico de precios"""
        from openpyxl.chart import BarChart, Reference
        
        chart = BarChart()
        chart.title = "Top 10 Productos por Precio"
        
        # Datos del gráfico
        data = Reference(worksheet, min_col=3, min_row=1, max_row=min(11, len(df)+1))
        cats = Reference(worksheet, min_col=1, min_row=2, max_row=min(11, len(df)+1))
        
        chart.add_data(data, titles_from_data=True)
        chart.set_categories(cats)
        
        worksheet.add_chart(chart, "K2")