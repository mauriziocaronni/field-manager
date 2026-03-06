from django.urls import path
from . import views

app_name = 'authentication'

urlpatterns = [
    path('login/', views.LoginView.as_view(), name='login'),
    path('logout/', views.LogoutView.as_view(), name='logout'),
    path('profile/', views.UserProfileView.as_view(), name='profile'),
    path('users/', views.UserListView.as_view(), name='user_list'),
    path('users/create/', views.UserCreateView.as_view(), name='user_create'),
    path('users/<uuid:user_id>/', views.UserDetailView.as_view(), name='user_detail'),
    path('users/<uuid:user_id>/toggle-active/', views.UserToggleActiveView.as_view(), name='user_toggle_active'),
    path('users/<uuid:user_id>/reset-password/', views.UserResetPasswordView.as_view(), name='user_reset_password'),
]
