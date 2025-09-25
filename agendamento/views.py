# Em views.py

from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
import json
import redis
from datetime import datetime, timedelta, date
from django.utils import timezone
import traceback # Import para debug detalhado

from .models import Business, Service, ServiceVariant, Appointment, User, Client, WorkingHours
from .api_clients import EvolutionAPI, GeminiClient

# Conexão com o Redis
redis_client = redis.StrictRedis(host='localhost', port=6379, db=0, decode_responses=True)

# --- FUNÇÕES AUXILIARES DE CONTEXTO ---
def get_user_context(phone):
    context = redis_client.hgetall(f"{phone}:context")
    return context if context else {}

def save_user_context(phone, context):
    """Salva o contexto no Redis de forma segura."""
    if not context:
        redis_client.delete(f"{phone}:context")
    else:
        # Garante que o mapping contenha apenas strings e filtra valores None
        mapping = {k: str(v) for k, v in context.items() if v is not None and k is not None}
        if mapping:
            # Usa hset com mapping, que é a forma moderna e segura
            redis_client.hset(f"{phone}:context", mapping=mapping)

# --- FUNÇÕES "FERRAMENTA" (As mesmas de antes) ---

def handle_show_services(business):
    services = Service.objects.filter(business=business)
    services_list = "\n".join([f"*{s.name}*" for i, s in enumerate(services)])
    return f"Claro! Temos os seguintes serviços disponíveis:\n\n{services_list}\n\nQual deles você gostaria de agendar?"

def handle_show_variants(context, business):
    service_id = context.get('service_id')
    if not service_id:
        return "Ocorreu um erro. O serviço não foi identificado. Por favor, comece novamente."
    variants = ServiceVariant.objects.filter(service_id=service_id)
    if not variants.exists():
        return "Este serviço não possui opções. Podemos continuar."
    variants_list = "\n".join([f"*{v.name}* (R$ {v.price})" for v in variants])
    return f"Para este serviço, temos as seguintes opções:\n\n{variants_list}\n\nQual delas você prefere?"

def get_available_times_for_date(target_date, service_or_variant, business):
    providers = User.objects.filter(business=business, role='provider')
    available_slots = []
    duration = service_or_variant.duration_minutes
    if not duration: return []
    for provider in providers:
        work_schedules = WorkingHours.objects.filter(provider=provider, date=target_date).order_by('start_time')
        for schedule in work_schedules:
            start_dt = timezone.make_aware(datetime.combine(target_date, schedule.start_time))
            end_dt = timezone.make_aware(datetime.combine(target_date, schedule.end_time))
            current_slot_start = start_dt
            while current_slot_start + timedelta(minutes=duration) <= end_dt:
                current_slot_end = current_slot_start + timedelta(minutes=duration)
                is_booked = Appointment.objects.filter(provider_user=provider, start_time__lt=current_slot_end, end_time__gt=current_slot_start).exists()
                if not is_booked and current_slot_start > timezone.now():
                    available_slots.append({'time': current_slot_start.strftime('%H:%M'), 'provider_id': provider.id, 'provider_name': provider.name, 'start_time': current_slot_start.isoformat(), 'end_time': current_slot_end.isoformat()})
                current_slot_start += timedelta(minutes=15)
    unique_times = sorted(list({slot['time']: slot for slot in available_slots}.values()), key=lambda x: x['time'])
    return unique_times[:10]

def handle_show_available_times(context, business):
    variant_id, service_id, date_str = context.get('variant_id'), context.get('service_id'), context.get('date')
    if not (variant_id or service_id) or not date_str: return "Preciso saber o serviço e a data antes de procurar horários."
    try:
        target_date = datetime.strptime(date_str, '%d/%m/%Y').date()
    except ValueError:
        return "A data que você informou não parece válida. Use o formato dd/mm/aaaa."
    service_obj = ServiceVariant.objects.get(id=variant_id) if variant_id else Service.objects.get(id=service_id)
    available_times = get_available_times_for_date(target_date, service_obj, business)
    if not available_times: return f"Puxa, não encontrei horários para {date_str}. Gostaria de tentar outra data?"
    time_map = {item['time']: json.dumps(item) for item in available_times}
    redis_client.hmset(f"{context['phone']}:times", time_map)
    times_list = "\n".join([f"*{item['time']}h* com {item['provider_name']}" for item in available_times])
    return f"Ótimo! Para o dia {date_str}, encontrei estes horários:\n\n{times_list}\n\nQual horário você prefere?"

def handle_show_confirmation(context):
    return (f"Perfeito! Confirme os detalhes:\n\n"
            f"Serviço: *{context.get('variant_name') or context.get('service_name')}*\n"
            f"Data: *{context.get('date')}*\n"
            f"Horário: *{context.get('time')}h*\n"
            f"Profissional: *{context.get('provider_name')}*\n\n"
            f"Está tudo certo? (Sim/Não)")

