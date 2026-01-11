import yagmail
from datetime import datetime

class Mailer:
    """Envío de emails con reportes"""
    
    def __init__(self, config):
        self.config = config
        self.yag = yagmail.SMTP(
            BaseConfig.EMAIL_USER,
            BaseConfig.EMAIL_PASSWORD
        )
    
    def send_report(self, df, summary, attachments=None):
        """Envía reporte por email"""
        recipients = self.config.get('recipients', [])
        
        if not recipients:
            logger.warning("No hay destinatarios configurados")
            return
        
        subject = self._build_subject()
        body = self._build_body(summary, df)
        
        try:
            self.yag.send(
                to=recipients,
                subject=subject,
                contents=body,
                attachments=attachments or []
            )
            logger.info(f"✓ Email enviado a {len(recipients)} destinatarios")
            
        except Exception as e:
            logger.error(f"Error enviando email: {str(e)}")
    
    def _build_subject(self):
        """Construye subject del email"""
        client_name = self.config.get('name', 'Cliente')
        date = datetime.now().strftime('%Y-%m-%d')
        return f"Reporte de Scraping - {client_name} - {date}"
    
    def _build_body(self, summary, df):
        """Construye cuerpo del email"""
        # Top 5 más baratos y más caros
        top_cheapest = ""
        top_expensive = ""
        
        if 'precio' in df.columns and len(df) > 0:
            df_sorted = df.sort_values('precio')
            
            top_cheapest = "
".join([
                f"  • {row['producto']}: ${row['precio']:,.2f}"
                for _, row in df_sorted.head(5).iterrows()
            ])
            
            top_expensive = "
".join([
                f"  • {row['producto']}: ${row['precio']:,.2f}"
                for _, row in df_sorted.tail(5).iterrows()
            ])
        
        body = f"""
Hola,

Aquí está tu reporte de scraping del {summary['fecha']}.

📊 RESUMEN:
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
• Total de productos: {summary['total_productos']}
• Precio promedio: ${summary['precio_promedio']:,.2f}
• Precio mínimo: ${summary['precio_min']:,.2f}
• Precio máximo: ${summary['precio_max']:,.2f}

💰 TOP 5 MÁS BARATOS:
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
{top_cheapest}

💎 TOP 5 MÁS CAROS:
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
{top_expensive}

Los datos completos están en el archivo adjunto.

Saludos,
Sistema de Scraping Automático
        """
        
        return body