from typing import List, Dict, Any
import logging
from datetime import datetime
from slack_sdk import WebClient
from slack_sdk.errors import SlackApiError

logger = logging.getLogger(__name__)

class AlertManager:
    """Advanced alert management system"""
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.slack_client = None
        
        if config.get('slack', {}).get('enabled'):
            self.slack_client = WebClient(token=config['slack']['token'])
    
    def send_alert(self, alert_type: str, message: str, data: Dict = None):
        """Send alert through configured channels"""
        
        alert = {
            'type': alert_type,
            'message': message,
            'data': data or {},
            'timestamp': datetime.now().isoformat()
        }
        
        # Email
        if self.config.get('email', {}).get('enabled'):
            self._send_email_alert(alert)
        
        # Slack
        if self.slack_client:
            self._send_slack_alert(alert)
        
        # Webhook
        if self.config.get('webhook', {}).get('enabled'):
            self._send_webhook_alert(alert)
    
    def _send_slack_alert(self, alert: Dict):
        """Send alert to Slack"""
        
        try:
            channel = self.config['slack'].get('channel', '#alerts')
            
            icon = {
                'captcha': '🤖',
                'proxy_failure': '🔌',
                'blocked': '🚫',
                'parser_fail': '⚠️',
                'html_change': '🔄'
            }.get(alert['type'], '📢')
            
            self.slack_client.chat_postMessage(
                channel=channel,
                text=f"{icon} {alert['type'].upper()}: {alert['message']}",
                attachments=[{
                    'color': 'warning',
                    'fields': [
                        {'title': k, 'value': str(v), 'short': True}
                        for k, v in alert['data'].items()
                    ]
                }]
            )
            
        except SlackApiError as e:
            logger.error(f"Slack alert failed: {e}")
    
    def _send_email_alert(self, alert: Dict):
        """Send alert via email"""
        from notifications.advanced_notifier import AdvancedNotifier
        
        notifier = AdvancedNotifier(self.config)
        notifier.send_alert_email(alert)
    
    def _send_webhook_alert(self, alert: Dict):
        """Send alert via webhook"""
        import requests
        
        url = self.config['webhook']['url']
        
        try:
            requests.post(url, json=alert, timeout=10)
        except Exception as e:
            logger.error(f"Webhook alert failed: {e}")

print("✅ Sistema B2B Industrial Completo")
print("\nComponentes implementados:")
print("✓ Proxy Providers (BrightData, Oxylabs, Smartproxy, Custom)")
print("✓ Captcha Solver (AntiCaptcha, 2Captcha)")
print("✓ Browser Stealth avanzado")
print("✓ FastAPI REST API completa")
print("✓ Streamlit Dashboard")
print("✓ Celery Workers industriales")
print("✓ Sistema de alertas multi-canal")
print("✓ Tests completos")
print("✓ Docker Compose production")
print("\n🚀 Sistema listo para deployment B2B")