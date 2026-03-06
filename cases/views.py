import json
import uuid as uuid_lib
from datetime import date as _date
from pathlib import Path

import boto3
from botocore.exceptions import BotoCoreError, ClientError
from django.conf import settings
from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.core.paginator import Paginator, EmptyPage, PageNotAnInteger
from django.db.models import Count, Q
from django.http import Http404, HttpResponse, HttpResponseForbidden, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views import View

from authentication.models import User
from .models import Case, CaseAttachment, Customer, InterventionMedia, InterventionType, MediaProcess, Notification, SiteIntervention


# ── Permission Mixins ─────────────────────────────────────────────────────

class ManagerRequiredMixin(UserPassesTestMixin):
    def test_func(self):
        return self.request.user.is_authenticated and self.request.user.can_manage_cases


class AdminRequiredMixin(UserPassesTestMixin):
    def test_func(self):
        return self.request.user.is_authenticated and self.request.user.is_admin


# ── Dashboard ─────────────────────────────────────────────────────────────

class DashboardView(LoginRequiredMixin, View):
    template_name = 'cases/dashboard.html'

    def get(self, request):
        user = request.user
        ctx = {}

        if user.can_manage_cases:
            base_cases = Case.objects.using('app')
            if user.is_case_manager:
                base_cases = base_cases.filter(case_manager=user)

            ctx['total_cases'] = base_cases.count()
            ctx['open_cases'] = base_cases.exclude(status='closed').count()
            ctx['critical_cases'] = base_cases.filter(priority='critical').exclude(status='closed').count()
            ctx['status_counts'] = {
                s: base_cases.filter(status=s).count()
                for s, _ in Case.STATUS_CHOICES
            }
            ctx['recent_cases'] = base_cases.select_related('customer', 'case_manager').order_by('-created_at')[:8]

            base_interventions = SiteIntervention.objects.using('app').select_related('case', 'field_technician')
            if user.is_case_manager:
                base_interventions = base_interventions.filter(case_manager=user)
            ctx['active_interventions'] = base_interventions.filter(status__in=['assigned', 'in_progress']).count()
            ctx['today_interventions'] = base_interventions.filter(
                scheduled_at__date=timezone.now().date()
            ).order_by('scheduled_at')[:5]

            # Chart data
            _now = timezone.now()
            _cm, _cc = [], []
            for _i in range(5, -1, -1):
                _m = _now.month - _i
                _y = _now.year
                while _m <= 0:
                    _m += 12
                    _y -= 1
                _ds = _date(_y, _m, 1)
                _de = _date(_y if _m < 12 else _y + 1, _m + 1 if _m < 12 else 1, 1)
                _cm.append(_ds.strftime('%b %Y'))
                _cc.append(base_cases.filter(created_at__date__gte=_ds, created_at__date__lt=_de).count())
            _tech = User.objects.using('app').filter(role='field_technician', is_active=True).annotate(
                total=Count('interventions'),
                completed=Count('interventions', filter=Q(interventions__status='completed')),
            ).order_by('-total')[:6]
            ctx.update({
                'chart_status_labels':   json.dumps([l for _, l in Case.STATUS_CHOICES]),
                'chart_status_data':     json.dumps([base_cases.filter(status=s).count() for s, _ in Case.STATUS_CHOICES]),
                'chart_priority_labels': json.dumps([l for _, l in Case.PRIORITY_CHOICES]),
                'chart_priority_data':   json.dumps([base_cases.filter(priority=p).exclude(status='closed').count() for p, _ in Case.PRIORITY_CHOICES]),
                'chart_months':          json.dumps(_cm),
                'chart_monthly_counts':  json.dumps(_cc),
                'chart_tech_names':      json.dumps([t.full_name for t in _tech]),
                'chart_tech_total':      json.dumps([t.total for t in _tech]),
                'chart_tech_completed':  json.dumps([t.completed for t in _tech]),
            })

        elif user.is_field_technician:
            my_interventions = SiteIntervention.objects.using('app').filter(
                field_technician=user
            ).select_related('case', 'case__customer')
            ctx['my_active'] = my_interventions.filter(status__in=['assigned', 'in_progress'])
            ctx['today_scheduled'] = my_interventions.filter(
                scheduled_at__date=timezone.now().date()
            ).order_by('scheduled_at')
            ctx['completed_count'] = my_interventions.filter(status='completed').count()

        elif user.is_customer_contact:
            my_cases = Case.objects.using('app').filter(
                customer=user.customer
            ).select_related('case_manager').order_by('-created_at')
            ctx['my_cases'] = my_cases[:10]
            ctx['open_count'] = my_cases.exclude(status='closed').count()

        ctx['unread_notifications'] = Notification.objects.using('app').filter(
            recipient=user, is_read=False
        ).count()

        return render(request, self.template_name, ctx)


