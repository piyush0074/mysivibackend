from rest_framework import serializers
from .models import Task, TaskCategory, TaskStatusHistory


class TaskCategorySerializer(serializers.ModelSerializer):
    """Serializer for TaskCategory"""
    
    class Meta:
        model = TaskCategory
        fields = ['id', 'name', 'created_at']
        read_only_fields = ['id', 'created_at']


class TaskStatusHistorySerializer(serializers.ModelSerializer):
    """Serializer for task status history"""
    changed_by_username = serializers.CharField(source='changed_by.username', read_only=True)
    previous_status_display = serializers.CharField(source='get_previous_status_display', read_only=True)
    new_status_display = serializers.CharField(source='get_new_status_display', read_only=True)

    class Meta:
        model = TaskStatusHistory
        fields = ['id', 'previous_status', 'previous_status_display', 'new_status', 
                  'new_status_display', 'changed_by_username', 'changed_at', 'comment']


class TaskSerializer(serializers.ModelSerializer):
    """
    Main Task serializer with different behaviors for managers and reportees.
    """
    assigned_to_username = serializers.CharField(source='assigned_to.username', read_only=True)
    created_by_username = serializers.CharField(source='created_by.username', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    category_names = serializers.ListField(
        child=serializers.CharField(),
        write_only=True,
        required=False
    )
    categories_display = TaskCategorySerializer(source='categories', many=True, read_only=True)
    status_history = TaskStatusHistorySerializer(many=True, read_only=True)

    class Meta:
        model = Task
        fields = ['id', 'title', 'description', 'status', 'status_display',
                  'assigned_to', 'assigned_to_username', 'created_by', 'created_by_username',
                  'category_names', 'categories_display', 'status_history',
                  'created_at', 'updated_at', 'is_deleted']
        read_only_fields = ['id', 'created_by', 'created_at', 'updated_at', 'is_deleted']

    def validate_assigned_to(self, value):
        """Ensure assigned user is a reportee in the same company"""
        request = self.context.get('request')
        if request and request.user:
            if value.company != request.user.company:
                raise serializers.ValidationError("Cannot assign task to user from different company.")
            if value.role != 'REPORTEE':
                raise serializers.ValidationError("Can only assign tasks to reportees.")
        return value

    def validate_status(self, value):
        """Validate status transitions based on user role"""
        request = self.context.get('request')
        instance = self.instance
        
        # For updates only
        if instance and request and request.user:
            user = request.user
            
            # Reportees can only update to COMPLETED
            if user.is_reportee():
                if value != 'COMPLETED':
                    raise serializers.ValidationError(
                        "Reportees can only update status to COMPLETED."
                    )
                # Ensure reportee is updating their own task
                if instance.assigned_to != user:
                    raise serializers.ValidationError(
                        "You can only update tasks assigned to you."
                    )
        
        return value

    def validate(self, data):
        assigned_to = data.get('assigned_to')
        created_by = self.context['request'].user

        if assigned_to and assigned_to.company != created_by.company:
            raise serializers.ValidationError("Assigned user must belong to the same company.")

        return data

    def create(self, validated_data):
        try:
            """Create task with categories"""
            category_names = validated_data.pop('category_names', [])
            request = self.context.get('request')
            print("Request user in create:", request.user)
            # Set company and created_by
            validated_data['company'] = request.user.company
            validated_data['created_by'] = request.user
            print("Validated data in create:", validated_data)
            task = Task.objects.create(
                title=validated_data["title"],
                description=validated_data["description"],
                status=validated_data.get("status", "DEV"),
                assigned_to=validated_data["assigned_to"],
                created_by=request.user,            
                company=request.user.company,
            )
            
            # Handle categories
            if category_names:
                for cat_name in category_names:
                    category, _ = TaskCategory.objects.get_or_create(
                        name=cat_name,
                        company=request.user.company
                    )
                    task.categories.add(category)
            
            return task
        except Exception as e:
            print("Error in TaskSerializer create:", str(e))
            raise e

    def update(self, instance, validated_data):
        """Update task and track status changes"""
        category_names = validated_data.pop('category_names', None)
        request = self.context.get('request')
        
        # Track status change
        old_status = instance.status
        new_status = validated_data.get('status', old_status)
        
        # Update task
        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        instance.save()
        
        # Update categories if provided
        if category_names is not None:
            instance.categories.clear()
            for cat_name in category_names:
                category, _ = TaskCategory.objects.get_or_create(
                    name=cat_name,
                    company=request.user.company
                )
                instance.categories.add(category)
        
        # Record status change
        if old_status != new_status:
            TaskStatusHistory.objects.create(
                task=instance,
                previous_status=old_status,
                new_status=new_status,
                changed_by=request.user
            )
        
        return instance


class TaskListSerializer(serializers.ModelSerializer):
    """Lightweight serializer for task listing"""
    assigned_to_username = serializers.CharField(source='assigned_to.username', read_only=True)
    created_by_username = serializers.CharField(source='created_by.username', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    
    class Meta:
        model = Task
        fields = ['id', 'title', 'status', 'status_display', 
                  'assigned_to_username', 'created_by_username', 
                  'created_at', 'updated_at']
