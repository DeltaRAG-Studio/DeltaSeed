"""Enterprise SSO routes (OIDC relying party, one IdP per workspace).

Mounted only when the ``sso`` feature is enabled. Two audiences share the prefix:

* workspace administrators configure and test the provider under
  ``/api/v1/tenants/{tenant}/sso``;
* end users are redirected through the provider under ``/api/v1/auth/sso/...``.

The callback is the only place that turns provider claims into a session, and it
always re-checks the stored flow, the browser-binding cookie and the configuration
revision, so a replayed or redirected callback cannot mint a session.
"""

from __future__ import annotations

import json
import logging
from collections.abc import Awaitable, Callable
from typing import Literal
from urllib.parse import quote

from fastapi import APIRouter, HTTPException, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, RedirectResponse, Response
from fastapi.routing import APIRoute
from pydantic import BaseModel, Field, SecretStr

from stacksprout.auth import SESSION_COOKIE_NAME
from stacksprout.engine.demo_mode import reject_in_demo_mode
from stacksprout.features.sso import oidc
from stacksprout.features.sso.store import FLOW_TTL, Purpose, SSOConflict, WorkspaceSSO
from stacksprout.interfaces.deps import RequestAccess
from stacksprout.interfaces.origin import resolve_public_origin
from stacksprout.service import StackSproutService

logger = logging.getLogger(__name__)

CALLBACK = "/api/v1/auth/sso/callback"
FLOW_COOKIE = "stacksprout_sso_attempt"
# Root path on purpose: a Set-Cookie whose Path is not a prefix of the request URI is
# dropped by strict clients (Python's cookiejar among them), and the value is opaque.
FLOW_COOKIE_PATH = "/"
_PRIVATE = {"Cache-Control": "no-store", "Referrer-Policy": "no-referrer"}


class _SSORoute(APIRoute):
    """Never echo a malformed secret, authorization code or invitation back to the client."""

    def get_route_handler(self) -> Callable[[Request], Awaitable[Response]]:
        handler = super().get_route_handler()

        async def validate(request: Request) -> Response:
            try:
                return await handler(request)
            except RequestValidationError:
                raise HTTPException(422, "Invalid enterprise SSO request.", headers=_PRIVATE) from None

        return validate


class SsoSettings(BaseModel):
    revision: str = Field(default="", max_length=80)
    issuer: str = Field(min_length=1, max_length=2048)
    client_id: str = Field(min_length=1, max_length=256)
    client_secret: SecretStr = Field(default=SecretStr(""), max_length=4096)


class SsoEnable(BaseModel):
    revision: str = Field(min_length=1, max_length=80)
    enabled: bool


def _need_origin(base: str, request: Request | None = None) -> None:
    if not base:
        raise oidc.OIDCError(
            "Set the deployment's public base URL (STACKSPROUT_PUBLIC_BASE_URL) before using enterprise SSO."
        )
    # A cross-site form or fetch must not be able to rewrite the SSO configuration.
    if request is not None and request.headers.get("origin") not in {None, base}:
        raise PermissionError("Use the configured origin to change enterprise SSO.")


def _http_error(exc: Exception) -> HTTPException:
    if isinstance(exc, PermissionError):
        return HTTPException(403, str(exc), headers=_PRIVATE)
    if isinstance(exc, KeyError):
        return HTTPException(404, str(exc.args[0]), headers=_PRIVATE)
    if isinstance(exc, SSOConflict):
        return HTTPException(409, str(exc), headers=_PRIVATE)
    return HTTPException(400, str(exc), headers=_PRIVATE)


def _error(target: str, exc: Exception) -> RedirectResponse:
    message = str(exc.args[0]) if isinstance(exc, KeyError) else str(exc)
    return RedirectResponse(
        f"{target}?oauth_error={quote(message, safe='')}", status_code=303, headers=_PRIVATE
    )


