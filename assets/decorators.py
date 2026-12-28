from functools import wraps
from django.shortcuts import redirect
from django.contrib import messages


def role_required(*roles):
    """Allow access only to users whose profile role is in `roles` (or superusers)."""
    def decorator(view_func):
        @wraps(view_func)
        def wrapper(request, *args, **kwargs):
            if not request.user.is_authenticated:
                return redirect("login")
            if request.user.is_superuser:
                return view_func(request, *args, **kwargs)
            try:
                if request.user.profile.role in roles:
                    return view_func(request, *args, **kwargs)
            except Exception:
                pass
            messages.error(request, "You do not have permission to perform this action.")
            return redirect("dashboard")
        return wrapper
    return decorator
