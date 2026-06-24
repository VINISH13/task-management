from django.contrib import admin
from .models import Todo, Comment

@admin.register(Todo)
class TodoAdmin(admin.ModelAdmin):
    list_display = ('title', 'task', 'assignee', 'priority', 'status', 'due_date', 'created_by', 'created_at')
    list_filter = ('status', 'priority', 'due_date', 'task', 'created_by')
    search_fields = ('title', 'description', 'assignee', 'created_by__username')
    readonly_fields = ('created_at', 'updated_at', 'created_by')
    fieldsets = (
        (None, {
            'fields': ('task', 'title', 'description', 'assignee', 'priority', 'due_date', 'attachment', 'created_by')
        }),
        ('Status', {
            'fields': ('status',)
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )
    
    def save_model(self, request, obj, form, change):
        if not obj.pk:
            obj.created_by = request.user
        super().save_model(request, obj, form, change)

@admin.register(Comment)
class CommentAdmin(admin.ModelAdmin):
    list_display = ('author', 'todo', 'created_at')
    list_filter = ('created_at',)
    search_fields = ('text', 'author__username', 'todo__title')
    readonly_fields = ('created_at',)