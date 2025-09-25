from django.contrib import admin
from django.urls import path, include
from agendamento import views as agendamento_views

urlpatterns = [
    path('admin/', admin.site.urls),
    path('api/webhook/<str:instance_name>/', agendamento_views.webhook, name='webhook_with_instance'),
    path('api/webhook/', agendamento_views.webhook, name='webhook_without_instance'),
]
