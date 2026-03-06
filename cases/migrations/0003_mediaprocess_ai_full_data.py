"""
Migration 0003 — cases app
Adds ai_full_data JSON field to InterventionMedia and creates MediaProcess model.
"""
import uuid
import django.db.models.deletion
import django.utils.timezone
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('cases', '0002_cases_interventions'),
    ]

    operations = [
        # Add ai_full_data to InterventionMedia
        migrations.AddField(
            model_name='interventionmedia',
            name='ai_full_data',
            field=models.JSONField(blank=True, null=True),
        ),

        # Create MediaProcess
        migrations.CreateModel(
            name='MediaProcess',
            fields=[
                ('id', models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ('media', models.ForeignKey(
                    on_delete=django.db.models.deletion.CASCADE,
                    related_name='processes',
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
                ('started_at', models.DateTimeField(blank=True, null=True)),
                ('completed_at', models.DateTimeField(blank=True, null=True)),
                ('error_message', models.TextField(blank=True)),
                ('pipeline_result', models.JSONField(blank=True, null=True)),
                ('created_at', models.DateTimeField(default=django.utils.timezone.now)),
                ('updated_at', models.DateTimeField(auto_now=True)),
            ],
            options={
                'verbose_name': 'Media Process',
                'verbose_name_plural': 'Media Processes',
                'db_table': 'fm_media_processes',
                'ordering': ['-created_at'],
            },
        ),
    ]
