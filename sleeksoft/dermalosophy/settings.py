"""
Settings của dự án Dermalosophy.

Dự án chạy chung VPS với một dự án Django khác, nên mọi thứ có thể "đụng" nhau đều được tách riêng:
- chỉ đọc .env nằm cạnh manage.py và bắt buộc PROJECT_NAME=dermalosophy (chặn dùng nhầm .env của dự án kia)
- giá trị trong .env luôn GHI ĐÈ biến môi trường có sẵn trên server
- static / media nằm trong thư mục của chính dự án
- tên cookie session / csrf riêng
"""

from pathlib import Path
import mimetypes
import os

from django.core.exceptions import ImproperlyConfigured

# Windows không có sẵn kiểu .webp/.avif -> server gửi "octet-stream" và trình duyệt tải ảnh về thay vì hiển thị
mimetypes.add_type('image/webp', '.webp')
mimetypes.add_type('image/avif', '.avif')
mimetypes.add_type('image/svg+xml', '.svg')

PROJECT_NAME = 'dermalosophy'

# Build paths inside the project like this: BASE_DIR / 'subdir'.
BASE_DIR = Path(__file__).resolve().parent.parent

CKEDITOR_UPLOAD_PATH = "CKeditor/"
# Ảnh chèn trong nội dung (CKEditor) cũng tự chuyển sang WebP khi tải lên
CKEDITOR_STORAGE_BACKEND = "sleekweb.storage.WebpCkeditorStorage"
CKEDITOR_CONFIGS = {
    'default': {
        'toolbar': 'Custom',
        'height': 400,
        'width': '100%',
        'toolbar_Custom': [
            ['Format', 'Font', 'FontSize'],
            ['Bold', 'Italic', 'Underline', 'Strike'],
            ['TextColor', 'BGColor'],
            ['JustifyLeft', 'JustifyCenter', 'JustifyRight', 'JustifyBlock'],
            ['NumberedList', 'BulletedList'],
            ['Outdent', 'Indent'],
            ['Link', 'Unlink', 'Image', 'Embed'],
            ['Undo', 'Redo'],
            ['RemoveFormat', 'Source', 'Maximize'],
        ],
        'fontSize_sizes': '12/12px;14/14px;16/16px;18/18px;20/20px;24/24px;28/28px;32/32px;36/36px;',
        'extraPlugins': ','.join([
            'justify',
            'font',
            'colorbutton',
            'embed',         # để chèn video
            'embedbase',
            'autoembed',
            'image2',        # cải tiến hiển thị ảnh
        ]),
        'removePlugins': 'image',  # bỏ plugin ảnh mặc định nếu dùng image2
        'allowedContent': True,    # cho phép tất cả các thẻ HTML (cần thiết cho justify, font-size...)
    }
}


DATA_UPLOAD_MAX_NUMBER_FILES = 200  # tải nhiều ảnh gallery cùng lúc
DATA_UPLOAD_MAX_MEMORY_SIZE = 10485760  # Ví dụ cho phép tải lên 10MB
FILE_UPLOAD_MAX_MEMORY_SIZE = 10485760  # Tương tự cho file upload

import environ

env = environ.Env()
ENV_FILE = BASE_DIR / '.env'
if not ENV_FILE.is_file():
    raise ImproperlyConfigured(f'Không tìm thấy file cấu hình {ENV_FILE}')
# overwrite=True: giá trị trong .env của dự án này thắng mọi biến môi trường đã export sẵn trên server
environ.Env.read_env(str(ENV_FILE), overwrite=True)
if env('PROJECT_NAME', default='') != PROJECT_NAME:
    raise ImproperlyConfigured(
        f'{ENV_FILE} không phải .env của dự án "{PROJECT_NAME}" (thiếu hoặc sai dòng PROJECT_NAME={PROJECT_NAME}). '
        'Có thể bạn đang dùng nhầm .env của dự án khác.')

DEBUG = env.bool('DEBUG', default=False)
SECRET_KEY = env('SECRET_KEY')
ALLOWED_HOSTS = env.list('ALLOWED_HOSTS')
DOMAIN = env('DOMAIN', default='')

SERVICE_END = env('SERVICE_END', default='').strip()          # YYYY-MM-DD hoặc để trống
SERVICE_CONTACT = env('SERVICE_CONTACT', default='').strip()

