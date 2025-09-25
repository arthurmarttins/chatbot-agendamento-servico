from rest_framework import viewsets, generics, permissions
from .models import Appointment, WorkingHours, Service, ServiceVariant
from .serializers import (
    AppointmentSerializer, WorkingHoursSerializer, 
    ServiceSerializer, ServiceVariantSerializer
)
from django.utils import timezone

class AppointmentListView(generics.ListAPIView):
    """
    View para listar os agendamentos de um profissional.
    Permite filtrar por data (hoje ou no futuro).
    """
    serializer_class = AppointmentSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        queryset = Appointment.objects.filter(provider_user=user).order_by('start_time')
        queryset = queryset.filter(start_time__gte=timezone.now())
        return queryset

class WorkingHoursViewSet(viewsets.ModelViewSet):
    """
    ViewSet para gerenciar os horários de trabalho de um profissional.
    Permite listar, criar, atualizar e excluir horários.
    """
    serializer_class = WorkingHoursSerializer
    permission_classes = [permissions.IsAuthenticated]
    
    def get_queryset(self):
        return WorkingHours.objects.filter(provider=self.request.user).order_by('date', 'start_time')
    
    def perform_create(self, serializer):
        serializer.save(provider=self.request.user)
    
    def perform_update(self, serializer):
        serializer.save()

class ServiceListView(generics.ListAPIView):
    """
    View para listar todos os serviços disponíveis.
    """
    queryset = Service.objects.all()
    serializer_class = ServiceSerializer
    permission_classes = [permissions.IsAuthenticated]

class ServiceVariantListView(generics.ListAPIView):
    """
    View para listar todas as variantes de serviço.
    """
    queryset = ServiceVariant.objects.all()
    serializer_class = ServiceVariantSerializer
    permission_classes = [permissions.IsAuthenticated]
