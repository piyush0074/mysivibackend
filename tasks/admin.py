from django.contrib import admin
from .models import Task, TaskCategory, TaskStatusHistory


@admin.register(TaskCategory)
class TaskCategoryAdmin(admin.ModelAdmin):
    list_display = ['name', 'company', 'created_at']
    list_filter = ['company', 'created_at']
    search_fields = ['name']


@admin.register(Task)
class TaskAdmin(admin.ModelAdmin):
    list_display = ['title', 'status', 'assigned_to', 'created_by', 'company', 'is_deleted', 'created_at']
    list_filter = ['status', 'company', 'is_deleted', 'created_at']
    search_fields = ['title', 'description']
    filter_horizontal = ['categories']
    readonly_fields = ['created_at', 'updated_at', 'deleted_at']
    
    fieldsets = (
        ('Basic Info', {'fields': ('title', 'description', 'status')}),
        ('Assignment', {'fields': ('company', 'assigned_to', 'created_by', 'categories')}),
        ('Deletion', {'fields': ('is_deleted', 'deleted_at')}),
        ('Timestamps', {'fields': ('created_at', 'updated_at')}),
    )


@admin.register(TaskStatusHistory)
class TaskStatusHistoryAdmin(admin.ModelAdmin):
    list_display = ['task', 'previous_status', 'new_status', 'changed_by', 'changed_at']
    list_filter = ['previous_status', 'new_status', 'changed_at']
    search_fields = ['task__title', 'changed_by__username']
    readonly_fields = ['changed_at']
