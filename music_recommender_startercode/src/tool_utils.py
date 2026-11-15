"""
Shared timeout and error handling for the Phase 3 tools.

Every tool raises ToolError for problems it expects (missing key, timeout, bad
status, nothing found), and its public functions are wrapped in @tool_result.
The wrapper turns any failure into {"ok": False, "error": "..."} instead of an
exception, so one broken service never stops the others.

Error messages never include exception text from `requests`, because that text
can contain the full request URL, and SeatGeek's key travels in the URL.
"""

import functools
import logging
from typing import Any, Callable, Dict, Optional

import requests

log = logging.getLogger(__name__)

# (connect, read) seconds. Long enough for a slow API, short enough that a dead
# one doesn't stall the whole lookup.
TIMEOUT = (5, 15)


class ToolError(Exception):
    """An expected failure with a message that is safe to show the user."""

    def __init__(self, message: str, status: Optional[int] = None):
        super().__init__(message)
        self.status = status  # HTTP status when the failure was an HTTP error


def get_json(
    service: str,
    url: str,
    *,
    params: Optional[Dict] = None,
    headers: Optional[Dict] = None,
    timeout=TIMEOUT,
    not_found_ok: bool = False,
) -> Any:
    """
    GETs a URL and returns the parsed JSON body.

    Raises ToolError for timeouts, connection problems, non-2xx statuses and
    non-JSON bodies. With not_found_ok=True, a 404 returns None instead (setlist.fm
    uses 404 for "no results").
    """
    try:
        resp = requests.get(url, params=params, headers=headers, timeout=timeout)
    except requests.Timeout:
        raise ToolError(f"{service} timed out") from None
    except requests.RequestException as e:
        # Only the class name: str(e) can contain the URL and its query string.
        raise ToolError(f"{service} could not be reached ({type(e).__name__})") from None

    if resp.status_code == 404 and not_found_ok:
        return None
    if resp.status_code in (401, 403):
        raise ToolError(f"{service} rejected the API key (HTTP {resp.status_code}); check .env",
                        resp.status_code)
    if resp.status_code == 429:
        raise ToolError(f"{service} rate limit reached (HTTP 429); try again shortly", 429)
    if not resp.ok:
        raise ToolError(f"{service} returned HTTP {resp.status_code}", resp.status_code)
    try:
        return resp.json()
    except ValueError:
        raise ToolError(f"{service} returned a response that was not JSON") from None


def require_key(service: str, value: Optional[str], env_name: str) -> str:
    """Returns the key, or raises ToolError if it's missing or still a placeholder."""
    if not value or value.strip() in ("", "..."):
        raise ToolError(f"{service} is not configured: set {env_name} in .env")
    return value


def tool_result(fn: Callable[..., Dict]) -> Callable[..., Dict]:
    """
    Wraps a tool so it always returns a dict and never raises.

    Success: the tool's own dict plus "ok": True.
    Failure: {"ok": False, "error": message}. Unexpected exceptions are logged
    with a traceback and reported only by their type.
    """
    @functools.wraps(fn)
    def wrapper(*args, **kwargs) -> Dict:
        try:
            result = fn(*args, **kwargs)
        except ToolError as e:
            return {"ok": False, "error": str(e)}
        except Exception as e:  # noqa: BLE001 - the point is to contain everything
            log.exception("%s failed unexpectedly", fn.__name__)
            return {"ok": False, "error": f"{fn.__name__} failed unexpectedly ({type(e).__name__})"}
        return {"ok": True, **result}
    return wrapper
