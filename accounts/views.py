"""Auth views: register (students only), login, logout.

Note on translation of labels/messages: form labels are defined in
Indonesian in forms.py; English rendering for dynamic form labels would
require rebuilding labels per-request. To keep full bilingual coverage of
form UI, the templates render labels via the custom {% trans %} tag and
treat form.label only as a fallback. See DEVELOPMENT_LOG.md decisions.
"""

import logging

from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.shortcuts import redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_http_methods

from accounts.forms import RegisterForm
from core.constants import ACTION_CREATE, ACTION_LOGIN, ACTION_LOGOUT
from core.i18n import get_language, translate
from core.utils import log_activity

logger = logging.getLogger(__name__)


@require_http_methods(["GET", "POST"])
def register_view(request):
    lang = get_language(request)
    if request.user.is_authenticated:
        return redirect("dashboard:home")

    if request.method == "POST":
        form = RegisterForm(request.POST, lang=lang)
        if form.is_valid():
            try:
                user = form.save()
                log_activity(user, ACTION_CREATE, user, summary="New student account registered.")
                messages.success(request, translate("auth_register_success", lang))
                return redirect("accounts:login")
            except Exception:
                logger.exception("Registration failed unexpectedly.")
                messages.error(request, translate("form_error_generic", lang))
        else:
            messages.error(request, translate("form_error_generic", lang))
    else:
        form = RegisterForm(lang=lang)
    return render(request, "accounts/register.html", {"form": form})


@require_http_methods(["GET", "POST"])
def login_view(request):
    lang = get_language(request)
    if request.user.is_authenticated:
        return redirect("dashboard:home")

    if request.method == "POST":
        username = request.POST.get("username", "").strip()
        password = request.POST.get("password", "")
        user = authenticate(request, username=username, password=password)
        if user is not None:
            login(request, user)
            log_activity(user, ACTION_LOGIN, user, summary="User logged in.")
            messages.success(request, translate("auth_login_success", lang))
            next_url = request.GET.get("next") or request.POST.get("next")
            if next_url and url_has_allowed_host_and_scheme(next_url, allowed_hosts={request.get_host()}):
                return redirect(next_url)
            return redirect("dashboard:home")
        messages.error(request, translate("auth_invalid_credentials", lang))
    return render(request, "accounts/login.html")


@require_http_methods(["POST"])
def logout_view(request):
    user = request.user
    if user.is_authenticated:
        log_activity(user, ACTION_LOGOUT, user, summary="User logged out.")
    logout(request)
    lang = get_language(request)
    messages.success(request, translate("auth_logout_success", lang))
    return redirect("accounts:login")
