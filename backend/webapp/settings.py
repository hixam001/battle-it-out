# SPDX-License-Identifier: AGPL-3.0-only
"""PostgreSQL web application; engine workers remain separate."""
import os
from pathlib import Path
from urllib.parse import urlsplit
from django.core.exceptions import ImproperlyConfigured

ROOT = Path(__file__).resolve().parents[2]
DEBUG = os.environ.get('BIO_WEB_DEBUG') == '1'
SECRET_KEY = os.environ.get('BIO_WEB_SECRET_KEY')
if not SECRET_KEY:
    raise ImproperlyConfigured('Set BIO_WEB_SECRET_KEY to a private random value')
ALLOWED_HOSTS = os.environ.get('BIO_WEB_HOSTS', 'localhost,127.0.0.1,testserver').split(',')
ROOT_URLCONF = 'backend.webapp.urls'
WSGI_APPLICATION = 'backend.webapp.wsgi.application'
INSTALLED_APPS = ['django.contrib.auth', 'django.contrib.contenttypes', 'django.contrib.sessions',
                  'rest_framework', 'backend.webapp']
MIDDLEWARE = ['backend.webapp.api_errors.APIResponseMiddleware',
              'django.middleware.security.SecurityMiddleware', 'django.contrib.sessions.middleware.SessionMiddleware',
              'django.middleware.common.CommonMiddleware', 'django.middleware.csrf.CsrfViewMiddleware',
              'django.contrib.auth.middleware.AuthenticationMiddleware', 'django.middleware.clickjacking.XFrameOptionsMiddleware']
DATABASES = {'default': {'ENGINE': 'django.db.backends.postgresql',
    'NAME': os.environ.get('BIO_PGDATABASE', 'battle_it_out'), 'USER': os.environ.get('BIO_PGUSER', 'bio'),
    'PASSWORD': os.environ.get('BIO_PGPASSWORD', ''), 'HOST': os.environ.get('BIO_PGHOST', '127.0.0.1'),
    'PORT': os.environ.get('BIO_PGPORT', '5432'), 'CONN_MAX_AGE': 0}}
DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'
USE_TZ = True
TIME_ZONE = 'UTC'
BIO_DATA_DIR = Path(os.environ.get('BIO_DATA_DIR', ROOT / 'backend/webapp/.state'))
BIO_ENGINE_JAR = Path(os.environ['BIO_ENGINE_JAR']) if os.environ.get('BIO_ENGINE_JAR') else None
# Dotted path of `sender(email=..., token=..., expires_in=...)`. No email provider is chosen; unset sends nothing.
BIO_VERIFICATION_SENDER = os.environ.get('BIO_VERIFICATION_SENDER') or None
# Dotted path of `sender(email=..., tournament_id=..., code=..., expires_at=...)`; unset returns codes to staff only.
BIO_INVITATION_SENDER = os.environ.get('BIO_INVITATION_SENDER') or None
# Dotted path of `sender(email=..., token=..., expires_in=...)` for password reset links; unset sends nothing.
BIO_PASSWORD_RESET_SENDER = os.environ.get('BIO_PASSWORD_RESET_SENDER') or None


def source_url(value):
    """The address where network users can get the deployed source (AGPL-3.0 section 13), or None."""
    if not value:
        return None
    parts = urlsplit(value)
    if (len(value) > 500 or parts.scheme not in ('http', 'https') or not parts.hostname or parts.username
            or parts.password or any(character <= ' ' for character in value)):
        raise ImproperlyConfigured('BIO_SOURCE_URL must be an http or https address without credentials or spaces.')
    return value


BIO_SOURCE_URL = source_url(os.environ.get('BIO_SOURCE_URL'))
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = 'Lax'
SESSION_COOKIE_SECURE = not DEBUG
CSRF_COOKIE_SECURE = not DEBUG
CSRF_FAILURE_VIEW = 'backend.webapp.api_errors.csrf_failure'
CSRF_TRUSTED_ORIGINS = os.environ.get('BIO_WEB_ORIGINS', 'http://localhost:5173,http://127.0.0.1:5173').split(',') if DEBUG else os.environ.get('BIO_WEB_ORIGINS', '').split(',') if os.environ.get('BIO_WEB_ORIGINS') else []
SECURE_CONTENT_TYPE_NOSNIFF = True
X_FRAME_OPTIONS = 'DENY'
DATA_UPLOAD_MAX_MEMORY_SIZE = 512 * 1024
FILE_UPLOAD_MAX_MEMORY_SIZE = 256 * 1024
# Replace Django's default console and exception-email handlers. Its runserver
# access logger has a separate handler and otherwise includes the raw query string.
LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'formatters': {'private_django': {'()': 'backend.webapp.service_logging.DjangoServiceFormatter'}},
    'handlers': {'private_django': {'class': 'logging.StreamHandler', 'formatter': 'private_django'}},
    'loggers': {
        'django': {'handlers': ['private_django'], 'level': 'WARNING', 'propagate': False},
        'django.server': {'handlers': ['private_django'], 'level': 'WARNING', 'propagate': False},
    },
}
REST_FRAMEWORK = {'DEFAULT_AUTHENTICATION_CLASSES': ['rest_framework.authentication.SessionAuthentication'],
                  'DEFAULT_PERMISSION_CLASSES': ['rest_framework.permissions.IsAuthenticated'],
                  'DEFAULT_RENDERER_CLASSES': ['rest_framework.renderers.JSONRenderer'],
                  'DEFAULT_PARSER_CLASSES': ['backend.webapp.json_input.SafeJSONParser',
                                             'rest_framework.parsers.FormParser',
                                             'rest_framework.parsers.MultiPartParser'],
                  'EXCEPTION_HANDLER': 'backend.webapp.api_errors.exception_handler'}
AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator'},
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},
]