# ── Customers ─────────────────────────────────────────────────────────────

class CustomerListView(LoginRequiredMixin, ManagerRequiredMixin, View):
    template_name = 'cases/customer_list.html'

    def get(self, request):
        qs = Customer.objects.using('app').annotate(case_count=Count('cases'))
        search = request.GET.get('search', '').strip()
        active_filter = request.GET.get('active', '')
        if search:
            qs = qs.filter(Q(name__icontains=search) | Q(code__icontains=search))
        if active_filter == '1':
            qs = qs.filter(is_active=True)
        elif active_filter == '0':
            qs = qs.filter(is_active=False)
        paginator = Paginator(qs, 20)
        page = request.GET.get('page')
        try:
            customers = paginator.page(page)
        except (PageNotAnInteger, EmptyPage):
            customers = paginator.page(1)
        return render(request, self.template_name, {
            'customers': customers,
            'search': search,
            'active_filter': active_filter,
        })


class CustomerDetailView(LoginRequiredMixin, ManagerRequiredMixin, View):
    template_name = 'cases/customer_detail.html'

    def get(self, request, customer_id):
        customer = get_object_or_404(Customer.objects.using('app'), pk=customer_id)
        cases = Case.objects.using('app').filter(customer=customer).order_by('-created_at')[:10]
        return render(request, self.template_name, {'customer': customer, 'cases': cases})

    def post(self, request, customer_id):
        customer = get_object_or_404(Customer.objects.using('app'), pk=customer_id)
        customer.name = request.POST.get('name', customer.name).strip()
        customer.code = request.POST.get('code', customer.code or '').strip() or None
        customer.address = request.POST.get('address', '').strip() or None
        customer.contact_email = request.POST.get('contact_email', '').strip() or None
        customer.contact_phone = request.POST.get('contact_phone', '').strip() or None
        customer.save(using='app')
        messages.success(request, f'Customer "{customer.name}" updated.')
        return redirect('cases:customer_detail', customer_id=customer_id)


class CustomerCreateView(LoginRequiredMixin, ManagerRequiredMixin, View):
    template_name = 'cases/customer_form.html'

    def get(self, request):
        return render(request, self.template_name)

    def post(self, request):
        name = request.POST.get('name', '').strip()
        if not name:
            messages.error(request, 'Customer name is required.')
            return render(request, self.template_name)
        customer = Customer.objects.using('app').create(
            name=name,
            code=request.POST.get('code', '').strip() or None,
            address=request.POST.get('address', '').strip() or None,
            contact_email=request.POST.get('contact_email', '').strip() or None,
            contact_phone=request.POST.get('contact_phone', '').strip() or None,
        )
        messages.success(request, f'Customer "{customer.name}" created.')
        return redirect('cases:customer_detail', customer_id=customer.id)


class CustomerToggleActiveView(LoginRequiredMixin, AdminRequiredMixin, View):
    def post(self, request, customer_id):
        customer = get_object_or_404(Customer.objects.using('app'), pk=customer_id)
        customer.is_active = not customer.is_active
        customer.save(using='app')
        return JsonResponse({'success': True, 'is_active': customer.is_active})


# ── Cases ─────────────────────────────────────────────────────────────────

