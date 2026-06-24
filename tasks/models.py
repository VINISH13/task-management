from django.db import models
from django.contrib.auth import get_user_model
from project.models import Project, Category

User = get_user_model()

class Task(models.Model):
    STATUS_CHOICES = [
        ('Todo', 'Todo'),
        ('In Progress', 'In Progress'),
        ('Completed', 'Completed'),
    ]
    
    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name='tasks')
    title = models.CharField(max_length=255, blank=True, null=True)  # ADD if missing
    description = models.TextField(blank=True, null=True)  # ADD if missing
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='Todo')  # ADD if missing
    categories = models.ManyToManyField(Category, blank=True)
    
    # Assignment
    assigned_to = models.ForeignKey(  # ADD if missing
        'team.TeamMember',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='assigned_tasks'
    )
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    created_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='created_tasks')

    def get_categories_display(self):
        return ", ".join([cat.name for cat in self.categories.all()])
    
    def get_status_display(self):
        return self.status

    def __str__(self):
        return f"{self.project.title} - {self.title or f'Task {self.id}'}"

    class Meta:
        ordering = ['-created_at']