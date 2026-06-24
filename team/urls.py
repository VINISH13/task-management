from django.urls import path
from . import views

app_name = 'team'

urlpatterns = [
    path('', views.team, name='team'),
    path('create/', views.create_team_member, name='create_team_member'),
    path('update/<int:pk>/', views.update_team_member, name='update_team_member'),
    path('delete/<int:pk>/', views.delete_team_member, name='delete_team_member'),
    # Department API endpoints
    path('departments/', views.list_departments, name='list_departments'),
    path('departments/create/', views.create_department, name='create_department'),
    path('departments/<int:pk>/update/', views.update_department, name='update_department'),
    path('departments/<int:pk>/delete/', views.delete_department, name='delete_department'),
]