class CaseListView(LoginRequiredMixin, View):
    template_name = 'cases/case_list.html'

    def get(self, request):
        user = request.user
        qs = Case.objects.using('app').select_related('customer', 'case_manager')

        if user.is_case_manager:
            qs = qs.filter(case_manager=user)
        elif user.is_customer_contact:
            qs = qs.filter(customer=user.customer)
        elif user.is_field_technician:
            qs = qs.filter(interventions__field_technician=user).distinct()

        status_filter = request.GET.get('status', '')
        priority_filter = request.GET.get('priority', '')
        customer_filter = request.GET.get('customer', '')
        search = request.GET.get('search', '').strip()

        if status_filter:
            qs = qs.filter(status=status_filter)
        if priority_filter:
            qs = qs.filter(priority=priority_filter)
        if customer_filter and user.can_manage_cases:
            qs = qs.filter(customer_id=customer_filter)
        if search:
            qs = qs.filter(
                Q(case_number__icontains=search) |
                Q(title__icontains=search) |
                Q(site_address__icontains=search)
            )

        sort = request.GET.get('sort', '-created_at')
        allowed_sorts = ['created_at', '-created_at', 'priority', '-priority', 'status', 'case_number']
        if sort not in allowed_sorts:
            sort = '-created_at'
        qs = qs.order_by(sort)

        paginator = Paginator(qs, 20)
        try:
            cases = paginator.page(request.GET.get('page'))
        except (PageNotAnInteger, EmptyPage):
            cases = paginator.page(1)

        customers = []
        if user.can_manage_cases:
            customers = Customer.objects.using('app').filter(is_active=True).order_by('name')

        return render(request, self.template_name, {
            'cases': cases,
            'status_choices': Case.STATUS_CHOICES,
            'priority_choices': Case.PRIORITY_CHOICES,
            'status_filter': status_filter,
            'priority_filter': priority_filter,
            'customer_filter': customer_filter,
            'search': search,
            'sort': sort,
            'customers': customers,
        })


class CaseDetailView(LoginRequiredMixin, View):
    template_name = 'cases/case_detail.html'

    def get(self, request, case_id):
        user = request.user
        qs = Case.objects.using('app').select_related('customer', 'case_manager', 'customer_contact')
        if user.is_customer_contact:
            qs = qs.filter(customer=user.customer)
        elif user.is_case_manager:
            qs = qs.filter(case_manager=user)
        case = get_object_or_404(qs, pk=case_id)
        interventions = case.interventions.using('app').select_related('field_technician').order_by('-assigned_at')
        attachments = case.attachments.using('app').select_related('uploaded_by').order_by('-uploaded_at')
        technicians = []
        case_managers = []
        if user.can_manage_cases:
            technicians = User.objects.using('app').filter(role='field_technician', is_active=True).order_by('last_name')
            case_managers = User.objects.using('app').filter(role='case_manager', is_active=True).order_by('last_name')
        return render(request, self.template_name, {
            'case': case,
            'interventions': interventions,
            'attachments': attachments,
            'technicians': technicians,
            'case_managers': case_managers,
            'status_choices': Case.STATUS_CHOICES,
        })


class CaseCreateView(LoginRequiredMixin, ManagerRequiredMixin, View):
    template_name = 'cases/case_form.html'

    def get(self, request):
        customers = Customer.objects.using('app').filter(is_active=True).order_by('name')
        case_managers = User.objects.using('app').filter(role='case_manager', is_active=True).order_by('last_name')
        intervention_types = InterventionType.objects.using('app').filter(is_active=True).order_by('label')
        return render(request, self.template_name, {
            'customers': customers,
            'case_managers': case_managers,
            'intervention_types': intervention_types,
            'priority_choices': Case.PRIORITY_CHOICES,
            'source_choices': Case.SOURCE_CHOICES,
        })

    def post(self, request):
        title = request.POST.get('title', '').strip()
        if not title:
            messages.error(request, 'Title is required.')
            return redirect('cases:case_create')
        customer = get_object_or_404(Customer.objects.using('app'), pk=request.POST.get('customer'))
        case_manager_id = request.POST.get('case_manager', '')
        case_manager = User.objects.using('app').filter(pk=case_manager_id).first() if case_manager_id else None
        case = Case.objects.using('app').create(
            title=title,
            description=request.POST.get('description', '').strip(),
            customer=customer,
            case_manager=case_manager,
            intervention_type=request.POST.get('intervention_type', '').strip(),
            priority=request.POST.get('priority', 'medium'),
            site_address=request.POST.get('site_address', '').strip(),
            site_lat=request.POST.get('site_lat') or None,
            site_lng=request.POST.get('site_lng') or None,
            incident_date=request.POST.get('incident_date') or None,
            estimated_duration=request.POST.get('estimated_duration') or None,
            sla_deadline=request.POST.get('sla_deadline') or None,
            source=request.POST.get('source', 'manual'),
        )
        _audit(request, 'create', 'Case', str(case.id), {})
        messages.success(request, f'Case {case.case_number} created.')
        return redirect('cases:case_detail', case_id=case.id)


