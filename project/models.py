from django.db import models

class Category(models.Model):
    name = models.CharField(max_length=50, unique=True)

    def __str__(self):
        return self.name

    class Meta:
        ordering = ['name']


class Project(models.Model):
    STATUS_CHOICES = [
        ('Planning', 'Planning'),
        ('In Progress', 'In Progress'),
        ('Review', 'Review'),
        ('Completed', 'Completed'),
    ]

    title = models.CharField(max_length=200, unique=True)
    description = models.TextField(blank=True)
    categories = models.ManyToManyField(Category, blank=True)
    status = models.CharField(max_length=50, choices=STATUS_CHOICES)
    manager_name = models.CharField(max_length=255, blank=True, null=True)
    team_members = models.ManyToManyField(
        'team.TeamMember',
        related_name='project_memberships',
        blank=True
    )
    team_leaders = models.ManyToManyField(
        'team.TeamMember',
        related_name='led_projects',
        blank=True
    )
    attachment = models.FileField(upload_to='project_attachments/', null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def get_categories_display(self):
        return ", ".join([cat.name for cat in self.categories.all()])

    def __str__(self):
        return self.title

    class Meta:
        ordering = ['-created_at']