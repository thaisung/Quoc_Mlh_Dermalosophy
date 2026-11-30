from datetime import datetime

from django.conf import settings
from django.shortcuts import render
from django.utils import timezone

OPEN_PATHS = ('/static/', '/upload/', '/robots.txt', '/favicon.ico')


def _end_date():
    raw = getattr(settings, 'SERVICE_END', '')
    if not raw:
        return None
    try:
        return datetime.strptime(raw, '%Y-%m-%d').date()
    except ValueError:
        return None


class ServiceMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response
        self.end = _end_date()

    def __call__(self, request):
        if self.end and timezone.localdate() >= self.end and not request.path.startswith(OPEN_PATHS):
            is_admin = request.path.startswith(('/admin', '/ckeditor'))
            resp = render(request, 'sleekweb/paused.html',
                          {'is_admin': is_admin, 'contact': getattr(settings, 'SERVICE_CONTACT', '')}, status=503)
            resp['Retry-After'] = '86400'
            resp['Cache-Control'] = 'no-store'
            return resp
        return self.get_response(request)
