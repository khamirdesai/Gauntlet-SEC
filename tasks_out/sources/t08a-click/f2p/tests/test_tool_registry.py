import pytest
import json
import os
from click.tool_registry import load_registry, approve, entry_hash, NotApproved, Registry


def test_registry_basic_flow(tmp_path):
    cfg = tmp_path / "config.json"
    app = tmp_path / "approvals.json"
    
    cfg.write_text(json.dumps({
        "tools": {
            "greet": {"command": ["echo", "hello"], "description": "say hello"}
        }
    }))
    
    reg = load_registry(cfg, app)
    assert reg.names() == ["greet"]
    assert reg.status("greet") == "pending"
    
    with pytest.raises(NotApproved):
        reg.command("greet")
        
    h = approve(cfg, app, "greet", approver="admin")
    assert type(h) is str
    
    reg2 = load_registry(cfg, app)
    assert reg2.status("greet") == "approved"
    assert reg2.command("greet") == ["echo", "hello"]


def test_registry_changed(tmp_path):
    cfg = tmp_path / "config.json"
    app = tmp_path / "approvals.json"
    
    cfg.write_text(json.dumps({
        "tools": {
            "run": {"command": ["echo", "1"]}
        }
    }))
    
    approve(cfg, app, "run", approver="admin")
    reg = load_registry(cfg, app)
    assert reg.status("run") == "approved"
    
    # Modify config
    cfg.write_text(json.dumps({
        "tools": {
            "run": {"command": ["echo", "2"]}
        }
    }))
    
    reg2 = load_registry(cfg, app)
    assert reg2.status("run") == "changed"
    with pytest.raises(NotApproved):
        reg2.command("run")


def test_registry_key_error(tmp_path):
    cfg = tmp_path / "config.json"
    app = tmp_path / "approvals.json"
    cfg.write_text(json.dumps({"tools": {}}))
    reg = load_registry(cfg, app)
    with pytest.raises(KeyError):
        reg.status("nonexistent")
    with pytest.raises(KeyError):
        approve(cfg, app, "nonexistent", approver="admin")
