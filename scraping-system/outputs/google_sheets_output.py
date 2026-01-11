import gspread
from oauth2client.service_account import ServiceAccountCredentials

class GoogleSheetsOutput:
    """Exportar a Google Sheets"""
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.client = self._authenticate()
    
    def _authenticate(self):
        """Autenticar con Google Sheets API"""
        
        scope = [
            'https://spreadsheets.google.com/feeds',
            'https://www.googleapis.com/auth/drive'
        ]
        
        creds = ServiceAccountCredentials.from_json_keyfile_name(
            Settings.GOOGLE_CREDENTIALS_PATH,
            scope
        )
        
        return gspread.authorize(creds)
    
    def export(self, df: pd.DataFrame, filename: str) -> str:
        """Exportar a Google Sheets"""
        
        sheet_name = self.config.get('sheet_name', filename)
        
        try:
            # Intentar abrir spreadsheet existente
            spreadsheet = self.client.open(sheet_name)
        except:
            # Crear nuevo
            spreadsheet = self.client.create(sheet_name)
            
            # Compartir con usuarios
            share_with = self.config.get('share_with', [])
            for email in share_with:
                spreadsheet.share(email, perm_type='user', role='writer')
        
        # Actualizar datos
        worksheet = spreadsheet.get_worksheet(0)
        
        # Limpiar hoja
        worksheet.clear()
        
        # Convertir DataFrame a lista de listas
        data = [df.columns.tolist()] + df.values.tolist()
        
        # Actualizar
        worksheet.update('A1', data)
        
        # Formatear encabezados
        worksheet.format('A1:Z1', {
            'textFormat': {'bold': True},
            'backgroundColor': {'red': 0.9, 'green': 0.9, 'blue': 0.9}
        })
        
        url = spreadsheet.url
        logger.info(f"Google Sheets exported: {url}")
        
        return url