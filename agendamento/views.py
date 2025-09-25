from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
import json
import redis
import os
from django.utils import timezone
from datetime import datetime, timedelta
import re

from .models import Business, ServiceVariant, Service, Appointment, User, Client, WorkingHours
from .evolution_api import EvolutionAPI

# Conexão com o Redis
redis_client = redis.StrictRedis(host='localhost', port=6379, db=0)

# --- Constantes ---
AGENDAR_COMMANDS = ['agendar', 'agendamento', 'marcar', 'horário', 'marcar horário', 'agend', 'marca', 'agenda']
CANCELAR_COMMANDS = ['cancelar', 'c', 'parar', 'sair', 'voltar']
CONFIRMAR_COMMANDS = ['1', 'sim', 'confirmar']
ALTERAR_COMMANDS = ['2', 'não', 'alterar']
EMOJI_NUMBERS = ['1️⃣', '2️⃣', '3️⃣', '4️⃣', '5️⃣', '6️⃣', '7️⃣', '8️⃣', '9️⃣', '🔟']

def get_emoji_number(number):
    """
    Retorna o emoji correspondente ao número, se disponível.
    """
    if number <= len(EMOJI_NUMBERS):
        return EMOJI_NUMBERS[number - 1]
    return str(number)

def format_date_pt(date_obj):
    """
    Formata um objeto datetime.date para uma string em português.
    """
    dias_semana_pt = {
        'Monday': 'Segunda-feira', 'Tuesday': 'Terça-feira', 'Wednesday': 'Quarta-feira',
        'Thursday': 'Quinta-feira', 'Friday': 'Sexta-feira', 'Saturday': 'Sábado', 'Sunday': 'Domingo',
    }
    meses_pt = {
        'January': 'Janeiro', 'February': 'Fevereiro', 'March': 'Março', 'April': 'Abril',
        'May': 'Maio', 'June': 'Junho', 'July': 'Julho', 'August': 'Agosto',
        'September': 'Setembro', 'October': 'Outubro', 'November': 'Novembro', 'December': 'Dezembro',
    }
    day_of_week = dias_semana_pt[date_obj.strftime('%A')]
    month = meses_pt[date_obj.strftime('%B')]
    return f"{day_of_week}, {date_obj.day} de {month}"


def get_available_dates_from_db(service_variant, business):
    """
    Busca as próximas 7 datas com horários disponíveis para um serviço.
    """
    available_dates = []
    today = timezone.now().date()
    
    for i in range(30):
        current_date = today + timedelta(days=i)
        
        if WorkingHours.objects.filter(date=current_date, provider__business=business).exists():
            if get_available_times(current_date, service_variant, business):
                available_dates.append(current_date)
    
    return available_dates[:7]


def get_available_times(date, service_variant, business):
    """
    Retorna os horários disponíveis para uma data, serviço e salão específicos.
    """
    available_times = []
    duration = service_variant.duration_minutes
    if duration is None:
        return []

    providers_with_hours = User.objects.filter(
        role='provider',
        workinghours__date=date,
        business=business
    ).distinct()

    for provider in providers_with_hours:
        work_schedules = WorkingHours.objects.filter(provider=provider, date=date).order_by('start_time')
        booked_appointments = Appointment.objects.filter(
            provider_user=provider,
            start_time__date=date
        ).order_by('start_time')

        for work_schedule in work_schedules:
            work_start = datetime.combine(date, work_schedule.start_time)
            work_end_dt = datetime.combine(date, work_schedule.end_time)
            current_time = work_start

            while current_time + timedelta(minutes=duration) <= work_end_dt:
                end_time_slot = current_time + timedelta(minutes=duration)
                
                is_booked = False
                for appt in booked_appointments:
                    if (appt.start_time.astimezone() < timezone.make_aware(end_time_slot) and
                        timezone.make_aware(current_time) < appt.end_time.astimezone()):
                        is_booked = True
                        break
                
                if not is_booked:
                    available_times.append({
                        'time': current_time.strftime('%H:%M'),
                        'provider_id': str(provider.id),
                        'provider_name': provider.name,
                        'start_time': current_time.isoformat(),
                        'end_time': end_time_slot.isoformat(),
                        'service_id': str(service_variant.id),
                        'service_name': service_variant.name,
                        'price': str(service_variant.price),
                        'date': date.isoformat()
                    })
                
                current_time += timedelta(minutes=duration)
    
    unique_times = {}
    for item in available_times:
        if item['time'] not in unique_times:
            unique_times[item['time']] = item
    
    return list(unique_times.values())


