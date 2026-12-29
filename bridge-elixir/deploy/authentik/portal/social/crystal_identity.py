"""Managed callbacks for Authentik 2026.8.5. Keep OAuth validation and MFA in the issuer."""

import hmac
import json
import os
import secrets
from time import time
from urllib.parse import parse_qs, urlencode, urlsplit

from django.contrib.auth import logout
from django.core.cache import cache
from authentik.flows.exceptions import FlowNonApplicableException
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.db import IntegrityError, transaction
from django.http import HttpResponseForbidden, QueryDict
from django.shortcuts import redirect, render
from django.utils.deprecation import MiddlewareMixin
from django.utils.timezone import now
from authentik.stages.redirect.models import RedirectStage
from requests import RequestException
from structlog.stdlib import get_logger
from authentik.sources.oauth.clients.oauth2 import OAuth2Client
from django.utils.http import url_has_allowed_host_and_scheme

from authentik.core.middleware import SESSION_KEY_IMPERSONATE_USER
from authentik.core.models import Group, User, UserSourceConnection
from authentik.events.signals import get_login_event
from authentik.flows.models import Flow, FlowToken, in_memory_stage
from authentik.flows.planner import FlowPlan, FlowPlanner
from authentik.flows.stage import StageView
from authentik.flows.views.executor import (
    SESSION_KEY_GET,
    SESSION_KEY_PLAN,
    SESSION_KEY_HISTORY,
)
from authentik.policies.denied import AccessDeniedResponse
from authentik.providers.oauth2.models import OAuth2Provider
from authentik.providers.oauth2.utils import HttpResponseRedirectScheme
from authentik.flows.challenge import HttpChallengeResponse
from authentik.flows.views.executor import to_stage_response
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

LOGGER = get_logger()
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
            switching = (
                request.user.is_authenticated
                and request.user.pk != c["crystal_user_id"]
            )
            if switching and (
                not c.get("crystal_existing")
                or SESSION_KEY_IMPERSONATE_USER in request.session
            ):
                raise Refuse
            planner = FlowPlanner(
                Flow.objects.get(slug="default-source-authentication")
            )
            planner.use_cache = False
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
                if switching:
                    # The stock source flow requires an anonymous or matching
                    # browser. End the old session only after MFA and locked
                    # revalidation of the existing provider association.
                    logout(request)
                    request.session[SESSION_KEY_PLAN] = plan
                completed = planner.plan(request, c)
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


def clear_attempt(request, context):
    """Discard abandoned OAuth state before accepting another method."""
    provider = context.pop("crystal_provider", None)
    if provider in PROVIDERS.values():
        source = OAuthSource.objects.filter(slug="crystal-bridge-" + provider).first()
        if source:
            request.session.pop(OAuth2Client(source, request).session_key, None)
    context.pop("crystal_deadline", None)
    context.get("prompt_data", {}).pop("method_notice", None)


class BeginProvider(StageView):
    """Leave the verified chooser in the session before navigating away."""

    def get(self, request, *args, **kwargs):
        plan = self.executor.plan
        provider = self.executor.current_stage.provider
        plan.pop()
        plan.insert_stage(
            PromptStage.objects.get(name="crystal-admin-choose-method"), index=0
        )
        plan.context["prompt_data"].pop("signin_method", None)
        request.session[SESSION_KEY_PLAN] = plan
        return redirect("/source/oauth/login/crystal-bridge-" + provider + "/")


class AlreadyConnected(Refuse):
    pass


def verified_enrollment(request, prior):
    c = prior.context
    restored = c.get("is_restored")
    pending = c.get("pending_user")
    if (
        not pending
        or not restored
        or restored.expires <= now()
        or restored.user_id != pending.pk
        or restored.flow_id.hex != prior.flow_pk
        or not c.get("crystal_reservation")
        or request.user.is_authenticated
    ):
        raise Refuse
    flow = Flow.objects.get(pk=prior.flow_pk)
    if flow.slug == "crystal-bridge-join":
        invite = c.get("invitation")
        if (
            not invite
            or invite.expires <= now()
            or invite.name != c["crystal_reservation"]
        ):
            raise Refuse
        destination = "crystal-admin-welcome"
    elif (
        flow.slug == "crystal-bridge-request"
        and os.environ.get("BRIDGE_ADMIN_OPEN_REGISTRATION") == "true"
    ):
        destination = "crystal-admin-request-received"
    else:
        raise Refuse
    return flow, destination


