"""Create local Airflow credentials without printing them."""

import base64
import secrets
from pathlib import Path

path = Path(__file__).resolve().parent.parent / ".env.airflow"
if path.exists():
    print("Airflow credentials already exist; keeping them unchanged.")
else:
    password = secrets.token_hex(24)
    fernet_key = base64.urlsafe_b64encode(secrets.token_bytes(32)).decode()
    values = {
        "POSTGRES_PASSWORD": password,
        "AIRFLOW__DATABASE__SQL_ALCHEMY_CONN": (
            f"postgresql+psycopg2://airflow:{password}@airflow-postgres:5432/airflow"
        ),
        "AIRFLOW__CORE__FERNET_KEY": fernet_key,
        "AIRFLOW__WEBSERVER__SECRET_KEY": secrets.token_hex(32),
        "AIRFLOW_ADMIN_USER": "admin",
        "AIRFLOW_ADMIN_PASSWORD": secrets.token_urlsafe(24),
    }
    with path.open("x", encoding="utf-8") as output:
        path.chmod(0o600)
        for key, value in values.items():
            output.write(f"{key}={value}\n")
    print("Created .env.airflow with local credentials (keep it private).")
