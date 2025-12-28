from rest_framework import serializers
from django.contrib.auth.password_validation import validate_password
from .models import User, Company


class CompanySerializer(serializers.ModelSerializer):
    """Serializer for Company model"""
    
    class Meta:
        model = Company
        fields = ['id', 'name', 'created_at', 'is_active']
        read_only_fields = ['id', 'created_at']


class UserRegistrationSerializer(serializers.ModelSerializer):
    """
    Serializer for manager registration.
    Creates a new company and manager user.
    """
    password = serializers.CharField(write_only=True, validators=[validate_password])
    password_confirm = serializers.CharField(write_only=True)
    company_name = serializers.CharField(write_only=True)

    class Meta:
        model = User
        fields = ['username', 'password', 'password_confirm', 'company_name']

    def validate(self, attrs):
        if attrs['password'] != attrs['password_confirm']:
            raise serializers.ValidationError({"password": "Passwords don't match."})
        return attrs

    def create(self, validated_data):
        validated_data.pop('password_confirm')
        company_name = validated_data.pop('company_name')
        
        # Create company
        company, _ = Company.objects.get_or_create(name=company_name)
        
        # Create manager user
        user = User.objects.create_user(
            username=validated_data['username'],
            password=validated_data['password'],
            role='MANAGER',
            company=company
        )
        return user


class ReporteeCreationSerializer(serializers.ModelSerializer):
    """
    Serializer for managers to create reportee accounts.
    """
    password = serializers.CharField(write_only=True, validators=[validate_password])

    class Meta:
        model = User
        fields = ['username', 'password']

    def create(self, validated_data):
        request = self.context.get('request')
        manager = request.user
        
        # Create reportee under same company
        user = User.objects.create_user(
            username=validated_data['username'],
            password=validated_data['password'],
            role='REPORTEE',
            company=manager.company,
            created_by=manager
        )
        return user


class UserSerializer(serializers.ModelSerializer):
    """Serializer for User display"""
    company_name = serializers.CharField(source='company.name', read_only=True)
    role_display = serializers.CharField(source='get_role_display', read_only=True)

    class Meta:
        model = User
        fields = ['id', 'username', 'role', 'role_display', 'company_name', 
                  'created_at', 'updated_at', 'is_active']
        read_only_fields = ['id', 'created_at', 'updated_at']
