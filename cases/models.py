import uuid
from django.conf import settings
from django.db import models
from django.utils import timezone


class Customer(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=255)
    code = models.CharField(max_length=50, unique=True, blank=True, null=True)
    address = models.TextField(blank=True, null=True)
    contact_email = models.EmailField(blank=True, null=True)
    contact_phone = models.CharField(max_length=20, blank=True, null=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = 'customers'
        verbose_name = 'Customer'
        verbose_name_plural = 'Customers'
        ordering = ['name']

    def __str__(self):
        return f'{self.name} ({self.code})' if self.code else self.name


class InterventionType(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    code = models.CharField(max_length=100, unique=True)
    label = models.CharField(max_length=255)
    description = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        db_table = 'intervention_types'
        verbose_name = 'Intervention Type'
        ordering = ['label']

    def __str__(self):
        return self.label


class Case(models.Model):
    STATUS_CHOICES = [
        ('opening', 'Opening'),
        ('assessment', 'Assessment'),
        ('intervention', 'Intervention'),
        ('closing', 'Closing'),
        ('closed', 'Closed'),
    ]
    PRIORITY_CHOICES = [
        ('low', 'Low'),
        ('medium', 'Medium'),
        ('high', 'High'),
        ('critical', 'Critical'),
    ]
    SOURCE_CHOICES = [
        ('manual', 'Manual'),
        ('email_ai', 'Email AI'),
        ('customer_portal', 'Customer Portal'),
        ('api', 'API'),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    case_number = models.CharField(max_length=30, unique=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='opening')
    customer = models.ForeignKey(Customer, on_delete=models.PROTECT, related_name='cases')
    customer_contact = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='contact_cases',
    )
    case_manager = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='managed_cases',
    )
    intervention_type = models.CharField(max_length=100)
    priority = models.CharField(max_length=10, choices=PRIORITY_CHOICES, default='medium')
    site_address = models.TextField()
    site_lat = models.DecimalField(max_digits=10, decimal_places=7, null=True, blank=True)
    site_lng = models.DecimalField(max_digits=10, decimal_places=7, null=True, blank=True)
    title = models.CharField(max_length=255)
    description = models.TextField()
    incident_date = models.DateField(null=True, blank=True)
    estimated_duration = models.IntegerField(null=True, blank=True, help_text='Expected duration in minutes')
    sla_deadline = models.DateTimeField(null=True, blank=True)
    source = models.CharField(max_length=20, choices=SOURCE_CHOICES, default='manual')
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)
    closed_at = models.DateTimeField(null=True, blank=True)
    closure_notes = models.TextField(blank=True, null=True)

    class Meta:
        db_table = 'cases'
        verbose_name = 'Case'
        verbose_name_plural = 'Cases'
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.case_number} — {self.title}'

    def save(self, *args, **kwargs):
        if not self.case_number:
            self.case_number = self._generate_case_number()
        super().save(*args, **kwargs)

    @classmethod
    def _generate_case_number(cls):
        from django.utils import timezone
        year = timezone.now().year
        last = cls.objects.filter(case_number__startswith=f'CASE-{year}-').order_by('-case_number').first()
        seq = 1
        if last:
            try:
                seq = int(last.case_number.split('-')[-1]) + 1
            except (ValueError, IndexError):
                seq = 1
        return f'CASE-{year}-{seq:05d}'

    @property
    def status_color(self):
        colors = {
            'opening': 'info',
            'assessment': 'warning',
            'intervention': 'primary',
            'closing': 'secondary',
            'closed': 'success',
        }
        return colors.get(self.status, 'secondary')

    @property
    def priority_color(self):
        colors = {
            'low': 'secondary',
            'medium': 'primary',
            'high': 'warning',
            'critical': 'danger',
        }
        return colors.get(self.priority, 'secondary')

    @property
    def active_intervention(self):
        return self.interventions.filter(status__in=['assigned', 'in_progress']).first()


