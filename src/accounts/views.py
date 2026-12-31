from django.contrib.auth import login, logout
from django.http import HttpResponseRedirect
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils.html import json_script
from django.utils.safestring import mark_safe
from django.views import generic

from accounts import how_it_works
from accounts.deletion import DeletionRefused, delete_account
from accounts.forms import LoginForm
from accounts.phone_verification import PASSWORD_RESET_PHONE_NUMBER_SESSION_KEY
from results.dashboard_access import active_dashboard

LANDING_COMPARISON_ROWS = (
    {
        "aspect": "Purpose",
        "is": "A citizen-driven platform to increase transparency and accountability.",
        "is_not": "Not a system to legally challenge election results.",
    },
    {
        "aspect": "Nature",
        "is": "An open-source system built for collaboration.",
        "is_not": "Not an official government or IEBC system.",
    },
    {
        "aspect": "Approach",
        "is": "A tool for civic empowerment, not political affiliation.",
        "is_not": "Not a partisan or politically affiliated project.",
    },
    {
        "aspect": "Function",
        "is": "A platform for education, participation, and digital oversight.",
        "is_not": "Not a means to announce or declare election results.",
    },
    {
        "aspect": "Role",
        "is": "A supplementary tool for civic engagement and transparency.",
        "is_not": "Not a replacement for legal electoral processes.",
    },
)

LANDING_TRUST_ITEMS = (
    ("Open source", "All code on GitHub. All bugs in the open."),
    (
        "Hashed receipts",
        "Every submission gets a sha256 hash. Tampered numbers fail the check.",
    ),
    (
        "Community verified",
        "Two independent submissions per station before a number rolls up.",
    ),
    (
        "Independent audit",
        "Audits can be performed by Kenyan civil-society partners.",
    ),
    ("No partisan ties", "MIT licensed, with no party affiliation."),
)

LANDING_FAQ_ITEMS = (
    {
        "question": "What is Kura Zetu?",
        "answer": (
            "Kura Zetu is an open-source, citizen-led parallel vote tallying platform for "
            "Kenya. Volunteers photograph signed Form 34A result sheets at polling stations "
            "and cross-verify totals so the public can inspect a transparent record."
        ),
    },
    {
        "question": "Is Kura Zetu an official IEBC election results system?",
        "answer": (
            "No. Only the Independent Electoral and Boundaries Commission (IEBC) is "
            "legally mandated to count, tally, and declare election results in Kenya. "
            "Kura Zetu is an independent civic transparency tool and never declares winners."
        ),
    },
    {
        "question": "How does citizen verification of Form 34A results work?",
        "answer": (
            "A volunteer photographs the signed Form 34A posted at a polling station and "
            "confirms the transcribed counts. A station total rolls up to the public "
            "parallel tally only after two independent citizen submissions agree, with "
            "each submission carrying a SHA-256 receipt."
        ),
    },
    {
        "question": "What is PinVerify254?",
        "answer": (
            "PinVerify254 is Kura Zetu's community mapping tool for locating Kenya's "
            "46,000+ polling centers on the map. A polling center's GPS location is "
            "verified once three matching citizen pins confirm the same ground truth."
        ),
    },
)


def _json_ld_script(value):
    script = str(json_script(value))
    return mark_safe(
        script.replace(
            'type="application/json"',
            'type="application/ld+json"',
            1,
        )
    )


def _landing_structured_data(home_url):
    return {
        "@context": "https://schema.org",
        "@graph": [
            {
                "@type": "Organization",
                "@id": f"{home_url}#organization",
                "name": "Kura Zetu",
                "alternateName": "KuraZetu",
                "url": home_url,
                "logo": "https://kurazetu.s3.eu-west-1.amazonaws.com/static/images/social/social-site.png",
                "description": (
                    "Open-source, non-partisan citizen platform for parallel vote "
                    "tallying and polling-station verification in Kenya."
                ),
                "areaServed": {"@type": "Country", "name": "Kenya"},
                "sameAs": [
                    "https://github.com/shamash92/KuraZetu",
                    "https://docs.kurazetu.com/",
                    "https://x.com/shamash92_",
                ],
            },
            {
                "@type": "WebSite",
                "@id": f"{home_url}#website",
                "url": home_url,
                "name": "Kura Zetu",
                "inLanguage": "en-KE",
                "publisher": {"@id": f"{home_url}#organization"},
            },
            {
                "@type": "SoftwareApplication",
                "@id": f"{home_url}#software",
                "name": "Kura Zetu",
                "applicationCategory": "GovernmentApplication",
                "operatingSystem": "Web, Android",
                "url": home_url,
                "license": "https://opensource.org/licenses/MIT",
                "isAccessibleForFree": True,
                "offers": {"@type": "Offer", "price": "0", "priceCurrency": "KES"},
                "publisher": {"@id": f"{home_url}#organization"},
                "areaServed": {"@type": "Country", "name": "Kenya"},
            },
            {
                "@type": "FAQPage",
                "@id": f"{home_url}#faq",
                "mainEntity": [
                    {
                        "@type": "Question",
                        "name": item["question"],
                        "acceptedAnswer": {
                            "@type": "Answer",
                            "text": item["answer"],
                        },
                    }
                    for item in LANDING_FAQ_ITEMS
                ],
            },
        ],
    }


