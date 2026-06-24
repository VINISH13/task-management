from django.db import models
from team.models import TeamMember


class UserActivity(models.Model):
    team_member = models.ForeignKey(
        TeamMember,
        on_delete=models.CASCADE,
        related_name='activities'
    )

    date = models.DateField()

    active_seconds = models.PositiveIntegerField(default=0)
    idle_seconds = models.PositiveIntegerField(default=0)

    status = models.CharField(
        max_length=10,
        choices=[
            ('active', 'Active'),
            ('idle', 'Idle')
        ],
        default='active'
    )

    last_activity = models.DateTimeField(null=True, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ('team_member', 'date')

    def __str__(self):
        return f"{self.team_member.full_name} - {self.date}"
