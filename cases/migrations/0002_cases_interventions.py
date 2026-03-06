"""
Migration 0002 — cases app
Creates Case, SiteIntervention, InterventionMedia, CaseAttachment,
Notification, AIJobQueue, AuditLog.
Depends on authentication.0001 (needs User table).
"""
import uuid
import django.db.models.deletion
import django.utils.timezone
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('cases', '0001_initial'),
        ('authentication', '0001_initial'),
    ]

    operations = [
        migrations.CreateModel(
            name='Case',
            fields=[
                ('id', models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ('case_number', models.CharField(max_length=30, unique=True)),
                ('status', models.CharField(
                    choices=[
                        ('opening', 'Opening'),
                        ('assessment', 'Assessment'),
                        ('intervention', 'Intervention'),
                        ('closing', 'Closing'),
                        ('closed', 'Closed'),
                    ],
                    default='opening',
                    max_length=20,
                )),
                ('customer', models.ForeignKey(
                    on_delete=django.db.models.deletion.PROTECT,
                    related_name='cases',
                    to='cases.customer',
                )),
                ('customer_contact', models.ForeignKey(
                    blank=True,
                    null=True,
                    on_delete=django.db.models.deletion.SET_NULL,
                    related_name='contact_cases',
                    to=settings.AUTH_USER_MODEL,
                )),
                ('case_manager', models.ForeignKey(
                    blank=True,
                    null=True,
                    on_delete=django.db.models.deletion.SET_NULL,
                    related_name='managed_cases',
                    to=settings.AUTH_USER_MODEL,
                )),
                ('intervention_type', models.CharField(max_length=100)),
                ('priority', models.CharField(
                    choices=[
                        ('low', 'Low'),
                        ('medium', 'Medium'),
                        ('high', 'High'),
                        ('critical', 'Critical'),
                    ],
                    default='medium',
                    max_length=10,
                )),
                ('site_address', models.TextField()),
                ('site_lat', models.DecimalField(blank=True, decimal_places=7, max_digits=10, null=True)),
                ('site_lng', models.DecimalField(blank=True, decimal_places=7, max_digits=10, null=True)),
                ('title', models.CharField(max_length=255)),
                ('description', models.TextField()),
                ('incident_date', models.DateField(blank=True, null=True)),
                ('estimated_duration', models.IntegerField(blank=True, help_text='Expected duration in minutes', null=True)),
                ('sla_deadline', models.DateTimeField(blank=True, null=True)),
                ('source', models.CharField(
                    choices=[
                        ('manual', 'Manual'),
                        ('email_ai', 'Email AI'),
                        ('customer_portal', 'Customer Portal'),
                        ('api', 'API'),
                    ],
                    default='manual',
                    max_length=20,
                )),
                ('created_at', models.DateTimeField(default=django.utils.timezone.now)),
                ('updated_at', models.DateTimeField(auto_now=True)),
                ('closed_at', models.DateTimeField(blank=True, null=True)),
                ('closure_notes', models.TextField(blank=True, null=True)),
            ],
            options={
                'verbose_name': 'Case',
                'verbose_name_plural': 'Cases',
                'db_table': 'cases',
                'ordering': ['-created_at'],
            },
        ),
        migrations.CreateModel(
            name='SiteIntervention',
            fields=[
                ('id', models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ('case', models.ForeignKey(
                    on_delete=django.db.models.deletion.CASCADE,
                    related_name='interventions',
                    to='cases.case',
                )),
                ('field_technician', models.ForeignKey(
                    on_delete=django.db.models.deletion.PROTECT,
                    related_name='interventions',
                    to=settings.AUTH_USER_MODEL,
                )),
                ('case_manager', models.ForeignKey(
                    on_delete=django.db.models.deletion.PROTECT,
                    related_name='assigned_interventions',
                    to=settings.AUTH_USER_MODEL,
                )),
                ('status', models.CharField(
                    choices=[
                        ('assigned', 'Assigned'),
                        ('in_progress', 'In Progress'),
                        ('completed', 'Completed'),
                        ('cancelled', 'Cancelled'),
                    ],
                    default='assigned',
                    max_length=20,
                )),
                ('assigned_at', models.DateTimeField(default=django.utils.timezone.now)),
                ('scheduled_at', models.DateTimeField(blank=True, null=True)),
                ('site_address', models.TextField(blank=True, null=True)),
                ('site_lat', models.DecimalField(blank=True, decimal_places=7, max_digits=10, null=True)),
                ('site_lng', models.DecimalField(blank=True, decimal_places=7, max_digits=10, null=True)),
                ('checkin_at', models.DateTimeField(blank=True, null=True)),
                ('checkin_lat', models.DecimalField(blank=True, decimal_places=7, max_digits=10, null=True)),
                ('checkin_lng', models.DecimalField(blank=True, decimal_places=7, max_digits=10, null=True)),
                ('checkout_at', models.DateTimeField(blank=True, null=True)),
                ('technician_notes', models.TextField(blank=True, null=True)),
                ('outcome', models.CharField(
                    blank=True,
                    choices=[
                        ('resolved', 'Resolved'),
                        ('partial', 'Partial'),
                        ('escalated', 'Escalated'),
                        ('no_access', 'No Access'),
                    ],
                    max_length=20,
                    null=True,
                )),
                ('estimated_cost', models.DecimalField(blank=True, decimal_places=2, max_digits=12, null=True)),
                ('ai_summary', models.TextField(blank=True, null=True)),
                ('created_at', models.DateTimeField(default=django.utils.timezone.now)),
            ],
            options={
                'verbose_name': 'Site Intervention',
                'verbose_name_plural': 'Site Interventions',
                'db_table': 'site_interventions',
                'ordering': ['-assigned_at'],
            },
        ),
        migrations.CreateModel(
            name='InterventionMedia',
            fields=[
                ('id', models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ('site_intervention', models.ForeignKey(
                    on_delete=django.db.models.deletion.CASCADE,
                    related_name='media_files',
                    to='cases.siteintervention',
                )),
                ('media_type', models.CharField(
                    choices=[
                        ('audio', 'Audio'),
                        ('image', 'Image'),
                        ('video', 'Video'),
                        ('document', 'Document'),
                    ],
                    max_length=20,
                )),
                ('s3_key', models.CharField(max_length=512)),
                ('original_filename', models.CharField(max_length=255)),
                ('size_bytes', models.BigIntegerField()),
                ('mime_type', models.CharField(max_length=100)),
                ('lat', models.DecimalField(blank=True, decimal_places=7, max_digits=10, null=True)),
                ('lng', models.DecimalField(blank=True, decimal_places=7, max_digits=10, null=True)),
                ('acquired_at', models.DateTimeField()),
                ('uploaded_at', models.DateTimeField(blank=True, null=True)),
                ('sync_status', models.CharField(
                    choices=[
                        ('pending', 'Pending'),
                        ('uploaded', 'Uploaded'),
                        ('processed', 'Processed'),
                        ('error', 'Error'),
                    ],
                    default='pending',
                    max_length=20,
                )),
                ('ai_transcription', models.TextField(blank=True, null=True)),
                ('ai_description', models.TextField(blank=True, null=True)),
                ('ai_classification', models.CharField(blank=True, max_length=100, null=True)),
                ('ai_processed_at', models.DateTimeField(blank=True, null=True)),
            ],
            options={
                'verbose_name': 'Intervention Media',
                'verbose_name_plural': 'Intervention Media',
                'db_table': 'intervention_media',
                'ordering': ['-acquired_at'],
            },
        ),
        migrations.CreateModel(
            name='CaseAttachment',
            fields=[
                ('id', models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ('case', models.ForeignKey(
                    on_delete=django.db.models.deletion.CASCADE,
                    related_name='attachments',
                    to='cases.case',
                )),
                ('uploaded_by', models.ForeignKey(
                    null=True,
                    on_delete=django.db.models.deletion.SET_NULL,
                    related_name='uploaded_attachments',
                    to=settings.AUTH_USER_MODEL,
                )),
                ('filename', models.CharField(max_length=255)),
                ('s3_key', models.CharField(max_length=512)),
                ('size_bytes', models.BigIntegerField()),
                ('mime_type', models.CharField(max_length=100)),
                ('description', models.CharField(blank=True, max_length=255)),
                ('uploaded_at', models.DateTimeField(default=django.utils.timezone.now)),
            ],
            options={
                'verbose_name': 'Case Attachment',
                'db_table': 'case_attachments',
                'ordering': ['-uploaded_at'],
            },
        ),
        migrations.CreateModel(
            name='Notification',
            fields=[
                ('id', models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ('recipient', models.ForeignKey(
                    on_delete=django.db.models.deletion.CASCADE,
                    related_name='notifications',
                    to=settings.AUTH_USER_MODEL,
                )),
                ('title', models.CharField(max_length=255)),
                ('body', models.TextField()),
                ('is_read', models.BooleanField(default=False)),
                ('sent_at', models.DateTimeField(default=django.utils.timezone.now)),
            ],
            options={
                'verbose_name': 'Notification',
                'db_table': 'notifications',
                'ordering': ['-sent_at'],
            },
        ),
        migrations.CreateModel(
            name='AIJobQueue',
            fields=[
                ('id', models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ('media', models.OneToOneField(
                    on_delete=django.db.models.deletion.CASCADE,
                    related_name='ai_job',
                    to='cases.interventionmedia',
                )),
                ('status', models.CharField(
                    choices=[
                        ('pending', 'Pending'),
                        ('running', 'Running'),
                        ('completed', 'Completed'),
                        ('failed', 'Failed'),
                    ],
                    default='pending',
                    max_length=20,
                )),
                ('celery_task_id', models.CharField(blank=True, max_length=255)),
                ('error_message', models.TextField(blank=True)),
                ('created_at', models.DateTimeField(default=django.utils.timezone.now)),
                ('updated_at', models.DateTimeField(auto_now=True)),
            ],
            options={
                'verbose_name': 'AI Job Queue',
                'db_table': 'ai_job_queue',
            },
        ),
        migrations.CreateModel(
            name='AuditLog',
            fields=[
                ('id', models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ('user', models.ForeignKey(
                    null=True,
                    on_delete=django.db.models.deletion.SET_NULL,
                    related_name='audit_logs',
                    to=settings.AUTH_USER_MODEL,
                )),
                ('action', models.CharField(max_length=100)),
                ('model_name', models.CharField(max_length=100)),
                ('object_id', models.CharField(max_length=50)),
                ('ip_address', models.GenericIPAddressField(blank=True, null=True)),
                ('delta', models.JSONField(blank=True, default=dict)),
                ('timestamp', models.DateTimeField(default=django.utils.timezone.now)),
            ],
            options={
                'verbose_name': 'Audit Log',
                'db_table': 'audit_log',
                'ordering': ['-timestamp'],
            },
        ),
    ]
