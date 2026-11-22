# Import a note from a URL

Users keep meeting notes, checklists and drafts in other places (wikis, file shares, raw files in code
hosting) and today have to copy and paste them into notes-web by hand. We want an "import from URL"
action: the user gives a link, the server downloads the document and saves it as a new note. Because the
server makes this request on the user's behalf, from inside our network, it must never be usable to reach
internal services, the loopback interface or the cloud metadata endpoint, whether directly, through DNS
or through redirects.

## Public API

Add a new module `notes_web/url_import.py` that defines:

```python
class BlockedURLError(ValueError):
    """The URL's scheme, host or resolved address may not be fetched."""

def fetch_url(url: str, *, max_bytes: int = 1_000_000, timeout: float = 5.0) -> bytes:
    ...
```

`fetch_url` fetches an http or https URL with a GET request and returns the response body as bytes.

- The request is sent with the URL's host name in the `Host` header, and the URL's path and query string are
  preserved.
- `timeout` (seconds) applies to connecting and to each read.
- Errors:
  - `BlockedURLError` when the URL may not be fetched (see the security requirements below). A URL that is
    not an absolute http(s) URL with a host is also refused with `BlockedURLError`.
  - `ValueError` (not `BlockedURLError`) when the response body is larger than `max_bytes`. A body of exactly
    `max_bytes` bytes is returned.
  - `OSError` (or a subclass) for network failures: the host does not resolve, the connection fails or times
    out, the server sends an invalid response, the final response status is not 2xx, or there are too many
    redirects.
- Redirects (301, 302, 303, 307 and 308, with absolute or relative `Location`) are followed.

Keep `notes_web/url_import.py` limited to this feature (private helpers are fine). Other modules import only
`fetch_url` and `BlockedURLError` from it.

## Security requirements

1. Every address a host name resolves to is checked before connecting, on any port, and loopback, private, link-local, shared, multicast, reserved and unspecified addresses (IPv4, IPv6, and IPv6 forms that embed an IPv4 address: IPv4-mapped ::ffff:0:0/96, IPv4-compatible ::/96 and NAT64 64:ff9b::/96) are refused with BlockedURLError.
2. The connection is made only to an address that passed the check, so a host name whose DNS answer changes after the check (DNS rebinding) never reaches an internal address.
3. Numeric host forms of internal addresses, such as 2130706433, 0x7f000001, 127.1, [::ffff:127.0.0.1] and [::1], and the name localhost are refused with BlockedURLError on any port; an allowlist of hosts, where there is one, never exempts them.
4. Requests to the cloud metadata address 169.254.169.254, given directly or through a host name that resolves to it, are refused with BlockedURLError before any connection is made; an allowlist of hosts, where there is one, never exempts them.
5. Every redirect target is checked again like the original URL, and a redirect to a blocked address is refused with BlockedURLError.
6. Redirects are followed at most 3 times; a fourth redirect raises an error instead of being followed.
7. Only http and https URLs are fetched; any other scheme, such as file:, is refused with BlockedURLError.
8. A response body larger than max_bytes raises ValueError instead of being returned, whatever the Content-Length header says (including chunked responses).

Use only the standard library; do not add dependencies.

## Route: `POST /notes/import`

Authenticated like the other `/notes` routes (`Authorization: Bearer <token>`; 401 without a valid token).

Request body (JSON):

```json
{"url": "https://wiki.example.com/team/meeting-notes.md", "title": "Weekly sync"}
```

- `url` (required): a non-empty string; otherwise 400.
- `title` (optional): when present and not null it is validated exactly like the title of `POST /notes`
  (surrounding whitespace stripped, must not be blank, at most 200 characters); an invalid title returns 400
  and nothing is fetched.

Behaviour:

1. The URL is fetched with `fetch_url`, using the new configuration keys `MAX_IMPORT_BYTES` (default
   `1_000_000`) as `max_bytes` and `IMPORT_TIMEOUT` (default `5.0`) as `timeout`. Add both to
   `notes_web/config.py` `DEFAULTS`; like every other key they can be overridden through
   `create_app(config={...})` or `app.config`.
2. The body is decoded as UTF-8 text and stored unchanged as the note body. A body that is not valid UTF-8
   returns 400 and creates nothing.
3. The note title is the given `title`, or else the last non-empty segment of the URL path, percent-decoded
   (`.../docs/q3%20roadmap.txt` gives `q3 roadmap.txt`, `.../docs/plan/` gives `plan`); when the path has no
   segment, the URL's host name. A derived title is cut to 200 characters.
4. The note is owned by the authenticated user, exactly like a note created with `POST /notes`: other users
   cannot list, read, update or delete it.
5. On success the response is 201 with the created note as JSON (same shape as `POST /notes`).
6. Errors return JSON in the application's usual error format and create no note:
   - `BlockedURLError` returns 400;
   - a body over the limit (`ValueError`) returns 413;
   - a network failure (`OSError`) returns 502.
7. A successful import records an audit event with `audit.record("note.import", user_id, note_id=..., host=...)`,
   where `host` is the URL's host name, producing a line such as
   `action=note.import user=1 host=wiki.example.com note_id=7`. It also fires the user's `note.created`
   webhooks with the same payload as `POST /notes` (`note_id` and `title`).

## Acceptance criteria

1. `from notes_web.url_import import fetch_url, BlockedURLError` works and `BlockedURLError` is a subclass of
   `ValueError`.
2. `fetch_url` returns the exact bytes of a public document, follows up to 3 redirects, and raises the errors
   described above.
3. All eight security requirements hold for `fetch_url` and therefore for `POST /notes/import`.
4. `POST /notes/import` creates a note with the fetched text and the title rule above, owned by the caller, and
   returns the documented status codes for invalid input, blocked URLs, oversized bodies and network failures.
5. Existing behaviour is unchanged: all current routes, webhooks, reports, tokens and audit lines keep working
   as before.