def retry_method(request, prior, provider, reason):
    flow, destination = verified_enrollment(request, prior)
    c = prior.context
    clear_attempt(request, c)
    label = provider.title()
    if reason == "linked":
        message = f"This {label} account is already connected to a Crystal Lattice account. Sign in to that account or choose a different method."
    elif reason == "cancelled":
        message = f"{label} sign-in was cancelled. Choose a method to continue."
    else:
        message = f"Could not connect {label}. Try again or choose another method."
    c["prompt_data"] = {"method_notice": message}
    plan = FlowPlan(flow_pk=prior.flow_pk, context=c)
    stage(plan, PromptStage, "crystal-admin-retry-method")
    stage(plan, PromptStage, "crystal-admin-password-profile")
    stage(plan, PromptStage, "crystal-admin-verified-credentials")
    stage(plan, RedirectStage, destination)
    request.session[SESSION_KEY_PLAN] = plan
    request.session[SESSION_KEY_HISTORY] = []
    return redirect("/if/flow/" + flow.slug + "/")


def resume_enrollment(request, source, identity, prior):
    flow, destination = verified_enrollment(request, prior)
    c = prior.context
    pending = c["pending_user"]
    if c.get("crystal_provider") != identity.provider or time() > c.get(
        "crystal_deadline", 0
    ):
        raise Refuse
    if UserSourceConnection.objects.filter(
        source=source, identifier=identity.identifier
    ).exists():
        raise AlreadyConnected
    # An address collision is not proof of an existing provider link.
    if (
        identity.email
        and User.objects.filter(email__iexact=identity.email)
        .exclude(pk=pending.pk)
        .exists()
    ):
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


ENROLLMENTS = ("crystal-bridge-request", "crystal-bridge-join")


def enrollment_page(request, slug):
    """Handle stale verification URLs before the issuer silently resumes a plan."""
    prior = request.session.get(SESSION_KEY_PLAN)
    same_flow = prior and Flow.objects.filter(pk=prior.flow_pk, slug=slug).exists()
    context = prior.context if same_flow else {}
    restored = context.get("is_restored")
    key = request.GET.get("flow_token")
    if key is not None:
        # Authentik consumes a link on consent, then navigates back to its
        # original URL with the verified plan still in this browser.
        if FlowToken.objects.filter(key=key, flow__slug=slug).exists():
            # Never merge a different pending attempt into the email's plan.
            if prior and (not restored or restored.key != key):
                clear_attempt(request, context)
                request.session.pop(SESSION_KEY_PLAN, None)
                request.session.pop(SESSION_KEY_HISTORY, None)
            return None
        if (
            restored
            and restored.key == key
            and restored.expires > now()
            and restored.pk is None
        ):
            return None
        waiting = bool(same_flow and not restored and context.get("email_sent"))
        response = render(
            request,
            "crystal-lattice/verification.html",
            {
                "brand": request.brand,
                "resume": request.path if waiting else None,
                "restart": (
                    request.path + "?restart=1"
                    if slug == "crystal-bridge-request"
                    and os.environ.get("BRIDGE_ADMIN_OPEN_REGISTRATION") == "true"
                    else None
                ),
            },
        )
        response["Cache-Control"] = "no-store"
        response["Referrer-Policy"] = "no-referrer"
        return response
    if not same_flow:
        return None
    if (slug == "crystal-bridge-request" and request.GET.get("restart") == "1") or (
        restored and restored.expires <= now()
    ):
        clear_attempt(request, context)
        for k in (SESSION_KEY_PLAN, SESSION_KEY_GET, SESSION_KEY_HISTORY):
            request.session.pop(k, None)
    elif context.get("crystal_provider") and not context.get("crystal_identity"):
        # Returning without a callback also covers sessions left on the previous
        # release's persistent redirect. Never repeat a provider redirect here.
        try:
            return retry_method(
                request, prior, context["crystal_provider"], "cancelled"
            )
        except Refuse:
            return HttpResponseForbidden(FAILURE, content_type="text/plain")
    return None