# --- Lógica de Estados do Chatbot ---
class ChatbotFlowHandler:
    def __init__(self, sender_phone, business, push_name, api_client):
        self.sender_phone = sender_phone
        self.business = business
        self.push_name = push_name
        self.api_client = api_client
        self.state = redis_client.get(sender_phone)
        self.state = self.state.decode('utf-8') if self.state else 'start'

    def send_response(self, message):
        self.api_client.send_message(self.business.name, self.sender_phone, message)

    def set_state(self, new_state):
        redis_client.set(self.sender_phone, new_state)

    def clear_flow_data(self):
        """Limpa apenas os dados de estado do Redis, sem enviar mensagem."""
        keys_to_delete = [
            f"{self.sender_phone}:services", f"{self.sender_phone}:variants",
            f"{self.sender_phone}:dates", f"{self.sender_phone}:times",
            f"{self.sender_phone}:chosen_service", f"{self.sender_phone}:final_appointment_data"
        ]
        redis_client.delete(*keys_to_delete)
        self.set_state('start')

    def reset_flow(self):
        """Reseta o fluxo e envia a mensagem de cancelamento."""
        self.clear_flow_data()
        self.send_response("Agendamento cancelado. Para começar novamente, digite 'agendar'.")

    def handle_message(self, message_text):
        if message_text in CANCELAR_COMMANDS and self.state not in ['waiting_for_confirmation', 'waiting_for_final_name']:
            self.reset_flow()
            return
        
        # Lógica de transição de estados
        if self.state == 'start':
            self.handle_start()
        elif self.state == 'waiting_for_command':
            self.handle_waiting_for_command(message_text)
        elif self.state == 'waiting_for_service_selection':
            self.handle_service_selection(message_text)
        elif self.state == 'waiting_for_variant_selection':
            self.handle_variant_selection(message_text)
        elif self.state == 'waiting_for_date_selection':
            self.handle_date_selection(message_text)
        elif self.state == 'waiting_for_time_selection':
            self.handle_time_selection(message_text)
        elif self.state == 'waiting_for_confirmation':
            self.handle_confirmation(message_text)
        elif self.state == 'waiting_for_final_name':
            self.handle_final_name(message_text)
        else:
            self.send_response("Desculpe, não entendi. Por favor, digite 'agendar' para começar.")
            self.set_state('waiting_for_command')

    def handle_start(self):
        self.send_response(f"Oi, {self.push_name}! 👋 Sou a assistente virtual do {self.business.display_name} e estou aqui para te ajudar a agendar seu horário. Para começar, é só digitar 'agendar' ✨.")
        self.set_state('waiting_for_command')

    def handle_waiting_for_command(self, message_text):
        if message_text in AGENDAR_COMMANDS:
            services = Service.objects.filter(business=self.business)
            if services.exists():
                services_list = "\n".join([f"{get_emoji_number(i+1)} *{s.name}*" for i, s in enumerate(services)])
                response_message = f"Ótimo! Para começar, me diga qual serviço você procura. Por favor, digite o número do serviço desejado:\n\n{services_list}"
                service_map = {str(i + 1): str(s.id) for i, s in enumerate(services)}
                redis_client.hmset(f"{self.sender_phone}:services", service_map)
                self.set_state('waiting_for_service_selection')
            else:
                response_message = "Ops! Nenhum serviço foi cadastrado para este salão ainda. Por favor, volte mais tarde. 🙏"
                self.set_state('start')
            self.send_response(response_message)
        else:
            self.send_response("Desculpe, não entendi. 😔 Para começar, por favor, digite 'agendar'.")

    def handle_service_selection(self, message_text):
        service_map = redis_client.hgetall(f"{self.sender_phone}:services")
        service_id = service_map.get(message_text.encode('utf-8'))
        if service_id:
            try:
                service = Service.objects.get(id=service_id.decode('utf-8'))
                variants = ServiceVariant.objects.filter(service=service)
                if variants.exists():
                    variants_list = "\n".join([f"{get_emoji_number(i+1)} *{sv.name}*" for i, sv in enumerate(variants)])
                    response_message = f"Excelente! 💖 Para o serviço de *{service.name}*, temos as seguintes opções:\n\n{variants_list}\n\nQual delas você deseja?"
                    variant_map = {str(i + 1): str(sv.id) for i, sv in enumerate(variants)}
                    redis_client.hmset(f"{self.sender_phone}:variants", variant_map)
                    self.set_state('waiting_for_variant_selection')
                else:
                    response_message = "Parece que este serviço não tem opções cadastradas. Por favor, escolha outro da lista. 😊"
                    self.set_state('waiting_for_service_selection')
                self.send_response(response_message)
            except Service.DoesNotExist:
                self.send_response("Hmm, essa opção de serviço não existe. Por favor, escolha um número da lista. 😕")
        else:
            self.send_response("Opção inválida. Por favor, escolha um número da lista. 🧐")

    def handle_variant_selection(self, message_text):
        variant_map = redis_client.hgetall(f"{self.sender_phone}:variants")
        variant_id = variant_map.get(message_text.encode('utf-8'))
        if variant_id:
            try:
                variant = ServiceVariant.objects.get(id=variant_id.decode('utf-8'))
                available_dates = get_available_dates_from_db(variant, self.business)
                if available_dates:
                    dates_list = "\n".join([f"{get_emoji_number(i+1)} *{format_date_pt(d)}*" for i, d in enumerate(available_dates)])
                    response_message = f"Perfeito! ✅ Agora, selecione a data para o seu agendamento:\n\n🗓️ {dates_list}\n\nSe as datas acima não servirem, digite a data desejada (ex: *dd/mm/aaaa*)."
                    date_map = {str(i + 1): d.strftime('%Y-%m-%d') for i, d in enumerate(available_dates)}
                    redis_client.hmset(f"{self.sender_phone}:dates", date_map)
                    redis_client.hmset(f"{self.sender_phone}:chosen_service", {
                        'id': str(variant.id), 'name': variant.name, 'price': str(variant.price),
                        'duration_minutes': str(variant.duration_minutes)
                    })
                    self.set_state('waiting_for_date_selection')
                else:
                    response_message = "Desculpe, não há datas disponíveis para este serviço nos próximos 30 dias. 😔"
                    self.set_state('start')
                self.send_response(response_message)
            except ServiceVariant.DoesNotExist:
                self.send_response("Opção de serviço inválida. Por favor, escolha um número da lista. 🤔")
        else:
            self.send_response("Opção de serviço inválida. Por favor, escolha um número da lista. 🤓")

    def handle_date_selection(self, message_text):
        chosen_date = None
        if message_text.isdigit():
            date_map = redis_client.hgetall(f"{self.sender_phone}:dates")
            chosen_date_str = date_map.get(message_text.encode('utf-8'))
            if chosen_date_str:
                chosen_date = datetime.strptime(chosen_date_str.decode('utf-8'), '%Y-%m-%d').date()
        else:
            try:
                chosen_date = datetime.strptime(message_text, '%d/%m/%Y').date()
            except ValueError:
                self.send_response("Ops! O formato da data está incorreto. 📆 Por favor, digite a data no formato *dd/mm/aaaa* ou escolha um número da lista.")
                return

        if chosen_date and chosen_date < timezone.now().date():
            self.send_response("A data não pode ser retroativa. Por favor, digite uma data válida.")
            return

        if chosen_date:
            chosen_service_data = redis_client.hgetall(f"{self.sender_phone}:chosen_service")
            variant = ServiceVariant.objects.get(id=chosen_service_data[b'id'].decode('utf-8'))
            available_times = get_available_times(chosen_date, variant, self.business)

            if available_times:
                times_list = "\n".join([f"{get_emoji_number(i+1)} *{item['time']}h* ({item['provider_name']})" for i, item in enumerate(available_times[:10])])
                response_message = f"Ótimo! Para *{format_date_pt(chosen_date)}*, temos os seguintes horários disponíveis:\n\n{times_list}\n\nPor favor, digite o número do horário que deseja. ⏰"
                time_map = {str(i + 1): json.dumps(item) for i, item in enumerate(available_times[:10])}
                redis_client.hmset(f"{self.sender_phone}:times", time_map)
                self.set_state('waiting_for_time_selection')
            else:
                response_message = "Desculpe, não há horários disponíveis para esta data. Por favor, escolha outra data."
                self.set_state('waiting_for_date_selection')
            self.send_response(response_message)
        else:
            self.send_response("Data inválida. Por favor, escolha uma data.")

    def handle_time_selection(self, message_text):
        time_map = redis_client.hgetall(f"{self.sender_phone}:times")
        chosen_time_data_json = time_map.get(message_text.encode('utf-8'))
        
        if chosen_time_data_json:
            chosen_time_data = json.loads(chosen_time_data_json)

            try:
                service_variant = ServiceVariant.objects.get(id=chosen_time_data['service_id'])
                full_service_name = f"{service_variant.service.name} - {service_variant.name}"
            except ServiceVariant.DoesNotExist:
                full_service_name = chosen_time_data['service_name']

            redis_client.hmset(f"{self.sender_phone}:final_appointment_data", {
                'service_id': chosen_time_data['service_id'],
                'service_name': full_service_name,
                'price': chosen_time_data['price'],
                'date': chosen_time_data['date'],
                'time': chosen_time_data['time'],
                'provider_name': chosen_time_data['provider_name'],
                'provider_id': chosen_time_data['provider_id'],
                'start_time': chosen_time_data['start_time'],
                'end_time': chosen_time_data['end_time']
            })
            
            response_message = (
                f"Perfeito! Seu agendamento está quase pronto. Por favor, confira os detalhes abaixo:\n\n"
                f"*Serviço:* {full_service_name}\n"
                f"*Valor:* R$ {chosen_time_data['price']}\n"
                f"*Data:* {datetime.strptime(chosen_time_data['date'], '%Y-%m-%d').strftime('%d/%m/%Y')}\n"
                f"*Horário:* {chosen_time_data['time']}\n"
                f"*Profissional:* {chosen_time_data['provider_name']}\n\n"
                f"Para confirmar o seu agendamento, digite *1*.\n"
                f"Para alterar ou cancelar, digite *2*."
            )
            self.set_state('waiting_for_confirmation')
            self.send_response(response_message)
        else:
            self.send_response("Horário inválido. Por favor, escolha um número da lista.")

    def handle_confirmation(self, message_text):
        if message_text in CONFIRMAR_COMMANDS:
            final_data = redis_client.hgetall(f"{self.sender_phone}:final_appointment_data")
            final_data = {k.decode('utf-8'): v.decode('utf-8') for k, v in final_data.items()}
            
            try:
                provider = User.objects.get(id=final_data['provider_id'])
                client, created = Client.objects.get_or_create(phone_number=self.sender_phone, defaults={'name': self.push_name or 'Desconhecido'})
                
                start_time_dt = datetime.fromisoformat(final_data['start_time'])
                end_time_dt = datetime.fromisoformat(final_data['end_time'])
                
                Appointment.objects.create(
                    service_variant=ServiceVariant.objects.get(id=final_data['service_id']),
                    client=client,
                    provider_user=provider,
                    start_time=timezone.make_aware(start_time_dt),
                    end_time=timezone.make_aware(end_time_dt),
                    status='confirmed'
                )
                
                # --- NOVO TRECHO DE MENSAGEM ---
                response_message = (
                    f"✅ Prontinho, {client.name}! Seu agendamento foi confirmado! \n\n"
                    f"Detalhes do seu horário:\n"
                    f"*Serviço:* {final_data['service_name']}\n"
                    f"*Profissional:* {provider.name}\n"
                    f"*Data:* {datetime.strptime(final_data['date'], '%Y-%m-%d').strftime('%d/%m/%Y')}\n"
                    f"*Horário:* {final_data['time']}h"
                )

                if client.name in (self.push_name, 'Desconhecido') or created:
                    response_message += "\n\nComo é seu primeiro agendamento conosco, por favor, me diga seu nome completo para que possamos te identificar corretamente. 😉"
                    self.set_state('waiting_for_final_name')
                else:
                    self.clear_flow_data()
                
                self.send_response(response_message)
            
            except (User.DoesNotExist, ServiceVariant.DoesNotExist, ValueError) as e:
                response_message = f"Ocorreu um erro ao confirmar o agendamento. Por favor, comece de novo digitando 'agendar'."
                self.reset_flow()
                self.send_response(response_message)
        elif message_text in ALTERAR_COMMANDS:
            self.reset_flow()
        else:
            self.send_response("Opção inválida. Por favor, digite '1' para confirmar ou '2' para cancelar.")

    def handle_final_name(self, message_text):
        if message_text:
            try:
                client = Client.objects.get(phone_number=self.sender_phone)
                client.name = message_text.title()
                client.save()
                
                self.send_response(f"Nome atualizado para *{client.name}*!\n\nSeu agendamento foi finalizado com sucesso. Aguardamos você! ✨")
                self.clear_flow_data()
            except Client.DoesNotExist:
                self.send_response("Ocorreu um erro. Por favor, comece de novo digitando 'agendar'.")
                self.reset_flow()
        else:
            self.send_response("Não entendi. Por favor, digite seu nome completo.")


# --- Função Principal do Webhook ---
@csrf_exempt
def webhook(request, instance_name=None, event_name=None):
    if request.method == 'POST':
        data = json.loads(request.body)
        payload_event_name = data.get('event')
        payload_instance_name = data.get('instance')
        
        if payload_event_name == 'messages.upsert' and data.get('data'):
            message_payload = data['data']
            sender_phone = message_payload['key']['remoteJid'].split('@')[0]
            message_text = message_payload.get('message', {}).get('conversation', '').lower().strip()
            push_name = message_payload.get('pushName')
            
            if not message_text:
                return JsonResponse({'status': 'no text message'}, status=200)

            try:
                business = Business.objects.get(name__iexact=payload_instance_name)
            except Business.DoesNotExist:
                EvolutionAPI().send_message(payload_instance_name, sender_phone, "Desculpe, a instância do salão não foi encontrada.")
                return JsonResponse({'status': 'business not found'}, status=200)

            handler = ChatbotFlowHandler(sender_phone, business, push_name, EvolutionAPI())
            handler.handle_message(message_text)

        return JsonResponse({'status': 'success'}, status=200)
    
    return JsonResponse({'status': 'invalid method'}, status=405)