def handle_save_appointment(context, client, business):
    try:
        provider = User.objects.get(id=context['provider_id'])
        service_variant = ServiceVariant.objects.get(id=context['variant_id']) if context.get('variant_id') else None
        Appointment.objects.create(business=business, client=client, provider_user=provider, service=service_variant.service if service_variant else Service.objects.get(id=context['service_id']), service_variant=service_variant, start_time=datetime.fromisoformat(context['start_time']), end_time=datetime.fromisoformat(context['end_time']), status='confirmed')
        return "Agendamento confirmado com sucesso! ✅\n\nAguardamos você!"
    except Exception as e:
        print(f"Erro ao salvar agendamento: {e}")
        return "Ocorreu um erro ao salvar seu agendamento. Tente novamente."

# --- O WEBHOOK COM DEBUGGING ---
@csrf_exempt
def webhook(request, instance_name=None, event_name=None):
    if request.method != 'POST': return JsonResponse({'status': 'invalid method'}, status=405)

    try:
        data = json.loads(request.body)
        if data.get('event') != 'messages.upsert' or not data.get('data'):
            return JsonResponse({'status': 'not a message'}, status=200)

        message_payload = data['data']
        sender_phone = message_payload['key']['remoteJid'].split('@')[0]
        message_text = message_payload.get('message', {}).get('conversation', '').strip()
        push_name = message_payload.get('pushName')

        if not message_text or message_payload.get('key', {}).get('fromMe', False):
            return JsonResponse({'status': 'ignored'}, status=200)

        business = Business.objects.get(name__iexact=data.get('instance'))
        api_client = EvolutionAPI()
        gemini_client = GeminiClient()
        
        context = get_user_context(sender_phone)
        context['phone'] = sender_phone

        services = Service.objects.filter(business=business)
        services_names = ", ".join([f"{s.name} (ID: {s.id})" for s in services])
        
        # --- DEBUGGING LOG ---
        print("\n--- INICIANDO DEBUG ---")
        print(f"Mensagem recebida: '{message_text}'")
        
        decision = gemini_client.decide_next_step(
            user_message=message_text,
            appointment_context=context,
            services_names=services_names,
            business_name=business.display_name
        )
        
        # --- DEBUGGING LOG ---
        print(f"--- DECISÃO DA GEMINI ---")
        print(decision)
        print(f"Tipo da variável 'decision': {type(decision)}")
        # ----------------------

        # Adicionando um try/except mais específico aqui para isolar o erro
        try:
            action = decision.get("next_action")
            updated_context = decision.get("updated_context", {})
            response_message = decision.get("response_message")

            # --- DEBUGGING LOG ---
            print(f"Ação extraída: {action}")
            print(f"Contexto atualizado: {updated_context}")
            # ----------------------

            if action == 'show_services': response_message = handle_show_services(business)
            elif action == 'show_variants': response_message = handle_show_variants(updated_context, business)
            elif action == 'show_available_times': response_message = handle_show_available_times(updated_context, business)
            elif action == 'show_confirmation':
                if updated_context.get('time'):
                    time_details_str = redis_client.hget(f"{sender_phone}:times", updated_context['time'])
                    if time_details_str: updated_context.update(json.loads(time_details_str))
                response_message = handle_show_confirmation(updated_context)
            elif action == 'save_appointment':
                client, _ = Client.objects.get_or_create(phone_number=sender_phone, defaults={'name': push_name})
                response_message = handle_save_appointment(updated_context, client, business)
                updated_context = {}
            elif action == 'handle_cancellation':
                updated_context = {}
                redis_client.delete(f"{sender_phone}:times")
            
            save_user_context(sender_phone, updated_context)
            
            if response_message:
                api_client.send_message(business.name, sender_phone, response_message)

        except Exception as inner_e:
            # Se o erro acontecer aqui dentro, teremos um log muito mais detalhado
            print("--- ERRO OCORREU DENTRO DO BLOCO DE AÇÕES ---")
            print(f"Erro: {inner_e}")
            print(traceback.format_exc()) # Imprime o traceback completo
            raise inner_e # Re-levanta a exceção para o bloco externo pegar

        return JsonResponse({'status': 'success'}, status=200)

    except Business.DoesNotExist:
        return JsonResponse({'error': 'Business instance not found'}, status=404)
    except Exception as e:
        print(f"Erro inesperado no webhook: {e}")
        print(f"--- TRACEBACK COMPLETO DO ERRO ---")
        print(traceback.format_exc())
        # --------------------------------------
        return JsonResponse({'error': 'Internal server error'}, status=500)