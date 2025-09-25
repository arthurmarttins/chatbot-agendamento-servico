# agendamento/urls.py

from django.urls import re_path
from . import views

urlpatterns = [
    re_path(r'^webhook/?(?P<instance_name>[\w-]*)?/?(?P<event_name>.*)$', views.webhook, name='webhook'),
]