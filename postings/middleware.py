"""ISS-01 / BR-18: close expired postings on any request, not only on posting pages.

The check runs at most once every EXPIRE_CHECK_SECONDS per server process, so it costs
one UPDATE query every few minutes instead of one per page. The daily
close_expired_postings command (scripts/close_expired_postings.bat) covers the hours
when nobody opens the site.
"""
import logging

from django.conf import settings
from django.core.cache import cache
from django.db import DatabaseError

from .models import OjtPosting

logger = logging.getLogger(__name__)

CACHE_KEY = "postings:last_expire_check"


class CloseExpiredPostingsMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        interval = getattr(settings, "EXPIRE_CHECK_SECONDS", 300)
        # cache.add only succeeds when the key is missing, so one request per interval does the work.
        if cache.add(CACHE_KEY, True, timeout=interval):
            try:
                closed = OjtPosting.close_expired()
                if closed:
                    logger.info("Closed %s expired posting(s).", closed)
            except DatabaseError:
                # Never break a page because of this background check.
                cache.delete(CACHE_KEY)
                logger.exception("Could not close expired postings.")
        return self.get_response(request)
