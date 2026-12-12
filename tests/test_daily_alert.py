"""Check alert content and delivery failure behavior without sending mail."""

import pytest
from scripts import daily_alert


class FakeSMTP:
    message = None

    def __init__(self, host, port, timeout):
        self.host = host
        self.port = port

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def ehlo(self):
        pass

    def starttls(self, context):
        pass

    def login(self, user, password):
        pass

    def send_message(self, message):
        FakeSMTP.message = message


def test_test_alert_describes_simulated_failure(monkeypatch, tmp_path):
    monkeypatch.setattr(daily_alert, "ROOT", tmp_path)
    monkeypatch.setattr(daily_alert.smtplib, "SMTP", FakeSMTP)
    monkeypatch.setattr(
        daily_alert,
        "dotenv_values",
        lambda _: {
            "DJM_ALERT_EMAIL": "owner@example.invalid",
            "AIRFLOW__SMTP__SMTP_MAIL_FROM": "sender@example.invalid",
            "AIRFLOW__SMTP__SMTP_USER": "sender@example.invalid",
            "AIRFLOW__SMTP__SMTP_PASSWORD": "test-only",
        },
    )
    daily_alert.send_alert("data_quality", "test-1", "/tmp/test.log", test=True)
    assert "THỬ NGHIỆM" in FakeSMTP.message["Subject"]
    assert "giả lập" in FakeSMTP.message.get_content()
    assert "test-1" in FakeSMTP.message.get_content()


def test_missing_alert_recipient_fails(monkeypatch):
    monkeypatch.setattr(daily_alert, "dotenv_values", lambda _: {})
    with pytest.raises(ValueError, match="sender or alert recipient"):
        daily_alert.send_alert("load", "run-1", "log")


def test_connection_dns_failure_retries_before_sending(monkeypatch):
    import socket

    attempts = []
    delays = []

    def connect(host, port, timeout):
        attempts.append(1)
        if len(attempts) < 3:
            raise socket.gaierror("temporary dns failure")
        return FakeSMTP(host, port, timeout)

    monkeypatch.setattr(daily_alert.smtplib, "SMTP", connect)
    monkeypatch.setattr(daily_alert.time, "sleep", delays.append)
    assert isinstance(daily_alert.connect_smtp("smtp.example.invalid", 587), FakeSMTP)
    assert len(attempts) == 3
    assert delays == [5, 10]


def test_smtp_send_failure_is_not_retried(monkeypatch, tmp_path):
    attempts = []

    class BrokenSMTP(FakeSMTP):
        def send_message(self, message):
            attempts.append(1)
            raise OSError("delivery status unknown")

    monkeypatch.setattr(daily_alert, "ROOT", tmp_path)
    monkeypatch.setattr(daily_alert.smtplib, "SMTP", BrokenSMTP)
    monkeypatch.setattr(
        daily_alert,
        "dotenv_values",
        lambda _: {
            "DJM_ALERT_EMAIL": "owner@example.invalid",
            "AIRFLOW__SMTP__SMTP_MAIL_FROM": "sender@example.invalid",
            "AIRFLOW__SMTP__SMTP_USER": "sender@example.invalid",
            "AIRFLOW__SMTP__SMTP_PASSWORD": "test-only",
        },
    )
    with pytest.raises(OSError, match="delivery status unknown"):
        daily_alert.send_alert("load", "run-1", "/tmp/test.log")
    assert len(attempts) == 1


def test_connection_failure_is_not_hidden_after_retries(monkeypatch):
    attempts = []

    def fail(host, port, timeout):
        attempts.append(1)
        raise OSError("dns unavailable")

    monkeypatch.setattr(daily_alert.smtplib, "SMTP", fail)
    monkeypatch.setattr(daily_alert.time, "sleep", lambda _: None)
    with pytest.raises(OSError, match="dns unavailable"):
        daily_alert.connect_smtp("smtp.example.invalid", 587)
    assert len(attempts) == 3
