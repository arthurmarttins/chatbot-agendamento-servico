# agendamento/evolution_api.py

import os
import requests

class EvolutionAPI:
    def __init__(self):
        # As credenciais agora são lidas aqui
        self.base_url = os.environ.get('EVO_BASE_URL')
        self.api_key = os.environ.get('AUTHENTICATION_API_KEY')
        self.headers = {
            'apikey': self.api_key,
            'Content-Type': 'application/json'
        }

    def send_message(self, instance_name, number, text):
        url = f'{self.base_url}/message/sendText/{instance_name}'
        payload = {
            'number': number,
            'text': text,
        }
        try:
            response = requests.post(url=url, json=payload, headers=self.headers)
            print("DEBUG Evolution API Response:", response.json())
            return response.json()
        except requests.exceptions.RequestException as e:
            print("DEBUG Evolution API Error:", e)
            return {"status": "error", "message": str(e)}