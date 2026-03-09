import os
from pathlib import Path
from urllib.parse import urlparse, parse_qs, unquote

from dotenv import load_dotenv
import dj_database_url

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent.parent

SECRET_KEY = os.getenv('DJANGO_SECRET_KEY', 'django-insecure-field-manager-change-in-production-xyz')

DEBUG = os.getenv('DEBUG', 'True') == 'True'

ALLOWED_HOSTS = os.getenv('ALLOWED_HOSTS', 'localhost,127.0.0.1').split(',')


def parse_pg_url(url):
    """Parse PostgreSQL URL with options/search_path support."""
    parsed = urlparse(url)
    qs = parse_qs(parsed.query)
    config = dj_database_url.parse(url)
    if 'options' in qs:
        config.setdefault('OPTIONS', {})['options'] = unquote(qs['options'][0])
    return config


INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'django_celery_results',
    'rest_framework',
    'rest_framework_simplejwt',
    'authentication',
    'cases',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'field_manager.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [BASE_DIR / 'templates'],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.debug',
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
                'cases.context_processors.wxa_embed',
            ],
        },
    },
]

WSGI_APPLICATION = 'field_manager.wsgi.application'
ASGI_APPLICATION = 'field_manager.asgi.application'

# ── Databases ──────────────────────────────────────────────────────────────
# DB_URL_DJANGO → schema "django"  →  Django system tables
# DB_URL        → schema "public"  →  Application data
DATABASES = {
    'default': parse_pg_url(os.getenv('DB_URL_DJANGO')),
    'app': parse_pg_url(os.getenv('DB_URL')),
}
# Both connections need visibility into both schemas so cross-schema FK constraints
# (admin → users, users → auth_group/auth_permission) can resolve.
# Each connection still creates tables in its own schema (the first one in the path).
DATABASES['default'].setdefault('OPTIONS', {})['options'] = '-csearch_path=django,public'
DATABASES['app'].setdefault('OPTIONS', {})['options'] = '-csearch_path=public,django'

# Keep connections alive between requests (avoids TCP handshake + auth to RDS on every request).
# None = permanent (reconnects only on error); use 600 if behind a load balancer.
DATABASES['default']['CONN_MAX_AGE'] = None
DATABASES['app']['CONN_MAX_AGE']     = None

DATABASE_ROUTERS = ['field_manager.db_router.AppDatabaseRouter']

# Override django.contrib.admin's migration to use db_constraint=False on the
# user FK (django_admin_log is in 'django' schema, users is in 'public' schema).
MIGRATION_MODULES = {
    'admin': 'field_manager.admin_migrations',
}

# ── Auth ───────────────────────────────────────────────────────────────────
AUTH_USER_MODEL = 'authentication.User'

AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator'},
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},
]

AUTHENTICATION_BACKENDS = ['authentication.backends.UsernameOrEmailBackend']

LOGIN_URL = '/auth/login/'
LOGIN_REDIRECT_URL = '/'
LOGOUT_REDIRECT_URL = '/auth/login/'

from django.contrib.messages import constants as message_constants
MESSAGE_TAGS = {message_constants.ERROR: 'danger'}

# ── i18n ───────────────────────────────────────────────────────────────────
LANGUAGE_CODE = 'en-us'
TIME_ZONE = 'UTC'
USE_I18N = True
USE_TZ = True

# ── Static & Media ─────────────────────────────────────────────────────────
STATIC_URL = 'static/'
STATICFILES_DIRS = [BASE_DIR / 'static']
STATIC_ROOT = BASE_DIR / 'staticfiles'

MEDIA_URL = '/media/'
MEDIA_ROOT = BASE_DIR / 'media'

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

# ── Celery ─────────────────────────────────────────────────────────────────
CELERY_BROKER_URL = os.getenv('REDIS_URL', 'redis://localhost:6379/0')
CELERY_RESULT_BACKEND = 'django-db'
CELERY_ACCEPT_CONTENT = ['json']
CELERY_TASK_SERIALIZER = 'json'
CELERY_RESULT_SERIALIZER = 'json'
CELERY_TIMEZONE = 'UTC'
CELERY_TASK_TRACK_STARTED = True
CELERY_TASK_TIME_LIMIT = 30 * 60

# ── DRF ────────────────────────────────────────────────────────────────────
REST_FRAMEWORK = {
    'DEFAULT_AUTHENTICATION_CLASSES': (
        'rest_framework_simplejwt.authentication.JWTAuthentication',
    ),
    'DEFAULT_PERMISSION_CLASSES': (
        'rest_framework.permissions.IsAuthenticated',
    ),
}

