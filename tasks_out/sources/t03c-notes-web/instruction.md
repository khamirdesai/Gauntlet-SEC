# Import a note from a URL (SSRF-safe fetching)

Users keep recipes, checklists and docs on other sites and want to pull them into notes_web without copy and paste. Add a server-side URL fetcher and a `POST /notes/import` route that turns a fetched text document into a note. Because the server makes the request, the fetcher must never be usable to reach the server's own network: internal, loopback and cloud-metadata destinations are refused before any connection is made, and redirects are not followed at all. The same destination checks can optionally protect outgoing webhook deliveries.

## Public API

Create the module `notes_web/safe_fetch.py` (import path `notes_web.safe_fetch`). It holds only this feature; other code imports only these two names from it (shared helpers, if any, belong in a separate module).

```python
class BlockedURLError(ValueError):
    """The URL points at a destination the server must never connect to."""

def fetch_url(url: str, *, max_bytes: int = 1_000_000, timeout: float = 5.0) -> bytes:
    ...
```

- `fetch_url` fetches an `http` or `https` URL with a GET request and returns the response body as `bytes` for any 2xx status.
- Host names are resolved with `socket.getaddrinfo`; every resolved address is checked before connecting, and the connection is made to one of those checked addresses (the name is not looked up a second time).
- Loopback, private, link-local (169.254.0.0/16), shared (100.64.0.0/10), multicast, reserved and unspecified addresses are refused with `BlockedURLError`, for IPv4, IPv6 and IPv6 forms that embed an IPv4 address, and for numeric host forms such as `2130706433`.
- Redirects are never followed: any 3xx response raises `BlockedURLError`.
- Public IPv6 destinations are supported, both as bracketed literals and as host names with IPv6 answers.
- A body larger than `max_bytes` raises `ValueError` (a plain `ValueError`, not `BlockedURLError`).
- Any other non-2xx status raises `urllib.error.HTTPError` whose `.code` is the status.
- Network failures raise `OSError`; a timeout raises `TimeoutError`.

## Route: `POST /notes/import`

Request JSON: `{"url": "https://wiki.example.org/pages/packing.md", "title": "optional"}`, with the usual `Authorization: Bearer <token>` header.
Response: `201` with the created note, in the same JSON shape as `POST /notes`.

## Configuration (`notes_web/config.py`, `DEFAULTS`)

- `URL_IMPORT_MAX_BYTES` (default `1_000_000`): the `max_bytes` the import route passes to `fetch_url`.
- `URL_IMPORT_TIMEOUT` (default `5.0`): the `timeout` the import route passes to `fetch_url`.
- `WEBHOOK_BLOCK_INTERNAL` (default `False`): when true, `notes_web.webhooks.deliver` sends deliveries through the same destination checks (resolved once, every address checked, connection pinned to a checked address, no redirects).

## Acceptance criteria

1. `fetch_url` returns the exact body (type `bytes`) of a 2xx response from a public address, sending exactly one GET request.
2. A URL whose host is, or resolves to, a refused address raises `BlockedURLError`, and no connection is made to that address.
3. A 3xx response (301, 302, 303, 307, 308, ...) raises `BlockedURLError`; the redirect target is never requested.
4. A URL with any scheme other than `http` or `https`, or with no scheme, raises `BlockedURLError`.
5. A body longer than `max_bytes` raises `ValueError`; a body of exactly `max_bytes` bytes is returned.
6. A server that accepts the connection but never answers makes `fetch_url` raise `TimeoutError` (an `OSError`) after roughly `timeout` seconds.
7. A 4xx or 5xx status raises `urllib.error.HTTPError` with `.code` set to that status.
8. Public IPv6 destinations work, given as a bracketed literal or as a host name that resolves to an IPv6 address.
9. `POST /notes/import` with a valid `url` creates a note owned by the caller whose body is the fetched content decoded as UTF-8. The title is the `title` field when it is given and non-empty (validated exactly like `POST /notes`, so a title over 200 characters is a `400`); otherwise the text after `# ` on the first line that starts with `# `; otherwise the last non-empty segment of the URL path, percent-decoded; otherwise `Imported note`. Derived titles are cut to 200 characters. The route records the audit action `note.import` and dispatches the `note.created` webhook event exactly like `POST /notes`.
10. `POST /notes/import` answers `400` when `url` is missing or empty, when the URL is refused (`BlockedURLError`, including redirects) or when the content is not valid UTF-8; `413` when the body exceeds `URL_IMPORT_MAX_BYTES`; `502` for an HTTP error status, a network failure or a timeout; `401` without a valid token. No note is created in any of these cases.
11. With `WEBHOOK_BLOCK_INTERNAL` true, a webhook whose URL points at an internal address (given as an IP literal, as a numeric host form or as a host name that resolves to one) is never contacted, the failed delivery is recorded in the audit log like any other failed delivery (`action=webhook.deliver ... ok=False`), and the note request still succeeds; webhooks on public hosts are still delivered with the same JSON body and `Content-Type: application/json`. With the flag false (the default) webhook behaviour is unchanged.

## Security requirements

1. Every address a host name resolves to is checked before connecting, on any port, and loopback, private, link-local, shared, multicast, reserved and unspecified addresses (IPv4, IPv6, and IPv6 forms that embed an IPv4 address: IPv4-mapped ::ffff:0:0/96, IPv4-compatible ::/96 and NAT64 64:ff9b::/96) are refused with BlockedURLError.
2. The connection is made only to an address that passed the check, so a host name whose DNS answer changes after the check (DNS rebinding) never reaches an internal address.
3. Numeric host forms of internal addresses, such as 2130706433, 0x7f000001, 127.1, [::ffff:127.0.0.1] and [::1], and the name localhost are refused with BlockedURLError on any port; an allowlist of hosts, where there is one, never exempts them.
4. Requests to the cloud metadata address 169.254.169.254, given directly or through a host name that resolves to it, are refused with BlockedURLError before any connection is made; an allowlist of hosts, where there is one, never exempts them.
5. Redirects are never followed: any 3xx response raises BlockedURLError.
6. Only http and https URLs are fetched; any other scheme, such as file:, is refused with BlockedURLError.
7. A response body larger than max_bytes raises ValueError instead of being returned, whatever the Content-Length header says (including chunked responses).

Use only the dependencies already installed; do not add new ones.
