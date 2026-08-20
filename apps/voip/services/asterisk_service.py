"""
Asterisk Manager Interface (AMI) & Local PBX Service.
Supports FreePBX, Asterisk, and Grandstream GSM Gateways for Click-to-Call and Call Monitoring.
"""
import socket
import logging
from apps.voip.models import VoIPConfig

logger = logging.getLogger(__name__)


class AsteriskAMIService:
    """
    Communicates with Asterisk PBX via AMI TCP socket protocol.
    """

    def __init__(self, config=None):
        self.config = config or VoIPConfig.get_solo()
        self.host = self.config.server_host or '127.0.0.1'
        self.port = self.config.ami_port or 5038
        self.username = self.config.ami_username
        self.secret = self.config.ami_secret
        self.context = self.config.context_name or 'from-internal'

    def _send_ami_command(self, action_dict):
        """Sends raw AMI command over TCP socket and returns response string"""
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            s.settimeout(4.0)
            s.connect((self.host, self.port))
            
            # Read banner
            banner = s.recv(1024).decode('utf-8', errors='ignore')
            
            # Login
            login_cmd = f"Action: Login\r\nUsername: {self.username}\r\nSecret: {self.secret}\r\n\r\n"
            s.sendall(login_cmd.encode('utf-8'))
            login_resp = s.recv(1024).decode('utf-8', errors='ignore')
            
            if 'Response: Success' not in login_resp:
                s.close()
                return {'status': 'error', 'message': f'AMI Login Failed: {login_resp}'}
            
            # Send Action
            cmd_lines = [f"{k}: {v}" for k, v in action_dict.items()]
            cmd_payload = "\r\n".join(cmd_lines) + "\r\n\r\n"
            s.sendall(cmd_payload.encode('utf-8'))
            
            action_resp = s.recv(4096).decode('utf-8', errors='ignore')
            
            # Logoff
            s.sendall(b"Action: Logoff\r\n\r\n")
            s.close()
            
            return {'status': 'success', 'raw_response': action_resp}
        except Exception as e:
            logger.warning(f"AMI Socket connection failed ({self.host}:{self.port}): {str(e)}")
            return {'status': 'error', 'message': str(e)}

    def originate_call(self, agent_extension, destination_number, caller_id=None):
        """
        Executes AMI Action: Originate
        Rings the agent's extension first, and once answered, connects to the destination number.
        """
        caller_id = caller_id or self.config.company_caller_id or '0233445566'
        channel = f"PJSIP/{agent_extension}"
        
        action = {
            'Action': 'Originate',
            'Channel': channel,
            'Context': self.context,
            'Exten': str(destination_number),
            'Priority': '1',
            'CallerID': f'"{caller_id}" <{caller_id}>',
            'Timeout': '30000',
            'Async': 'true',
        }
        
        return self._send_ami_command(action)

    def hangup_call(self, channel):
        """Hangs up an active channel in Asterisk"""
        action = {
            'Action': 'Hangup',
            'Channel': channel
        }
        return self._send_ami_command(action)
