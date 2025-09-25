# Em api_clients.py

import os
import requests
import json
import re

# NOVAS IMPORTAÇÕES PARA O VERTEX AI
import vertexai
from vertexai.generative_models import GenerativeModel, GenerationConfig

from django.utils import timezone
from .prompts import CHATBOT_PROMPT_V2

# -------------------------------------------------------------------
# !! IMPORTANTE !!
# PREENCHA COM OS DADOS DO SEU PROJETO GOOGLE CLOUD
GOOGLE_CLOUD_PROJECT = "gen-lang-client-0553504211"  # ID do seu projeto
GOOGLE_CLOUD_LOCATION = "us-central1"     # Região (pode manter esta)
# -------------------------------------------------------------------

class EvolutionAPI:
    def __init__(self):
        self.base_url = os.environ.get('EVO_BASE_URL')
        self.api_key = os.environ.get('AUTHENTICATION_API_KEY')
        self.headers = {'apikey': self.api_key, 'Content-Type': 'application/json'}

    def send_message(self, instance_name, number, text):
        url = f'{self.base_url}/message/sendText/{instance_name}'
        payload = {"number": str(number), "text": text}
        try:
            response = requests.post(url=url, json=payload, headers=self.headers)
            response.raise_for_status() 
            return response.json()
        except requests.exceptions.RequestException as e:
            print(f"Erro ao enviar mensagem via Evolution API: {e}")
            return {"status": "error", "message": str(e)}

# --- NOVA CLASSE GEMINI CLIENT USANDO VERTEX AI ---
class GeminiClient:
    def __init__(self):
        try:
            vertexai.init(project=GOOGLE_CLOUD_PROJECT, location=GOOGLE_CLOUD_LOCATION)
            
            # --- CORREÇÃO FINAL DO MODELO ---
            # Usando um modelo estável e amplamente disponível que funciona para texto.
            self.model = GenerativeModel('gemini-1.0-pro-vision')
            # ----------------------------------

        except Exception as e:
            print(f"ERRO: Falha ao inicializar o Vertex AI. Verifique se você rodou 'gcloud auth application-default login' e se o nome do projeto está correto.")
            raise e

    def decide_next_step(self, user_message, appointment_context, services_names, business_name):
        current_date = timezone.now().strftime('%d/%m/%Y')
        context_str = json.dumps(appointment_context, indent=2)
        prompt = CHATBOT_PROMPT_V2.format(
            business_name=business_name,
            current_date=current_date,
            services_names=services_names,
            appointment_context=context_str,
            user_message=user_message
        )
        
        generation_config = GenerationConfig(
            response_mime_type="application/json",
            temperature=0.2
        )
        
        response = None
        try:
            response = self.model.generate_content(
                prompt,
                generation_config=generation_config
            )
            
            response_text = response.text
            match = re.search(r'\{.*\}', response_text, re.DOTALL)
            if match:
                clean_json_str = match.group(0)
                decision = json.loads(clean_json_str)
                return decision
            else:
                raise ValueError("Nenhum JSON válido encontrado na resposta da Gemini/Vertex AI.")

        except Exception as e:
            print(f"Erro ao processar decisão da Gemini/Vertex AI: {e}")
            print(f"Resposta bruta recebida: {getattr(response, 'text', 'N/A')}")
            return {
                "next_action": "clarify_confusion",
                "updated_context": appointment_context,
                "response_message": "Desculpe, meu sistema de IA está com problemas no momento. Por favor, tente novamente mais tarde."
            }