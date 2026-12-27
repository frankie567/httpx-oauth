from httpx_oauth.clients.openid import OpenID

BASE_SCOPES = ["openid", "email"]


class OktaOAuth2(OpenID):
    """OAuth2 client for Okta."""

    def __init__(
        self,
        client_id: str,
        client_secret: str,
        okta_domain: str,
        auth_server_id: str | None = None,
        scopes: list[str] | None = BASE_SCOPES,
        name: str = "okta",
    ):
        """
        Args:
            client_id: The client ID provided by the OAuth2 provider.
            client_secret: The client secret provided by the OAuth2 provider.
            okta_domain: The Okta organization domain.
            auth_server_id: The ID of a custom authorization server. If not set, the default authorization server is used.
            scopes: The default scopes to be used in the authorization URL.
            name: A unique name for the OAuth2 client.
        """
        if auth_server_id is None:
            openid_configuration_endpoint = (
                f"https://{okta_domain}/.well-known/openid-configuration"
            )
        else:
            openid_configuration_endpoint = (
                f"https://{okta_domain}/oauth2/{auth_server_id}"
                "/.well-known/openid-configuration"
            )
        super().__init__(
            client_id,
            client_secret,
            openid_configuration_endpoint,
            name=name,
            base_scopes=scopes,
        )
