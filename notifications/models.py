# notifications/models.py
from django.db import models
from django.contrib.auth import get_user_model
from django.utils import timezone
from django.utils.timesince import timesince

User = get_user_model()

class Notification(models.Model):
    NOTIFICATION_TYPES = (
        ('project_added', 'Added to Project'),
        ('task_created', 'Task Created'),
        ('task_comment', 'New Comment'),
    )

    recipient = models.ForeignKey(User, on_delete=models.CASCADE, related_name='notifications')
    sender = models.ForeignKey(User, on_delete=models.CASCADE, related_name='sent_notifications')
    type = models.CharField(max_length=20, choices=NOTIFICATION_TYPES)
    message = models.TextField()
    project = models.ForeignKey('project.Project', null=True, blank=True, on_delete=models.CASCADE)
    task = models.ForeignKey('tasks.Task', null=True, blank=True, on_delete=models.CASCADE)
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.sender} → {self.recipient}: {self.type}"

    def time_ago(self):
        return timesince(self.created_at)