class CaseUpdateView(LoginRequiredMixin, ManagerRequiredMixin, View):
    template_name = 'cases/case_form.html'

    def get(self, request, case_id):
        case = get_object_or_404(Case.objects.using('app'), pk=case_id)
        customers = Customer.objects.using('app').filter(is_active=True).order_by('name')
        case_managers = User.objects.using('app').filter(role='case_manager', is_active=True).order_by('last_name')
        intervention_types = InterventionType.objects.using('app').filter(is_active=True).order_by('label')
        return render(request, self.template_name, {
            'case': case,
            'customers': customers,
            'case_managers': case_managers,
            'intervention_types': intervention_types,
            'priority_choices': Case.PRIORITY_CHOICES,
            'source_choices': Case.SOURCE_CHOICES,
        })

    def post(self, request, case_id):
        case = get_object_or_404(Case.objects.using('app'), pk=case_id)
        old_status = case.status
        case.title = request.POST.get('title', case.title).strip()
        case.description = request.POST.get('description', case.description).strip()
        case.priority = request.POST.get('priority', case.priority)
        case.status = request.POST.get('status', case.status)
        case.intervention_type = request.POST.get('intervention_type', case.intervention_type).strip()
        case.site_address = request.POST.get('site_address', case.site_address).strip()
        case.site_lat = request.POST.get('site_lat') or None
        case.site_lng = request.POST.get('site_lng') or None
        case.estimated_duration = request.POST.get('estimated_duration') or None
        case.sla_deadline = request.POST.get('sla_deadline') or None
        closure_notes = request.POST.get('closure_notes', '').strip()
        if closure_notes:
            case.closure_notes = closure_notes
        if case.status == 'closed' and old_status != 'closed':
            case.closed_at = timezone.now()
        cm_id = request.POST.get('case_manager', '')
        if cm_id:
            case.case_manager = User.objects.using('app').filter(pk=cm_id).first()
        case.save(using='app')
        _audit(request, 'update', 'Case', str(case.id), {'status': [old_status, case.status]})
        messages.success(request, f'Case {case.case_number} updated.')
        return redirect('cases:case_detail', case_id=case_id)


class CaseStatusUpdateView(LoginRequiredMixin, ManagerRequiredMixin, View):
    def post(self, request, case_id):
        case = get_object_or_404(Case.objects.using('app'), pk=case_id)
        new_status = request.POST.get('status')
        allowed = [s for s, _ in Case.STATUS_CHOICES]
        if new_status not in allowed:
            return JsonResponse({'success': False, 'message': 'Invalid status.'}, status=400)
        old_status = case.status
        case.status = new_status
        if new_status == 'closed':
            case.closed_at = timezone.now()
        case.save(using='app')
        _audit(request, 'status_change', 'Case', str(case.id), {'status': [old_status, new_status]})
        return JsonResponse({'success': True, 'status': new_status, 'status_display': case.get_status_display()})


# ── Site Interventions ────────────────────────────────────────────────────

class InterventionListView(LoginRequiredMixin, View):
    template_name = 'cases/intervention_list.html'

    def get(self, request):
        user = request.user
        qs = SiteIntervention.objects.using('app').select_related(
            'case', 'case__customer', 'field_technician'
        ).annotate(num_media=Count('media_files'))

        if user.is_field_technician:
            qs = qs.filter(field_technician=user)
        elif user.is_case_manager:
            qs = qs.filter(case_manager=user)

        status_filter = request.GET.get('status', '')
        technician_filter = request.GET.get('technician', '')
        date_filter = request.GET.get('date', '')

        if status_filter:
            qs = qs.filter(status=status_filter)
        if technician_filter and user.can_manage_cases:
            qs = qs.filter(field_technician_id=technician_filter)
        if date_filter:
            qs = qs.filter(scheduled_at__date=date_filter)

        qs = qs.order_by('-assigned_at')
        paginator = Paginator(qs, 20)
        try:
            interventions = paginator.page(request.GET.get('page'))
        except (PageNotAnInteger, EmptyPage):
            interventions = paginator.page(1)

        technicians = []
        if user.can_manage_cases:
            technicians = User.objects.using('app').filter(role='field_technician', is_active=True).order_by('last_name')

        return render(request, self.template_name, {
            'interventions': interventions,
            'status_choices': SiteIntervention.STATUS_CHOICES,
            'status_filter': status_filter,
            'technician_filter': technician_filter,
            'date_filter': date_filter,
            'technicians': technicians,
        })


