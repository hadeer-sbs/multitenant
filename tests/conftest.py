"""
conftest.py — Runs automatically before any test
Uses testcontainers to spin up a real PostgreSQL Docker container.
"""

import pytest
from testcontainers.postgres import PostgresContainer
from django.conf import settings


def _resolve_host(host: str) -> str:
    """Force IPv4 — Windows resolves 'localhost' to ::1 which often has no listener."""
    if host in ("localhost", "::1"):
        return "127.0.0.1"
    return host


@pytest.fixture(scope="session")
def postgres_container():
    with PostgresContainer(
        image="postgres:16-alpine",
        username="test_user",
        password="test_password",
        dbname="test_db",
    ) as postgres:
        host = _resolve_host(postgres.get_container_host_ip())
        port = postgres.get_exposed_port(5432)
        print(f"\n🐘 PostgreSQL container running on {host}:{port}")
        yield postgres


@pytest.fixture(scope="session", autouse=True)
def django_db_setup(postgres_container, django_db_blocker):
    from django.db import connections, connection
    from django.core.management import call_command

    host = _resolve_host(postgres_container.get_container_host_ip())
    port = postgres_container.get_exposed_port(5432)

    new_db_config = {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": postgres_container.dbname,
        "USER": postgres_container.username,
        "PASSWORD": postgres_container.password,
        "HOST": host,
        "PORT": port,
        "ATOMIC_REQUESTS": True,
        # Required keys Django expects even if empty
        "OPTIONS": {},
        "CONN_MAX_AGE": 0,
        "CONN_HEALTH_CHECKS": False,
        "TIME_ZONE": None,
        "AUTOCOMMIT": True,
        "TEST": {
            "CHARSET": None,
            "COLLATION": None,
            "MIGRATE": True,
            "MIRROR": None,
            "NAME": None,
        },
    }

    # 1. Patch the settings dict Django reads at startup
    settings.DATABASES["default"] = new_db_config

    # 2. Close and fully reset every cached connection object —
    #    just closing isn't enough; settings_dict is baked in at creation.
    for alias in connections:
        conn = connections[alias]
        conn.close()
        conn.settings_dict.update(new_db_config)

    print(f"\n🔌 Django DB → container at {host}:{port}")

    # 3. Run migrations so the schema exists before any test touches the DB
    with django_db_blocker.unblock():
        call_command("migrate", "--run-syncdb", verbosity=0)