def create_router(svc: StackSproutService, access: RequestAccess) -> APIRouter:
    router = APIRouter(route_class=_SSORoute)
    store = WorkspaceSSO(svc.rbac, svc.secret_box, required_plan=svc.cfg.sso.required_plan)
    settings_url = "/api/v1/tenants/{tenant_id}/sso"

    def session(request: Request) -> str:
        return access.extract_session_token(request) or ""

    def view_payload(data: dict, base: str, tenant_id: str) -> JSONResponse:
        return JSONResponse(
            {
                **data,
                "callback_url": base + CALLBACK if base and data["can_manage"] else "",
                "login_url": f"{base}/api/v1/auth/sso/{quote(tenant_id, safe='')}/start"
                if base and data["enabled"]
                else "",
            },
            headers=_PRIVATE,
        )

    @router.get(settings_url)
    async def get_settings(tenant_id: str, request: Request) -> JSONResponse:
        reject_in_demo_mode(svc, "Enterprise SSO")
        try:
            data = await store.view(tenant_id, session(request))
        except (PermissionError, KeyError) as exc:
            raise _http_error(exc) from exc
        return view_payload(data, await resolve_public_origin(svc, request), tenant_id)

    @router.put(settings_url)
    async def save_settings(tenant_id: str, request: Request, body: SsoSettings) -> JSONResponse:
        reject_in_demo_mode(svc, "Enterprise SSO")
        base = await resolve_public_origin(svc, request)
        try:
            _need_origin(base, request)
            client_id = body.client_id.strip()
            if not client_id:
                raise oidc.OIDCError("A Client ID is required.")
            data = await store.save(
                tenant_id,
                session(request),
                issuer=oidc.validate_issuer(body.issuer),
                client_id=client_id,
                secret=body.client_secret.get_secret_value(),
                revision=body.revision,
            )
        except (PermissionError, KeyError, oidc.OIDCError) as exc:
            raise _http_error(exc) from exc
        logger.info("Enterprise SSO draft changed for workspace %s", tenant_id)
        return view_payload(data, base, tenant_id)

    @router.post(settings_url + "/enabled")
    async def set_enabled(tenant_id: str, request: Request, body: SsoEnable) -> JSONResponse:
        reject_in_demo_mode(svc, "Enterprise SSO")
        base = await resolve_public_origin(svc, request)
        try:
            _need_origin(base, request)
            data = await store.set_enabled(
                tenant_id, session(request), revision=body.revision, enabled=body.enabled
            )
        except (PermissionError, KeyError, oidc.OIDCError) as exc:
            raise _http_error(exc) from exc
        logger.info("Enterprise SSO sign-in set to %s for workspace %s", body.enabled, tenant_id)
        return view_payload(data, base, tenant_id)

    async def begin(
        *, tenant_id: str, purpose: Purpose, request: Request, base: str, invite: str = ""
    ) -> tuple[str, str]:
        flow, config, state_token, browser = await store.begin(
            tenant_id,
            session(request),
            purpose=purpose,
            redirect_uri=base + CALLBACK,
            invite=invite,
        )
        provider = await oidc.discover(config["issuer"])
        url = oidc.authorize_url(
            provider,
            client_id=config["client_id"],
            redirect_uri=flow["redirect_uri"],
            state=state_token,
            nonce=flow["nonce"],
            verifier=flow["verifier"],
            prompt_login=purpose in {"test", "bind"},
        )
        return url, browser

    @router.post(settings_url + "/{purpose}")
    async def begin_signed_in(
        tenant_id: str, purpose: Literal["test", "bind"], request: Request
    ) -> JSONResponse:
        reject_in_demo_mode(svc, "Enterprise SSO")
        base = await resolve_public_origin(svc, request)
        try:
            _need_origin(base, request)
            url, browser = await begin(
                tenant_id=tenant_id, purpose=purpose, request=request, base=base
            )
        except (PermissionError, KeyError, oidc.OIDCError) as exc:
            raise _http_error(exc) from exc
        response = JSONResponse({"authorization_url": url}, headers=_PRIVATE)
        response.set_cookie(
            FLOW_COOKIE,
            browser,
            path=FLOW_COOKIE_PATH,
            max_age=int(FLOW_TTL.total_seconds()),
            httponly=True,
            samesite="lax",
            secure=base.startswith("https://"),
        )
        return response

    async def begin_login(tenant_id: str, request: Request, invite: str = "") -> RedirectResponse:
        reject_in_demo_mode(svc, "Enterprise SSO")
        base = await resolve_public_origin(svc, request)
        try:
            _need_origin(base)
            url, browser = await begin(
                tenant_id=tenant_id, purpose="login", request=request, base=base, invite=invite
            )
        except (PermissionError, KeyError, oidc.OIDCError) as exc:
            return _error("/login", exc)
        response = RedirectResponse(url, status_code=303, headers=_PRIVATE)
        response.set_cookie(
            FLOW_COOKIE,
            browser,
            path=FLOW_COOKIE_PATH,
            max_age=int(FLOW_TTL.total_seconds()),
            httponly=True,
            samesite="lax",
            secure=base.startswith("https://"),
        )
        return response

    @router.get("/api/v1/auth/sso/invitation/start")
    async def begin_invited_login(
        request: Request, invite: str = Query(min_length=1, max_length=180)
    ) -> RedirectResponse:
        reject_in_demo_mode(svc, "Enterprise SSO")
        tenant_id = await store.tenant_for_invite(invite)
        if not tenant_id:
            return _error("/login", PermissionError("This invitation is not available for SSO."))
        return await begin_login(tenant_id, request, invite)

    @router.get("/api/v1/auth/sso/{workspace}/start")
    async def start_login(workspace: str, request: Request) -> RedirectResponse:
        tenant_id = await store.resolve_tenant(workspace)
        if not tenant_id:
            return _error(
                "/login", PermissionError("Enterprise SSO is not enabled for this workspace.")
            )
        return await begin_login(tenant_id, request)

    @router.get(CALLBACK)
    async def callback(
        request: Request,
        state: str = Query(default="", max_length=128),
        code: str = Query(default="", max_length=4096),
        error: str = Query(default="", max_length=128),
        iss: str = Query(default="", max_length=2048),
    ) -> RedirectResponse:
        reject_in_demo_mode(svc, "Enterprise SSO")
        base = await resolve_public_origin(svc, request)
        failure = "/login"
        consumed = False
        try:
            _need_origin(base)
            flow, config = await store.take(
                state, request.cookies.get(FLOW_COOKIE, ""), session(request), base + CALLBACK
            )
            consumed = True
            if flow["purpose"] in {"test", "bind"}:
                failure = "/settings"
            if error or not code or (iss and iss != config["issuer"]):
                raise oidc.OIDCError("The configured identity provider did not complete this sign-in.")
            provider = await oidc.discover(config["issuer"])
            try:
                secret = json.loads(svc.secret_box.decrypt(config["secret"]))
                if not isinstance(secret, str) or not secret:
                    raise ValueError
            except (ValueError, TypeError) as exc:
                raise oidc.OIDCError(
                    "The configured client secret could not be read. Save the settings again."
                ) from exc
            claims = await oidc.exchange(
                provider,
                client_id=config["client_id"],
                client_secret=secret,
                code=code,
                redirect_uri=flow["redirect_uri"],
                verifier=flow["verifier"],
                nonce=flow["nonce"],
            )
            token = await store.finish(flow, session(request), claims)
            destination = {
                "test": "/settings?sso_tested=1",
                "bind": "/settings?linked=enterprise-sso",
                "login": "/overview",
            }[flow["purpose"]]
            response = RedirectResponse(destination, status_code=303, headers=_PRIVATE)
            if token:
                # A workspace-SSO session is never "remember me": it is short-lived and
                # scoped to the workspace whose IdP vouched for it.
                response.set_cookie(
                    SESSION_COOKIE_NAME,
                    token,
                    max_age=min(24, svc.cfg.auth.session_ttl_hours) * 3600,
                    httponly=True,
                    samesite="lax",
                    secure=base.startswith("https://"),
                )
            logger.info(
                "Enterprise SSO %s completed for workspace %s", flow["purpose"], flow["tenant_id"]
            )
        except (PermissionError, KeyError, oidc.OIDCError) as exc:
            response = _error(failure, exc)
        if consumed:
            response.delete_cookie(
                FLOW_COOKIE, path=FLOW_COOKIE_PATH, httponly=True, samesite="lax", secure=base.startswith("https://")
            )
        return response

    return router
