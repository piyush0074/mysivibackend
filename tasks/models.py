from django.db import models
from django.utils import timezone
from django.conf import settings


class TaskCategory(models.Model):
    """
    Task categories for better organization.
    Company-specific to maintain multi-tenant isolation.
    """
    name = models.CharField(max_length=100)
    company = models.ForeignKey(
        'accounts.Company',
        on_delete=models.CASCADE,
        related_name='categories'
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'task_categories'
        unique_together = ('name', 'company')
        verbose_name_plural = 'Task Categories'

    def __str__(self):
        return f"{self.name} ({self.company.name})"


class Task(models.Model):
    """
    Task model with status tracking and role-based permissions.
    """
    STATUS_CHOICES = (
        ('DEV', 'Development'),
        ('TEST', 'Testing'),
        ('STUCK', 'Stuck'),
        ('COMPLETED', 'Completed'),
    )

    title = models.CharField(max_length=255)
    description = models.TextField()
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default='DEV')
    
    # Multi-tenant isolation
    company = models.ForeignKey(
        'accounts.Company',
        on_delete=models.CASCADE,
        related_name='tasks'
    )
    
    # Categories (Many-to-Many)
    categories = models.ManyToManyField(
        TaskCategory,
        related_name='tasks',
        blank=True
    )
    
    # User relationships
    assigned_to = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='assigned_tasks',
        limit_choices_to={'role': 'REPORTEE'}
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='created_tasks',
        limit_choices_to={'role': 'MANAGER'}
    )
    
    # Soft delete support
    is_deleted = models.BooleanField(default=False)
    deleted_at = models.DateTimeField(null=True, blank=True)
    
    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'tasks'
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['company', 'is_deleted']),
            models.Index(fields=['assigned_to', 'status']),
            models.Index(fields=['created_by', 'status']),
        ]

    def __str__(self):
        return f"{self.title} - {self.get_status_display()}"

    def soft_delete(self):
        """Soft delete the task"""
        self.is_deleted = True
        self.deleted_at = timezone.now()
        self.save()

    def restore(self):
        """Restore a soft-deleted task"""
        self.is_deleted = False
        self.deleted_at = None
        self.save()


class TaskStatusHistory(models.Model):
    """
    Track status changes for audit trail.
    """
    task = models.ForeignKey(
        Task,
        on_delete=models.CASCADE,
        related_name='status_history'
    )
    previous_status = models.CharField(max_length=10, choices=Task.STATUS_CHOICES)
    new_status = models.CharField(max_length=10, choices=Task.STATUS_CHOICES)
    changed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='status_changes'
    )
    changed_at = models.DateTimeField(auto_now_add=True)
    comment = models.TextField(blank=True, null=True)

    class Meta:
        db_table = 'task_status_history'
        ordering = ['-changed_at']

    def __str__(self):
        return f"{self.task.title}: {self.previous_status} -> {self.new_status}"
