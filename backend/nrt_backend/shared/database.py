import json
import logging
import os
from collections import OrderedDict
from importlib import import_module
from threading import RLock
from time import monotonic

logger = logging.getLogger(__name__)
CREDENTIAL_TTL_SECONDS = 300
CREDENTIAL_CACHE_MAX_ENTRIES = 8
_credential_cache = OrderedDict()
_credential_lock = RLock()


class DatabaseConfigurationError(RuntimeError):
    """Raised when required database configuration is missing or invalid."""


def _required_env(name):
    value = os.environ.get(name)

    if not value:
        raise DatabaseConfigurationError(f"Missing required environment variable: {name}")

    return value


def database_config():
    return {
        "host": _required_env("DB_HOST"),
        "port": int(_required_env("DB_PORT")),
        "dbname": _required_env("DB_NAME"),
        "secret_arn": _required_env("DB_SECRET_ARN"),
    }


def database_credentials(secret_arn):
    # Serialize cold loads as well as cache mutations to bound concurrent reads.
    with _credential_lock:
        now = monotonic()
        for key, (expires, _) in list(_credential_cache.items()):
            if expires <= now:
                del _credential_cache[key]
        if secret_arn in _credential_cache:
            _credential_cache.move_to_end(secret_arn)
            return dict(_credential_cache[secret_arn][1])
        credentials = _fetch_credentials(secret_arn)
        _credential_cache[secret_arn] = (monotonic() + CREDENTIAL_TTL_SECONDS, credentials)
        while len(_credential_cache) > CREDENTIAL_CACHE_MAX_ENTRIES:
            _credential_cache.popitem(last=False)
        return dict(credentials)


def invalidate_credentials(secret_arn):
    with _credential_lock:
        _credential_cache.pop(secret_arn, None)


def _fetch_credentials(secret_arn):
    boto3 = import_module("boto3")
    botocore_config = import_module("botocore.config")
    client = boto3.client(
        "secretsmanager",
        config=botocore_config.Config(
            connect_timeout=2,
            read_timeout=2,
            retries={"max_attempts": 1},
        ),
    )
    response = client.get_secret_value(SecretId=secret_arn)
    secret = json.loads(response["SecretString"])
    if not all(isinstance(secret.get(key), str) and secret[key] for key in ("username", "password")):
        raise DatabaseConfigurationError("Database secret requires a username and password")

    return {
        "user": secret["username"],
        "password": secret["password"],
    }


_database_config = database_config
_database_credentials = database_credentials


def connect(*, connect_timeout=30, statement_timeout_ms=None, before_connect=None):
    if type(connect_timeout) is not int or connect_timeout <= 0:
        raise ValueError("connect_timeout must be a positive integer")
    options = {}
    if statement_timeout_ms is not None:
        if type(statement_timeout_ms) is not int or statement_timeout_ms <= 0:
            raise ValueError("statement_timeout_ms must be a positive integer")
        options["options"] = f"-c statement_timeout={statement_timeout_ms}"
    config = database_config()
    psycopg = import_module("psycopg")
    for attempt in range(2):
        if before_connect is not None:
            before_connect()
        credentials = database_credentials(config["secret_arn"])
        if before_connect is not None:
            before_connect()
        try:
            return psycopg.connect(
                host=config["host"], port=config["port"], dbname=config["dbname"],
                user=credentials["user"], password=credentials["password"],
                connect_timeout=connect_timeout, **options,
            )
        except Exception as error:
            if not _authentication_failure(error):
                raise
            # Evict even after the second failure; never leave rejected credentials cached.
            invalidate_credentials(config["secret_arn"])
            if attempt:
                raise
            logger.warning("Database authentication rejected; refreshing credentials once")


def _authentication_failure(error):
    if getattr(error, "sqlstate", None) in {"28P01", "28000"}:
        return True
    # libpq startup errors can lack SQLSTATE. Only recognize its password rejection,
    # not timeouts, unavailable hosts, TLS, or arbitrary OperationalError messages.
    return "password authentication failed for user" in str(error)
