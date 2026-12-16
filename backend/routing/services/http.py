"""One place for outbound HTTP: timeouts, bounded retries, error mapping.

Logs only the provider name and status, never URLs or headers, so API keys
cannot leak into logs.
"""
import logging

import requests

from .errors import ProviderRateLimited, ProviderRejected, UpstreamError

log = logging.getLogger(__name__)
TIMEOUT_SECONDS = 15
MAX_ATTEMPTS = 2  # one retry, only for timeouts / connection errors / 5xx


def _reason(resp):
    """Open-Meteo says which limit was hit (minutely/hourly/daily) in a JSON body."""
    try:
        return str(resp.json().get("reason", ""))[:200]
    except (ValueError, AttributeError):
        return ""


def request_json(method, url, *, provider, **kwargs):
    last = None
    for _ in range(MAX_ATTEMPTS):
        try:
            resp = requests.request(method, url, timeout=TIMEOUT_SECONDS, **kwargs)
        except requests.RequestException as exc:
            log.warning("%s request failed: %s", provider, type(exc).__name__)
            last = UpstreamError(f"{provider} is not responding.")
            continue
        if resp.status_code == 429:
            raise ProviderRateLimited(f"{provider} rate limit reached; try again shortly. {_reason(resp)}".strip())
        if resp.status_code >= 500:
            log.warning("%s returned %s", provider, resp.status_code)
            last = UpstreamError(f"{provider} returned an error ({resp.status_code}).")
            continue
        if resp.status_code >= 400:
            log.info("%s rejected request with %s", provider, resp.status_code)
            raise ProviderRejected(f"{provider} rejected the request ({resp.status_code}).")
        try:
            return resp.json()
        except ValueError:
            raise UpstreamError(f"{provider} returned an unreadable response.")
    raise last
