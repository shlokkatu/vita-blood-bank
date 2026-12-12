import os
import logging
import urllib.request
import urllib.parse
import json
from django.conf import settings

logger = logging.getLogger('vitabank.sms')

def send_reservation_token_sms(phone_number, token, patient_name, blood_group, units, expiry_date):
    """
    Dispatches an SMS notification containing the reservation token to the user's mobile number.
    In local development or when SMS_GATEWAY_ENABLED=False, logs cleanly and returns simulated status.
    In production with valid credentials, contacts the configured SMS gateway.
    """
    message_text = (
        f"Vita Blood Bank: Your blood reservation has been accepted. "
        f"Your reference token is {token} for {units}U of {blood_group}. "
        f"Please bring your original doctor's prescription for verification. "
        f"Collection deadline: {expiry_date}."
    )

    enabled = getattr(settings, 'SMS_GATEWAY_ENABLED', False)
    api_key = getattr(settings, 'SMS_API_KEY', '').strip()
    provider = getattr(settings, 'SMS_PROVIDER', 'FAST2SMS').upper()
    sender_id = getattr(settings, 'SMS_SENDER_ID', 'VITABANK')

    # If SMS is not enabled or credentials are missing
    if not enabled or not api_key:
        logger.info(
            f"[SMS GATEWAY SIMULATION - LOCAL DEV]\n"
            f"Recipient: {phone_number}\n"
            f"Message: {message_text}\n"
            f"Status: SMS Gateway not active in local environment. Token visible on User Dashboard."
        )
        return {
            'success': False,
            'simulated': True,
            'message': 'SMS Gateway in simulation mode. Not configured in local environment. Notification preserved in In-App Dashboard.'
        }

    # Production Provider Dispatch (e.g., Fast2SMS for Indian Numbers)
    try:
        clean_phone = phone_number.replace('+', '').replace('-', '').replace(' ', '')
        if clean_phone.startswith('91') and len(clean_phone) > 10:
            clean_phone = clean_phone[-10:]

        if provider == 'FAST2SMS':
            url = "https://www.fast2sms.com/dev/bulkV2"
            headers = {
                'authorization': api_key,
                'Content-Type': 'application/json'
            }
            payload = {
                "route": "q",
                "message": message_text,
                "language": "english",
                "flash": 0,
                "numbers": clean_phone,
            }
            data = json.dumps(payload).encode('utf-8')
            req = urllib.request.Request(url, data=data, headers=headers, method='POST')
            with urllib.request.urlopen(req, timeout=10) as response:
                res_body = json.loads(response.read().decode('utf-8'))
                if res_body.get('return') is True:
                    return {'success': True, 'simulated': False, 'message': 'SMS successfully dispatched.'}
                else:
                    return {'success': False, 'simulated': False, 'message': str(res_body.get('message'))}

        else:
            # Generic REST SMS API interface
            return {
                'success': False,
                'simulated': False,
                'message': f"Provider {provider} configured but custom adapter pending."
            }

    except Exception as e:
        logger.error(f"Failed to dispatch SMS via gateway: {e}")
        return {
            'success': False,
            'simulated': False,
            'message': f"SMS Gateway transmission error: {str(e)}"
        }
