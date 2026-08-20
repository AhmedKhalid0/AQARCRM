"""
Twilio Cloud VoIP Service.
Handles Cloud Outbound Dialing, TwiML generation, and Webhooks for Cloud VoIP.
"""
import logging
from apps.voip.models import VoIPConfig

logger = logging.getLogger(__name__)


class TwilioVoiceService:
    def __init__(self, config=None):
        self.config = config or VoIPConfig.get_solo()
        self.account_sid = self.config.account_sid
        self.auth_token = self.config.auth_token
        self.from_number = self.config.from_number or self.config.company_caller_id

    def originate_call(self, agent_phone_or_client, destination_number, callback_url=None):
        """
        Calls outbound via Twilio REST API.
        """
        if not self.account_sid or not self.auth_token:
            logger.warning("Twilio credentials not configured.")
            return {'status': 'error', 'message': 'Twilio credentials not configured'}

        try:
            import urllib.request
            import urllib.parse
            import base64
            import json

            url = f"https://api.twilio.com/2010-04-01/Accounts/{self.account_sid}/Calls.json"
            
            # Format auth header
            auth_str = f"{self.account_sid}:{self.auth_token}"
            b64_auth = base64.b64encode(auth_str.encode('utf-8')).decode('utf-8')
            
            data = urllib.parse.urlencode({
                'To': destination_number,
                'From': self.from_number,
                'Url': callback_url or 'http://demo.twilio.com/docs/voice.xml',
                'Record': 'true',
            }).encode('utf-8')

            req = urllib.request.Request(url, data=data, method='POST')
            req.add_header('Authorization', f'Basic {b64_auth}')
            req.add_header('Content-Type', 'application/x-www-form-urlencoded')

            with urllib.request.urlopen(req, timeout=5.0) as resp:
                result = json.loads(resp.read().decode('utf-8'))
                return {
                    'status': 'success',
                    'call_sid': result.get('sid'),
                    'twilio_status': result.get('status')
                }
        except Exception as e:
            logger.error(f"Twilio call initiation failed: {str(e)}")
            return {'status': 'error', 'message': str(e)}
