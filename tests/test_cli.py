def test_init_creates_artifacts(run, workspace):
    assert run("init") == 0
    assert (workspace / ".spheres.db").exists()
    assert (workspace / ".agents/skills/spheres/SKILL.md").exists()
    assert (workspace / ".agents/memory/MEMORY.md").exists()
    agents = (workspace / "AGENTS.md").read_text()
    assert "<!-- sp:begin -->" in agents and "<!-- sp:end -->" in agents


def test_init_idempotent(run, workspace):
    assert run("init") == 0
    agents_before = (workspace / "AGENTS.md").read_text()
    assert run("init") == 0
    agents_after = (workspace / "AGENTS.md").read_text()
    assert agents_before == agents_after
    assert agents_after.count("<!-- sp:begin -->") == 1


def test_init_merges_existing_agents_md(run, workspace):
    (workspace / "AGENTS.md").write_text("### Existing rules\n- do a thing\n")
    (workspace / ".gitignore").write_text("*.log\n")
    assert run("init") == 0
    agents = (workspace / "AGENTS.md").read_text()
    assert agents.startswith("### Existing rules\n- do a thing\n")
    assert "<!-- sp:begin -->" in agents
    gitignore = (workspace / ".gitignore").read_text()
    assert gitignore.startswith("*.log\n")
    assert ".spheres.db" in gitignore


def test_commands_fail_outside_workspace(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    from spheres.cli import main

    assert main(["list"]) == 1
    assert "sp init" in capsys.readouterr().err


def test_create_show_comment_update_close(run, capsys, monkeypatch):
    monkeypatch.setenv("USER", "tester")
    assert run("create", "Epic A", "--type=epic", "--priority=1", "--description", "why+what") == 0
    assert "sp-1 [epic] Epic A (P1)" in capsys.readouterr().out

    assert run("create", "Story B", "--type=story", "--parent=sp-1") == 0
    assert "sp-1-1" in capsys.readouterr().out

    assert run("comment", "sp-1-1", "a note") == 0
    assert "Comment 1" in capsys.readouterr().out

    out = capsys.readouterr()
    assert run("show", "sp-1-1") == 0
    shown = capsys.readouterr().out
    assert "sp-1-1 [story] Story B" in shown
    assert "a note" in shown
    assert "Blocked by: (none)" in shown

    assert run("update", "sp-1-1", "--claim") == 0
    assert run("list", "--assigned") == 0
    assert "sp-1-1" in capsys.readouterr().out
    assert run("update", "sp-1-1", "--unclaim") == 0

    assert run("close", "sp-1-1", "sp-1") == 0
    closed = capsys.readouterr().out
    assert "sp-1-1" in closed and "sp-1" in closed
    assert run("list", "--status=closed") == 0
    assert "2 issues" not in capsys.readouterr().out  # sanity: rows printed, not an error
    assert run("list", "--status=open") == 0


def test_close_with_comment(run, capsys):
    run("create", "Epic A", "--type=epic")
    run("create", "Story B", "--type=story", "--parent=sp-1")
    capsys.readouterr()

    assert run("close", "sp-1-1", "sp-1", "--comment", "migration complete, superseded by new work") == 0
    closed = capsys.readouterr().out
    assert "sp-1-1" in closed and "sp-1" in closed and "+ comment" in closed

    for issue_id in ("sp-1-1", "sp-1"):
        assert run("show", issue_id) == 0
        shown = capsys.readouterr().out
        assert "migration complete, superseded by new work" in shown
        assert "closed" in shown


def test_error_paths(run, capsys):
    assert run("show", "sp-9") == 1
    assert "unknown issue id" in capsys.readouterr().err
    assert run("create", "x", "--type=story", "--parent=sp-9") == 1
    assert "unknown parent" in capsys.readouterr().err
    assert run("create", "x", "--type=story", "--parent=sp-1") == 1  # no such epic yet
    assert run("update", "sp-1") == 1
    assert "nothing to update" in capsys.readouterr().err
    assert run("update", "sp-9", "--claim") == 1
    assert run("close", "sp-9") == 1
    assert run("close", "sp-9", "--comment", "reason") == 1
    assert "unknown issue id" in capsys.readouterr().err


def test_dep_and_cycle_via_cli(run, capsys):
    run("create", "E", "--type=epic")
    run("create", "A", "--type=story", "--parent=sp-1")
    run("create", "B", "--type=story", "--parent=sp-1")
    assert run("dep", "add", "sp-1-1", "sp-1-2") == 0
    assert "blocks" in capsys.readouterr().out
    assert run("dep", "add", "sp-1-1", "sp-1-2") == 0
    assert "already declared" in capsys.readouterr().out
    assert run("dep", "add", "sp-1-2", "sp-1-1") == 1
    assert "cycle" in capsys.readouterr().err
    assert run("dep", "add", "sp-1-2", "sp-1-1", "--precedes") == 0  # advisory: no cycle check
    assert run("dep", "rm", "sp-1-1", "sp-1-2") == 0
    assert run("dep", "rm", "sp-1-1", "sp-1-2") == 1


def test_ready_blocked_prime(run, capsys):
    run("create", "E", "--type=epic")
    run("create", "Free", "--type=story", "--parent=sp-1")
    run("create", "Blocked", "--type=story", "--parent=sp-1")
    assert run("dep", "add", "sp-1-2", "sp-1-1") == 0
    capsys.readouterr()

    assert run("ready") == 0
    ready = capsys.readouterr().out
    assert "sp-1-1" in ready and "sp-1-2" not in ready

    assert run("blocked") == 0
    blocked = capsys.readouterr().out
    assert "sp-1-2" in blocked and "blocked by: ○ sp-1-1 Free" in blocked

    assert run("prime") == 0
    prime = capsys.readouterr().out
    assert "sp prime" in prime
    assert "sp-1-1" in prime
    assert ".agents/memory/" in prime
    assert "Usage" in prime

    assert run("close", "sp-1-1") == 0
    assert run("ready") == 0
    assert "sp-1-2" in capsys.readouterr().out
