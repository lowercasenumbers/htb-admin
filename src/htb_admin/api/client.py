"""HTB API client."""


import httpx

from htb_admin.config import get_api_token, load_config


class HTBAPIError(Exception):
    """Base exception for HTB API errors."""

    pass


class HTBAuthenticationError(HTBAPIError):
    """Authentication error."""

    pass


class HTBNotFoundError(HTBAPIError):
    """Resource not found error."""

    pass


class HTBClient:
    """HackTheBox API v4 client."""

    def __init__(self, token: str | None = None):
        """
        Initialize HTB API client.

        Args:
            token: API token. If not provided, will be loaded from keyring.
        """
        self.config = load_config()
        self.base_url = self.config.api.base_url
        self.timeout = self.config.api.timeout

        # Get token from parameter or keyring
        self.token = token or get_api_token()
        if not self.token:
            raise HTBAuthenticationError(
                "No API token found. Run 'htb-admin init' to set up authentication."
            )

        # Create HTTP client
        self.client = httpx.Client(
            base_url=self.base_url,
            timeout=self.timeout,
            headers={
                "Authorization": f"Bearer {self.token}",
                "Content-Type": "application/json",
                "User-Agent": "htb-admin/0.1.0",
            },
        )

    def __enter__(self) -> "HTBClient":
        """Context manager entry."""
        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> None:  # type: ignore
        """Context manager exit."""
        self.close()

    def close(self) -> None:
        """Close the HTTP client."""
        self.client.close()

    def _request(
        self,
        method: str,
        endpoint: str,
        **kwargs  # type: ignore
    ) -> dict:  # type: ignore
        """
        Make an API request.

        Args:
            method: HTTP method
            endpoint: API endpoint
            **kwargs: Additional arguments for httpx request

        Returns:
            Response JSON data

        Raises:
            HTBAuthenticationError: If authentication fails
            HTBNotFoundError: If resource not found
            HTBAPIError: For other API errors
        """
        try:
            response = self.client.request(method, endpoint, **kwargs)

            # Handle errors
            if response.status_code == 401:
                raise HTBAuthenticationError("Invalid or expired API token")
            elif response.status_code == 404:
                raise HTBNotFoundError(f"Resource not found: {endpoint}")
            elif response.status_code >= 400:
                raise HTBAPIError(
                    f"API request failed with status {response.status_code}: "
                    f"{response.text}"
                )

            return response.json()

        except httpx.TimeoutException:
            raise HTBAPIError(f"Request timeout after {self.timeout} seconds")
        except httpx.RequestError as e:
            raise HTBAPIError(f"Request failed: {str(e)}")

    def get(self, endpoint: str, **kwargs) -> dict:  # type: ignore
        """Make a GET request."""
        return self._request("GET", endpoint, **kwargs)

    def post(self, endpoint: str, **kwargs) -> dict:  # type: ignore
        """Make a POST request."""
        return self._request("POST", endpoint, **kwargs)

    def put(self, endpoint: str, **kwargs) -> dict:  # type: ignore
        """Make a PUT request."""
        return self._request("PUT", endpoint, **kwargs)

    def delete(self, endpoint: str, **kwargs) -> dict:  # type: ignore
        """Make a DELETE request."""
        return self._request("DELETE", endpoint, **kwargs)

    # Test connection
    def test_connection(self) -> bool:
        """
        Test API connection and authentication.

        Returns:
            True if connection is successful
        """
        try:
            self.get("/user/info")
            return True
        except Exception:
            return False