class InterventionDetailView(LoginRequiredMixin, View):
    template_name = 'cases/intervention_detail.html'

    def get(self, request, intervention_id):
        user = request.user
        qs = SiteIntervention.objects.using('app').select_related('case', 'case__customer', 'field_technician', 'case_manager')
        if user.is_field_technician:
            qs = qs.filter(field_technician=user)
        intervention = get_object_or_404(qs, pk=intervention_id)
        media = intervention.media_files.using('app').order_by('-acquired_at')
        return render(request, self.template_name, {
            'intervention': intervention,
            'media': media,
            'outcome_choices': SiteIntervention.OUTCOME_CHOICES,
            'status_choices': SiteIntervention.STATUS_CHOICES,
        })


class InterventionCreateView(LoginRequiredMixin, ManagerRequiredMixin, View):
    template_name = 'cases/intervention_form.html'

    def get(self, request):
        case_id = request.GET.get('case_id', '')
        cases = Case.objects.using('app').exclude(status='closed').order_by('-created_at')
        technicians = User.objects.using('app').filter(role='field_technician', is_active=True).order_by('last_name')
        return render(request, self.template_name, {
            'cases': cases,
            'technicians': technicians,
            'preselected_case_id': case_id,
        })

    def post(self, request):
        case = get_object_or_404(Case.objects.using('app'), pk=request.POST.get('case'))
        technician = get_object_or_404(
            User.objects.using('app').filter(role='field_technician'), pk=request.POST.get('field_technician')
        )
        intervention = SiteIntervention.objects.using('app').create(
            case=case,
            field_technician=technician,
            case_manager=request.user,
            scheduled_at=request.POST.get('scheduled_at') or None,
            site_address=request.POST.get('site_address', '').strip() or None,
        )
        # Update case status to 'intervention'
        if case.status in ('opening', 'assessment'):
            case.status = 'intervention'
            case.save(using='app', update_fields=['status', 'updated_at'])
        _audit(request, 'create', 'SiteIntervention', str(intervention.id), {})
        messages.success(request, 'Intervention assigned successfully.')
        return redirect('cases:intervention_detail', intervention_id=intervention.id)


class InterventionUpdateView(LoginRequiredMixin, ManagerRequiredMixin, View):
    def post(self, request, intervention_id):
        intervention = get_object_or_404(SiteIntervention.objects.using('app'), pk=intervention_id)
        old_status = intervention.status
        new_status = request.POST.get('status', intervention.status)
        if new_status in [s for s, _ in SiteIntervention.STATUS_CHOICES]:
            intervention.status = new_status
        intervention.scheduled_at = request.POST.get('scheduled_at') or intervention.scheduled_at
        intervention.technician_notes = request.POST.get('technician_notes', intervention.technician_notes or '').strip() or None
        outcome = request.POST.get('outcome', '')
        if outcome:
            intervention.outcome = outcome
        cost = request.POST.get('estimated_cost', '')
        if cost:
            intervention.estimated_cost = cost
        site_addr = request.POST.get('site_address', '').strip()
        if site_addr:
            intervention.site_address = site_addr
        try:
            slat = request.POST.get('site_lat', '').strip()
            slng = request.POST.get('site_lng', '').strip()
            if slat and slng:
                intervention.site_lat = float(slat)
                intervention.site_lng = float(slng)
        except ValueError:
            pass
        intervention.save(using='app')
        _audit(request, 'update', 'SiteIntervention', str(intervention.id), {'status': [old_status, new_status]})
        messages.success(request, 'Intervention updated.')
        return redirect('cases:intervention_detail', intervention_id=intervention_id)


# ── Media ─────────────────────────────────────────────────────────────────

