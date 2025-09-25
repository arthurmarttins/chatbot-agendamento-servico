from rest_framework import serializers
from .models import User, Client, Service, ServiceVariant, Appointment, WorkingHours

class UserSerializer(serializers.ModelSerializer):
    """
    Serializador para o modelo User.
    Inclui apenas os campos necessários para a API.
    """
    class Meta:
        model = User
        fields = ['id', 'name']

class ClientSerializer(serializers.ModelSerializer):
    """
    Serializador para o modelo Client.
    """
    class Meta:
        model = Client
        fields = ['id', 'name']

class ServiceSerializer(serializers.ModelSerializer):
    """
    Serializador para o modelo Service.
    """
    class Meta:
        model = Service
        fields = ['id', 'name']

class ServiceVariantSerializer(serializers.ModelSerializer):
    """
    Serializador para o modelo ServiceVariant.
    """
    service_name = serializers.CharField(source='service.name', read_only=True)
    
    class Meta:
        model = ServiceVariant
        fields = ['id', 'name', 'price', 'duration_minutes', 'service_name']

class AppointmentSerializer(serializers.ModelSerializer):
    """
    Serializador para o modelo Appointment.
    Inclui informações aninhadas do serviço e do cliente.
    """
    client = ClientSerializer(read_only=True)
    service_variant = ServiceVariantSerializer(read_only=True)
    
    class Meta:
        model = Appointment
        fields = ['id', 'start_time', 'end_time', 'status', 'client', 'service_variant']

class WorkingHoursSerializer(serializers.ModelSerializer):
    """
    Serializador para o modelo WorkingHours.
    Permite aos provedores gerenciar seus horários de trabalho.
    """
    provider = serializers.PrimaryKeyRelatedField(read_only=True)

    class Meta:
        model = WorkingHours
        fields = ['id', 'date', 'start_time', 'end_time', 'provider']
