from django.db import models
from django.contrib.auth import get_user_model

CustomUser = get_user_model()


class Department(models.Model):
    """
    Department model to store department information.
    """
    name = models.CharField(max_length=100, unique=True)
    created_by = models.ForeignKey(
        CustomUser,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='created_departments'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.name

    class Meta:
        ordering = ['name']


class TeamMember(models.Model):
    user = models.OneToOneField(
        CustomUser,
        on_delete=models.CASCADE,
        null=True, blank=True,
        related_name='team_member',
        help_text='The user account this team member profile belongs to.'
    )
    username = models.CharField(
        max_length=150, unique=True, blank=True, null=True,
        help_text='The associated CustomUser username.'
    )
    full_name = models.CharField(max_length=255)
    employee_id = models.CharField(max_length=50, unique=True)
    designation = models.CharField(max_length=100)
    department = models.ForeignKey(
        Department,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='team_members'
    )

    
    is_team_leader = models.BooleanField(default=False)

    status = models.CharField(
    max_length=10,
    choices=[
        ('Active', 'Active'),
        ('Inactive', 'Inactive')
    ],
    default='Active'
)

    created_by = models.ForeignKey(
        CustomUser,
        on_delete=models.SET_NULL,
        null=True,
        related_name='created_team_members'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    plain_password = models.CharField(max_length=255, blank=True, null=True, help_text='The plain text password for reminder purposes.')
    projects = models.ManyToManyField(
        'project.Project',
        related_name='assigned_team_members',
        blank=True
    )

    def get_initials(self):
        """
        Get the first two letters of the full name (first letter of first two words).
        """
        names = self.full_name.split()
        if len(names) >= 2:
            return ''.join([name[0].upper() for name in names[:2]])
        elif len(names) == 1:
            return names[0][:2].upper()
        return '??'

    def __str__(self):
        return f"{self.full_name} ({self.employee_id})"

    class Meta:
        ordering = ['full_name']