from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.http import JsonResponse
from django.shortcuts import redirect, render
from django.views import View

from .models import User


class AdminRequiredMixin(UserPassesTestMixin):
    def test_func(self):
        return self.request.user.is_authenticated and self.request.user.is_admin


class LoginView(View):
    template_name = 'authentication/login.html'

    def get(self, request):
        if request.user.is_authenticated:
            return redirect('cases:dashboard')
        return render(request, self.template_name)

    def post(self, request):
        username = request.POST.get('username', '').strip()
        password = request.POST.get('password', '')
        remember = request.POST.get('remember_me')

        user = authenticate(request, username=username, password=password)
        if user:
            if not user.is_active:
                messages.error(request, 'Your account has been disabled.')
                return render(request, self.template_name, {'username': username})
            login(request, user)
            if not remember:
                request.session.set_expiry(0)
            next_url = request.GET.get('next', '/')
            return redirect(next_url)

        messages.error(request, 'Invalid username or password.')
        return render(request, self.template_name, {'username': username})


class LogoutView(LoginRequiredMixin, View):
    def post(self, request):
        logout(request)
        return redirect('authentication:login')


class UserProfileView(LoginRequiredMixin, View):
    template_name = 'authentication/user_profile.html'

    def get(self, request):
        return render(request, self.template_name, {'profile_user': request.user})

    def post(self, request):
        user = request.user
        user.first_name = request.POST.get('first_name', user.first_name).strip()
        user.last_name = request.POST.get('last_name', user.last_name).strip()
        user.phone = request.POST.get('phone', user.phone or '').strip() or None
        user.save(using='app')
        messages.success(request, 'Profile updated successfully.')
        return redirect('authentication:profile')


class UserListView(LoginRequiredMixin, AdminRequiredMixin, View):
    template_name = 'authentication/user_list.html'

    def get(self, request):
        qs = User.objects.using('app').select_related('customer')
        role_filter = request.GET.get('role', '')
        search = request.GET.get('search', '').strip()
        if role_filter:
            qs = qs.filter(role=role_filter)
        if search:
            qs = qs.filter(email__icontains=search) | qs.filter(first_name__icontains=search) | qs.filter(last_name__icontains=search)
        return render(request, self.template_name, {
            'users': qs,
            'role_choices': User.ROLE_CHOICES,
            'role_filter': role_filter,
            'search': search,
        })


class UserDetailView(LoginRequiredMixin, AdminRequiredMixin, View):
    template_name = 'authentication/user_detail.html'

    def get(self, request, user_id):
        from django.shortcuts import get_object_or_404
        from cases.models import Customer
        profile_user = get_object_or_404(User.objects.using('app'), pk=user_id)
        customers = Customer.objects.using('app').filter(is_active=True).order_by('name')
        return render(request, self.template_name, {
            'profile_user': profile_user,
            'role_choices': User.ROLE_CHOICES,
            'customers': customers,
        })

    def post(self, request, user_id):
        from django.shortcuts import get_object_or_404
        from cases.models import Customer
        profile_user = get_object_or_404(User.objects.using('app'), pk=user_id)
        profile_user.first_name = request.POST.get('first_name', '').strip()
        profile_user.last_name = request.POST.get('last_name', '').strip()
        profile_user.role = request.POST.get('role', profile_user.role)
        profile_user.phone = request.POST.get('phone', '').strip() or None
        customer_id = request.POST.get('customer_id', '')
        if customer_id:
            profile_user.customer = Customer.objects.using('app').filter(pk=customer_id).first()
        else:
            profile_user.customer = None
        profile_user.save(using='app')
        messages.success(request, f'User {profile_user.full_name} updated.')
        return redirect('authentication:user_detail', user_id=user_id)


class UserCreateView(LoginRequiredMixin, AdminRequiredMixin, View):
    template_name = 'authentication/user_detail.html'

    def get(self, request):
        from cases.models import Customer
        customers = Customer.objects.using('app').filter(is_active=True).order_by('name')
        return render(request, self.template_name, {
            'profile_user': None,
            'role_choices': User.ROLE_CHOICES,
            'customers': customers,
            'creating': True,
        })

    def post(self, request):
        from cases.models import Customer
        email = request.POST.get('email', '').strip()
        if User.objects.using('app').filter(email=email).exists():
            messages.error(request, 'A user with this email already exists.')
            return redirect('authentication:user_create')
        customer_id = request.POST.get('customer_id', '')
        customer = Customer.objects.using('app').filter(pk=customer_id).first() if customer_id else None
        user = User.objects.db_manager('app').create_user(
            email=email,
            password=request.POST.get('password', 'ChangeMe123!'),
            first_name=request.POST.get('first_name', '').strip(),
            last_name=request.POST.get('last_name', '').strip(),
            role=request.POST.get('role', 'field_technician'),
            phone=request.POST.get('phone', '').strip() or None,
            customer=customer,
        )
        messages.success(request, f'User {user.full_name} created successfully.')
        return redirect('authentication:user_detail', user_id=user.id)


class UserToggleActiveView(LoginRequiredMixin, AdminRequiredMixin, View):
    def post(self, request, user_id):
        from django.shortcuts import get_object_or_404
        if str(request.user.id) == str(user_id):
            return JsonResponse({'success': False, 'message': 'You cannot disable your own account.'}, status=400)
        user = get_object_or_404(User.objects.using('app'), pk=user_id)
        user.is_active = not user.is_active
        user.save(using='app')
        status = 'enabled' if user.is_active else 'disabled'
        return JsonResponse({'success': True, 'is_active': user.is_active, 'message': f'User {status}.'})


class UserResetPasswordView(LoginRequiredMixin, AdminRequiredMixin, View):
    def post(self, request, user_id):
        from django.shortcuts import get_object_or_404
        user = get_object_or_404(User.objects.using('app'), pk=user_id)
        new_password = request.POST.get('new_password', 'ChangeMe123!')
        user.set_password(new_password)
        user.save(using='app')
        return JsonResponse({'success': True, 'message': 'Password reset successfully.'})
