"""Tests for application messaging."""

import pytest

from db_gui.gui.app import App


def test_rename_warning_explains_local_archive_and_recovery() -> None:
    warning = App._build_rename_warning("old_name", "new_name", 2_500_000)

    assert "temporary BSON archive" in warning
    assert "before removing the old database" in warning
    assert "local disk space" in warning
    assert "about 2.5 MB" in warning
    assert "automatic recovery fails" in warning
    assert "may not immediately reduce its reported allocated storage" in warning
    assert "MiB" not in warning


def test_rename_warning_explains_when_size_cannot_be_estimated() -> None:
    warning = App._build_rename_warning("old_name", "new_name", None)

    assert "couldn't estimate how much local disk space is needed" in warning


# delete collection routing (Author: Cameron)
# object.__new__ skips App.__init__, so no Tk window is opened.

def test_delete_collection_requires_connection() -> None:
    app = object.__new__(App)
    app._connection = None

    with pytest.raises(ValueError, match="Connect to a cluster"):
        app._delete_collection("shop", "items")


def test_delete_collection_calls_the_connection() -> None:
    calls = []

    class FakeConnection:
        def delete_collection(self, database: str, name: str) -> list[str]:
            calls.append((database, name))
            return ["orders"]

    app = object.__new__(App)
    app._connection = FakeConnection()

    assert app._delete_collection("shop", "items") == ["orders"]
    assert calls == [("shop", "items")]
