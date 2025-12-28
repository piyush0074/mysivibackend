from rest_framework import permissions


class IsManager(permissions.BasePermission):
    """
    Permission class to check if user is a Manager.
    """
    def has_permission(self, request, view):
        return request.user and request.user.is_authenticated and request.user.is_manager()


class IsReportee(permissions.BasePermission):
    """
    Permission class to check if user is a Reportee.
    """
    def has_permission(self, request, view):
        return request.user and request.user.is_authenticated and request.user.is_reportee()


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
