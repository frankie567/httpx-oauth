import re
from urllib.parse import parse_qs, urlparse

import pytest
import respx
from httpx import HTTPError, Response

from httpx_oauth.clients.anyoauth import (
    ACCESS_TOKEN_ENDPOINT,
    PROFILE_ENDPOINT,
    AnyOAuthOAuth2,
)
from httpx_oauth.exceptions import GetIdEmailError, GetProfileError
from httpx_oauth.oauth2 import OAuth2Token

client = AnyOAuthOAuth2("CLIENT_ID", "CLIENT_SECRET")


def test_anyoauth_oauth2():
    assert client.authorize_endpoint == "https://api.anyoauth.com/authorize"
    assert client.access_token_endpoint == ACCESS_TOKEN_ENDPOINT
    assert client.refresh_token_endpoint is None
    assert client.revoke_token_endpoint is None
    assert client.base_scopes == ["profile"]
    assert client.name == "anyoauth"
    assert client.display_name == "AnyOAuth"


@pytest.mark.asyncio
async def test_authorization_url_with_pkce_and_provider():
    url = await client.get_authorization_url(
        "https://app.example.com/auth/callback",
        state="state-1234567890",
        code_challenge="challenge",
        code_challenge_method="S256",
        extras_params={"provider": "github"},
    )
    parsed = urlparse(url)
    query = parse_qs(parsed.query)

    assert (
        f"{parsed.scheme}://{parsed.netloc}{parsed.path}" == client.authorize_endpoint
    )
    assert query["response_type"] == ["code"]
    assert query["client_id"] == ["CLIENT_ID"]
    assert query["redirect_uri"] == ["https://app.example.com/auth/callback"]
    assert query["state"] == ["state-1234567890"]
    assert query["scope"] == ["profile"]
    assert query["code_challenge"] == ["challenge"]
    assert query["code_challenge_method"] == ["S256"]
    assert query["provider"] == ["github"]


@pytest.mark.asyncio
@respx.mock
async def test_get_access_token_with_verifier(get_respx_call_args):
    request = respx.post(ACCESS_TOKEN_ENDPOINT).mock(
        return_value=Response(
            200,
            json={
                "access_token": "aop_token",
                "token_type": "Bearer",
                "expires_in": 900,
                "scope": "profile",
            },
        )
    )

    token = await client.get_access_token(
        "CODE", "https://app.example.com/auth/callback", code_verifier="VERIFIER"
    )
    _, headers, content = await get_respx_call_args(request)

    assert headers["Content-Type"] == "application/x-www-form-urlencoded"
    assert headers["Accept"] == "application/json"
    assert "grant_type=authorization_code" in content
    assert "code=CODE" in content
    assert "redirect_uri=https%3A%2F%2Fapp.example.com%2Fauth%2Fcallback" in content
    assert "client_id=CLIENT_ID" in content
    assert "client_secret=CLIENT_SECRET" in content
    assert "code_verifier=VERIFIER" in content
    assert isinstance(token, OAuth2Token)
    assert token["access_token"] == "aop_token"


@pytest.mark.asyncio
@respx.mock
async def test_get_access_token_error():
    respx.post(ACCESS_TOKEN_ENDPOINT).mock(
        return_value=Response(400, json={"error": "bad"})
    )

    with pytest.raises(Exception) as excinfo:
        await client.get_access_token("CODE", "https://app.example.com/auth/callback")
    assert excinfo.value.response.status_code == 400


@pytest.mark.asyncio
@respx.mock
async def test_get_profile_success(get_respx_call_args):
    profile = {
        "subject": "sub_123",
        "name": "Ada Lovelace",
        "username": "ada",
        "email": "ada@example.com",
        "emailVerified": True,
        "avatarUrl": "https://example.com/ada.png",
    }
    request = respx.get(re.compile(f"^{PROFILE_ENDPOINT}$")).mock(
        return_value=Response(200, json=profile)
    )

    result = await client.get_profile("TOKEN")
    _, headers, _ = await get_respx_call_args(request)

    assert headers["Authorization"] == "Bearer TOKEN"
    assert headers["Accept"] == "application/json"
    assert result == profile


@pytest.mark.asyncio
@respx.mock
async def test_get_id_email_success():
    respx.get(re.compile(f"^{PROFILE_ENDPOINT}$")).mock(
        return_value=Response(
            200,
            json={"subject": "sub_123", "email": "ada@example.com"},
        )
    )

    assert await client.get_id_email("TOKEN") == ("sub_123", "ada@example.com")


@pytest.mark.asyncio
@respx.mock
async def test_get_id_email_missing_email():
    respx.get(re.compile(f"^{PROFILE_ENDPOINT}$")).mock(
        return_value=Response(200, json={"subject": "sub_123", "email": None})
    )

    assert await client.get_id_email("TOKEN") == ("sub_123", None)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "payload", [{}, {"subject": ""}, {"subject": "   "}, {"subject": 123}]
)
@respx.mock
async def test_get_id_email_invalid_subject(payload):
    respx.get(re.compile(f"^{PROFILE_ENDPOINT}$")).mock(
        return_value=Response(200, json=payload)
    )

    with pytest.raises(GetIdEmailError) as excinfo:
        await client.get_id_email("TOKEN")
    assert excinfo.value.response is None


@pytest.mark.asyncio
@respx.mock
async def test_get_profile_error():
    respx.get(re.compile(f"^{PROFILE_ENDPOINT}$")).mock(
        return_value=Response(500, json={"error": "boom"})
    )

    with pytest.raises(GetProfileError) as excinfo:
        await client.get_profile("TOKEN")
    assert isinstance(excinfo.value.response, Response)


@pytest.mark.asyncio
@respx.mock
async def test_get_id_email_profile_error():
    respx.get(re.compile(f"^{PROFILE_ENDPOINT}$")).mock(
        return_value=Response(400, json={"error": "bad"})
    )

    with pytest.raises(GetIdEmailError) as excinfo:
        await client.get_id_email("TOKEN")
    assert isinstance(excinfo.value.response, Response)


@pytest.mark.asyncio
@respx.mock
async def test_get_profile_http_error():
    respx.get(re.compile(f"^{PROFILE_ENDPOINT}$")).mock(side_effect=HTTPError("ERROR"))

    with pytest.raises(HTTPError):
        await client.get_profile("TOKEN")