def home_view(request):
    if request.user.is_authenticated:
        return redirect("/ui/")

    home_url = request.build_absolute_uri(reverse("home"))
    return render(
        request,
        "landing/home.html",
        {
            "canonical_url": home_url,
            "comparison_rows": LANDING_COMPARISON_ROWS,
            "trust_items": LANDING_TRUST_ITEMS,
            "faq_items": LANDING_FAQ_ITEMS,
            "structured_data_script": _json_ld_script(
                _landing_structured_data(home_url)
            ),
        },
    )


def how_it_works_view(request):
    page_url = request.build_absolute_uri(reverse("how_it_works"))
    home_url = request.build_absolute_uri(reverse("home"))
    return render(
        request,
        "landing/how_it_works.html",
        {
            **how_it_works.context(),
            "canonical_url": page_url,
            "current_nav": "how_it_works",
            "structured_data_script": _json_ld_script(
                how_it_works.structured_data(page_url, home_url)
            ),
        },
    )


def post_login_url(user):
    return "/ui/dashboards/user/" if active_dashboard(user) else "/"


class LoginView(generic.FormView):
    form_class = LoginForm
    template_name = "accounts/login.html"

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated:
            return redirect("/accounts/already-logged-in/")
        return super().dispatch(request, *args, **kwargs)

    def get_form_kwargs(self):
        return {**super().get_form_kwargs(), "request": self.request}

    def form_valid(self, form):
        if not form.user.is_phone_verified:
            self.request.session[PASSWORD_RESET_PHONE_NUMBER_SESSION_KEY] = str(
                form.user.phone_number
            )
            return redirect("/ui/password-reset/?reason=phone_unverified")
        login(self.request, form.user)
        return super().form_valid(form)

    def get_success_url(self):
        return post_login_url(self.request.user)


def csrf_failure(request, reason=""):
    """Replace Django's CSRF error page (CSRF_FAILURE_VIEW)."""
    # Login rotates the token, so a second login POST fails after the first worked.
    if request.resolver_match.view_name == "login" and request.user.is_authenticated:
        return redirect(post_login_url(request.user))
    return render(
        request, "403_csrf.html", {"form_url": request.get_full_path()}, status=403
    )


def logout_view(request):
    logout(request)
    return HttpResponseRedirect("/")


class PasswordResetView(generic.RedirectView):
    """Send legacy reset links to the OTP-protected client flow."""

    def get_redirect_url(self, *args, **kwargs):
        return "/ui/password-reset/"


class AlreadyLoggedInView(generic.TemplateView):
    template_name = "accounts/already-loggedin.html"


DELETE_TEMPLATE = "accounts/delete_account.html"
DELETION_REFUSED_MESSAGE = (
    "This account can only be deleted by an administrator. Ask one to delete it."
)


def delete_account_view(request):
    """Step 1: what is deleted and what is kept. Public, never asks to sign in."""
    return render(request, DELETE_TEMPLATE, {"step": "about"})


class DeleteAccountConfirmView(generic.FormView):
    """Step 2: phone number and password, signed in or not."""

    form_class = LoginForm
    template_name = DELETE_TEMPLATE
    extra_context = {"step": "confirm"}

    def get_form_kwargs(self):
        return {**super().get_form_kwargs(), "request": self.request}

    def form_valid(self, form):
        signed_in_as_it = self.request.user.pk == form.user.pk
        try:
            delete_account(form.user, channel="web")
        except DeletionRefused:
            return self.render_to_response(
                self.get_context_data(form=form, refused=DELETION_REFUSED_MESSAGE)
            )
        if signed_in_as_it:
            # flush() rather than logout(): the logout signal would write an
            # auth log line tying this request to the deleted account.
            self.request.session.flush()
        return redirect("delete_account_done")


def delete_account_done_view(request):
    return render(request, DELETE_TEMPLATE, {"step": "done"})
