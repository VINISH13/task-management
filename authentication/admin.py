from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from django.contrib.auth.forms import UserCreationForm
from django import forms
from .models import CustomUser
from team.models import TeamMember
from django.core.exceptions import ValidationError


class CustomUserAdminForm(UserCreationForm):
    designation = forms.CharField(
        max_length=100, required=True,
        widget=forms.TextInput(attrs={'class': 'form-control'})
    )
    department = forms.ChoiceField(
        choices=[('', '---------'), ('SEO', 'SEO'), ('Development', 'Development'),
                 ('UI/UX', 'UI/UX'), ('Management', 'Management')],
        required=False,
        widget=forms.Select(attrs={'class': 'form-control'})
    )
    employee_id = forms.CharField(
        max_length=50, required=True,
        widget=forms.TextInput(attrs={'class': 'form-control'})
    )

    
    is_team_leader = forms.BooleanField(
        required=False,
        label="Team Leader",
        widget=forms.CheckboxInput(attrs={'class': 'rounded'})
    )

    class Meta:
        model = CustomUser
        fields = ('username', 'email', 'first_name', 'last_name')

    def clean_employee_id(self):
        employee_id = self.cleaned_data.get('employee_id')
        if TeamMember.objects.filter(employee_id=employee_id).exists():
            raise ValidationError("This Employee ID is already in use.")
        return employee_id


@admin.register(CustomUser)
class CustomUserAdmin(UserAdmin):
    list_display = ('username', 'email', 'first_name', 'last_name',
                    'is_staff', 'is_active', 'designation', 'is_team_leader')
    list_filter = ('is_staff', 'is_active', 'groups')
    search_fields = ('username', 'email', 'first_name', 'last_name')
    readonly_fields = ('last_login', 'date_joined')
    fieldsets = (
        (None, {'fields': ('username', 'password')}),
        ('Personal Info', {'fields': ('first_name', 'last_name', 'email')}),
        ('Permissions', {'fields': ('is_active', 'is_staff', 'is_superuser',
                                    'groups', 'user_permissions')}),
        ('Important dates', {'fields': ('last_login', 'date_joined')}),
    )
    add_fieldsets = (
        (None, {
            'classes': ('wide',),
            'fields': ('username', 'email', 'first_name', 'last_name',
                       'password1', 'password2', 'employee_id',
                       'designation', 'department', 'is_team_leader'),
        }),
    )
    add_form = CustomUserAdminForm
    filter_horizontal = ('groups', 'user_permissions')
    ordering = ('username',)
    date_hierarchy = 'date_joined'

    def get_queryset(self, request):
        return super().get_queryset(request).prefetch_related('groups', 'team_member')

    def save_model(self, request, obj, form, change):
        super().save_model(request, obj, form, change)
        if not change:  
            try:
                full_name = f"{obj.first_name} {obj.last_name}".strip()
                if not full_name:
                    full_name = obj.username

                TeamMember.objects.create(
                    user=obj,
                    username=obj.username,
                    full_name=full_name,
                    employee_id=form.cleaned_data.get('employee_id'),
                    designation=form.cleaned_data.get('designation'),
                    department=form.cleaned_data.get('department') or None,
                    created_by=request.user,
                    is_team_leader=form.cleaned_data.get('is_team_leader', False)
                )
            except Exception as e:
                self.message_user(request, f"Error creating TeamMember: {str(e)}", level='error')

    def designation(self, obj):
        return (obj.team_member.designation
                if hasattr(obj, 'team_member') and obj.team_member else 'N/A')
    designation.short_description = 'Designation'

    def is_team_leader(self, obj):
        return (obj.team_member.is_team_leader
                if hasattr(obj, 'team_member') and obj.team_member else False)
    is_team_leader.boolean = True
    is_team_leader.short_description = 'Team Leader'