EMAIL_BACKEND = 'django.core.mail.backends.smtp.EmailBackend'
EMAIL_HOST = env('EMAIL_HOST')
EMAIL_USE_TLS = env.bool('EMAIL_USE_TLS', default=True)
EMAIL_PORT = env.int('EMAIL_PORT', default=587)
EMAIL_TIMEOUT = 15            # không để form liên hệ bị treo nếu máy chủ mail chậm
EMAIL_HOST_USER = env('EMAIL_HOST_USER')
EMAIL_HOST_PASSWORD = env('EMAIL_HOST_PASSWORD')


# Quick-start development settings - unsuitable for production
# See https://docs.djangoproject.com/en/5.1/howto/deployment/checklist/


# Application definition

INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'django.contrib.sitemaps',
    'sleekweb',
    'ckeditor',
    'ckeditor_uploader',
]

AUTH_USER_MODEL = 'sleekweb.User'

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'sleekweb.service.ServiceMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
    # 'sleekweb.middleware.MaintenanceMiddleware',
    'sleekweb.middleware.Redirect404ToHomeMiddleware',
    # 'sleekweb.middleware.BlockAfterDateMiddleware',
]



ROOT_URLCONF = 'dermalosophy.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [BASE_DIR / "templates"],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.debug',
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
                'sleekweb.context_processors.dm_site',
            ],
        },
    },
]

WSGI_APPLICATION = 'dermalosophy.wsgi.application'


# Database
# https://docs.djangoproject.com/en/5.1/ref/settings/#databases

# DATABASES = {
#     'default': {
#         'ENGINE': 'django.db.backends.sqlite3',
#         'NAME': BASE_DIR / 'db.sqlite3',
#     }
# }

DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.postgresql_psycopg2',
        'NAME': env('NAME_DB'),
        'USER': env('USER_DB'),
        'PASSWORD': env('PASSWORD_DB'),
        'HOST': env('HOST_DB', default='localhost'),
        'PORT': env('PORT_DB', default=''),
    }
}

# Password validation
# https://docs.djangoproject.com/en/5.1/ref/settings/#auth-password-validators

AUTH_PASSWORD_VALIDATORS = [
    {
        'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator',
    },
]


# Internationalization
# https://docs.djangoproject.com/en/5.1/topics/i18n/

LANGUAGE_CODE = 'vi'

TIME_ZONE = 'Asia/Ho_Chi_Minh'

USE_I18N = True

USE_TZ = True


# Static files (CSS, JavaScript, Images)
# https://docs.djangoproject.com/en/5.1/howto/static-files/

STATIC_URL = '/static/'
# Mặc định nằm TRONG thư mục dự án -> collectstatic của dự án này không thể ghi đè static của dự án khác
STATIC_ROOT = env('STATIC_ROOT', default=str(BASE_DIR / 'staticfiles'))
MEDIA_URL = '/upload/'
MEDIA_ROOT = env('MEDIA_ROOT', default=str(BASE_DIR / 'upload'))

# Cookie mang tên riêng -> đăng nhập admin dự án này không đá văng phiên của dự án kia
SESSION_COOKIE_NAME = f'{PROJECT_NAME}_sessionid'

# Bộ nhớ đếm số lần đăng nhập admin sai: lưu ra file để 3 tiến trình gunicorn dùng chung
import tempfile
CACHES = {
    'default': {'BACKEND': 'django.core.cache.backends.locmem.LocMemCache'},
    'login': {'BACKEND': 'django.core.cache.backends.filebased.FileBasedCache',
              'LOCATION': os.path.join(tempfile.gettempdir(), f'{PROJECT_NAME}_login_guard')},
}
CSRF_COOKIE_NAME = f'{PROJECT_NAME}_csrftoken'

# Chạy sau nginx (HTTPS kết thúc ở nginx)
CSRF_TRUSTED_ORIGINS = env.list('CSRF_TRUSTED_ORIGINS', default=[])
SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')
SESSION_COOKIE_SECURE = CSRF_COOKIE_SECURE = env.bool('SECURE_COOKIES', default=False)
# Bật sau khi đã có HTTPS (certbot): tự chuyển http -> https và báo trình duyệt luôn dùng https
SECURE_SSL_REDIRECT = env.bool('SECURE_SSL_REDIRECT', default=False)
SECURE_HSTS_SECONDS = env.int('SECURE_HSTS_SECONDS', default=0)
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = 'same-origin'

LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'formatters': {'p': {'format': f'[{PROJECT_NAME}] %(asctime)s %(levelname)s %(name)s: %(message)s'}},
    'handlers': {'console': {'class': 'logging.StreamHandler', 'formatter': 'p'}},
    'root': {'handlers': ['console'], 'level': 'WARNING'},
}
# Default primary key field type
# https://docs.djangoproject.com/en/5.1/ref/settings/#default-auto-field

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'