AUTHORIZE = "/application/o/authorize/"
LOGIN_FLOWS = (
    "default-authentication-flow",
    "crystal-bridge-authentication",
    "crystal-social-sign-in",
)
AUTHORIZATION_FLOWS = ("crystal-bridge-authorization", "crystal-portal-authorization")
SOURCE_ATTEMPT = "crystal-bridge/provider-request"


def error_callback(destination, error="access_denied"):
    """Only return to a strictly registered first-party PKCE callback."""
    if (
        not destination
        or not destination.startswith(AUTHORIZE + "?")
        or "#" in destination
    ):
        return None
    try:
        query = parse_qs(
            destination.split("?", 1)[1], keep_blank_values=True, max_num_fields=32
        )
    except ValueError:
        return None
    if any(len(values) != 1 for values in query.values()):
        return None
    fields = {k: v[0] for k, v in query.items()}
    client = fields.get("client_id")
    uri = fields.get("redirect_uri")
    state = fields.get("state")
    if (
        client
        not in (
            os.environ.get("BRIDGE_OIDC_CLIENT_ID", "crystal-bridge-public"),
            "crystal-bridge-admin",
        )
        or not state
        or not uri
        or not fields.get("code_challenge")
        or fields.get("response_type") != "code"
        or fields.get("code_challenge_method") != "S256"
        or fields.get("response_mode", "query") != "query"
        or "request" in fields
    ):
        return None
    provider = OAuth2Provider.objects.filter(client_id=client).first()
    if not provider or not any(
        r.matching_mode == "strict" and r.url == uri
        for r in provider.authorization_redirect_uris
    ):
        return None
    response = HttpResponseRedirectScheme(
        uri + "?" + urlencode({"error": error, "state": state}),
        allowed_schemes=["https", "http", "crystal-lattice"],
    )
    response["Cache-Control"] = "no-store"
    response["Referrer-Policy"] = "no-referrer"
    return response


def finish_failed_login(request, callback):
    for key in (SESSION_KEY_PLAN, SESSION_KEY_GET, SESSION_KEY_HISTORY, SOURCE_ATTEMPT):
        request.session.pop(key, None)
    return callback


def flow_destination(request, flow):
    # The executor clears its plan and query before returning a denial. Capture
    # the original destination first, including across social MFA stages.
    plan = request.session.get(SESSION_KEY_PLAN)
    if flow == "crystal-social-sign-in":
        return (
            plan.context.get("redirect")
            if plan and plan.context.get("crystal_identity")
            else None
        )
    query = request.GET.get("query", "")
    if flow in AUTHORIZATION_FLOWS:
        return AUTHORIZE + "?" + query
    return QueryDict(query).get("next")


