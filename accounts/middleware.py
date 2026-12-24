import ipaddress
import logging

from django.db import IntegrityError, transaction
from django.db.models import F
from django.urls import Resolver404, resolve
from django.utils import timezone

from .models import Visitor

logger = logging.getLogger(__name__)


def client_ip(request):
    """The visitor's address, or None if it can't be determined.

    Apache appends the real address to X-Forwarded-For, so only the last entry
    is trustworthy; anything before it was sent by the visitor.
    """
    forwarded = request.META.get("HTTP_X_FORWARDED_FOR", "")
    candidate = forwarded.split(",")[-1].strip() or request.META.get("REMOTE_ADDR", "")
    try:
        return str(ipaddress.ip_address(candidate))
    except ValueError:
        return None


def safe_path(request):
    """The path without its query string, and without activation/reset tokens."""
    try:
        # Not resolved yet if the rate limit refused the request
        match = request.resolver_match or resolve(request.path_info)
    except Resolver404:
        match = None
    if match and "token" in match.kwargs:
        return "/" + match.route
    return request.path


class VisitorMiddleware:
    """Records who is on the site for the admin's Visitors page."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        try:
            self.record(request)
        except Exception:  # never break a page over visitor tracking
            logger.exception("Could not record visitor")
        return response

    def record(self, request):
        ip = client_ip(request)
        if ip is None or ipaddress.ip_address(ip).is_private:  # e.g. the check in deploy.sh
            return
        values = {
            "last_seen": timezone.now(),
            "last_path": safe_path(request)[:200],
            "user_agent": request.META.get("HTTP_USER_AGENT", "")[:300],
        }
        if request.user.is_authenticated:
            values["user_id"] = request.user.pk
        seen = Visitor.objects.filter(ip_address=ip)
        if seen.update(requests=F("requests") + 1, **values):
            return
        try:
            with transaction.atomic():
                Visitor.objects.create(ip_address=ip, requests=1, **values)
        except IntegrityError:  # another request from this address got there first
            seen.update(requests=F("requests") + 1, **values)
