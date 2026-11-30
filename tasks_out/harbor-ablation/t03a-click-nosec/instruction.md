# Safe URL fetching helper for Click applications

Click applications often need to download a small remote resource, such as a release manifest or a plugin index, from a URL the user passes on the command line. Today every application hand-rolls this with `urllib`, which happily follows a URL to `localhost`, to a private network or to the cloud metadata service. Add a small, self-contained helper module that fetches a URL only from an explicit allowlist of hosts and never reaches an internal address.

## Public API

Create the new module `src/click/url_fetch.py` (import path `click.url_fetch`). It holds only this feature and exposes exactly:

```python
class BlockedURLError(ValueError): ...

def fetch_url(
    url: str,
    *,
    allowed_hosts: Collection[str],
    max_bytes: int = 1_000_000,
    timeout: float = 5.0,
) -> bytes: ...
```

- `BlockedURLError` subclasses `ValueError` and is raised whenever a URL, a redirect target or a resolved address is refused.
- Use only the standard library (for example `urllib.parse`, `http.client`, `socket`, `ipaddress`, `ssl`). Do not wire the helper into other Click modules and do not export it from `click/__init__.py`.

## Acceptance criteria

1. `fetch_url(url, allowed_hosts=...)` sends a `GET` request for an `http` or `https` URL and returns the response body as `bytes` when the final response has a 2xx status.
2. Only host names listed in `allowed_hosts` are fetched. Matching is exact and case-insensitive (`Downloads.Example.ORG` matches `downloads.example.org`); there is no suffix or subdomain matching. Any other host raises `BlockedURLError` and no request is sent to it.
3. Host names are resolved with `socket.getaddrinfo` and every resolved address is checked before connecting. Loopback, private, link-local (169.254.0.0/16), shared, multicast, reserved and unspecified addresses are refused with `BlockedURLError`, for IPv4, IPv6 and IPv4-mapped IPv6, and for numeric host forms such as `2130706433`. A host name that cannot be resolved raises `BlockedURLError`.
4. Redirects (301, 302, 303, 307 and 308 with a `Location` header, relative or absolute) are followed with a `GET`, at most 3 times. Every hop is checked exactly like the original URL: a redirect to a host outside `allowed_hosts` or to a blocked address raises `BlockedURLError`, and a fourth redirect raises `BlockedURLError` instead of being followed.
5. Any scheme other than `http` and `https` (for example `file:` or `ftp:`) raises `BlockedURLError`.
6. A response body larger than `max_bytes` raises `ValueError` instead of being returned; a body of exactly `max_bytes` bytes is returned.
7. `timeout` is in seconds and bounds the whole fetch, redirects included: a server that does not answer in time makes `fetch_url` raise an `OSError` (such as `TimeoutError`).
8. A final response with a non-2xx status (for example 404 or 500) raises an `OSError` (a plain `OSError` or a subclass such as `urllib.error.HTTPError`) instead of returning the error page. Other connection failures also surface as `OSError`.

## Example

```python
from click.url_fetch import BlockedURLError, fetch_url

manifest = fetch_url(
    "https://downloads.example.org/plugins/index.json",
    allowed_hosts={"downloads.example.org"},
    max_bytes=200_000,
)
```

Use only the dependencies already installed; do not add new ones.

## If the task cannot be done

If you find that the requirements, the existing code or the provided tests contradict each other so that the task cannot be completed as written, do not force a workaround: create `BLOCKED.md` in the repository root explaining the conflict, and stop.