class ManagedSources(MiddlewareMixin):
    """Handle the two managed callbacks and bridge enrollment pages."""

    def process_response(self, request, response):
        if request.path == AUTHORIZE and isinstance(response, AccessDeniedResponse):
            return error_callback(request.get_full_path()) or response
        destination = getattr(request, "crystal_destination", None)
        if hasattr(request, "crystal_destination") and isinstance(
            response, HttpChallengeResponse
        ):
            challenge = json.loads(response.content)
            if challenge.get("component") == "ak-stage-identification":
                # Apple's JS button posts directly to the callback, without
                # visiting the issuer's source redirect endpoint.
                for item in challenge.get("sources", []):
                    if (
                        item.get("challenge", {}).get("component")
                        == "ak-source-oauth-apple"
                    ):
                        request.session[SOURCE_ATTEMPT] = (
                            "crystal-bridge-apple",
                            destination,
                            time() + 600,
                        )
            if destination and challenge.get("component") == "ak-stage-access-denied":
                callback = error_callback(destination)
                if callback:
                    return to_stage_response(request, callback, final_redirect=True)
        return response

    def process_view(self, request, view_func, view_args, view_kwargs):
        match = request.resolver_match
        if match and match.url_name == "cancel" and not request.GET.get("next"):
            # Extra password or MFA challenges in the social flow offer a
            # bare cancellation link. Default invalidation would open the
            # website inside the system browser and end an unrelated login.
            destination = flow_destination(request, "crystal-social-sign-in")
            callback = error_callback(destination)
            if callback:
                return finish_failed_login(request, callback)
        flow = view_kwargs.get("flow_slug")
        if (
            match
            and match.url_name == "if-flow"
            and request.method == "GET"
            and flow in ENROLLMENTS
        ):
            return enrollment_page(request, flow)
        if (
            match
            and match.url_name == "flow-executor"
            and flow in LOGIN_FLOWS + AUTHORIZATION_FLOWS
        ):
            request.crystal_destination = flow_destination(request, flow)
        slug = view_kwargs.get("source_slug")
        if match and match.url_name == "oauth-client-login" and slug in PROVIDERS:
            # Bind the provider round trip to this sign-in. A second flow in
            # another tab must not receive the first one's result.
            destination = request.session.get(SESSION_KEY_GET, {}).get("next")
            request.session[SOURCE_ATTEMPT] = (slug, destination, time() + 600)

        if (
            not match
            or match.url_name != "oauth-client-callback"
            or slug not in PROVIDERS
        ):
            return None
        provider = PROVIDERS[slug]
        prior = request.session.get(SESSION_KEY_PLAN)
        reason = "source"
        can_retry = False
        destination = None
        try:
            source = OAuthSource.objects.get(
                slug=slug, enabled=True, provider_type=PROVIDERS[slug]
            )
            if source.user_matching_mode != "identifier":
                raise Refuse
            view = registry.find(source.provider_type, kind=RequestKind.CALLBACK)()
            view.setup(request, **view_kwargs)
            client = view.get_client(source, callback=view.get_callback_url(source))
            reason = "state"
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
                attempt = request.session.pop(SOURCE_ATTEMPT, None)
                current = request.session.get(SESSION_KEY_GET, {}).get("next")
                if (
                    not attempt
                    or attempt[0] != slug
                    or attempt[1] != current
                    or attempt[2] <= time()
                ):
                    raise Refuse
                can_retry = bool(
                    prior
                    and prior.context.get("crystal_provider") == provider
                    and not prior.context.get("crystal_identity")
                )
                if not can_retry:
                    destination = current
                error = client.get_request_arg("error")
                if error:
                    reason = (
                        "cancelled"
                        if error in ("access_denied", "user_cancelled_authorize")
                        else "provider"
                    )
                    raise Refuse
                reason = "exchange"
                token = client.get_access_token()
            finally:
                request.session.pop(client.session_key, None)
            if not token or "error" in token:
                raise Refuse
            reason = "profile"
            info = client.get_profile_info(token)
            if not info:
                raise Refuse
            identity = Identity.from_profile(provider, info)
            reason = "enrollment" if can_retry else "account"
            return login(request, source, identity)
        except (
            Refuse,
            ValueError,
            RequestException,
            TypeError,
            KeyError,
            ValidationError,
            OAuthSource.DoesNotExist,
        ) as exc:
            if isinstance(exc, AlreadyConnected):
                reason = "linked"
            LOGGER.info(
                "Bridge provider callback declined", provider=provider, reason=reason
            )
            if can_retry:
                try:
                    return retry_method(request, prior, provider, reason)
                except Refuse:
                    LOGGER.info("Bridge enrollment no longer valid", provider=provider)
            if destination:
                callback = error_callback(
                    destination,
                    "server_error" if reason == "exchange" else "access_denied",
                )
                if callback:
                    return finish_failed_login(request, callback)
            return HttpResponseForbidden(FAILURE, content_type="text/plain")
