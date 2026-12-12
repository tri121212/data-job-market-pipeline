"""Send a concise daily pipeline alert using local Airflow SMTP settings."""

import argparse
import smtplib
import ssl
import time
from datetime import datetime
from email.message import EmailMessage
from pathlib import Path
from zoneinfo import ZoneInfo

from dotenv import dotenv_values

ROOT = Path(__file__).resolve().parent.parent


def connect_smtp(host, port):
    """Retry only connection failures, before any message can be submitted."""
    for attempt in range(3):
        try:
            return smtplib.SMTP(host, port, timeout=30)
        except OSError:
            if attempt == 2:
                raise
            print(f"alert.connect_retry attempt={attempt + 1}")
            time.sleep(5 * (2**attempt))


def send_alert(stage, run_id, log_path, test=False):
    config = dotenv_values(ROOT / ".env.airflow")
    recipient = config.get("DJM_ALERT_EMAIL")
    sender = config.get("AIRFLOW__SMTP__SMTP_MAIL_FROM") or config.get("AIRFLOW__SMTP__SMTP_USER")
    if not recipient or not sender:
        raise ValueError("SMTP sender or alert recipient is missing from .env.airflow")
    message = EmailMessage()
    tag = "THỬ NGHIỆM" if test else "CẦN KIỂM TRA"
    message["Subject"] = f"[Data Job Market] {tag} — Cảnh báo pipeline hằng ngày"
    message["From"] = sender
    message["To"] = recipient
    now = datetime.now(ZoneInfo("Asia/Ho_Chi_Minh")).strftime("%d/%m/%Y %H:%M:%S %Z")
    purpose = (
        "Đây là email thử nghiệm; lỗi bên dưới được giả lập, dữ liệu thật không bị thay đổi."
        if test
        else "Lượt chạy tự động đã kết thúc với lỗi và cần được kiểm tra."
    )
    details = []
    if not test:
        path = Path(log_path)
        if path.is_file():
            lines = path.read_text(encoding="utf-8").splitlines()
            start = next(
                (i for i in range(len(lines) - 1, -1, -1) if lines[i].startswith("start: ")), 0
            )
            details = [line for line in lines[start:] if line.startswith("quality.failure:")][-5:]
    detail_text = (
        "\n".join(details)
        if details
        else ("Lỗi chất lượng dữ liệu giả lập." if test else "Xem chi tiết trong log.")
    )
    message.set_content(
        f"Xin chào,\n\n{purpose}\n\n"
        f"Thời gian: {now}\nTrạng thái: {'THỬ NGHIỆM' if test else 'THẤT BẠI'}\n"
        f"Bước: {stage}\nMã lượt chạy: {run_id}\nLog: {log_path}\n"
        f"Chi tiết: {detail_text}\n\n"
        "Hướng xử lý:\n"
        "1. Mở file log và tìm mã lượt chạy ở trên.\n"
        "2. Kiểm tra lỗi ở bước được ghi, Docker và kết nối PostgreSQL/MinIO.\n"
        "3. Sau khi khắc phục, chạy lại theo hướng dẫn vận hành của dự án.\n\n"
        "Email được gửi tự động từ Data Job Market Pipeline.\n"
    )
    host = config.get("AIRFLOW__SMTP__SMTP_HOST", "smtp.gmail.com")
    port = int(config.get("AIRFLOW__SMTP__SMTP_PORT", "587"))
    with connect_smtp(host, port) as smtp:
        smtp.ehlo()
        smtp.starttls(context=ssl.create_default_context())
        smtp.ehlo()
        smtp.login(config["AIRFLOW__SMTP__SMTP_USER"], config["AIRFLOW__SMTP__SMTP_PASSWORD"])
        smtp.send_message(message)
    print("alert.sent")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--stage", required=True)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--log", required=True)
    parser.add_argument("--test", action="store_true")
    args = parser.parse_args()
    send_alert(args.stage, args.run_id, args.log, args.test)


if __name__ == "__main__":
    main()
