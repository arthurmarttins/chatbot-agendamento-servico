# seed_data.py

import os
import django

def create_test_data():
    """Cria um usuário, um negócio e serviços de exemplo."""

    # As importações de modelos devem vir depois de django.setup()
    from agendamento.models import User, Business, Service, ServiceVariant

    print("Criando dados de teste...")
    
    # Cria um usuário para ser o proprietário
    try:
        user = User.objects.get(email='sandra@email.com')
        print("Usuário 'sandra' já existe. Usando o existente.")
    except User.DoesNotExist:
        # AQUI ESTÁ A CORREÇÃO. O campo password_hash é um campo simples.
        # Não precisamos de um método de encriptação aqui.
        user = User.objects.create(
            email='sandra@email.com',
            name='Sandra',
            password_hash='senha_secreta_facil_de_lembrar',
            role='provider'
        )
        print("Usuário 'sandra' criado com sucesso!")

    # Cria o negócio e associa ao usuário
    try:
        business = Business.objects.get(name='SalaoDeSandra')
        print("Negócio 'SalaoDeSandra' já existe. Usando o existente.")
    except Business.DoesNotExist:
        business = Business.objects.create(
            name='SalaoDeSandra',
            address='Rua dos Amores, 123',
            phone='557398473030',
            owner=user
        )
        print("Negócio 'SalaoDeSandra' criado com sucesso!")

    # Cria os serviços principais
    try:
        service_corte = Service.objects.get(name='Corte de Cabelo', business=business)
        print("Serviço 'Corte de Cabelo' já existe.")
    except Service.DoesNotExist:
        service_corte = Service.objects.create(
            name='Corte de Cabelo',
            business=business
        )
        # Cria as variações para o serviço de corte
        ServiceVariant.objects.get_or_create(
            service=service_corte,
            name='Cabelo Curto',
            price=50.00,
            duration_minutes=30
        )
        ServiceVariant.objects.get_or_create(
            service=service_corte,
            name='Cabelo Longo',
            price=80.00,
            duration_minutes=60
        )
        print("Serviço 'Corte de Cabelo' e variantes criados com sucesso!")

    print("\nDados de teste criados com sucesso! Verifique o painel administrativo.")

if __name__ == '__main__':
    # Configura o ambiente Django
    os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
    django.setup()
    create_test_data()