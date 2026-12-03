"""Run compatibility tests on a new loopback-only Docker PostgreSQL; always clean up."""

import json
import os
from pathlib import Path
import re
import secrets
import subprocess
import sys
import time
from uuid import uuid4

import psycopg


def main():
    root = Path(__file__).resolve().parents[1]
    docker = ["docker", "--context", "desktop-linux"]
    name = "nrt-cost-test-" + uuid4().hex
    database = "nrt_cost_test_" + uuid4().hex
    password = secrets.token_hex(24)
    container_env = os.environ.copy()
    container_env["POSTGRES_PASSWORD"] = password
    # No app connection configuration or inherited test URL is used to choose a target.
    container_id = None
    evidence = root / "dist" / (name + ".json")
    evidence.parent.mkdir(parents=True, exist_ok=True)
    summary = {"container_name": name, "database": database, "image": "postgres:17-alpine",
               "application_database_used": False, "cleanup_complete": False}
    try:
        print("Starting isolated PostgreSQL 17 container", flush=True)
        result = subprocess.run(docker + ["run", "--detach", "--rm", "--name", name,
            "--label", "nrt.disposable-cost-test=true", "--publish", "127.0.0.1::5432",
            "--tmpfs", "/var/lib/postgresql/data:rw,size=512m",
            "--env", "POSTGRES_USER=nrt_test", "--env", "POSTGRES_DB=" + database,
            "--env", "POSTGRES_PASSWORD", "postgres:17-alpine"],
            env=container_env, capture_output=True, text=True)
        if result.returncode:
            raise RuntimeError("Disposable container creation failed: " + result.stderr)
        container_id = result.stdout.strip()
        if not re.fullmatch(r"[0-9a-f]{64}", container_id):
            raise RuntimeError("Unexpected container ID")
        info = json.loads(subprocess.check_output(docker + ["inspect", "--format",
            '{{json .NetworkSettings.Ports}}', container_id], text=True))
        binding = info["5432/tcp"]
        if len(binding) != 1 or binding[0]["HostIp"] != "127.0.0.1":
            raise RuntimeError("Disposable database must be loopback only")
        port = int(binding[0]["HostPort"])
        summary["port"] = port
        summary["image_id"] = subprocess.check_output(docker + ["inspect", "--format", "{{.Image}}", container_id], text=True).strip()
        dsn = f"postgresql://nrt_test:{password}@127.0.0.1:{port}/{database}"
        deadline = time.monotonic() + 60
        while True:
            try:
                with psycopg.connect(dsn, connect_timeout=2) as connection:
                    actual, version = connection.execute("SELECT current_database(), version()").fetchone()
                    if actual != database or not version.startswith("PostgreSQL 17."):
                        raise RuntimeError("Disposable database identity mismatch")
                    summary["server_version"] = version
                break
            except psycopg.OperationalError:
                if time.monotonic() >= deadline:
                    raise RuntimeError("Disposable PostgreSQL did not become ready") from None
                time.sleep(1)
        print("Verified isolated loopback database:", version.split(" on ")[0], flush=True)
        environment = os.environ.copy()
        for key in list(environment):
            if key.startswith("DB_") or key in {"DATABASE_URL", "NRT_TEST_DATABASE_URL", "DATABASE_CLUSTER_ARN"}:
                environment.pop(key)
        environment["NRT_TEST_DATABASE_URL"] = dsn.replace("postgresql://", "postgresql+psycopg://", 1)
        environment["PYTHONDONTWRITEBYTECODE"] = "1"
        environment["AWS_EC2_METADATA_DISABLED"] = "true"
        result = subprocess.run([sys.executable, str(root / "scripts/Check-NrtCostCompatibility.py"),
            "--dispatch-worktree", "C:/Users/rm/.codex/worktrees/ab7e/next_right_thing",
            "--explanations-worktree", "C:/Users/rm/.codex/worktrees/52c2/next_right_thing",
            "--use-disposable-test-database"], cwd=root, env=environment)
        summary["compatibility_exit_code"] = result.returncode
        # All tests should remove their isolated schemas. Check only our fresh DB.
        with psycopg.connect(dsn, connect_timeout=2) as connection:
            schemas = connection.execute("SELECT nspname FROM pg_namespace WHERE nspname NOT LIKE 'pg_%' AND nspname NOT IN ('public','information_schema')").fetchall()
            summary["remaining_test_schemas"] = [row[0] for row in schemas]
        return result.returncode or int(bool(schemas))
    finally:
        if container_id and re.fullmatch(r"[0-9a-f]{64}", container_id):
            print("Removing only the disposable test container", flush=True)
            stopped = subprocess.run(docker + ["stop", "--time", "10", container_id], capture_output=True, text=True)
            if stopped.returncode:
                removed = subprocess.run(docker + ["rm", "--force", container_id], capture_output=True, text=True)
                if removed.returncode:
                    raise RuntimeError("Disposable container cleanup failed")
            remaining = subprocess.check_output(docker + ["ps", "--all", "--quiet", "--filter", "id=" + container_id], text=True).strip()
            summary["cleanup_complete"] = not bool(remaining)
        evidence.write_text(json.dumps(summary, indent=2), encoding="utf-8")
        print("Disposable database evidence:", evidence, flush=True)


if __name__ == "__main__":
    sys.exit(main())
