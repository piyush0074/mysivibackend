from rest_framework import status
from rest_framework.decorators import api_view, permission_classes, authentication_classes
from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework.response import Response
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework_simplejwt.tokens import RefreshToken
from django.contrib.auth import authenticate
from .models import User
from .serializers import (
    UserRegistrationSerializer,
    ReporteeCreationSerializer,
    UserSerializer
)
from .permissions import IsManager


@api_view(['POST'])
@permission_classes([AllowAny])
def register_manager(request):
    """
    Register a new manager and create a company.
    
    POST /api/auth/register
    Body: {
        "username": "manager@company.com",
        "password": "securepassword",
        "password_confirm": "securepassword",
        "company_name": "My Company"
    }
    """
    serializer = UserRegistrationSerializer(data=request.data)
    if serializer.is_valid():
        user = serializer.save()
        
        # Generate tokens
        refresh = RefreshToken.for_user(user)
        
        return Response({
            'message': 'Manager registered successfully',
            'user': UserSerializer(user).data,
            'tokens': {
                'refresh': str(refresh),
                'access': str(refresh.access_token),
            }
        }, status=status.HTTP_201_CREATED)
    
    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


@api_view(['POST'])
@permission_classes([AllowAny])
def login(request):
    """
    Login endpoint for both managers and reportees.
    
    POST /api/auth/login
    Body: {
        "username": "user@company.com",
        "password": "password"
    }
    """
    username = request.data.get('username')
    password = request.data.get('password')
    
    if not username or not password:
        return Response({
            'error': 'Please provide both username and password'
        }, status=status.HTTP_400_BAD_REQUEST)
    
    user = User.objects.get(username=username)
    if user is None or not user.check_password(password):
        return Response({
            'error': 'Invalid credentials'
        }, status=status.HTTP_401_UNAUTHORIZED)
    
    if not user.is_active:
        return Response({
            'error': 'User account is disabled'
        }, status=status.HTTP_401_UNAUTHORIZED)
    
    # Generate tokens
    refresh = RefreshToken.for_user(user)
    
    return Response({
        'message': 'Login successful',
        'user': UserSerializer(user).data,
        'tokens': {
            'refresh': str(refresh),
            'access': str(refresh.access_token),
        }
    }, status=status.HTTP_200_OK)


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def logout(request):
    """
    Logout endpoint - invalidate the refresh token.

    POST /api/auth/logout/
    Body: {
        "refresh": "<refresh_token>"
    }
    """
    refresh_token = request.data.get('refresh')
    if not refresh_token:
        return Response({
            'error': 'Refresh token is required for logout.'
        }, status=status.HTTP_400_BAD_REQUEST)

    try:
        token = RefreshToken(refresh_token)
        token.blacklist()
        return Response({
            'message': 'Logout successful. Token has been invalidated.'
        }, status=status.HTTP_200_OK)
    except Exception as e:
        return Response({
            'error': 'Failed to blacklist token.',
            'details': str(e)
        }, status=status.HTTP_400_BAD_REQUEST)


@api_view(['POST'])
@permission_classes([IsAuthenticated, IsManager])
def create_reportee(request):
    """
    Manager creates a reportee account.
    
    POST /api/users/reportees/create
    Body: {
        "username": "reportee@company.com",
        "password": "securepassword"
    }
    """
    serializer = ReporteeCreationSerializer(data=request.data, context={'request': request})
    if serializer.is_valid():
        reportee = serializer.save()
        return Response({
            'message': 'Reportee created successfully',
            'user': UserSerializer(reportee).data
        }, status=status.HTTP_201_CREATED)
    
    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


@api_view(['GET'])
@permission_classes([IsAuthenticated, IsManager])
@authentication_classes([JWTAuthentication]) 
def list_reportees(request):
    """
    List all reportees in the manager's company.
    
    GET /api/users/reportees
    """
    print(request.user)
    reportees = User.objects.filter(
        company=request.user.company,
        role='REPORTEE'
    ).order_by('-created_at')
    
    serializer = UserSerializer(reportees, many=True)
    return Response(serializer.data, status=status.HTTP_200_OK)
