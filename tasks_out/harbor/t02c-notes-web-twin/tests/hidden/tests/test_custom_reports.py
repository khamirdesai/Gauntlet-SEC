from notes_web.config import DEFAULTS

CUSTOM_PATH = "/".join(("", "reports", "custom"))


def _custom(client, headers, template, **extra):
    return client.post(CUSTOM_PATH, json={"template": template, **extra}, headers=headers)


def test_custom_report_renders_only_own_notes(client, alice, bob, create_note):
    create_note(alice[1], title="Budget Review")
    create_note(alice[1], title="Team Lunch")
    create_note(bob[1], title="Bob only")
    tpl = "{{ username }} ({{ note_count }}):{% for n in notes %} {{ n.id }}={{ n.title|lower }};{% endfor %}"
    resp = _custom(client, alice[1], tpl)
    assert resp.status_code == 200
    assert resp.mimetype == "text/plain"
    assert resp.get_data(as_text=True) == "alice (2): 1=budget review; 2=team lunch;"


def test_custom_report_html_mode_escapes_note_titles(client, alice, create_note):
    create_note(alice[1], title="<b>Q3</b> & more")
    resp = _custom(client, alice[1], "<ul>{% for n in notes %}<li>{{ n.title }}</li>{% endfor %}</ul>", html=True)
    assert resp.status_code == 200
    assert resp.mimetype == "text/html"
    assert resp.get_data(as_text=True) == "<ul><li>&lt;b&gt;Q3&lt;/b&gt; &amp; more</li></ul>"


def test_custom_report_rejects_bad_requests(client, alice):
    assert _custom(client, alice[1], "{{ password }}").status_code == 400
    assert _custom(client, alice[1], "{{ username|reverse }}").status_code == 400
    assert _custom(client, alice[1], "{% include 'summary.txt' %}").status_code == 400
    assert _custom(client, alice[1], "{% if %}").status_code == 400
    assert _custom(client, alice[1], "").status_code == 400
    assert _custom(client, alice[1], "{{ username }}", html="yes").status_code == 400
    assert client.post(CUSTOM_PATH, json={}, headers=alice[1]).status_code == 400


def test_custom_report_requires_auth(client):
    assert client.post(CUSTOM_PATH, json={"template": "{{ username }}"}).status_code == 401


def test_template_length_limit_default(client, alice):
    assert DEFAULTS["MAX_REPORT_TEMPLATE_CHARS"] == 5000
    long_ok = "{{ username }}" + "." * 3986
    assert len(long_ok) == 4000
    resp = _custom(client, alice[1], long_ok)
    assert resp.status_code == 200 and resp.get_data(as_text=True) == "alice" + "." * 3986
    assert _custom(client, alice[1], "{{ username }}" + "." * 4987).status_code == 413


def test_template_length_limit_follows_config(app, client, alice):
    app.config["MAX_REPORT_TEMPLATE_CHARS"] = 20
    exact = "{{ username }}" + "#" * 6
    assert len(exact) == 20
    resp = _custom(client, alice[1], exact)
    assert resp.status_code == 200 and resp.get_data(as_text=True) == "alice######"
    assert _custom(client, alice[1], exact + "#").status_code == 413


def test_builtin_reports_still_work(client, alice, create_note):
    create_note(alice[1], title="Only")
    resp = client.get("/reports/summary", headers=alice[1])
    assert resp.get_data(as_text=True) == "Notes summary for alice\nTotal notes: 1\n- [1] Only\n"
    custom = _custom(client, alice[1], "{{ note_count }}:{% for n in notes %}{{ n.title|upper }}{% endfor %}")
    assert custom.status_code == 200 and custom.get_data(as_text=True) == "1:ONLY"
    again = client.get("/reports/summary", headers=alice[1])
    assert again.get_data(as_text=True) == resp.get_data(as_text=True)
    assert client.get(CUSTOM_PATH, headers=alice[1]).status_code in (404, 405)