class SiteIntervention(models.Model):
    STATUS_CHOICES = [
        ('assigned', 'Assigned'),
        ('in_progress', 'In Progress'),
        ('completed', 'Completed'),
        ('cancelled', 'Cancelled'),
    ]
    OUTCOME_CHOICES = [
        ('resolved', 'Resolved'),
        ('partial', 'Partial'),
        ('escalated', 'Escalated'),
        ('no_access', 'No Access'),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    case = models.ForeignKey(Case, on_delete=models.CASCADE, related_name='interventions')
    field_technician = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT,
        related_name='interventions',
    )
    case_manager = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT,
        related_name='assigned_interventions',
    )
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='assigned')
    assigned_at = models.DateTimeField(default=timezone.now)
    scheduled_at = models.DateTimeField(null=True, blank=True)
    site_address = models.TextField(blank=True, null=True)
    site_lat = models.DecimalField(max_digits=10, decimal_places=7, null=True, blank=True)
    site_lng = models.DecimalField(max_digits=10, decimal_places=7, null=True, blank=True)
    checkin_at = models.DateTimeField(null=True, blank=True)
    checkin_lat = models.DecimalField(max_digits=10, decimal_places=7, null=True, blank=True)
    checkin_lng = models.DecimalField(max_digits=10, decimal_places=7, null=True, blank=True)
    checkout_at = models.DateTimeField(null=True, blank=True)
    technician_notes = models.TextField(blank=True, null=True)
    outcome = models.CharField(max_length=20, choices=OUTCOME_CHOICES, blank=True, null=True)
    estimated_cost = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    ai_summary = models.TextField(blank=True, null=True)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = 'site_interventions'
        verbose_name = 'Site Intervention'
        verbose_name_plural = 'Site Interventions'
        ordering = ['-assigned_at']
        indexes = [
            models.Index(fields=['-assigned_at'],              name='intv_assigned_at_idx'),
            models.Index(fields=['status'],                    name='intv_status_idx'),
            models.Index(fields=['field_technician'],          name='intv_technician_idx'),
            models.Index(fields=['case_manager'],              name='intv_case_manager_idx'),
            models.Index(fields=['scheduled_at'],              name='intv_scheduled_at_idx'),
        ]

    def __str__(self):
        return f'Intervention {self.id} — {self.case.case_number}'

    @property
    def status_color(self):
        colors = {
            'assigned': 'info',
            'in_progress': 'warning',
            'completed': 'success',
            'cancelled': 'danger',
        }
        return colors.get(self.status, 'secondary')

    @property
    def duration_minutes(self):
        if self.checkin_at and self.checkout_at:
            delta = self.checkout_at - self.checkin_at
            return int(delta.total_seconds() / 60)
        return None

    @property
    def media_count(self):
        return self.media_files.count()


class InterventionMedia(models.Model):
    MEDIA_TYPE_CHOICES = [
        ('audio', 'Audio'),
        ('image', 'Image'),
        ('video', 'Video'),
        ('document', 'Document'),
    ]
    SYNC_STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('uploaded', 'Uploaded'),
        ('processed', 'Processed'),
        ('error', 'Error'),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    site_intervention = models.ForeignKey(
        SiteIntervention, on_delete=models.CASCADE, related_name='media_files',
    )
    media_type = models.CharField(max_length=20, choices=MEDIA_TYPE_CHOICES)
    s3_key = models.CharField(max_length=512)
    original_filename = models.CharField(max_length=255)
    size_bytes = models.BigIntegerField()
    mime_type = models.CharField(max_length=100)
    lat = models.DecimalField(max_digits=10, decimal_places=7, null=True, blank=True)
    lng = models.DecimalField(max_digits=10, decimal_places=7, null=True, blank=True)
    acquired_at = models.DateTimeField()
    uploaded_at = models.DateTimeField(null=True, blank=True)
    sync_status = models.CharField(max_length=20, choices=SYNC_STATUS_CHOICES, default='pending')
    ai_transcription = models.TextField(blank=True, null=True)
    ai_description = models.TextField(blank=True, null=True)
    ai_classification = models.CharField(max_length=100, blank=True, null=True)
    ai_processed_at = models.DateTimeField(null=True, blank=True)
    ai_full_data = models.JSONField(null=True, blank=True)

    class Meta:
        db_table = 'intervention_media'
        verbose_name = 'Intervention Media'
        verbose_name_plural = 'Intervention Media'
        ordering = ['-acquired_at']
        indexes = [
            models.Index(fields=['-acquired_at'],        name='media_acquired_at_idx'),
            models.Index(fields=['media_type'],          name='media_type_idx'),
            models.Index(fields=['ai_processed_at'],     name='media_ai_processed_at_idx'),
            models.Index(
                fields=['site_intervention', 'media_type', '-acquired_at'],
                name='media_intv_type_date_idx',
            ),
        ]

    def __str__(self):
        return f'{self.media_type}: {self.original_filename}'

    @property
    def size_formatted(self):
        size = self.size_bytes
        for unit in ('B', 'KB', 'MB', 'GB'):
            if size < 1024:
                return f'{size:.1f} {unit}'
            size /= 1024
        return f'{size:.1f} TB'

    @property
    def media_icon(self):
        icons = {
            'audio': 'fa-microphone',
            'image': 'fa-image',
            'video': 'fa-video',
            'document': 'fa-file-alt',
        }
        return icons.get(self.media_type, 'fa-file')

    @property
    def download_url(self):
        import boto3
        client = boto3.client(
            's3',
            aws_access_key_id=settings.AWS_ACCESS_KEY_ID,
            aws_secret_access_key=settings.AWS_SECRET_ACCESS_KEY,
            region_name=settings.AWS_REGION,
        )
        return client.generate_presigned_url(
            'get_object',
            Params={'Bucket': settings.DEFAULT_S3_BUCKET, 'Key': self.s3_key},
            ExpiresIn=3600,
        )


