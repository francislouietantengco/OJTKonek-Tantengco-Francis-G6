from functools import wraps

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.shortcuts import redirect


def role_required(*roles):
    """
    Allow only logged-in users whose role is in `roles` (BR-05). The check runs in the
    view itself, so hiding a button in a template is never the only protection.
      - Logged-out user        -> sent to the login page (by @login_required)
      - Wrong role             -> sent back to their own dashboard with an error message
      - Right role, no profile -> 403 page (e.g. an account created in /admin without a profile),
                                  instead of crashing on request.user.profile
    """

    def decorator(view_func):
        @wraps(view_func)
        @login_required
        def wrapper(request, *args, **kwargs):
            if request.user.role not in roles:
                messages.error(request, "You do not have permission to open that page.")
                return redirect("accounts:dashboard")
            if request.user.profile is None:
                messages.error(request, "Your account has no profile yet. Please contact the administrator.")
                raise PermissionDenied("User has no role profile.")
            return view_func(request, *args, **kwargs)

        return wrapper

    return decorator