class MediaGalleryView(LoginRequiredMixin, View):
    template_name = 'cases/media_gallery.html'

    def get(self, request, intervention_id):
        user = request.user
        qs = SiteIntervention.objects.using('app').select_related('case', 'field_technician')
        if user.is_field_technician:
            qs = qs.filter(field_technician=user)
        intervention = get_object_or_404(qs, pk=intervention_id)
        media = intervention.media_files.using('app').order_by('media_type', '-acquired_at')
        type_filter = request.GET.get('type', '')
        if type_filter:
            media = media.filter(media_type=type_filter)
        return render(request, self.template_name, {
            'intervention': intervention,
            'media': media,
            'type_filter': type_filter,
            'media_types': InterventionMedia.MEDIA_TYPE_CHOICES,
        })


def _s3_client():
    return boto3.client(
        's3',
        aws_access_key_id=settings.AWS_ACCESS_KEY_ID,
        aws_secret_access_key=settings.AWS_SECRET_ACCESS_KEY,
        region_name=settings.AWS_REGION,
    )


class InterventionMediaUploadView(LoginRequiredMixin, View):
    def post(self, request, intervention_id):
        qs = SiteIntervention.objects.using('app')
        if request.user.is_field_technician:
            qs = qs.filter(field_technician=request.user)
        intervention = get_object_or_404(qs, pk=intervention_id)

        files = request.FILES.getlist('files')
        if not files:
            return JsonResponse({'success': False, 'message': 'No files provided.'}, status=400)

        s3 = _s3_client()
        bucket = settings.DEFAULT_S3_BUCKET
        uploaded = []

        for f in files:
            mime = f.content_type or 'application/octet-stream'
            if mime.startswith('image/'):
                media_type = 'image'
            elif mime.startswith('video/'):
                media_type = 'video'
            elif mime.startswith('audio/'):
                media_type = 'audio'
            else:
                media_type = 'document'

            ext = Path(f.name).suffix.lower()
            s3_key = f'interventions/{intervention_id}/{uuid_lib.uuid4()}{ext}'

            try:
                s3.upload_fileobj(f, bucket, s3_key, ExtraArgs={'ContentType': mime})
            except (BotoCoreError, ClientError) as e:
                return JsonResponse({'success': False, 'message': f'S3 upload failed: {e}'}, status=500)

            media = InterventionMedia.objects.using('app').create(
                site_intervention=intervention,
                media_type=media_type,
                s3_key=s3_key,
                original_filename=f.name,
                size_bytes=f.size,
                mime_type=mime,
                acquired_at=timezone.now(),
                uploaded_at=timezone.now(),
                sync_status='uploaded',
            )

            # Create a MediaProcess record and enqueue the WXO pipeline task
            process = MediaProcess.objects.using('app').create(media=media)
            from cases.tasks import process_media_file
            process_media_file.delay(str(media.id), str(process.id))

            uploaded.append({
                'id': str(media.id),
                'name': media.original_filename,
                'size': media.size_formatted,
                'type': media.media_type,
                'icon': media.media_icon,
            })

        return JsonResponse({'success': True, 'uploaded': uploaded, 'count': len(uploaded)})


class InterventionMediaServeView(LoginRequiredMixin, View):
    """Fetches a media file from S3 and serves it to the browser."""
    def get(self, request, media_id):
        media = get_object_or_404(InterventionMedia.objects.using('app'), pk=media_id)
        intervention = media.site_intervention
        if request.user.is_field_technician and intervention.field_technician != request.user:
            return HttpResponseForbidden()

        try:
            obj = _s3_client().get_object(
                Bucket=settings.DEFAULT_S3_BUCKET,
                Key=media.s3_key,
            )
        except ClientError as exc:
            code = exc.response['Error']['Code']
            msg = exc.response['Error']['Message']
            if settings.DEBUG:
                return HttpResponse(
                    f'S3 ClientError [{code}]: {msg}\n'
                    f'Bucket: {settings.DEFAULT_S3_BUCKET!r}\n'
                    f'Key:    {media.s3_key!r}',
                    content_type='text/plain',
                    status=502,
                )
            raise Http404
        except BotoCoreError as exc:
            if settings.DEBUG:
                return HttpResponse(
                    f'S3 BotoCoreError: {exc}\n'
                    f'Bucket: {settings.DEFAULT_S3_BUCKET!r}\n'
                    f'Key:    {media.s3_key!r}',
                    content_type='text/plain',
                    status=502,
                )
            raise Http404

        content = obj['Body'].read()
        response = HttpResponse(content, content_type=media.mime_type or 'application/octet-stream')
        response['Content-Length'] = len(content)
        response['Accept-Ranges'] = 'bytes'
        response['X-Frame-Options'] = 'SAMEORIGIN'
        if request.GET.get('dl'):
            response['Content-Disposition'] = f'attachment; filename="{media.original_filename}"'
        else:
            response['Content-Disposition'] = f'inline; filename="{media.original_filename}"'
        return response


