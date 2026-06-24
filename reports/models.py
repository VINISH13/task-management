from project.models import Project
from django.db import models

class ProjectDocument(models.Model):

    project = models.ForeignKey(
        Project,
        on_delete=models.CASCADE,
        related_name='documents',
        null=True,
        blank=True
    )

    DOCUMENT_TYPES = (
        ('flow_scope', 'Flow & Scope'),
        ('proposal', 'Proposal'),
        ('completion', 'Completion'),
    )

    document_type = models.CharField(
        max_length=30,
        choices=DOCUMENT_TYPES
    )

    file = models.FileField(
        upload_to='documents/'
    )

    uploaded_at = models.DateTimeField(
        auto_now_add=True
    )