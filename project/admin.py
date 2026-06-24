from django.contrib import admin
from .models import Project, Category
from team.models import TeamMember

class CategoryAdmin(admin.ModelAdmin):
    list_display = ('name',)
    search_fields = ('name',)

admin.site.register(Category, CategoryAdmin)

class ProjectAdmin(admin.ModelAdmin):
    list_display = ('title', 'get_categories_display', 'status', 'manager_name', 'team_members_count', 'created_at', 'updated_at')
    list_filter = ('status', 'categories',)
    search_fields = ('title', 'description', 'manager_name')
    filter_horizontal = ('team_members', 'team_leaders', 'categories')
    list_per_page = 25
    date_hierarchy = 'created_at'

    fieldsets = (
        (None, {
            'fields': ('title', 'description')
        }),
        ('Details', {
            'fields': ('categories', 'status', 'manager_name', 'team_members', 'team_leaders', 'attachment')
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )

    readonly_fields = ('created_at', 'updated_at')

    def team_members_count(self, obj):
        return obj.team_members.count()
    team_members_count.short_description = 'Team Members Count'

    def get_queryset(self, request):
        return super().get_queryset(request).prefetch_related('team_members', 'team_leaders', 'categories')

admin.site.register(Project, ProjectAdmin)