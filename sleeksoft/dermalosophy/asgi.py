"""ASGI của dự án Dermalosophy."""
import os

from django.core.asgi import get_asgi_application

os.environ['DJANGO_SETTINGS_MODULE'] = 'dermalosophy.settings'

application = get_asgi_application()
