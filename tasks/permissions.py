from rest_framework import permissions


class IsManagerOrReadOnly(permissions.BasePermission):
    """
    Managers have full access, Reportees have read-only access.
    """
    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False
        
        if request.method in permissions.SAFE_METHODS:
            return True
        
        return request.user.is_manager()


class IsTaskOwnerOrManager(permissions.BasePermission):
    """
    Allow access if:
    - User is a manager from the same company
    - User is the assigned reportee
    """
    def has_object_permission(self, request, view, obj):
        user = request.user
        
        # Company isolation check
        if obj.company != user.company:
            return False
        
        # Managers can access all tasks in their company
        if user.is_manager():
            return True
        
        # Reportees can only access their assigned tasks
        if user.is_reportee() and obj.assigned_to == user:
            # Reportees can only update (PATCH/PUT) not delete
            if request.method in ['PATCH', 'PUT', 'GET']:
                return True
        
        return False


class CanUpdateTaskStatus(permissions.BasePermission):
    """
    Permission for task status updates:
    - Managers can update to any status
    - Reportees can only update to COMPLETED
    """
    def has_object_permission(self, request, view, obj):
        user = request.user
        
        # Company isolation
        if obj.company != user.company:
            return False
        
        # Managers can update any task
        if user.is_manager():
            return True
        
        # Reportees can only update their own tasks
        if user.is_reportee() and obj.assigned_to == user:
            # Additional validation happens in serializer
            return True
        
        return False

class SameCompanyPermission(permissions.BasePermission):
    """
    Ensure users can only access data from their own company.
    """
    def has_permission(self, request, view):
        return request.user and request.user.is_authenticated and request.user.company is not None

    def has_object_permission(self, request, view, obj):
        # Check if object has company field
        if hasattr(obj, 'company'):
            return obj.company == request.user.company
        
        # For User objects
        if hasattr(obj, 'company'):
            return obj.company == request.user.company
        
        return True
