import logging
from urllib import request

logger = logging.getLogger(__name__)

def log_request_middleware(get_response):
    """
    Middleware to log the Authorization header for debugging purposes.
    """
    def middleware(request):
        # print("abc")
        # print(request.user)
        # print(request.headers.get('Authorization'))
        # auth = request.META.get("HTTP_AUTHORIZATION")
        # print("AUTH HEADER:", auth)
        logger.info(f"Authorization Header: {request.headers.get('Authorization')}")
        return get_response(request)

    return middleware