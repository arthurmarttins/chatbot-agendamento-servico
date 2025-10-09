from django.contrib import admin
from django.urls import path, re_path, include
from agendamento import views as agendamento_views

urlpatterns = [
    path('admin/', admin.site.urls),
    # Rota mais flexível: Aceita /api/webhook/SalaoDeSandra/ e /api/webhook/SalaoDeSandra//messages-upsert
    re_path(r'^api/webhook/(?P<instance_name>[\w-]+)/?$', agendamento_views.webhook, name='webhook_with_instance'),
    re_path(r'^api/webhook/(?P<instance_name>[\w-]+)/?(?P<event_name>.*)$', agendamento_views.webhook, name='webhook_with_event'),
]