class InterventionMediaDeleteView(LoginRequiredMixin, View):
    def post(self, request, media_id):
        media = get_object_or_404(InterventionMedia.objects.using('app'), pk=media_id)
        intervention = media.site_intervention
        if request.user.is_field_technician and intervention.field_technician != request.user:
            return JsonResponse({'success': False, 'message': 'Permission denied.'}, status=403)

        try:
            _s3_client().delete_object(Bucket=settings.DEFAULT_S3_BUCKET, Key=media.s3_key)
        except (BotoCoreError, ClientError):
            pass  # Object may not exist; proceed with DB deletion

        media.delete(using='app')
        return JsonResponse({'success': True})


class MediaAIDataView(LoginRequiredMixin, View):
    """Return AI analysis data for a single media file as JSON."""

    def get(self, request, media_id):
        media = get_object_or_404(InterventionMedia.objects.using('app'), pk=media_id)
        if request.user.is_field_technician and media.site_intervention.field_technician != request.user:
            return JsonResponse({'error': 'Permission denied.'}, status=403)
        return JsonResponse({
            'id': str(media.id),
            'media_type': media.media_type,
            'original_filename': media.original_filename,
            'mime_type': media.mime_type,
            'ai_classification': media.ai_classification or '',
            'ai_description': media.ai_description or '',
            'ai_transcription': media.ai_transcription or '',
            'ai_full_data': media.ai_full_data,
            'ai_processed_at': media.ai_processed_at.isoformat() if media.ai_processed_at else None,
            'sync_status': media.sync_status,
        })


# ── Media AI Detail (full page) ───────────────────────────────────────────

class MediaAIDetailView(LoginRequiredMixin, View):
    template_name = 'cases/media_ai_detail.html'

    def get(self, request, media_id):
        media = get_object_or_404(
            InterventionMedia.objects.using('app').select_related(
                'site_intervention', 'site_intervention__case', 'site_intervention__case__customer'
            ),
            pk=media_id,
        )
        if request.user.is_field_technician and media.site_intervention.field_technician != request.user:
            return HttpResponseForbidden()
        return render(request, self.template_name, {'media': media})


# ── Global Media List ─────────────────────────────────────────────────────

class MediaListView(LoginRequiredMixin, View):
    template_name = 'cases/media_list.html'

    def get(self, request):
        qs = InterventionMedia.objects.using('app').select_related(
            'site_intervention', 'site_intervention__case', 'site_intervention__case__customer'
        ).defer('ai_full_data', 'ai_transcription').order_by('-acquired_at')

        if request.user.is_field_technician:
            qs = qs.filter(site_intervention__field_technician=request.user)

        type_filter = request.GET.get('type', '')
        ai_filter = request.GET.get('ai', '')
        search = request.GET.get('q', '').strip()

        if type_filter:
            qs = qs.filter(media_type=type_filter)
        if ai_filter == 'processed':
            qs = qs.filter(ai_processed_at__isnull=False)
        elif ai_filter == 'pending':
            qs = qs.filter(ai_processed_at__isnull=True)
        if search:
            qs = qs.filter(
                Q(original_filename__icontains=search) |
                Q(ai_description__icontains=search) |
                Q(ai_classification__icontains=search) |
                Q(site_intervention__case__case_number__icontains=search)
            )

        paginator = Paginator(qs, 40)
        try:
            page_obj = paginator.page(request.GET.get('page'))
        except (PageNotAnInteger, EmptyPage):
            page_obj = paginator.page(1)

        return render(request, self.template_name, {
            'page_obj': page_obj,
            'media_types': InterventionMedia.MEDIA_TYPE_CHOICES,
            'type_filter': type_filter,
            'ai_filter': ai_filter,
            'search': search,
        })


# ── Media Process List ────────────────────────────────────────────────────

