from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .api_views import AppointmentListView, WorkingHoursViewSet, ServiceListView, ServiceVariantListView

# Criando um router para as views que suportam operações CRUD completas
router = DefaultRouter()
router.register(r'working-hours', WorkingHoursViewSet, basename='working-hours')

urlpatterns = [
    # Rota para o ViewSet de WorkingHours (list, create, retrieve, update, delete)
    path('', include(router.urls)),
    
    # Rota para listar agendamentos do profissional
    path('appointments/', AppointmentListView.as_view(), name='appointment-list'),
    
    # Rotas para listar serviços e variantes
    path('services/', ServiceListView.as_view(), name='service-list'),
    path('service-variants/', ServiceVariantListView.as_view(), name='service-variant-list'),
]