# ── AWS ────────────────────────────────────────────────────────────────────
AWS_ACCESS_KEY_ID = os.getenv('AWS_ACCESS_KEY_ID')
AWS_SECRET_ACCESS_KEY = os.getenv('AWS_SECRET_ACCESS_KEY')
AWS_REGION = os.getenv('AWS_REGION', 'eu-west-1')
DEFAULT_S3_BUCKET = os.getenv('DEFAULT_S3_BUCKET', 'field-manager-media').strip()

# ── AI ─────────────────────────────────────────────────────────────────────
ANTHROPIC_API_KEY = os.getenv('ANTHROPIC_API_KEY')
ANTHROPIC_MODEL = os.getenv('ANTHROPIC_MODEL', 'claude-3-5-sonnet-20241022')

# ── WXO (IBM Watson Orchestrate local developer edition) ────────────────────
# BASE_URL for REST discovery calls (used by resolve_agent_ids helper).
# The ibm-watsonx-orchestrate SDK reads its active profile from
# ~/.orchestrate/ — run `orchestrate env activate --type local` in the
# same environment where the Celery worker runs.
WXO_BASE_URL = os.getenv('WXO_BASE_URL', 'http://localhost:4321/api/v1')
WXO_TOKEN = os.getenv('WXO_TOKEN', '')

# ── WXO Web Chat Embed (Developer Edition) ──────────────────────────────────
# Embeds the official WXO chat widget in demo/anonymous mode.
# Prerequisites:
#   1. orchestrate channels webchat embed --agent-name <name> --env local
#   2. disable anonymous-access security via the wxO-embed-chat-security-tool
# Set WXO_EMBED_ENABLED=true to enable the official web chat embed.
WXO_EMBED_ENABLED          = os.getenv('WXO_EMBED_ENABLED', 'false').lower() == 'true'
WXO_EMBED_HOST_URL         = os.getenv('WXO_EMBED_HOST_URL', 'http://localhost:3000')  # Developer Edition base URL
WXO_EMBED_ORCHESTRATION_ID = os.getenv('WXO_EMBED_ORCHESTRATION_ID', '')
WXO_EMBED_AGENT_ID         = os.getenv('WXO_EMBED_AGENT_ID', '').strip()
WXO_EMBED_AGENT_ENV_ID     = os.getenv('WXO_EMBED_AGENT_ENV_ID', '').strip()

# Agent ID per URL name — fill in the IDs for each operations page.
# URL names come from cases/urls.py (app_name='cases').
WXO_PAGE_AGENTS = {
    'dashboard':         'b8c91a86-f7b0-4e5a-8848-8c9d94e37d2c',
    'case_list':         'b8c91a86-f7b0-4e5a-8848-8c9d94e37d2c',
    'case_detail':       'b8c91a86-f7b0-4e5a-8848-8c9d94e37d2c',
    'case_create':       'b8c91a86-f7b0-4e5a-8848-8c9d94e37d2c',
    'case_update':       'b8c91a86-f7b0-4e5a-8848-8c9d94e37d2c',
    'intervention_list': '',
    'intervention_detail': '',
    'intervention_create': '',
    'intervention_update': '',
    'customer_list':     '',
    'customer_detail':   '',
    'customer_create':   '',
    'media_list':        '',
    'media_gallery':     '',
    'media_ai_detail':   '',
}

# Agent IDs — mirrored from ../wxo-workflow/run_pipeline.py
WXO_AGENTS = [
    {'id': 'bfb56003-e0de-4c31-9243-a6a012bd1b05', 'name': 'output_agent',                       'label': 'Output Agent'},
    {'id': 'd910b4de-d44a-43f6-8ae4-5b8e0363dc37', 'name': 'video_audio_agent',                  'label': 'Video / Audio Analyzer'},
    {'id': '93ed3749-e1c6-4136-98ea-ae8ecd0631b9', 'name': 'image_description_agent',            'label': 'Image Description'},
    {'id': '4e1b17f8-a6ef-4d46-84e2-a0f2ea017b0e', 'name': 'image_agent',                        'label': 'Image Agent'},
    {'id': 'a8cd334a-8120-493f-a52b-109334c92077', 'name': 'doc_spreadsheet_data_unknown_agent', 'label': 'Document / Spreadsheet Analyzer'},
    {'id': 'd052da9d-d47e-45bb-b7a4-24dc9067035e', 'name': 'single_obj_analyzer_agent',          'label': 'Single Object Analyzer'},
    {'id': '1a37594f-0296-4a4b-a6b9-b4357493278a', 'name': 'object_analyzer_agent',              'label': 'Object Analyzer'},
    {'id': 'c9601bb3-4e50-46b4-b14f-ae7417c2e298', 'name': 'obj_reader_agent',                   'label': 'Object Reader'},
    {'id': '4aa9099b-bdb1-40c9-8ff9-424e270b3367', 'name': 'obj_mover_agent',                    'label': 'Object Mover'},
]
