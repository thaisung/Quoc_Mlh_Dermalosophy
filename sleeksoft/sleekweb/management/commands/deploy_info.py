"""In ra các thông số nhận diện dự án đang chạy, để kiểm tra không bị lẫn với dự án khác trên cùng VPS.

    python manage.py deploy_info
"""
import sys

from django.conf import settings
from django.core.management.base import BaseCommand
from django.db import connection


class Command(BaseCommand):
    help = 'Kiểm tra dự án đang chạy đúng thư mục, .env, database, static'

    def handle(self, *args, **opts):
        db = settings.DATABASES['default']
        try:
            with connection.cursor() as c:
                c.execute('select current_database(), current_user')
                db_live = '%s (user %s)' % c.fetchone()
        except Exception as e:  # noqa: BLE001
            db_live = f'KHÔNG KẾT NỐI ĐƯỢC: {e}'
        rows = [
            ('Dự án', settings.PROJECT_NAME),
            ('Thư mục (BASE_DIR)', settings.BASE_DIR),
            ('File .env', settings.ENV_FILE),
            ('Python', sys.executable),
            ('DEBUG', settings.DEBUG),
            ('ALLOWED_HOSTS', ', '.join(settings.ALLOWED_HOSTS)),
            ('Database (cấu hình)', f"{db['NAME']} @ {db['HOST']}:{db['PORT'] or 5432}"),
            ('Database (đang kết nối)', db_live),
            ('STATIC_ROOT', settings.STATIC_ROOT),
            ('MEDIA_ROOT', settings.MEDIA_ROOT),
            ('Cookie session / csrf', f'{settings.SESSION_COOKIE_NAME} / {settings.CSRF_COOKIE_NAME}'),
        ]
        w = max(len(k) for k, _ in rows)
        for k, v in rows:
            self.stdout.write(f'{k.ljust(w)} : {v}')
        base = str(settings.BASE_DIR)
        for name in ('STATIC_ROOT', 'MEDIA_ROOT'):
            if not str(getattr(settings, name)).startswith(base):
                self.stdout.write(self.style.WARNING(f'Chú ý: {name} nằm ngoài thư mục dự án, hãy chắc chắn không trùng với dự án khác.'))
