from datetime import timedelta

from django.utils import timezone

from .models import Visitor

VISITOR_RETENTION_DAYS = 30


def delete_old_visitors() -> None:
    """Scheduled daily: IP addresses are personal data, so don't keep them forever."""
    Visitor.objects.filter(last_seen__lt=timezone.now() - timedelta(days=VISITOR_RETENTION_DAYS)).delete()
