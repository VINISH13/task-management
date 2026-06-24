from django.urls import path
from .views import update_activity

urlpatterns = [
    path('update-activity/', update_activity, name='update_activity'),
]