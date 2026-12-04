"""Check that failed demo setup cleans up only its own containers."""

import subprocess
from unittest.mock import Mock

import pytest
from scripts import demo


def test_cleans_up_first_container_when_second_fails(monkeypatch):
    docker_calls = []
    cleaned = []

    def fake_run(*args, **kwargs):
        docker_calls.append(args)
        if len(docker_calls) == 2:
            raise subprocess.CalledProcessError(1, args)
        return Mock(stdout="")

    monkeypatch.setattr(demo, "run", fake_run)
    monkeypatch.setattr(demo.subprocess, "run", lambda args, **kwargs: cleaned.append(args))
    with pytest.raises(subprocess.CalledProcessError):
        demo.main()
    assert cleaned == [["docker", "rm", "-f", docker_calls[0][4]]]
    assert docker_calls[0][4].startswith("djm-demo-pg-")
