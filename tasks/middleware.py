from django.core.cache import cache
from django.http import JsonResponse
from django.conf import settings
import time


class RateLimitMiddleware:
    """
    Rate limiting middleware that limits API requests per IP and per user.
    
    Uses Django's cache framework (can be backed by Redis for production).
    
    Rate limits are configured in settings.py:
    - RATE_LIMIT_AUTH: For authentication endpoints
    - RATE_LIMIT_TASK_CREATE: For task creation
    - RATE_LIMIT_TASK_LIST: For task listing
    - RATE_LIMIT_GENERAL: For other endpoints
    
    Trade-offs:
    1. Memory-based (default cache): Fast but not distributed, resets on server restart
    2. Redis-based: Persistent, distributed, but requires Redis setup
    3. Per-minute window: Simple but can allow bursts at window boundaries
    4. Sliding window would be more accurate but more complex
    """
    
    def __init__(self, get_response):
        self.get_response = get_response
        
        # Rate limits (requests per minute)
        self.rate_limits = {
            'auth': getattr(settings, 'RATE_LIMIT_AUTH', 10),
            'task_create': getattr(settings, 'RATE_LIMIT_TASK_CREATE', 30),
            'task_list': getattr(settings, 'RATE_LIMIT_TASK_LIST', 60),
            'general': getattr(settings, 'RATE_LIMIT_GENERAL', 100),
        }

    def __call__(self, request):
        # Skip rate limiting for admin panel
        if request.path.startswith('/admin/'):
            return self.get_response(request)
        
        # Determine rate limit category
        limit_category = self._get_limit_category(request)
        rate_limit = self.rate_limits.get(limit_category, self.rate_limits['general'])
        
        # Get identifier (IP + User if authenticated)
        identifier = self._get_identifier(request)
        
        # Check rate limit
        if not self._check_rate_limit(identifier, rate_limit):
            return JsonResponse({
                'error': 'Rate limit exceeded',
                'message': f'Too many requests. Limit: {rate_limit} requests per minute.',
                'retry_after': 60
            }, status=429)
        
        response = self.get_response(request)
        
        # Add rate limit headers
        response['X-RateLimit-Limit'] = str(rate_limit)
        response['X-RateLimit-Remaining'] = str(self._get_remaining(identifier, rate_limit))
        
        return response

    def _get_identifier(self, request):
        """
        Generate unique identifier for rate limiting.
        Uses both IP address and user ID if authenticated.
        """
        # Get IP address
        x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
        if x_forwarded_for:
            ip = x_forwarded_for.split(',')[0]
        else:
            ip = request.META.get('REMOTE_ADDR', '')
        
        # Add user ID if authenticated
        if request.user.is_authenticated:
            return f"user_{request.user.id}_{ip}"
        
        return f"ip_{ip}"

    def _get_limit_category(self, request):
        """
        Determine which rate limit category applies to this request.
        """
        path = request.path
        method = request.method
        
        # Authentication endpoints
        if '/api/auth/' in path:
            return 'auth'
        
        # Task creation
        if '/api/tasks/' in path and method == 'POST':
            return 'task_create'
        
        # Task listing
        if '/api/tasks/' in path and method == 'GET':
            return 'task_list'
        
        return 'general'

    def _check_rate_limit(self, identifier, limit):
        """
        Check if request is within rate limit.
        Uses fixed window counter.
        """
        current_minute = int(time.time() / 60)
        cache_key = f"rate_limit_{identifier}_{current_minute}"
        
        # Get current count
        count = cache.get(cache_key, 0)
        
        if count >= limit:
            return False
        
        # Increment counter
        cache.set(cache_key, count + 1, 60)  # Expire after 60 seconds
        
        return True

    def _get_remaining(self, identifier, limit):
        """
        Get remaining requests in current window.
        """
        current_minute = int(time.time() / 60)
        cache_key = f"rate_limit_{identifier}_{current_minute}"
        count = cache.get(cache_key, 0)
        return max(0, limit - count)
