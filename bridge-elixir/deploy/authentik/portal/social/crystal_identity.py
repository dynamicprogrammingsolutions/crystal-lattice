"""Managed callbacks for Authentik 2026.8.5. Keep OAuth validation and MFA in the issuer."""

import hmac
import os
import secrets
from time import time
from urllib.parse import urlsplit

from django.core.cache import cache
from authentik.flows.exceptions import FlowNonApplicableException
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.db import IntegrityError, transaction
from django.http import HttpResponseForbidden
from django.shortcuts import redirect
from django.utils.deprecation import MiddlewareMixin
from django.utils.timezone import now
from authentik.stages.redirect.models import RedirectStage
from requests import RequestException
from django.utils.http import url_has_allowed_host_and_scheme

from authentik.core.middleware import SESSION_KEY_IMPERSONATE_USER
from authentik.core.models import Group, User, UserSourceConnection
from authentik.events.signals import get_login_event
from authentik.flows.models import Flow, in_memory_stage
from authentik.flows.planner import FlowPlan, FlowPlanner
from authentik.flows.stage import StageView
from authentik.flows.views.executor import (
    SESSION_KEY_GET,
    SESSION_KEY_PLAN,
    SESSION_KEY_HISTORY,
)
from authentik.sources.oauth.models import OAuthSource, UserOAuthSourceConnection
from authentik.sources.oauth.types.registry import RequestKind, registry
from authentik.stages.authenticator_validate.models import AuthenticatorValidateStage
from authentik.stages.email.utils import TemplateEmailMessage
from authentik.stages.email.tasks import send_mails
from authentik.stages.password import BACKEND_INBUILT
from authentik.stages.password.models import PasswordStage
from authentik.stages.password.stage import PasswordStageView
from authentik.stages.prompt.models import PromptStage
from data.crystal_policy import Identity, Proof, mailbox_stamp, recent_password

PROVIDERS = {"crystal-bridge-google": "google", "crystal-bridge-apple": "apple"}
KEY = os.environ["BRIDGE_ADMIN_ACTION_KEY"].encode()
FAILURE = "Unable to connect this sign-in method. Please sign in with your existing method or contact the bridge administrator."


class Refuse(Exception):
    pass


def notice(address, kind, provider, code=""):
    subject = (
        "Confirm your Crystal Lattice sign-in"
        if code
        else "New sign-in method added to Crystal Lattice"
    )
    send_mails(
        None,
        TemplateEmailMessage(
            to=[("", address)],
            subject=subject,
            template_name="crystal-lattice/message.html",
            template_context={"kind": kind, "provider": provider.title(), "code": code},
        ),
    )


def require_account(user):
    if (
        not user.is_active
        or user.is_superuser
        or user.type not in ("internal", "external")
        or not user.email
    ):
        raise Refuse
    if User.objects.filter(email__iexact=user.email).exclude(pk=user.pk).exists():
        raise Refuse
    if (
        not user.all_groups()
        .filter(name__in=["bridge-administrators", "bridge-users"])
        .exists()
    ):
        raise Refuse


def proof_for(identity, user):
    require_account(user)
    privileged = (
        user.type != "external"
        or user.path != "users/bridge"
        or user.all_roles().exists()
        or user.all_groups().exclude(name="bridge-users").exists()
    )
    verified = hmac.compare_digest(
        user.attributes.get("crystal_verified_email", ""),
        mailbox_stamp(KEY, user.uuid, user.email),
    )
    return identity.proof(address=user.email, verified=verified, privileged=privileged)


def resolve(identity, address, source):
    validate_email(address)
    candidates = list(User.objects.filter(email__iexact=address)[:2])
    if len(candidates) != 1:
        raise Refuse
    user = candidates[0]
    if UserSourceConnection.objects.filter(source=source, user=user).exists():
        raise Refuse
    return user, proof_for(identity, user)


def stage(plan, model, name):
    plan.append_stage(model.objects.get(name=name))


class LinkPassword(PasswordStageView):
    """Confirm a new provider using the existing Authentik password challenge."""

    def format_title(self):
        provider = self.executor.plan.context["crystal_identity"].provider.title()
        return f"Enter your Crystal Lattice password to connect {provider}"


def recent_login_id(request, user, identity):
    if (
        not identity.verified
        or not request.user.is_authenticated
        or request.user.pk != user.pk
        or SESSION_KEY_IMPERSONATE_USER in request.session
    ):
        return None
    event = get_login_event(request)
    if recent_password(event, user, now()):
        return event.pk
    return None


