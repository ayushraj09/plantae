import ipaddress

from django.core.cache import caches
from django.http import HttpResponse, JsonResponse

from .middleware import client_ip

# (name, requests allowed, window in seconds), counted per IP address.
# Static files and photos are served by Apache and don't count.
ALL_REQUESTS = ("all", 120, 60)
NOT_FOUND = ("not_found", 20, 3600)  # scanners guess at files that don't exist

# Never limited: Slack signs its calls, and a payment confirmation must always get through.
EXEMPT_PATHS = ("/agent/slack/", "/orders/razorpay/callback/")

MESSAGE = "Too many requests. Please wait a little and try again."


def _count(cache, rule, ip):
    """Add one to this IP's counter for the rule and return the new total."""
    name, _, window = rule
    key = f"{name}:{ip}"
    cache.add(key, 0, window)
    try:
        return cache.incr(key)
    except ValueError:  # expired between the two calls
        cache.set(key, 1, window)
        return 1


class RateLimitMiddleware:
    """Answers 429 to an IP address that sends too many requests."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        ip = client_ip(request)
        if ip is None or ipaddress.ip_address(ip).is_private or request.path.startswith(EXEMPT_PATHS):
            return self.get_response(request)

        cache = caches["ratelimit"]
        too_many = _count(cache, ALL_REQUESTS, ip) > ALL_REQUESTS[1]
        too_many_misses = cache.get(f"{NOT_FOUND[0]}:{ip}", 0) >= NOT_FOUND[1]
        # Staff are checked last, because it needs a database lookup
        if (too_many or too_many_misses) and not (request.user.is_authenticated and request.user.is_staff):
            return self.refuse(request, ALL_REQUESTS[2] if too_many else NOT_FOUND[2])

        response = self.get_response(request)
        if response.status_code == 404:
            _count(cache, NOT_FOUND, ip)
        return response

    def refuse(self, request, retry_after):
        if request.path.startswith("/agent/"):  # the chat widget expects JSON
            response = JsonResponse({"response": MESSAGE, "error": MESSAGE, "interrupt": False}, status=429)
        else:
            response = HttpResponse(MESSAGE, status=429, content_type="text/plain")
        response["Retry-After"] = str(retry_after)
        return response