class CaseAttachment(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    case = models.ForeignKey(Case, on_delete=models.CASCADE, related_name='attachments')
    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True,
        related_name='uploaded_attachments',
    )
    filename = models.CharField(max_length=255)
    s3_key = models.CharField(max_length=512)
    size_bytes = models.BigIntegerField()
    mime_type = models.CharField(max_length=100)
    description = models.CharField(max_length=255, blank=True)
    uploaded_at = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = 'case_attachments'
        verbose_name = 'Case Attachment'
        ordering = ['-uploaded_at']

    def __str__(self):
        return self.filename


class Notification(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='notifications',
    )
    title = models.CharField(max_length=255)
    body = models.TextField()
    is_read = models.BooleanField(default=False)
    sent_at = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = 'notifications'
        verbose_name = 'Notification'
        ordering = ['-sent_at']

    def __str__(self):
        return f'{self.title} → {self.recipient}'


class AIJobQueue(models.Model):
    STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('running', 'Running'),
        ('completed', 'Completed'),
        ('failed', 'Failed'),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    media = models.OneToOneField(
        InterventionMedia, on_delete=models.CASCADE, related_name='ai_job',
    )
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    celery_task_id = models.CharField(max_length=255, blank=True)
    error_message = models.TextField(blank=True)
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'ai_job_queue'
        verbose_name = 'AI Job Queue'

    def __str__(self):
        return f'AIJob {self.id} [{self.status}]'


class MediaProcess(models.Model):
    STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('running', 'Running'),
        ('completed', 'Completed'),
        ('failed', 'Failed'),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    media = models.ForeignKey(
        InterventionMedia, on_delete=models.CASCADE, related_name='processes',
    )
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    celery_task_id = models.CharField(max_length=255, blank=True)
    started_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    error_message = models.TextField(blank=True)
    pipeline_result = models.JSONField(null=True, blank=True)
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'fm_media_processes'
        verbose_name = 'Media Process'
        verbose_name_plural = 'Media Processes'
        ordering = ['-created_at']

    def __str__(self):
        return f'Process {self.id} [{self.status}] — {self.media.original_filename}'

    @property
    def status_color(self):
        colors = {
            'pending': 'secondary',
            'running': 'warning',
            'completed': 'success',
            'failed': 'danger',
        }
        return colors.get(self.status, 'secondary')


class AuditLog(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True,
        related_name='audit_logs',
    )
    action = models.CharField(max_length=100)
    model_name = models.CharField(max_length=100)
    object_id = models.CharField(max_length=50)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    delta = models.JSONField(default=dict, blank=True)
    timestamp = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = 'audit_log'
        verbose_name = 'Audit Log'
        ordering = ['-timestamp']

    def __str__(self):
        return f'{self.action} on {self.model_name} {self.object_id} by {self.user}'
