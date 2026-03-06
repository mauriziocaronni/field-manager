"""
Custom admin migration — replaces django.contrib.admin's 0001_initial.
The FK from django_admin_log.user_id to AUTH_USER_MODEL is declared with
db_constraint=False so that PostgreSQL does not enforce a cross-schema
foreign key constraint (users lives in schema 'public', django_admin_log
lives in schema 'django').
"""
import django.contrib.admin.models
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
        ('contenttypes', '__first__'),
    ]

    operations = [
        migrations.CreateModel(
            name='LogEntry',
            fields=[
                ('id', models.AutoField(
                    verbose_name='ID',
                    serialize=False,
                    auto_created=True,
                    primary_key=True,
                )),
                ('action_time', models.DateTimeField(
                    auto_now=True,
                    verbose_name='action time',
                )),
                ('object_id', models.TextField(
                    null=True,
                    verbose_name='object id',
                    blank=True,
                )),
                ('object_repr', models.CharField(
                    max_length=200,
                    verbose_name='object repr',
                )),
                ('action_flag', models.PositiveSmallIntegerField(
                    verbose_name='action flag',
                )),
                ('change_message', models.TextField(
                    verbose_name='change message',
                    blank=True,
                )),
                ('content_type', models.ForeignKey(
                    on_delete=models.SET_NULL,
                    blank=True,
                    null=True,
                    to='contenttypes.ContentType',
                    verbose_name='content type',
                )),
                # db_constraint=False: users is in schema 'public', this table
                # is in schema 'django' — PostgreSQL cannot enforce cross-schema
                # FK constraints across different search_path contexts.
                ('user', models.ForeignKey(
                    to=settings.AUTH_USER_MODEL,
                    on_delete=models.CASCADE,
                    verbose_name='user',
                    db_constraint=False,
                )),
            ],
            options={
                'ordering': ['-action_time'],
                'db_table': 'django_admin_log',
                'verbose_name': 'log entry',
                'verbose_name_plural': 'log entries',
            },
            bases=(models.Model,),
            managers=[
                ('objects', django.contrib.admin.models.LogEntryManager()),
            ],
        ),
    ]
