from rest_framework import viewsets, status, filters
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from .models import Task, TaskCategory
from .serializers import (
    TaskSerializer,
    TaskListSerializer,
    TaskCategorySerializer
)
from .permissions import (
    IsTaskOwnerOrManager,
    CanUpdateTaskStatus,
    SameCompanyPermission
)
from accounts.permissions import IsManager

from tasks import models
from django.db.models import Q


class TaskViewSet(viewsets.ModelViewSet):
    """
    ViewSet for Task CRUD operations with role-based permissions.
    
    List: GET /api/tasks
    Create: POST /api/tasks
    Retrieve: GET /api/tasks/{id}
    Update: PUT/PATCH /api/tasks/{id}
    Delete: DELETE /api/tasks/{id}
    """
    permission_classes = [IsAuthenticated, SameCompanyPermission]
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ['title', 'description']
    ordering_fields = ['created_at', 'updated_at', 'status']
    ordering = ['-created_at']

    def get_serializer_class(self):
        """Use lightweight serializer for list view"""
        if self.action == 'list':
            return TaskListSerializer
        return TaskSerializer

    def get_queryset(self):
        """
        Filter tasks based on user role:
        - Managers see all tasks in their company
        - Reportees see only their assigned tasks
        """
        user = self.request.user
        queryset = Task.objects.filter(company=user.company, is_deleted=False)
        print("user is reportee:", user.is_reportee())
        if user.is_reportee():
            print("Filtering tasks for reportee:", user)
            queryset = queryset.filter(assigned_to=user)
        
        # Filter by status
        status_filter = self.request.query_params.get('status', None)
        if status_filter:
            queryset = queryset.filter(status=status_filter)
        
        # Filter by assigned_to (managers only)
        assigned_to = self.request.query_params.get('assigned_to', None)
        if assigned_to and user.is_manager():
            queryset = queryset.filter(assigned_to__id=assigned_to)
        
        # 🔍 Search (title + description)
        search = self.request.query_params.get("search")
        if search:
            queryset = queryset.filter(
                Q(title__icontains=search) |
                Q(description__icontains=search)
            )

        return (
            queryset
            .select_related("assigned_to", "created_by", "company")
            .prefetch_related("categories", "status_history")
        )
        # return queryset.select_related('assigned_to', 'created_by', 'company').prefetch_related('categories', 'status_history')

    def get_permissions(self):
        """
        Set permissions based on action:
        - Only managers can create tasks
        - Both can view tasks (filtered by queryset)
        - Update/delete require specific object permissions
        """
        if self.action == 'create':
            return [IsAuthenticated(), IsManager()]
        elif self.action in ['update', 'partial_update']:
            return [IsAuthenticated(), CanUpdateTaskStatus()]
        elif self.action == 'destroy':
            return [IsAuthenticated(), IsManager()]
        return [IsAuthenticated(), SameCompanyPermission()]

    def perform_create(self, serializer):
        """Managers create tasks"""
        serializer.save(created_by=self.request.user)

    def destroy(self, request, *args, **kwargs):
        """Soft delete for managers"""
        instance = self.get_object()
        instance.soft_delete()
        return Response({
            'message': 'Task deleted successfully'
        }, status=status.HTTP_200_OK)

    @action(detail=False, methods=['get'], permission_classes=[IsAuthenticated, IsManager])
    def deleted(self, request):
        """
        List soft-deleted tasks (managers only).
        
        GET /api/tasks/deleted/
        """
        tasks = Task.objects.filter(
            company=request.user.company,
            is_deleted=True
        ).select_related('assigned_to', 'created_by')
        
        serializer = TaskListSerializer(tasks, many=True)
        return Response(serializer.data)

    @action(detail=True, methods=['post'], permission_classes=[IsAuthenticated, IsManager])
    def restore(self, request, pk=None):
        """
        Restore a soft-deleted task (managers only).
        
        POST /api/tasks/{id}/restore/
        """
        task = self.get_object()
        if not task.is_deleted:
            return Response({
                'error': 'Task is not deleted'
            }, status=status.HTTP_400_BAD_REQUEST)
        
        task.restore()
        return Response({
            'message': 'Task restored successfully',
            'task': TaskSerializer(task).data
        }, status=status.HTTP_200_OK)

    @action(detail=False, methods=['get'])
    def statistics(self, request):
        """
        Get task statistics for the user.
        
        GET /api/tasks/statistics/
        """
        user = request.user
        
        if user.is_manager():
            tasks = Task.objects.filter(company=user.company, is_deleted=False)
        else:
            tasks = Task.objects.filter(assigned_to=user, is_deleted=False)
        
        stats = {
            'total': tasks.count(),
            'by_status': {
                'dev': tasks.filter(status='DEV').count(),
                'test': tasks.filter(status='TEST').count(),
                'stuck': tasks.filter(status='STUCK').count(),
                'completed': tasks.filter(status='COMPLETED').count(),
            }
        }
        
        return Response(stats, status=status.HTTP_200_OK)


class TaskCategoryViewSet(viewsets.ModelViewSet):
    """
    ViewSet for managing task categories.
    """
    serializer_class = TaskCategorySerializer
    permission_classes = [IsAuthenticated, SameCompanyPermission]

    def get_queryset(self):
        """Get categories for user's company"""
        return TaskCategory.objects.filter(
            company=self.request.user.company
        ).order_by('name')

    def perform_create(self, serializer):
        """Create category for user's company"""
        serializer.save(company=self.request.user.company)
