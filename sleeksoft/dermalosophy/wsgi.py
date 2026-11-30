"""WSGI của dự án Dermalosophy (gunicorn: dermalosophy.wsgi:application)."""
import os

from django.core.wsgi import get_wsgi_application

# Ép cố định (không dùng setdefault) để không bao giờ nạp nhầm settings của dự án khác trên cùng VPS
os.environ['DJANGO_SETTINGS_MODULE'] = 'dermalosophy.settings'

application = get_wsgi_application()