class ProcessListView(LoginRequiredMixin, AdminRequiredMixin, View):
    template_name = 'cases/process_list.html'

    def get(self, request):
        qs = MediaProcess.objects.using('app').select_related(
            'media', 'media__site_intervention', 'media__site_intervention__case'
        ).order_by('-created_at')

        status_filter = request.GET.get('status', '')
        if status_filter:
            qs = qs.filter(status=status_filter)

        paginator = Paginator(qs, 30)
        try:
            processes = paginator.page(request.GET.get('page'))
        except (PageNotAnInteger, EmptyPage):
            processes = paginator.page(1)

        status_counts = [
            (s, label, MediaProcess.objects.using('app').filter(status=s).count())
            for s, label in MediaProcess.STATUS_CHOICES
        ]

        return render(request, self.template_name, {
            'processes': processes,
            'status_choices': MediaProcess.STATUS_CHOICES,
            'status_filter': status_filter,
            'status_counts': status_counts,
        })


# ── KPI Dashboard ─────────────────────────────────────────────────────────

class KPIDashboardView(LoginRequiredMixin, ManagerRequiredMixin, View):
    template_name = 'cases/kpi_dashboard.html'

    def get(self, request):
        now = timezone.now()
        month_start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)

        cases_qs = Case.objects.using('app')
        interventions_qs = SiteIntervention.objects.using('app')

        status_dist = [
            {'status': s, 'label': l, 'count': cases_qs.filter(status=s).count()}
            for s, l in Case.STATUS_CHOICES
        ]
        priority_dist = [
            {'priority': p, 'label': l, 'count': cases_qs.filter(priority=p).exclude(status='closed').count()}
            for p, l in Case.PRIORITY_CHOICES
        ]
        tech_stats = list(User.objects.using('app').filter(
            role='field_technician', is_active=True
        ).annotate(
            total=Count('interventions'),
            completed=Count('interventions', filter=Q(interventions__status='completed')),
        ).order_by('-total')[:10])

        _cm, _cc = [], []
        for _i in range(5, -1, -1):
            _m = now.month - _i
            _y = now.year
            while _m <= 0:
                _m += 12
                _y -= 1
            _ds = _date(_y, _m, 1)
            _de = _date(_y if _m < 12 else _y + 1, _m + 1 if _m < 12 else 1, 1)
            _cm.append(_ds.strftime('%b %Y'))
            _cc.append(cases_qs.filter(created_at__date__gte=_ds, created_at__date__lt=_de).count())

        ctx = {
            'total_cases': cases_qs.count(),
            'cases_this_month': cases_qs.filter(created_at__gte=month_start).count(),
            'open_cases': cases_qs.exclude(status='closed').count(),
            'closed_cases': cases_qs.filter(status='closed').count(),
            'critical_open': cases_qs.filter(priority='critical').exclude(status='closed').count(),
            'total_interventions': interventions_qs.count(),
            'completed_interventions': interventions_qs.filter(status='completed').count(),
            'active_interventions': interventions_qs.filter(status__in=['assigned', 'in_progress']).count(),
            'status_distribution': status_dist,
            'priority_distribution': priority_dist,
            'top_customers': Customer.objects.using('app').annotate(
                case_count=Count('cases')
            ).order_by('-case_count')[:5],
            'technician_stats': tech_stats,
            'chart_status_labels':   json.dumps([d['label'] for d in status_dist]),
            'chart_status_data':     json.dumps([d['count'] for d in status_dist]),
            'chart_priority_labels': json.dumps([d['label'] for d in priority_dist]),
            'chart_priority_data':   json.dumps([d['count'] for d in priority_dist]),
            'chart_months':          json.dumps(_cm),
            'chart_monthly_counts':  json.dumps(_cc),
            'chart_tech_names':      json.dumps([t.full_name for t in tech_stats[:6]]),
            'chart_tech_total':      json.dumps([t.total for t in tech_stats[:6]]),
            'chart_tech_completed':  json.dumps([t.completed for t in tech_stats[:6]]),
        }
        return render(request, self.template_name, ctx)



# ── Utilities ─────────────────────────────────────────────────────────────

def _audit(request, action, model_name, object_id, delta):
    from .models import AuditLog
    ip = request.META.get('HTTP_X_FORWARDED_FOR', '').split(',')[0].strip() or \
         request.META.get('REMOTE_ADDR')
    AuditLog.objects.using('app').create(
        user=request.user,
        action=action,
        model_name=model_name,
        object_id=object_id,
        ip_address=ip or None,
        delta=delta,
    )