def add_proof(request, plan, user, proof):
    c = plan.context
    identity = c["crystal_identity"]
    c.update(
        pending_user=user,
        pending_user_identifier=user.email,
        crystal_proof=proof,
        crystal_user_id=user.pk,
        crystal_address=user.email,
        crystal_password_version=user.password_change_date,
    )
    if proof == Proof.PASSWORD:
        if not user.has_usable_password():
            raise Refuse
        event_id = recent_login_id(request, user, identity)
        if event_id:
            c["crystal_password_login"] = event_id
        else:
            password = PasswordStage.objects.get(name="default-authentication-password")
            if BACKEND_INBUILT not in password.backends:
                raise Refuse
            plan.append_stage(
                in_memory_stage(
                    LinkPassword,
                    backends=[BACKEND_INBUILT],
                    allow_show_password=password.allow_show_password,
                    failed_attempts_before_cancel=password.failed_attempts_before_cancel,
                )
            )
    if proof == Proof.MAILBOX:
        code = secrets.token_hex(5).upper()
        c["crystal_code"] = hmac.digest(
            KEY, (c["crystal_attempt"] + code).encode(), "sha256"
        )
        notice(user.email, "verify-link", identity.provider, code)
        stage(plan, PromptStage, "crystal-confirm-mailbox")
    finish(plan)


def finish(plan):
    stage(plan, AuthenticatorValidateStage, "default-authentication-mfa-validation")
    plan.append_stage(in_memory_stage(CommitLink))


def check_attempt(c):
    if time() > c["crystal_deadline"]:
        raise Refuse
    if (
        c["crystal_identity"].relay
        and not c.get("crystal_existing")
        and not c.get("prompt_data", {}).get("relay_consent")
    ):
        raise Refuse


class RelayAddress(StageView):
    """Collect explicit consent and an address before determining the required proof."""

    def dispatch(self, request):
        plan = self.executor.plan
        c = plan.context
        try:
            check_attempt(c)
            address = c["prompt_data"]["account_address"].strip()
            user, proof = resolve(c["crystal_identity"], address, c["source"])
            add_proof(request, plan, user, proof)
        except (Refuse, ValidationError, KeyError):
            return self.executor.stage_invalid(FAILURE)
        return self.executor.stage_ok()


class CommitLink(StageView):
    """Re-read the account and serialize links before the normal issuer login stage."""

    def dispatch(self, request):
        plan = self.executor.plan
        c = plan.context
        identity = c["crystal_identity"]
        try:
            check_attempt(c)
            # Refuse a stale, different signed-in account before any link is saved.
            if (
                request.user.is_authenticated
                and request.user.pk != c["crystal_user_id"]
            ):
                raise Refuse
            flow = Flow.objects.get(slug="default-source-authentication")
            planner = FlowPlanner(flow)
            planner.use_cache = False
            completed = planner.plan(request, c)
            with transaction.atomic():
                Group.objects.select_for_update().get(name="bridge-administrators")
                source = OAuthSource.objects.select_for_update().get(
                    pk=c["source"].pk,
                    enabled=True,
                    provider_type=identity.provider,
                    slug="crystal-bridge-" + identity.provider,
                    user_matching_mode="identifier",
                )
                user = User.objects.select_for_update().get(pk=c["crystal_user_id"])
                require_account(user)
                if (
                    c["pending_user"].pk != user.pk
                    or c["crystal_address"] != user.email
                    or c["crystal_password_version"] != user.password_change_date
                ):
                    raise Refuse
                existing = UserSourceConnection.objects.filter(
                    source=source, identifier=identity.identifier
                )
                if c.get("crystal_existing"):
                    if list(existing.values_list("user_id", flat=True)) != [user.pk]:
                        raise Refuse
                else:
                    if (
                        existing.exists()
                        or UserSourceConnection.objects.filter(
                            source=source, user=user
                        ).exists()
                    ):
                        raise Refuse
                    proof = proof_for(identity, user)
                    if proof != c["crystal_proof"]:
                        raise Refuse
                    fields = c.get("prompt_data", {})
                    if proof == Proof.PASSWORD:
                        if event_id := c.get("crystal_password_login"):
                            if recent_login_id(request, user, identity) != event_id:
                                raise Refuse
                        elif (
                            c.get("auth_method") != "password"
                            or c.get("user_backend") != BACKEND_INBUILT
                        ):
                            raise Refuse
                    if not cache.add(
                        "crystal-link:" + c["crystal_attempt"], True, timeout=660
                    ):
                        raise Refuse
                    if proof == Proof.MAILBOX:
                        code = fields.pop("verification_code", "").strip().upper()
                        if not hmac.compare_digest(
                            c["crystal_code"],
                            hmac.digest(
                                KEY, (c["crystal_attempt"] + code).encode(), "sha256"
                            ),
                        ):
                            raise Refuse
                        user.attributes["crystal_verified_email"] = mailbox_stamp(
                            KEY, user.uuid, user.email
                        )
                        user.save(update_fields=["attributes"])
                    UserOAuthSourceConnection.objects.create(
                        source=source, user=user, identifier=identity.identifier
                    )
                    notice(user.email, "linked", identity.provider)
                c["pending_user"] = user
        except (
            Refuse,
            ValidationError,
            IntegrityError,
            User.DoesNotExist,
            FlowNonApplicableException,
            OAuthSource.DoesNotExist,
        ):
            return self.executor.stage_invalid(FAILURE)
        plan.bindings.extend(completed.bindings)
        plan.markers.extend(completed.markers)
        return self.executor.stage_ok()


