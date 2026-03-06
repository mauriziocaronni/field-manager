from django.urls import path
from . import views

app_name = 'cases'

urlpatterns = [
    # Dashboard
    path('', views.DashboardView.as_view(), name='dashboard'),

    # Customers
    path('customers/', views.CustomerListView.as_view(), name='customer_list'),
    path('customers/create/', views.CustomerCreateView.as_view(), name='customer_create'),
    path('customers/<uuid:customer_id>/', views.CustomerDetailView.as_view(), name='customer_detail'),
    path('customers/<uuid:customer_id>/toggle-active/', views.CustomerToggleActiveView.as_view(), name='customer_toggle_active'),

    # Cases
    path('cases/', views.CaseListView.as_view(), name='case_list'),
    path('cases/create/', views.CaseCreateView.as_view(), name='case_create'),
    path('cases/<uuid:case_id>/', views.CaseDetailView.as_view(), name='case_detail'),
    path('cases/<uuid:case_id>/edit/', views.CaseUpdateView.as_view(), name='case_update'),
    path('cases/<uuid:case_id>/status/', views.CaseStatusUpdateView.as_view(), name='case_status_update'),

    # Interventions
    path('interventions/', views.InterventionListView.as_view(), name='intervention_list'),
    path('interventions/create/', views.InterventionCreateView.as_view(), name='intervention_create'),
    path('interventions/<uuid:intervention_id>/', views.InterventionDetailView.as_view(), name='intervention_detail'),
    path('interventions/<uuid:intervention_id>/edit/', views.InterventionUpdateView.as_view(), name='intervention_update'),
    path('interventions/<uuid:intervention_id>/media/', views.MediaGalleryView.as_view(), name='media_gallery'),
    path('interventions/<uuid:intervention_id>/media/upload/', views.InterventionMediaUploadView.as_view(), name='media_upload'),
    path('media/<uuid:media_id>/serve/', views.InterventionMediaServeView.as_view(), name='media_serve'),
    path('media/<uuid:media_id>/delete/', views.InterventionMediaDeleteView.as_view(), name='media_delete'),
    path('media/<uuid:media_id>/ai-data/', views.MediaAIDataView.as_view(), name='media_ai_data'),
    path('media/<uuid:media_id>/ai/', views.MediaAIDetailView.as_view(), name='media_ai_detail'),

    # Global Media List
    path('media/', views.MediaListView.as_view(), name='media_list'),

    # KPI
    path('kpi/', views.KPIDashboardView.as_view(), name='kpi_dashboard'),

    # Media Processes
    path('processes/', views.ProcessListView.as_view(), name='process_list'),
]
