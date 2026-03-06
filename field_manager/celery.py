import os
from celery import Celery

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'field_manager.settings')

app = Celery('field_manager')
app.config_from_object('django.conf:settings', namespace='CELERY')
app.autodiscover_tasks()