def resume_enrollment(request, source, identity, prior):
    c = prior.context
    restored = c.get("is_restored")
    pending = c.get("pending_user")
    if (
        not pending
        or not restored
        or restored.expires <= now()
        or restored.user_id != pending.pk
        or restored.flow_id.hex != prior.flow_pk
        or c.get("crystal_provider") != identity.provider
        or time() > c.get("crystal_deadline", 0)
        or not c.get("crystal_reservation")
        or request.user.is_authenticated
    ):
        raise Refuse
    flow = Flow.objects.get(pk=prior.flow_pk)
    if flow.slug == "crystal-bridge-join":
        destination = "crystal-admin-welcome"
    elif (
        flow.slug == "crystal-bridge-request"
        and os.environ.get("BRIDGE_ADMIN_OPEN_REGISTRATION") == "true"
    ):
        destination = "crystal-admin-request-received"
    else:
        raise Refuse
    if UserSourceConnection.objects.filter(
        source=source, identifier=identity.identifier
    ).exists():
        raise Refuse
    plan = FlowPlan(flow_pk=prior.flow_pk, context=c)
    c.update(
        crystal_identity=identity,
        crystal_signup_user=pending.pk,
        crystal_signup_source=source.pk,
    )
    c.setdefault("prompt_data", {})[
        "link_account"
    ] = f"{identity.provider.title()} • {pending.email}"
    stage(plan, PromptStage, "crystal-social-enrollment")
    stage(plan, RedirectStage, destination)
    request.session[SESSION_KEY_PLAN] = plan
    request.session[SESSION_KEY_HISTORY] = []
    return redirect("/if/flow/" + flow.slug + "/")


def login(request, source, identity):
    prior = request.session.get(SESSION_KEY_PLAN)
    if prior and prior.context.get("crystal_provider"):
        return resume_enrollment(request, source, identity, prior)
    destination = request.session.get(SESSION_KEY_GET, {}).get("next", "/if/user/")
    if (
        not destination.startswith("/")
        or destination.startswith("//")
        or "\\" in destination
        or urlsplit(destination).netloc
        or not url_has_allowed_host_and_scheme(
            destination, allowed_hosts=set(), require_https=True
        )
    ):
        raise Refuse
    flow = Flow.objects.get(slug="crystal-social-sign-in")
    plan = FlowPlan(
        flow_pk=flow.pk.hex,
        context={
            "crystal_identity": identity,
            "source": source,
            "is_sso": True,
            "user_backend": BACKEND_INBUILT,
            "redirect": destination,
            "crystal_attempt": secrets.token_hex(20),
            "crystal_deadline": time() + 600,
        },
    )
    rows = list(
        UserSourceConnection.objects.filter(
            source=source, identifier=identity.identifier
        ).select_related("user")[:2]
    )
    if rows:
        if len(rows) != 1:
            raise Refuse
        user = rows[0].user
        require_account(user)
        plan.context.update(
            crystal_existing=True,
            pending_user=user,
            pending_user_identifier=user.email,
            crystal_user_id=user.pk,
            crystal_address=user.email,
            crystal_password_version=user.password_change_date,
        )
        finish(plan)
    elif identity.relay:
        stage(plan, PromptStage, "crystal-relay-account")
        plan.append_stage(in_memory_stage(RelayAddress))
    else:
        user, proof = resolve(identity, identity.email, source)
        add_proof(request, plan, user, proof)
    request.session[SESSION_KEY_PLAN] = plan
    request.session[SESSION_KEY_HISTORY] = []
    return redirect("/if/flow/crystal-social-sign-in/")


class ManagedSources(MiddlewareMixin):
    """Handle only the two managed callbacks, including when a browser session exists."""

    def process_view(self, request, view_func, view_args, view_kwargs):
        match = request.resolver_match
        slug = view_kwargs.get("source_slug")
        if (
            not match
            or match.url_name != "oauth-client-callback"
            or slug not in PROVIDERS
        ):
            return None
        try:
            source = OAuthSource.objects.get(
                slug=slug, enabled=True, provider_type=PROVIDERS[slug]
            )
            if source.user_matching_mode != "identifier":
                raise Refuse
            view = registry.find(source.provider_type, kind=RequestKind.CALLBACK)()
            view.setup(request, **view_kwargs)
            client = view.get_client(source, callback=view.get_callback_url(source))
            if (
                request.method not in ("GET", "POST")
                or not client.check_application_state()
                or len(
                    (request.POST if request.method == "POST" else request.GET).getlist(
                        "state"
                    )
                )
                != 1
            ):
                raise Refuse
            try:
                token = client.get_access_token()
            finally:
                request.session.pop(client.session_key, None)
            if not token or "error" in token:
                raise Refuse
            info = client.get_profile_info(token)
            if not info:
                raise Refuse
            return login(
                request, source, Identity.from_profile(source.provider_type, info)
            )
        except (
            Refuse,
            ValueError,
            RequestException,
            TypeError,
            KeyError,
            ValidationError,
            OAuthSource.DoesNotExist,
        ):
            return HttpResponseForbidden(FAILURE, content_type="text/plain")
