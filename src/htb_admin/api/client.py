"""HTB API client."""

import json as json_mod
import logging
import re
import time
from collections.abc import Iterator
from contextlib import contextmanager

import httpx

from htb_admin import __version__
from htb_admin.config import get_api_token, load_config
from htb_admin.utils.formatters import is_debug_enabled, print_debug

logger = logging.getLogger(__name__)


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
                "User-Agent": f"htb-admin/{__version__}",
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
        retries: int = 3,
        backoff_base: float = 2.0,
        backoff_max: float = 30.0,
        api_version: str | None = None,
        **kwargs,  # type: ignore
    ) -> dict:  # type: ignore
        """
        Make an API request with automatic retry for transient failures.

        Retries on timeouts, connection errors, and 5xx server errors.
        Does not retry on 4xx client errors (auth, not found, etc).

        Args:
            method: HTTP method
            endpoint: API endpoint
            retries: Max retry attempts for transient failures (default: 3)
            backoff_base: Base delay in seconds for exponential backoff (default: 2.0)
            backoff_max: Maximum backoff delay in seconds (default: 30.0)
            **kwargs: Additional arguments for httpx request

        Returns:
            Response JSON data

        Raises:
            HTBAuthenticationError: If authentication fails
            HTBNotFoundError: If resource not found
            HTBAPIError: For other API errors
        """
        last_error: Exception | None = None
        debug = is_debug_enabled()

        # Build the actual URL, substituting the API version if requested
        if api_version:
            versioned_base = re.sub(r"v\d+", api_version, self.base_url)
            actual_url = versioned_base + endpoint
        else:
            actual_url = endpoint

        # Log request details
        if debug:
            full_url = actual_url if api_version else f"{self.base_url}{endpoint}"
            redacted_token = self.token[:8] + "..." if self.token else "None"
            print_debug(f"--> {method} {full_url}")
            print_debug(
                f"    Headers: Authorization=Bearer {redacted_token}, Content-Type=application/json, User-Agent=htb-admin/0.1.0"
            )
            if "json" in kwargs:
                print_debug(f"    Body: {json_mod.dumps(kwargs['json'])}")
            if "params" in kwargs:
                print_debug(f"    Params: {kwargs['params']}")

        for attempt in range(1 + retries):
            try:
                request_start = time.monotonic()
                response = self.client.request(method, actual_url, **kwargs)
                elapsed = time.monotonic() - request_start

                # Log response
                if debug:
                    status_text = f"{response.status_code}"
                    try:
                        resp_body = json_mod.dumps(response.json(), default=str)
                    except Exception:
                        resp_body = response.text[:500]
                    print_debug(f"<-- {status_text} ({elapsed:.2f}s)")
                    print_debug(f"    Response: {resp_body}")

                # Client errors - don't retry
                if response.status_code == 401:
                    raise HTBAuthenticationError("Invalid or expired API token")
                elif response.status_code == 404:
                    raise HTBNotFoundError(f"Resource not found: {endpoint}")
                elif response.status_code == 429 or response.status_code >= 500:
                    # Rate limited or server error - retry
                    last_error = HTBAPIError(
                        f"API request failed with status {response.status_code}: "
                        f"{response.text}"
                    )
                elif response.status_code >= 400:
                    raise HTBAPIError(
                        f"API request failed with status {response.status_code}: "
                        f"{response.text}"
                    )
                else:
                    return response.json()

            except (HTBAuthenticationError, HTBNotFoundError):
                raise
            except HTBAPIError as e:
                last_error = e
            except httpx.TimeoutException:
                last_error = HTBAPIError(f"Request timeout after {self.timeout} seconds")
                if debug:
                    print_debug(f"<-- TIMEOUT after {self.timeout}s")
            except httpx.RequestError as e:
                last_error = HTBAPIError(f"Request failed: {str(e)}")
                if debug:
                    print_debug(f"<-- CONNECTION ERROR: {str(e)}")

            # Retry with backoff if we have attempts left
            if attempt < retries:
                delay = min(backoff_base * (2**attempt), backoff_max)
                if debug:
                    print_debug(
                        f"    Retrying {method} {endpoint} (attempt {attempt + 1}/{retries}) in {delay:.1f}s..."
                    )
                logger.debug(
                    "Retrying %s %s (attempt %d/%d) in %.1fs",
                    method,
                    endpoint,
                    attempt + 1,
                    retries,
                    delay,
                )
                time.sleep(delay)

        raise last_error  # type: ignore[misc]

    def get(self, endpoint: str, **kwargs) -> dict:  # type: ignore
        """Make a GET request."""
        return self._request("GET", endpoint, **kwargs)

    def get_raw(self, endpoint: str) -> bytes:
        """Make a GET request and return raw bytes (for file downloads)."""
        debug = is_debug_enabled()
        if debug:
            full_url = f"{self.base_url}{endpoint}"
            redacted_token = self.token[:8] + "..." if self.token else "None"
            print_debug(f"--> GET {full_url}")
            print_debug(f"    Headers: Authorization=Bearer {redacted_token}")

        response = self.client.request("GET", endpoint)

        if debug:
            print_debug(f"<-- {response.status_code} ({len(response.content)} bytes)")

        if response.status_code == 401:
            raise HTBAuthenticationError("Invalid or expired API token")
        elif response.status_code == 404:
            raise HTBNotFoundError(f"Resource not found: {endpoint}")
        elif response.status_code >= 400:
            raise HTBAPIError(
                f"API request failed with status {response.status_code}: {response.text}"
            )
        return response.content

    @contextmanager
    def stream(
        self,
        method: str,
        endpoint: str,
        timeout: float | None = None,
        follow_redirects: bool = True,
    ) -> Iterator[httpx.Response]:
        """Stream a response from an HTB API endpoint.

        Use for binary downloads. Inherits base_url, auth headers, etc. from
        the underlying httpx client. Raises the same exceptions as `_request`.
        """
        debug = is_debug_enabled()
        if debug:
            full_url = f"{self.base_url}{endpoint}"
            redacted = self.token[:8] + "..." if self.token else "None"
            print_debug(f"--> {method} {full_url} (stream)")
            print_debug(f"    Headers: Authorization=Bearer {redacted}")

        request_timeout = timeout if timeout is not None else self.timeout

        with self.client.stream(
            method,
            endpoint,
            timeout=request_timeout,
            follow_redirects=follow_redirects,
        ) as response:
            if debug:
                print_debug(f"<-- {response.status_code}")
            if response.status_code == 401:
                raise HTBAuthenticationError("Invalid or expired API token")
            elif response.status_code == 404:
                raise HTBNotFoundError(f"Resource not found: {endpoint}")
            elif response.status_code >= 400:
                body = response.read().decode(errors="replace")
                raise HTBAPIError(f"API request failed with status {response.status_code}: {body}")
            yield response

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
