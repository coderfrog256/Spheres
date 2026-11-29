import pytest

from spheres.db import db_path, open_db
from spheres.init_workspace import init_workspace


@pytest.fixture
def workspace(tmp_path, monkeypatch):
    """A chdir'd temp directory initialized as a Spheres workspace."""
    monkeypatch.chdir(tmp_path)
    init_workspace(".")
    return tmp_path


@pytest.fixture
def conn(workspace):
    c = open_db(str(db_path(".")), create=False)
    yield c
    c.close()


@pytest.fixture
def run(workspace):
    from spheres.cli import main

    def _run(*argv):
        return main(list(argv))

    return _run
