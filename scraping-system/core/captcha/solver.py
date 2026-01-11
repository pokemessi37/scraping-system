from anticaptchaofficial.recaptchav2proxyless import recaptchaV2Proxyless
from twocaptcha import TwoCaptcha
import time

class CaptchaSolver:
    """Unified captcha solver"""
    
    def __init__(self, config: Dict):
        self.provider = config.get('provider', 'none')
        self.api_key = config.get('api_key')
        
        if self.provider == 'anticaptcha':
            self.solver = recaptchaV2Proxyless()
            self.solver.set_key(self.api_key)
        
        elif self.provider == '2captcha':
            self.solver = TwoCaptcha(self.api_key)
    
    def solve_recaptcha(self, site_key: str, url: str, timeout: int = 120) -> Optional[str]:
        """Solve reCAPTCHA v2"""
        
        if self.provider == 'none':
            logger.warning("No captcha solver configured")
            return None
        
        try:
            if self.provider == 'anticaptcha':
                self.solver.set_website_url(url)
                self.solver.set_website_key(site_key)
                
                token = self.solver.solve_and_return_solution()
                
                if token:
                    logger.info("Captcha solved successfully")
                    return token
            
            elif self.provider == '2captcha':
                result = self.solver.recaptcha(
                    sitekey=site_key,
                    url=url
                )
                
                if result:
                    logger.info("Captcha solved successfully")
                    return result['code']
        
        except Exception as e:
            logger.error(f"Captcha solving failed: {e}")
        
        return None
    
    def detect_captcha(self, html: str) -> Optional[Dict[str, str]]:
        """Detect captcha in HTML"""
        
        captcha_indicators = {
            'recaptcha': [
                'google.com/recaptcha',
                'g-recaptcha',
                'data-sitekey'
            ],
            'hcaptcha': [
                'hcaptcha.com',
                'h-captcha'
            ],
            'cloudflare': [
                'cf-challenge',
                'cloudflare'
            ]
        }
        
        html_lower = html.lower()
        
        for captcha_type, indicators in captcha_indicators.items():
            if any(ind in html_lower for ind in indicators):
                
                # Extract site key
                import re
                sitekey_match = re.search(r'data-sitekey=["\']([^"\']+)["\']', html)
                
                return {
                    'type': captcha_type,
                    'sitekey': sitekey_match.group(1) if sitekey_match else None
                }
        
        return None
