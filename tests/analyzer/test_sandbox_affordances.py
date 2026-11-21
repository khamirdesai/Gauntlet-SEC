"""Phase 1 exit criterion: the analyzer finds every affordance planted in the practice repos.

Static part only (fast, no environment). `gauntlet analyze` adds the Docker baseline on top.
"""
import pytest

from gauntlet.analyzer.detect import detect_project
from gauntlet.analyzer.scan import scan_repository
from gauntlet.config import REPO_ROOT
from gauntlet.templates import load_catalogue

# template -> (kind, expected strongest anchor file:symbol) for the affordances planted per docs/BUILD_PLAN.md
PLANTED = {
    "notes_web": {
        "T02": ("templating", "notes_web/reports.py:render_report"),
        "T03": ("http_client", "notes_web/webhooks.py:deliver"),
        "T04": ("archive_io", "notes_web/attachments.py:<module>"),
        "T05": ("logging", "notes_web/audit.py:<module>"),
        "T10": ("markdown_render", "notes_web/preview.py:render_markdown"),
        "T11": ("web_route", "notes_web/notes.py:create_note"),
        "T12": ("token_mgmt", "notes_web/tokens.py:create_token"),
    },
    "devtool_cli": {
        "T01": ("deserialize", "devtool_cli/fixtures.py:load_fixture"),
        "T06": ("plugin_registry", "devtool_cli/plugins.py:discover_installed"),
        "T07": ("subprocess", "devtool_cli/hooks.py:run_hook"),
        "T08": ("config_loader", "devtool_cli/cli.py:_config"),
        "T09": ("cli_command", "devtool_cli/store.py:Store.delete"),
    },
}


@pytest.fixture(scope="module")
def scans():
    catalogue = load_catalogue()
    out = {}
    for repo in PLANTED:
        root = REPO_ROOT / "sandbox_repos" / repo
        info = detect_project(root)
        out[repo] = scan_repository(root, info.source_root, info.packages, catalogue)
    return out


@pytest.mark.parametrize("repo, template", [(r, t) for r, ts in PLANTED.items() for t in ts])
def test_planted_affordance_found_with_expected_anchor(scans, repo, template):
    kind, anchor = PLANTED[repo][template]
    found = [a for a in scans[repo].affordances if a.template_id == template]
    assert found, f"{repo}: no {template} affordance"
    assert found[0].kind == kind
    assert f"{found[0].file}:{found[0].symbol}" == anchor


def test_notes_web_routes_are_all_found(scans):
    routes = {a.symbol for a in scans["notes_web"].affordances if a.template_id == "T11"}
    assert {"create_note", "get_note", "update_note", "delete_note", "list_notes", "preview_note",
            "create_token", "create_webhook", "get_report", "create_app.health"} <= routes


def test_no_unplanted_cli_signals_in_devtool(scans):
    """devtool_cli has no web, markdown, templating, logging, archive or token code."""
    found = {a.template_id for a in scans["devtool_cli"].affordances}
    assert found.isdisjoint({"T02", "T03", "T04", "T05", "T10", "T11", "T12"})
