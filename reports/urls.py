from django.urls import path
from . import views

app_name = 'reports'

urlpatterns = [
    path('', views.reports_dashboard, name='dashboard'),
    path('employee-performance/', views.employee_performance, name='employee_performance'),
    path('employee-performance/<int:employee_id>/', views.employee_performance, name='employee_performance_detail'),
    path('project-report/', views.project_report, name='project_report'),
    path('employee-report/', views.employee_report, name='employee_report'),
    path( 'activity-report/',views.activity_report,name='activity_report'),
    path('download-activity-excel/',views.download_activity_excel,name='download_activity_excel'),
    path('documentation/',views.documentation,name='documentation'),
    path( 'view-documents/<int:project_id>/', views.view_documents, name='view_documents'),
    path('document-file/<int:doc_id>/', views.document_file, name='document_file'),
]