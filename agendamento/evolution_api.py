from rest_framework import serializers
from .models import User, Client, Service, ServiceVariant, Appointment, WorkingHours
from django.db.models import F
from django.utils import timezone
from datetime import date, timedelta
import os
import requests
import json
import google.generativeai as genai
from .prompts import CHATBOT_PROMPT

class EvolutionAPI:
    """
    Cliente para interagir com a Evolution API.
    """
    def __init__(self):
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
            return response.json()
        except requests.exceptions.RequestException as e:
            return {"status": "error", "message": str(e)}

class GeminiClient:
    """
    Cliente para interagir com a API do Google Gemini para análise de texto.
    """
    def __init__(self):
        self.api_key = os.environ.get('GOOGLE_API_KEY')
        if not self.api_key:
            raise ValueError("GOOGLE_API_KEY não está configurada no .env")
        
        genai.configure(api_key=self.api_key)
        self.model = genai.GenerativeModel('gemini-1.5-pro')

    def get_intent(self, user_message, conversation_state, services_names):
        """
        Analisa a mensagem do usuário e o estado atual para determinar a intenção.
        Retorna a intenção e os dados extraídos.
        """
        # Formata o prompt para o Gemini
        prompt = CHATBOT_PROMPT.format(
            conversation_state=conversation_state,
            services_names=services_names,
            user_message=user_message
        )
        
        try:
            response = self.model.generate_content(prompt, stream=False)
            response_json = json.loads(response.text)
            return response_json
        except Exception as e:
            print(f"Erro ao chamar a API do Gemini: {e}")
            return {"intent": "desconhecido"}
