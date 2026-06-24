from django.urls import path
from . import views

app_name = 'todo'

urlpatterns = [
    path('<int:task_id>/', views.todo_list, name='todo_list'),
    path('update/<int:todo_id>/', views.update_todo_status, name='update_todo_status'),
    path('full-update/<int:todo_id>/', views.update_todo, name='update_todo'),
    path('delete/<int:todo_id>/', views.delete_todo, name='delete_todo'),
    path('comments/<int:todo_id>/', views.get_comments, name='get_comments'),
    path('comment/<int:todo_id>/', views.add_comment, name='add_comment'),
]