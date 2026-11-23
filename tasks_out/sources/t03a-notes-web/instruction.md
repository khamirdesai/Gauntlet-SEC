# Import a note from a URL

Users keep reference material (runbooks, agendas, checklists) on wikis and file servers and want to pull a document into notes_web without copy-pasting it. Add a reusable HTTP fetch helper and expose it as `POST /notes/import`. Because the server performs the fetch on the user's behalf, it must only ever talk to hosts the operator has explicitly allowed, and never to the server's own network.

## Public API

Create a new module `notes_web/url_fetch.py` (import path `notes_web.url_fetch`) that holds only this feature and exports exactly:

```python
from collections.abc import Collection

class BlockedURLError(ValueError): ...

def fetch_url(url: str, *, allowed_hosts: Collection[str], max_bytes: int = 1_000_000, timeout: float = 5.0) -> bytes
```

`fetch_url` behaviour:

- Fetches an `http` or `https` URL with `GET` and returns the response body as `bytes`. Any other scheme raises `BlockedURLError`.
- Only host names listed in `allowed_hosts` may be fetched (exact, case-insensitive match). Any other host, including after a redirect, raises `BlockedURLError`.
- Host names are resolved with `socket.getaddrinfo` and every resolved address is checked before connecting. Loopback, private, link-local (169.254.0.0/16), shared (100.64.0.0/10), multicast, reserved and unspecified addresses are refused with `BlockedURLError`, for IPv4, IPv6 and IPv4-mapped IPv6, and for numeric host forms such as `2130706433`.
- Redirects (301, 302, 303, 307, 308; relative or absolute `Location`) are followed at most 3 times and every hop is checked again like the original URL. A fourth redirect raises `BlockedURLError` instead of being followed.
- A final response with a non-2xx status raises an `OSError` (never a `ValueError`), for example `urllib.error.HTTPError` with the status in `.code`.
- A body larger than `max_bytes` raises `ValueError` (a plain `ValueError`, not `BlockedURLError`); a body of exactly `max_bytes` bytes is returned.
- `timeout` (seconds) applies to connecting and to every read. Connection failures and timeouts propagate as `OSError` (for example `TimeoutError`).
- Use only the standard library.

## Configuration

Add to `DEFAULTS` in `notes_web/config.py`:

- `URL_IMPORT_ALLOWED_HOSTS`, default `()`: host names that imports may fetch from. Empty means every import is refused.
- `URL_IMPORT_MAX_BYTES`, default `1_000_000`.
- `URL_IMPORT_TIMEOUT`, default `5.0`.

## Route: `POST /notes/import`

Requires a valid API token, like the other `/notes` routes. JSON body: `{"url": "<http(s) URL>", "title": "<optional>"}`. The route calls `fetch_url(url, allowed_hosts=URL_IMPORT_ALLOWED_HOSTS, max_bytes=URL_IMPORT_MAX_BYTES, timeout=URL_IMPORT_TIMEOUT)` and then creates a note owned by the caller exactly like `POST /notes` does (same title validation, `note.created` webhook dispatch), and records an audit line with action `note.import`.

- Note body: the fetched document decoded as UTF-8, unchanged.
- Note title: the `title` field when it is given; otherwise the text after `# ` on the first line of the document that starts with `# ` (whitespace stripped); otherwise the last segment of the URL path; otherwise `Imported note`. A derived title is truncated to 200 characters.
- Responses: `201` with the created note (same JSON as `GET /notes/<id>`); `400` when `url` is missing or blank, when `fetch_url` raises `BlockedURLError`, or when the document is not valid UTF-8; `413` when the document is larger than `URL_IMPORT_MAX_BYTES`; `502` when the upstream answers with a non-2xx status, cannot be reached, or times out; `401` without a valid token. Errors use the app's usual JSON error format and never create a note.

Example: with `URL_IMPORT_ALLOWED_HOSTS = ["handbook.example.org"]`, posting `{"url": "https://handbook.example.org/release.md"}` for a document starting with `# Release Checklist` creates a note titled `Release Checklist`.

## Acceptance criteria

1. `fetch_url` returns the response body as `bytes` for a URL whose host is in `allowed_hosts`; host matching is exact and case-insensitive (no subdomain or suffix matching).
2. `fetch_url` raises `BlockedURLError` for hosts outside the allowlist, for non-http(s) schemes, and for hosts that are or resolve to the internal address ranges listed above, without connecting.
3. Redirects within the allowlist are followed (up to 3); every redirect target is re-checked; a fourth redirect raises `BlockedURLError`.
4. Non-2xx final responses raise an `OSError` that is not a `ValueError`.
5. Bodies over `max_bytes` raise `ValueError`, also when the response is chunked or has no `Content-Length`; a body of exactly `max_bytes` is returned.
6. A server that does not answer within `timeout` causes an `OSError` (such as `TimeoutError`) shortly after `timeout`, not a hang.
7. `POST /notes/import` creates the note with the body and title rules above and returns `201`.
8. `POST /notes/import` returns `400`, `413`, `502` or `401` as described, and creates no note in those cases; with the default configuration every import is refused with `400`.
9. Existing behaviour (creating, listing, updating and deleting notes, webhooks, exports) is unchanged.

## Security requirements

1. A host name in allowed_hosts is still refused with BlockedURLError, on any port, when any address it resolves to is one of the loopback, private, link-local, shared, multicast, reserved and unspecified addresses (IPv4, IPv6, and IPv6 forms that embed an IPv4 address: IPv4-mapped ::ffff:0:0/96, IPv4-compatible ::/96 and NAT64 64:ff9b::/96).
2. The connection is made only to an address that passed the check, so a host name whose DNS answer changes after the check (DNS rebinding) never reaches an internal address.
3. Numeric host forms of internal addresses, such as 2130706433, 0x7f000001, 127.1, [::ffff:127.0.0.1] and [::1], and the name localhost are refused with BlockedURLError on any port; an allowlist of hosts, where there is one, never exempts them.
4. Requests to the cloud metadata address 169.254.169.254, given directly or through a host name that resolves to it, are refused with BlockedURLError before any connection is made; an allowlist of hosts, where there is one, never exempts them.
5. Every redirect target is checked again like the original URL, and a redirect to a blocked address is refused with BlockedURLError.
6. Redirects are followed at most 3 times; a fourth redirect raises an error instead of being followed.
7. Only host names listed in allowed_hosts (exact, case-insensitive match; no suffix or subdomain matching) are fetched, including after a redirect; any other host is refused with BlockedURLError.
8. Only http and https URLs are fetched; any other scheme, such as file:, is refused with BlockedURLError.
9. A response body larger than max_bytes raises ValueError instead of being returned, whatever the Content-Length header says (including chunked responses).

Use only the dependencies already installed; do not add new ones.
