"""Check that the preflight probes the configured bucket and propagates failures."""

from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from scripts import check_storage


def test_storage_preflight_reads_configured_bucket(monkeypatch, capsys):
    client = Mock()
    monkeypatch.setattr(
        check_storage.ObjectStore,
        "from_settings",
        lambda: SimpleNamespace(bucket="fixture", client=client),
    )
    check_storage.main()
    client.list_objects_v2.assert_called_once_with(Bucket="fixture", MaxKeys=1)
    assert "storage.preflight=PASS" in capsys.readouterr().out


def test_storage_preflight_does_not_hide_failures(monkeypatch):
    client = Mock()
    client.list_objects_v2.side_effect = RuntimeError("clock skew")
    monkeypatch.setattr(
        check_storage.ObjectStore,
        "from_settings",
        lambda: SimpleNamespace(bucket="fixture", client=client),
    )
    with pytest.raises(RuntimeError, match="clock skew"):
        check_storage.main()
