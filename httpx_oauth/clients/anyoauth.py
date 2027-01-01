from typing import Any, Literal, TypedDict, cast

from httpx_oauth.exceptions import GetIdEmailError, GetProfileError
from httpx_oauth.oauth2 import BaseOAuth2

AUTHORIZE_ENDPOINT = "https://api.anyoauth.com/authorize"
ACCESS_TOKEN_ENDPOINT = "https://api.anyoauth.com/v1/token"
PROFILE_ENDPOINT = "https://api.anyoauth.com/v1/profile"
BASE_SCOPES = ["profile"]

# Official AnyOAuth mark.
LOGO_SVG = """
<svg xmlns="http://www.w3.org/2000/svg" viewBox="-2 -5 32 32"><rect x="-2" y="-5" width="32" height="32" rx="6" fill="#ffffff"/><path d="M7 21v-7a7 7 0 0 1 14 0v4M11 24V14a3 3 0 0 1 6 0v9M3 17v-3a11 11 0 0 1 22 0v7" stroke="#6363f1" stroke-width="2" fill="none" stroke-linecap="round"/><circle cx="14" cy="-1" r="1.5" fill="none" stroke="#6363f1" stroke-width="1"/></svg>
"""


class AnyOAuthAuthorizeParams(TypedDict, total=False):
    provider: Literal["google", "github", "email"]


class AnyOAuthOAuth2(BaseOAuth2[AnyOAuthAuthorizeParams]):
    """OAuth2 client for AnyOAuth.

    AnyOAuth requires PKCE S256 and a state value. Pass
    ``code_challenge`` / ``code_challenge_method="S256"`` to
    ``get_authorization_url`` and the matching ``code_verifier`` to
    ``get_access_token``. Use ``extras_params={"provider": "google"}`` (or
    ``"github"`` / ``"email"``) to pick the upstream provider; omit it to use
    the AnyOAuth project default.
    """

    display_name = "AnyOAuth"
    logo_svg = LOGO_SVG

    def __init__(
        self,
        client_id: str,
        client_secret: str,
        scopes: list[str] | None = BASE_SCOPES,
        name: str = "anyoauth",
    ):
        super().__init__(
            client_id,
            client_secret,
            AUTHORIZE_ENDPOINT,
            ACCESS_TOKEN_ENDPOINT,
            None,
            None,
            name=name,
            base_scopes=scopes,
            token_endpoint_auth_method="client_secret_post",
        )

    async def get_profile(self, token: str) -> dict[str, Any]:
        async with self.get_httpx_client() as client:
            response = await client.get(
                PROFILE_ENDPOINT,
                headers={
                    **self.request_headers,
                    "Authorization": f"Bearer {token}",
                },
            )

            if response.status_code >= 400:
                raise GetProfileError(response=response)

            return cast(dict[str, Any], response.json())

    async def get_id_email(self, token: str) -> tuple[str, str | None]:
        try:
            profile = await self.get_profile(token)
        except GetProfileError as e:
            raise GetIdEmailError(response=e.response) from e

        subject = profile.get("subject")
        if not isinstance(subject, str) or not subject.strip():
            raise GetIdEmailError()

        email = profile.get("email")
        return subject, email if isinstance(email, str) else None
