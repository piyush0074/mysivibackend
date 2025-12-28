from django.urls import path
from .views import (
    register_manager,
    login,
    logout,
    create_reportee,
    list_reportees
)

urlpatterns = [
    # Authentication
    path('auth/register', register_manager, name='register'),
    path('auth/login', login, name='login'),
    path('auth/logout', logout, name='logout'),
    
    # User management
    path('users/reportees/create', create_reportee, name='create-reportee'),
    path('users/reportees', list_reportees, name='list-reportees'),
]
