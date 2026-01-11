import yagmail
from typing import List, Dict, Any
from datetime import datetime
from config.settings import Settings
import logging

logger = logging.getLogger(__name__)

class EmailNotifier:
    """Notificaciones por email"""
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.recipients = config.get('recipients', [])
        
        self.yag = yagmail.SMTP(
            Settings.EMAIL_USER,
            Settings.EMAIL_PASSWORD
        )
    
    def send(self, subject: str, summary: Dict[str, Any], attachments: List[str] = None):
        """Enviar reporte por email"""
        
        body = self._build_html_body(summary)
        
        try:
            self.yag.send(
                to=self.recipients,
                subject=subject,
                contents=body,
                attachments=attachments or []
            )
            
            logger.info(f"Email sent to {len(self.recipients)} recipients")
            
        except Exception as e:
            logger.error(f"Error sending email: {e}")
            raise
    
    def send_error(self, client_name: str, error_message: str):
        """Enviar notificación de error"""
        
        subject = f"🚨 ERROR - Scraping {client_name}"
        
        body = f"""
        <html>
        <body style="font-family: Arial, sans-serif;">
            <h2 style="color: #d32f2f;">Error en Scraping</h2>
            <p><strong>Cliente:</strong> {client_name}</p>
            <p><strong>Fecha:</strong> {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</p>
            <p><strong>Error:</strong></p>
            <pre style="background: #f5f5f5; padding: 10px; border-radius: 5px;">{error_message}</pre>
            <p>Por favor revisar logs para más detalles.</p>
        </body>
        </html>
        """
        
        try:
            self.yag.send(
                to=self.recipients,
                subject=subject,
                contents=body
            )
        except Exception as e:
            logger.error(f"Error sending error notification: {e}")
    
    def _build_html_body(self, summary: Dict[str, Any]) -> str:
        """Construir cuerpo HTML del email"""
        
        # Top productos más baratos
        top_cheapest_html = ""
        for item in summary.get('top_cheapest', []):
            top_cheapest_html += f"<li>{item['name']}: <strong>${item['price']:,.2f}</strong></li>"
        
        # Top productos más caros
        top_expensive_html = ""
        for item in summary.get('top_expensive', []):
            top_expensive_html += f"<li>{item['name']}: <strong>${item['price']:,.2f}</strong></li>"
        
        # Alertas
        alerts_section = ""
        if summary.get('alerts_count', 0) > 0:
            alerts_section = f"""
            <div style="background: #fff3cd; padding: 15px; border-radius: 5px; margin: 20px 0;">
                <h3 style="color: #856404; margin-top: 0;">⚠️ {summary['alerts_count']} Alertas Generadas</h3>
                <p>Se detectaron cambios importantes. Ver detalles en el archivo adjunto.</p>
            </div>
            """
        
        html = f"""
        <html>
        <head>
            <style>
                body {{ font-family: Arial, sans-serif; line-height: 1.6; color: #333; }}
                .container {{ max-width: 800px; margin: 0 auto; padding: 20px; }}
                .header {{ background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); 
                          color: white; padding: 30px; border-radius: 10px; text-align: center; }}
                .stats {{ display: flex; justify-content: space-around; margin: 30px 0; }}
                .stat {{ text-align: center; padding: 20px; background: #f8f9fa; 
                        border-radius: 8px; flex: 1; margin: 0 10px; }}
                .stat-value {{ font-size: 32px; font-weight: bold; color: #667eea; }}
                .stat-label {{ color: #6c757d; font-size: 14px; margin-top: 5px; }}
                .section {{ margin: 30px 0; }}
                .section h3 {{ color: #667eea; border-bottom: 2px solid #667eea; padding-bottom: 10px; }}
                ul {{ list-style: none; padding: 0; }}
                ul li {{ padding: 8px 0; border-bottom: 1px solid #eee; }}
                .footer {{ text-align: center; margin-top: 40px; padding-top: 20px; 
                          border-top: 1px solid #ddd; color: #6c757d; font-size: 12px; }}
            </style>
        </head>
        <body>
            <div class="container">
                <div class="header">
                    <h1 style="margin: 0;">📊 Reporte de Scraping</h1>
                    <p style="margin: 10px 0 0 0; opacity: 0.9;">
                        {datetime.now().strftime('%d de %B de %Y - %H:%M')}
                    </p>
                </div>
                
                <div class="stats">
                    <div class="stat">
                        <div class="stat-value">{summary['total_products']}</div>
                        <div class="stat-label">Productos</div>
                    </div>
                    <div class="stat">
                        <div class="stat-value">${summary['price_average']:,.0f}</div>
                        <div class="stat-label">Precio Promedio</div>
                    </div>
                    <div class="stat">
                        <div class="stat-value">${summary['price_min']:,.0f}</div>
                        <div class="stat-label">Precio Mínimo</div>
                    </div>
                    <div class="stat">
                        <div class="stat-value">${summary['price_max']:,.0f}</div>
                        <div class="stat-label">Precio Máximo</div>
                    </div>
                </div>
                
                {alerts_section}
                
                <div class="section">
                    <h3>💰 Top 5 Productos Más Baratos</h3>
                    <ul>{top_cheapest_html}</ul>
                </div>
                
                <div class="section">
                    <h3>💎 Top 5 Productos Más Caros</h3>
                    <ul>{top_expensive_html}</ul>
                </div>
                
                <div class="section">
                    <p style="background: #e3f2fd; padding: 15px; border-radius: 5px;">
                        📎 Los datos completos están disponibles en los archivos adjuntos.
                    </p>
                </div>
                
                <div class="footer">
                    <p>Sistema de Scraping Automático</p>
                    <p>Este es un email automático. No responder.</p>
                </div>
            </div>
        </body>
        </html>
        """
        
        return html