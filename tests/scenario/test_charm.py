# Copyright 2023 Canonical Ltd.
# See LICENSE file for licensing details.

import dataclasses
import json
import logging
import textwrap
import unittest.mock

import ops
import ops.testing
import pytest

import relations.vault as vault_relation_module

logger = logging.getLogger(__name__)

CONFIG = {
    "log-level": "debug",
    "host": "test-host",
    "namespace": "test-namespace",
    "queue": "test-queue",
    "sentry-dsn": "",
    "sentry-release": "",
    "sentry-environment": "",
    "encryption-key": "",
    "auth-provider": "candid",
    "tls-root-cas": "",
    "candid-url": "test-url",
    "candid-username": "test-username",
    "candid-public-key": "test-public-key",
    "candid-private-key": "test-private-key",
    "oidc-auth-type": "",
    "oidc-project-id": "",
    "oidc-private-key-id": "",
    "oidc-private-key": "",
    "oidc-client-email": "",
    "oidc-client-id": "",
    "oidc-auth-uri": "",
    "oidc-token-uri": "",
    "oidc-auth-cert-url": "",
    "oidc-client-cert-url": "",
}

VAULT_CONFIG = {
    "vault_address": "127.0.0.1:8081",
    "vault_ca_certificate": "abcd",
    "vault_mount": "temporal-worker-k8s",
    "vault_role_id": "111",
    "vault_role_secret_id": "222",
}

DATABASE_CONFIG = {
    "TEMPORAL_DB_HOST": "myhost",
    "TEMPORAL_DB_PORT": "5432",
    "TEMPORAL_DB_USER": "jean-luc",
    "TEMPORAL_DB_PASSWORD": "inner-light",
    "TEMPORAL_DB_TLS": "True",
}

WANT_ENV = {
    "TEMPORAL_AUTH_PROVIDER": "candid",
    "TEMPORAL_CANDID_PRIVATE_KEY": "test-private-key",
    "TEMPORAL_CANDID_PUBLIC_KEY": "test-public-key",
    "TEMPORAL_CANDID_URL": "test-url",
    "TEMPORAL_CANDID_USERNAME": "test-username",
    "TEMPORAL_DB_NAME": "",
    "TEMPORAL_ENCRYPTION_KEY": "",
    "TEMPORAL_HOST": "test-host",
    "TEMPORAL_LOG_LEVEL": "debug",
    "TEMPORAL_NAMESPACE": "test-namespace",
    "TEMPORAL_PROMETHEUS_PORT": 9000,
    "TEMPORAL_OIDC_AUTH_CERT_URL": "",
    "TEMPORAL_OIDC_AUTH_TYPE": "",
    "TEMPORAL_OIDC_AUTH_URI": "",
    "TEMPORAL_OIDC_CLIENT_CERT_URL": "",
    "TEMPORAL_OIDC_CLIENT_EMAIL": "",
    "TEMPORAL_OIDC_CLIENT_ID": "",
    "TEMPORAL_OIDC_PRIVATE_KEY": "",
    "TEMPORAL_OIDC_PRIVATE_KEY_ID": "",
    "TEMPORAL_OIDC_PROJECT_ID": "",
    "TEMPORAL_OIDC_TOKEN_URI": "",
    "TEMPORAL_QUEUE": "test-queue",
    "TEMPORAL_SENTRY_DSN": "",
    "TEMPORAL_SENTRY_ENVIRONMENT": "",
    "TEMPORAL_SENTRY_RELEASE": "",
    "TEMPORAL_SENTRY_SAMPLE_RATE": 1.0,
    "TEMPORAL_SENTRY_REDACT_PARAMS": False,
    "TEMPORAL_TLS_ROOT_CAS": "",
    # The below are kept for backwards-compatibility
    "TWC_AUTH_PROVIDER": "candid",
    "TWC_CANDID_PRIVATE_KEY": "test-private-key",
    "TWC_CANDID_PUBLIC_KEY": "test-public-key",
    "TWC_CANDID_URL": "test-url",
    "TWC_CANDID_USERNAME": "test-username",
    "TWC_DB_NAME": "",
    "TWC_ENCRYPTION_KEY": "",
    "TWC_HOST": "test-host",
    "TWC_LOG_LEVEL": "debug",
    "TWC_NAMESPACE": "test-namespace",
    "TWC_PROMETHEUS_PORT": 9000,
    "TWC_OIDC_AUTH_CERT_URL": "",
    "TWC_OIDC_AUTH_TYPE": "",
    "TWC_OIDC_AUTH_URI": "",
    "TWC_OIDC_CLIENT_CERT_URL": "",
    "TWC_OIDC_CLIENT_EMAIL": "",
    "TWC_OIDC_CLIENT_ID": "",
    "TWC_OIDC_PRIVATE_KEY": "",
    "TWC_OIDC_PRIVATE_KEY_ID": "",
    "TWC_OIDC_PROJECT_ID": "",
    "TWC_OIDC_TOKEN_URI": "",
    "TWC_QUEUE": "test-queue",
    "TWC_SENTRY_DSN": "",
    "TWC_SENTRY_ENVIRONMENT": "",
    "TWC_SENTRY_RELEASE": "",
    "TWC_SENTRY_SAMPLE_RATE": 1.0,
    "TWC_SENTRY_REDACT_PARAMS": False,
    "TWC_TLS_ROOT_CAS": "",
}

WANT_ENV_AUTH = {
    "TEMPORAL_AUTH_PROVIDER": "google",
    "TEMPORAL_ENCRYPTION_KEY": "123",
    "TEMPORAL_OIDC_AUTH_TYPE": "example-auth-type",
    "TEMPORAL_OIDC_PROJECT_ID": "example-project-id",
    "TEMPORAL_OIDC_PRIVATE_KEY_ID": "example-private-key-id",
    "TEMPORAL_OIDC_PRIVATE_KEY": "example-private-key",
    "TEMPORAL_OIDC_CLIENT_EMAIL": "example-client-email",
    "TEMPORAL_OIDC_CLIENT_ID": "example-client-id",
    "TEMPORAL_OIDC_AUTH_URI": "https://example.com/auth",
    "TEMPORAL_OIDC_TOKEN_URI": "https://example.com/token",
    "TEMPORAL_OIDC_AUTH_CERT_URL": "https://example.com/certs",
    "TEMPORAL_OIDC_CLIENT_CERT_URL": "https://example.com/client-certs",
    "TWC_AUTH_PROVIDER": "google",
    "TWC_ENCRYPTION_KEY": "123",
    "TWC_OIDC_AUTH_TYPE": "example-auth-type",
    "TWC_OIDC_PROJECT_ID": "example-project-id",
    "TWC_OIDC_PRIVATE_KEY_ID": "example-private-key-id",
    "TWC_OIDC_PRIVATE_KEY": "example-private-key",
    "TWC_OIDC_CLIENT_EMAIL": "example-client-email",
    "TWC_OIDC_CLIENT_ID": "example-client-id",
    "TWC_OIDC_AUTH_URI": "https://example.com/auth",
    "TWC_OIDC_TOKEN_URI": "https://example.com/token",
    "TWC_OIDC_AUTH_CERT_URL": "https://example.com/certs",
    "TWC_OIDC_CLIENT_CERT_URL": "https://example.com/client-certs",
}


def _build_environment_config(
    secret_id: str,
    variable_name: str = "TEMPORAL_ENCRYPTION_KEY",
    secret_key: str = "encryption-key",
    include_env: bool = False,
    include_vault: bool = False,
    env_value: str = "env-value",
    vault_path: str = "secrets",
    vault_key: str = "token",
) -> str:
    """Build `environment` config YAML (env / juju / vault blocks) for precedence tests.

    Used to avoid duplicating YAML; callers choose variable name and which sections to include.
    """
    env_section = (
        """
        env:
            - name: {variable_name}
              value: {env_value}
        """
        if include_env
        else ""
    )
    vault_section = (
        """
        vault:
            - path: {vault_path}
              name: {variable_name}
              key: {vault_key}
        """
        if include_vault
        else ""
    )
    return textwrap.dedent(
        f"""
        {env_section.format(variable_name=variable_name, env_value=env_value)}
        juju:
            - secret-id: {secret_id}
              name: {variable_name}
              key: {secret_key}
        {vault_section.format(variable_name=variable_name, vault_path=vault_path, vault_key=vault_key)}
        """
    )


def _get_plan_environment(state_out: ops.testing.State) -> dict:
    """Return the Pebble `environment` dict for the temporal-worker service (focused assertions)."""
    return state_out.get_container("temporal-worker").plan.to_dict()["services"]["temporal-worker"]["environment"]


@pytest.fixture
def all_required_relations(peer_relation, vault_relation, database_relation):
    return [
        peer_relation,
        vault_relation,
        database_relation,
    ]


@pytest.fixture
def state(temporal_worker_container, all_required_relations, config, token_secret, vault_nonce_secret, simple_secret):
    return ops.testing.State(
        leader=True,
        config=config,
        containers=[temporal_worker_container],
        relations=all_required_relations,
        secrets=[
            token_secret,
            vault_nonce_secret,
            simple_secret,
        ],
    )


def test_smoke(context, state):
    context.run(context.on.start(), state)


def test_blocked_on_missing_required_config(context, state):
    state = dataclasses.replace(state, config={})
    state_out = context.run(context.on.config_changed(), state)

    assert state_out.unit_status == ops.BlockedStatus("Invalid config: namespace value missing")


def test_image_without_entrypoint(context, state, temporal_worker_container):
    with unittest.mock.patch("ops.Container.exists", return_value=False):
        state_out = context.run(context.on.pebble_ready(temporal_worker_container), state)

    assert state_out.unit_status == ops.BlockedStatus("Please refresh the charm with a valid worker image")


def test_error_replanning_pebble_plan(context, state, temporal_worker_container, pebble_change_error):
    with unittest.mock.patch("ops.Container.replan", side_effect=pebble_change_error):
        state_out = context.run(context.on.pebble_ready(temporal_worker_container), state)
        state_out = context.run(context.on.config_changed(), state_out)

    assert state_out.unit_status == ops.BlockedStatus(
        "Failed to start pebble services - please consult logs for further details"
    )


def test_ready(context, state, temporal_worker_container, namespace, queue):
    state_out = context.run(context.on.pebble_ready(temporal_worker_container), state)
    state_out = context.run(context.on.config_changed(), state_out)

    assert sorted(state_out.get_container("temporal-worker").plan.to_dict()) == sorted(
        {
            "services": {
                "temporal-worker": {
                    "summary": "temporal worker",
                    "command": "/app/scripts/start-worker.sh",
                    "startup": "enabled",
                    "override": "replace",
                    "environment": WANT_ENV,
                },
            },
            "checks": {
                "start-worker-check": {
                    "override": "replace",
                    "threshold": 3,
                    "exec": {"command": "pgrep -f start-worker.sh"},
                }
            },
        }
    )

    assert (
        state_out.get_container("temporal-worker").service_statuses["temporal-worker"]
        == ops.pebble.ServiceStatus.ACTIVE
    )
    assert state_out.unit_status == ops.ActiveStatus(f"worker listening to namespace {namespace!r} on queue {queue!r}")


def test_invalid_juju_secret(
    context, state, temporal_worker_container, config, missing_oidc_auth_type_secret, vault_nonce_secret
):
    state = dataclasses.replace(
        state,
        secrets=[missing_oidc_auth_type_secret, vault_nonce_secret],
        config={
            **config,
            "auth-secret-id": missing_oidc_auth_type_secret.id,
        },
    )

    state_out = context.run(context.on.pebble_ready(temporal_worker_container), state)
    state_out = context.run(context.on.config_changed(), state_out)

    assert state_out.unit_status == ops.BlockedStatus("Invalid config: oidc-auth-type value missing")


def test_auth_juju_secret(
    context, state, temporal_worker_container, config, oidc_auth_secret, vault_nonce_secret, namespace, queue
):
    state = dataclasses.replace(
        state,
        secrets=[oidc_auth_secret, vault_nonce_secret],
        config={
            **config,
            "auth-secret-id": oidc_auth_secret.id,
        },
    )

    state_out = context.run(context.on.pebble_ready(temporal_worker_container), state)
    state_out = context.run(context.on.config_changed(), state_out)

    expected_env = {**WANT_ENV}
    expected_env.update(**WANT_ENV_AUTH)

    assert sorted(state_out.get_container("temporal-worker").plan.to_dict()) == sorted(
        {
            "services": {
                "temporal-worker": {
                    "summary": "temporal worker",
                    "command": "/app/scripts/start-worker.sh",
                    "startup": "enabled",
                    "override": "replace",
                    "environment": expected_env,
                },
            },
            "checks": {
                "start-worker-check": {
                    "override": "replace",
                    "threshold": 3,
                    "exec": {"command": "pgrep -f start-worker.sh"},
                }
            },
        }
    )

    assert (
        state_out.get_container("temporal-worker").service_statuses["temporal-worker"]
        == ops.pebble.ServiceStatus.ACTIVE
    )
    assert state_out.unit_status == ops.ActiveStatus(f"worker listening to namespace {namespace!r} on queue {queue!r}")


def test_vault_relation(context, state, temporal_worker_container):
    state_out = context.run(context.on.pebble_ready(temporal_worker_container), state)
    state_out = context.run(context.on.config_changed(), state_out)

    assert sorted(state_out.get_container("temporal-worker").plan.to_dict()) == sorted(
        {
            "services": {
                "temporal-worker": {
                    "summary": "temporal worker",
                    "command": "/app/scripts/start-worker.sh",
                    "startup": "enabled",
                    "override": "replace",
                    "environment": WANT_ENV,
                },
            },
            "checks": {
                "start-worker-check": {
                    "override": "replace",
                    "threshold": 3,
                    "exec": {"command": "pgrep -f start-worker.sh"},
                }
            },
        }
    )


def test_vault_client_recreates_ca_certificate_from_relation_data(
    context, state, temporal_worker_container, config, role_secret, tmp_path
):
    """Vault client should not depend on persistent Juju storage for its CA certificate."""
    state = dataclasses.replace(state, secrets=[*state.secrets, role_secret])
    state_out = context.run(context.on.pebble_ready(temporal_worker_container), state)
    ca_cert_dir = tmp_path / vault_relation_module.VAULT_CA_CERT_DIR_NAME
    ca_cert_path = ca_cert_dir / vault_relation_module.VAULT_CA_CERT_FILENAME
    environment_config = textwrap.dedent(
        """
        vault:
            - path: secrets
              name: access_token
              key: token
        """
    )
    state_out = dataclasses.replace(state_out, config={**config, "environment": environment_config})

    with unittest.mock.patch("relations.vault.tempfile.gettempdir", return_value=str(tmp_path)), unittest.mock.patch(
        "relations.vault.VaultClient"
    ) as vault_client:
        mock_vault_client = unittest.mock.Mock()
        mock_vault_client.read_secret.return_value = "token_secret"
        vault_client.return_value = mock_vault_client

        state_out = context.run(context.on.config_changed(), state_out)
        state_out = context.run(context.on.config_changed(), state_out)

    assert ca_cert_path.read_text() == "abcd"
    assert oct(ca_cert_dir.stat().st_mode & 0o777) == "0o700"
    assert oct(ca_cert_path.stat().st_mode & 0o777) == "0o600"
    vault_client.assert_called_with(
        address="127.0.0.1:8081",
        role_id="111",
        role_secret_id="222",
        mount_point="temporal-worker-k8s",
        cert_path=str(ca_cert_path),
    )
    assert _get_plan_environment(state_out)["access_token"] == "token_secret"


def test_invalid_environment_config(context, state, temporal_worker_container, config):
    state_out = context.run(context.on.pebble_ready(temporal_worker_container), state)
    state_out = context.run(context.on.config_changed(), state_out)

    invalid_environment_config_env = textwrap.dedent(
        """
        env:
            - hello: world
              wrong: key
    """
    )

    state_out = dataclasses.replace(state_out, config={**config, "environment": invalid_environment_config_env})

    state_out = context.run(context.on.config_changed(), state_out)

    assert state_out.unit_status == ops.BlockedStatus("Invalid environment structure. Check logs")

    invalid_environment_config_juju = textwrap.dedent(
        """
        juju:
            - wrong: key
              key: hello
    """
    )

    state_out = dataclasses.replace(state_out, config={**config, "environment": invalid_environment_config_juju})

    state_out = context.run(context.on.config_changed(), state_out)

    assert state_out.unit_status == ops.BlockedStatus("Invalid environment structure. Check logs")

    invalid_environment_config_vault = textwrap.dedent(
        """
        vault:
            - path: path
              value: wrong
    """
    )

    state_out = dataclasses.replace(state_out, config={**config, "environment": invalid_environment_config_vault})

    state_out = context.run(context.on.config_changed(), state_out)

    assert state_out.unit_status == ops.BlockedStatus("Invalid environment structure. Check logs")


def test_valid_environment_config(context, state, temporal_worker_container, config, simple_secret, token_secret):
    with unittest.mock.patch(
        "ops.jujuversion.JujuVersion.from_environ", return_value=ops.jujuversion.JujuVersion(version="3.6")
    ), unittest.mock.patch(
        "relations.vault.VaultRelation.get_vault_config", return_value=VAULT_CONFIG
    ), unittest.mock.patch(
        "relations.vault.VaultRelation.get_vault_client"
    ) as get_vault_client, unittest.mock.patch(
        "os.makedirs"
    ), unittest.mock.patch(
        "builtins.open", new_callable=unittest.mock.mock_open
    ):
        mock_vault_client = unittest.mock.Mock()
        mock_vault_client.read_secret.return_value = "token_secret"
        get_vault_client.return_value = mock_vault_client

        state_out = context.run(context.on.pebble_ready(temporal_worker_container), state)
        state_out = context.run(context.on.config_changed(), state_out)

        simple_secret_id = simple_secret.id.split(":")[1]
        token_secret_id = token_secret.id.split(":")[1]

        environment_config = textwrap.dedent(
            f"""
            env:
                - name: hello
                  value: world
                - name: test
                  value: variable
                - name: test_nested
                  value:
                    - connection_id: my_connection_id
                      unnesting:
                        tables:
                          table1: [col1, col2]
                          table2: [col3]
                      redaction:
            juju:
                - secret-id: {simple_secret_id}
                  name: sensitive1
                  key: key1
                - secret-id: {simple_secret_id}
                  name: sensitive2
                  key: key2
                - secret-id: {token_secret_id}
            vault:
                - path: secrets
                  name: access_token
                  key: token
        """
        )

        state_out = dataclasses.replace(state_out, config={**config, "environment": environment_config})

        state_out = context.run(context.on.config_changed(), state_out)

        assert sorted(state_out.get_container("temporal-worker").plan.to_dict()) == sorted(
            {
                "services": {
                    "temporal-worker": {
                        "summary": "temporal worker",
                        "command": "/app/scripts/start-worker.sh",
                        "startup": "enabled",
                        "override": "replace",
                        "environment": {
                            **WANT_ENV,
                            # User added secrets through config
                            **{
                                "ACCESS_TOKEN": "token",
                                "CLIENT_SECRET": "secret",
                                "hello": "world",
                                "test": "variable",
                                "sensitive1": "hello",
                                "sensitive2": "world",
                                "access_token": "token_secret",
                                "test_nested": '[{"connection_id": "my_connection_id", "unnesting": {"tables": {"table1": ["col1", "col2"], "table2": ["col3"]}}, "redaction": null}]',
                            },
                        },
                    },
                },
                "checks": {
                    "start-worker-check": {
                        "override": "replace",
                        "threshold": 3,
                        "exec": {"command": "pgrep -f start-worker.sh"},
                    }
                },
            }
        )


@pytest.mark.parametrize(
    "charm_encryption_key, expected_temporal_key, expected_twc_key",
    [
        ("", "secret-encryption-key", ""),
        ("plaintext-config-key", "secret-encryption-key", "plaintext-config-key"),
    ],
    ids=["empty-charm-config", "non-empty-charm-config"],
)
def test_environment_juju_secret_overrides_charm_config(
    context,
    state,
    temporal_worker_container,
    config,
    encryption_key_secret,
    vault_nonce_secret,
    charm_encryption_key,
    expected_temporal_key,
    expected_twc_key,
):
    """Juju secret in `environment` must override charm-derived TEMPORAL_ENCRYPTION_KEY (see #36).

    Charm maps encryption-key to both TWC_* and TEMPORAL_*; juju supplies TEMPORAL_ENCRYPTION_KEY only.
    """
    state = dataclasses.replace(state, secrets=[encryption_key_secret, vault_nonce_secret])
    state_out = context.run(context.on.pebble_ready(temporal_worker_container), state)

    environment_config = _build_environment_config(secret_id=encryption_key_secret.id)

    state_out = dataclasses.replace(
        state_out,
        config={**config, "encryption-key": charm_encryption_key, "environment": environment_config},
    )
    with unittest.mock.patch(
        "ops.jujuversion.JujuVersion.from_environ", return_value=ops.jujuversion.JujuVersion(version="3.6")
    ):
        state_out = context.run(context.on.config_changed(), state_out)

    actual_env = _get_plan_environment(state_out)
    assert actual_env["TEMPORAL_ENCRYPTION_KEY"] == expected_temporal_key
    assert actual_env["TWC_ENCRYPTION_KEY"] == expected_twc_key


def test_environment_precedence_vault_over_juju_over_env(
    context, state, temporal_worker_container, config, encryption_key_secret, vault_nonce_secret
):
    """Within `environment`, merge order is vault over juju over env for the same key.

    Uses a non-reserved variable name so vault env rules do not reject TEMPORAL_/TWC_ prefixes.
    """
    state = dataclasses.replace(state, secrets=[encryption_key_secret, vault_nonce_secret])
    state_out = context.run(context.on.pebble_ready(temporal_worker_container), state)

    environment_config = _build_environment_config(
        secret_id=encryption_key_secret.id,
        variable_name="test_key",
        include_env=True,
        include_vault=True,
    )

    state_out = dataclasses.replace(state_out, config={**config, "environment": environment_config})
    with unittest.mock.patch(
        "ops.jujuversion.JujuVersion.from_environ", return_value=ops.jujuversion.JujuVersion(version="3.6")
    ), unittest.mock.patch(
        "relations.vault.VaultRelation.get_vault_config", return_value=VAULT_CONFIG
    ), unittest.mock.patch(
        "relations.vault.VaultRelation.get_vault_client"
    ) as get_vault_client, unittest.mock.patch(
        "os.makedirs"
    ), unittest.mock.patch(
        "builtins.open", new_callable=unittest.mock.mock_open
    ):
        mock_vault_client = unittest.mock.Mock()
        mock_vault_client.read_secret.return_value = "vault-value"
        get_vault_client.return_value = mock_vault_client
        state_out = context.run(context.on.config_changed(), state_out)

    actual_env = _get_plan_environment(state_out)
    assert actual_env["test_key"] == "vault-value"


def test_auth_secret_overrides_environment_auth_keys(
    context, state, temporal_worker_container, config, encryption_key_secret, oidc_auth_secret, vault_nonce_secret
):
    """auth-secret-id must win over `environment` juju bindings for overlapping auth keys."""
    state = dataclasses.replace(state, secrets=[encryption_key_secret, oidc_auth_secret, vault_nonce_secret])
    state_out = context.run(context.on.pebble_ready(temporal_worker_container), state)

    environment_config = _build_environment_config(secret_id=encryption_key_secret.id)

    state_out = dataclasses.replace(
        state_out,
        config={**config, "auth-secret-id": oidc_auth_secret.id, "environment": environment_config},
    )
    with unittest.mock.patch(
        "ops.jujuversion.JujuVersion.from_environ", return_value=ops.jujuversion.JujuVersion(version="3.6")
    ):
        state_out = context.run(context.on.config_changed(), state_out)

    actual_env = _get_plan_environment(state_out)
    for key, value in WANT_ENV_AUTH.items():
        assert actual_env[key] == value


def test_blocked_by_missing_db_name(context, state, temporal_worker_container, config):
    config_without_db_name = {**config}
    del config_without_db_name["db-name"]

    state = dataclasses.replace(state, config=config_without_db_name)

    state_out = context.run(context.on.pebble_ready(temporal_worker_container), state)
    state_out = context.run(context.on.config_changed(), state_out)

    assert state_out.unit_status == ops.BlockedStatus("Invalid config: db name value missing")


def _make_check_state(state_out, name, threshold):
    """Return (container, check_info, updated_state) with the named check registered.

    See https://github.com/canonical/operator/issues/2565: the consistency checker builds
    all_checks using raw container names but compares against the normalised event name,
    so containers with hyphens always fail. Patching here until the bug is fixed.
    """
    check_info = ops.testing.CheckInfo(
        name=name,
        level=ops.pebble.CheckLevel.UNSET,
        startup=ops.pebble.CheckStartup.UNSET,
        threshold=threshold,
    )
    container = dataclasses.replace(
        state_out.get_container("temporal-worker"),
        check_infos=frozenset([check_info]),
    )
    return container, check_info, dataclasses.replace(state_out, containers={container})


def test_pebble_check_failed(context, state, temporal_worker_container):
    state_out = context.run(context.on.pebble_ready(temporal_worker_container), state)
    state_out = context.run(context.on.config_changed(), state_out)

    container, check_info, state_out = _make_check_state(state_out, "start-worker-check", threshold=3)

    # ops-scenario 7.21.1 bug: consistency checker does not normalise container names
    with unittest.mock.patch("scenario._consistency_checker.check_consistency"):
        state_out = context.run(context.on.pebble_check_failed(container, check_info), state_out)

    assert state_out.unit_status == ops.BlockedStatus(
        "temporal-worker service is not running; check logs for crash details"
    )


def test_pebble_check_recovered(context, state, temporal_worker_container, namespace, queue):
    state_out = context.run(context.on.pebble_ready(temporal_worker_container), state)
    state_out = context.run(context.on.config_changed(), state_out)

    container, check_info, state_out = _make_check_state(state_out, "start-worker-check", threshold=3)

    # ops-scenario 7.21.1 bug: consistency checker does not normalise container names
    with unittest.mock.patch("scenario._consistency_checker.check_consistency"):
        state_out = context.run(context.on.pebble_check_failed(container, check_info), state_out)
    assert state_out.unit_status == ops.BlockedStatus(
        "temporal-worker service is not running; check logs for crash details"
    )

    with unittest.mock.patch("scenario._consistency_checker.check_consistency"):
        state_out = context.run(context.on.pebble_check_recovered(container, check_info), state_out)
    assert state_out.unit_status == ops.ActiveStatus(f"worker listening to namespace {namespace!r} on queue {queue!r}")


def test_eviction_loop_check_detected(context, state, temporal_worker_container):
    state_out = context.run(context.on.pebble_ready(temporal_worker_container), state)
    state_out = context.run(context.on.config_changed(), state_out)

    container, check_info, state_out = _make_check_state(state_out, "eviction-loop-check", threshold=1)

    # ops-scenario 7.21.1 bug: consistency checker does not normalise container names
    with unittest.mock.patch("scenario._consistency_checker.check_consistency"):
        state_out = context.run(context.on.pebble_check_failed(container, check_info), state_out)

    assert state_out.unit_status == ops.BlockedStatus("eviction loop detected - fix workflow code before restarting")


def test_update_status_recovers_after_transient_secret_error(
    context, state, temporal_worker_container, config, encryption_key_secret, vault_nonce_secret, namespace, queue
):
    """A transient failure to read a Juju secret in update-status must not leave the unit Blocked."""
    state = dataclasses.replace(state, secrets=[encryption_key_secret, vault_nonce_secret])
    state_out = context.run(context.on.pebble_ready(temporal_worker_container), state)

    environment_config = _build_environment_config(secret_id=encryption_key_secret.id)
    state_out = dataclasses.replace(state_out, config={**config, "environment": environment_config})
    active_status = ops.ActiveStatus(f"worker listening to namespace {namespace!r} on queue {queue!r}")

    with unittest.mock.patch(
        "ops.jujuversion.JujuVersion.from_environ", return_value=ops.jujuversion.JujuVersion(version="3.6")
    ):
        state_out = context.run(context.on.config_changed(), state_out)
        assert state_out.unit_status == active_status

        with unittest.mock.patch("ops.model.Secret.get_content", side_effect=ops.ModelError("transient error")):
            state_out = context.run(context.on.update_status(), state_out)
        assert state_out.unit_status == ops.BlockedStatus(
            f"Access permission not granted to charm for secret `{encryption_key_secret.id}`"
        )

        # The secret is readable again: nothing else would clear the Blocked status.
        state_out = context.run(context.on.update_status(), state_out)

    assert state_out.unit_status == active_status


def test_restart_action_restores_active_immediately(context, state, temporal_worker_container, namespace, queue):
    state_out = context.run(context.on.pebble_ready(temporal_worker_container), state)
    state_out = context.run(context.on.config_changed(), state_out)

    state_out = context.run(context.on.action("restart"), state_out)

    assert context.action_results == {"result": "worker successfully restarted"}
    assert state_out.unit_status == ops.ActiveStatus(f"worker listening to namespace {namespace!r} on queue {queue!r}")


def test_restart_action_fails_when_pebble_check_is_down(context, state, temporal_worker_container):
    state_out = context.run(context.on.pebble_ready(temporal_worker_container), state)
    state_out = context.run(context.on.config_changed(), state_out)

    check_info = ops.testing.CheckInfo(
        name="start-worker-check",
        level=ops.pebble.CheckLevel.UNSET,
        startup=ops.pebble.CheckStartup.UNSET,
        status=ops.pebble.CheckStatus.DOWN,
        failures=3,
        threshold=3,
    )
    container = dataclasses.replace(state_out.get_container("temporal-worker"), check_infos=frozenset([check_info]))
    state_out = dataclasses.replace(state_out, containers={container})

    with pytest.raises(
        ops.testing.ActionFailed,
        match="temporal-worker service is not running; check logs for crash details",
    ):
        context.run(context.on.action("restart"), state_out)


def test_update_status_restores_active_after_restart_action(
    context, state, temporal_worker_container, namespace, queue
):
    state_out = context.run(context.on.pebble_ready(temporal_worker_container), state)
    state_out = dataclasses.replace(state_out, unit_status=ops.MaintenanceStatus("restarting worker"))

    state_out = context.run(context.on.update_status(), state_out)

    assert state_out.unit_status == ops.ActiveStatus(f"worker listening to namespace {namespace!r} on queue {queue!r}")


@pytest.mark.parametrize("event_name", ["config_changed", "update_status", "rotated_database_credentials"])
def test_reconcile_blocks_while_pebble_check_is_failing(
    context, state, temporal_worker_container, database_relation, event_name
):
    """Reconciliation applies current inputs but does not mask a failing worker check."""
    state_out = context.run(context.on.pebble_ready(temporal_worker_container), state)
    state_out = context.run(context.on.config_changed(), state_out)

    check_info = ops.testing.CheckInfo(
        name="start-worker-check",
        level=ops.pebble.CheckLevel.UNSET,
        startup=ops.pebble.CheckStartup.UNSET,
        status=ops.pebble.CheckStatus.DOWN,
        failures=3,
        threshold=3,
    )
    container = dataclasses.replace(state_out.get_container("temporal-worker"), check_infos=frozenset([check_info]))
    state_out = dataclasses.replace(state_out, containers={container})

    if event_name == "config_changed":
        state_out = context.run(context.on.config_changed(), state_out)
    else:
        if event_name == "rotated_database_credentials":
            rotated = {**database_relation.remote_app_data, "password": "rotated-password"}
            state_out = _with_relation(state_out, state_out.get_relation(database_relation.id), remote_app_data=rotated)
        state_out = context.run(context.on.update_status(), state_out)

    assert state_out.unit_status == ops.BlockedStatus(
        "temporal-worker service is not running; check logs for crash details"
    )
    if event_name == "rotated_database_credentials":
        assert _get_plan_environment(state_out)["TEMPORAL_DB_PASSWORD"] == "rotated-password"


def test_eviction_check_takes_priority_when_multiple_pebble_checks_are_down(context, state, temporal_worker_container):
    state_out = context.run(context.on.pebble_ready(temporal_worker_container), state)
    state_out = context.run(context.on.config_changed(), state_out)

    start_worker_check = ops.testing.CheckInfo(
        name="start-worker-check",
        level=ops.pebble.CheckLevel.UNSET,
        startup=ops.pebble.CheckStartup.UNSET,
        status=ops.pebble.CheckStatus.DOWN,
        failures=3,
        threshold=3,
    )
    eviction_check = ops.testing.CheckInfo(
        name="eviction-loop-check",
        level=ops.pebble.CheckLevel.UNSET,
        startup=ops.pebble.CheckStartup.UNSET,
        status=ops.pebble.CheckStatus.DOWN,
        failures=1,
        threshold=1,
    )
    container = dataclasses.replace(
        state_out.get_container("temporal-worker"),
        check_infos=frozenset([start_worker_check, eviction_check]),
    )
    state_out = dataclasses.replace(state_out, containers={container})

    state_out = context.run(context.on.update_status(), state_out)

    assert state_out.unit_status == ops.BlockedStatus("eviction loop detected - fix workflow code before restarting")


def test_pebble_check_recovered_does_not_mask_another_down_check(context, state, temporal_worker_container):
    state_out = context.run(context.on.pebble_ready(temporal_worker_container), state)
    state_out = context.run(context.on.config_changed(), state_out)

    start_worker_check = ops.testing.CheckInfo(
        name="start-worker-check",
        level=ops.pebble.CheckLevel.UNSET,
        startup=ops.pebble.CheckStartup.UNSET,
        status=ops.pebble.CheckStatus.DOWN,
        failures=3,
        threshold=3,
    )
    eviction_check = ops.testing.CheckInfo(
        name="eviction-loop-check",
        level=ops.pebble.CheckLevel.UNSET,
        startup=ops.pebble.CheckStartup.UNSET,
        status=ops.pebble.CheckStatus.DOWN,
        failures=1,
        threshold=1,
    )
    container = dataclasses.replace(
        state_out.get_container("temporal-worker"),
        check_infos=frozenset([start_worker_check, eviction_check]),
    )
    state_out = dataclasses.replace(state_out, containers={container})

    recovered_check = dataclasses.replace(start_worker_check, status=ops.pebble.CheckStatus.UP, failures=0)
    container = dataclasses.replace(container, check_infos=frozenset([recovered_check, eviction_check]))
    state_out = dataclasses.replace(state_out, containers={container})

    with unittest.mock.patch("scenario._consistency_checker.check_consistency"):
        state_out = context.run(context.on.pebble_check_recovered(container, recovered_check), state_out)

    assert state_out.unit_status == ops.BlockedStatus("eviction loop detected - fix workflow code before restarting")


def test_db_relation(context, state, temporal_worker_container):
    state_out = context.run(context.on.pebble_ready(temporal_worker_container), state)
    state_out = context.run(context.on.config_changed(), state_out)

    assert sorted(state_out.get_container("temporal-worker").plan.to_dict()) == sorted(
        {
            "services": {
                "temporal-worker": {
                    "summary": "temporal worker",
                    "command": "/app/scripts/start-worker.sh",
                    "startup": "enabled",
                    "override": "replace",
                    "environment": {
                        **WANT_ENV,
                        **DATABASE_CONFIG,
                        "TEMPORAL_DB_NAME": "temporal-worker-k8s_db",
                        "TWC_DB_NAME": "temporal-worker-k8s_db",
                    },
                },
            },
            "checks": {
                "start-worker-check": {
                    "override": "replace",
                    "threshold": 3,
                    "exec": {"command": "pgrep -f start-worker.sh"},
                }
            },
        }
    )


@pytest.mark.parametrize("event_name", ["pebble_ready", "config_changed"])
def test_metrics_endpoint_address_refreshed(context, state, temporal_worker_container, event_name):
    """The unit publishes its current IP for Prometheus to scrape after a pod restart or config change."""
    metrics_relation = ops.testing.Relation(
        "metrics-endpoint",
        remote_app_name="prometheus",
        local_unit_data={"prometheus_scrape_unit_address": "10.1.0.1"},
    )
    network = ops.testing.Network(
        "metrics-endpoint",
        bind_addresses=[ops.testing.BindAddress([ops.testing.Address("10.1.0.2")])],
    )
    state = dataclasses.replace(
        state,
        relations=[*state.relations, metrics_relation],
        networks={network},
    )

    if event_name == "pebble_ready":
        event = context.on.pebble_ready(temporal_worker_container)
    else:
        event = context.on.config_changed()
    state_out = context.run(event, state)

    unit_data = state_out.get_relation(metrics_relation.id).local_unit_data
    assert unit_data["prometheus_scrape_unit_address"] == "10.1.0.2"


FRONTEND_HOST = "temporal-k8s.test-model.svc.cluster.local"
CA_BUNDLE = "-----BEGIN CERTIFICATE-----\nMIIB\n-----END CERTIFICATE-----"


def _host_info_state(state, tls, config=None):
    """Return the state with a temporal-host-info relation publishing the frontend.

    Args:
        state: The base state.
        tls: Whether the provider reports that the frontend serves TLS.
        config: Charm config overrides.

    Returns:
        The state with the relation added.
    """
    host_info = ops.testing.Relation(
        "temporal-host-info",
        remote_app_data={"host": FRONTEND_HOST, "port": "7233", "tls": str(tls).lower()},
    )
    return dataclasses.replace(
        state,
        relations=[*state.relations, host_info],
        config={**state.config, **(config or {})},
    )


def test_host_info_plaintext_frontend(context, state, temporal_worker_container):
    """Without frontend TLS the worker uses the published address and needs no CA."""
    state = _host_info_state(state, tls=False)

    state_out = context.run(context.on.pebble_ready(temporal_worker_container), state)

    assert isinstance(state_out.unit_status, ops.ActiveStatus)
    env = _get_plan_environment(state_out)
    assert env["TEMPORAL_HOST"] == f"{FRONTEND_HOST}:7233"
    assert env["TEMPORAL_TLS_ROOT_CAS"] == ""


def test_host_info_tls_frontend_without_ca_blocks(context, state, temporal_worker_container):
    """A TLS frontend without a CA would make the workload dial plaintext, so block."""
    state = _host_info_state(state, tls=True)

    state_out = context.run(context.on.pebble_ready(temporal_worker_container), state)

    assert state_out.unit_status == ops.BlockedStatus("Temporal frontend uses TLS: set tls-root-cas to its CA")
    assert not state_out.get_container("temporal-worker").plan.services


def test_host_info_tls_frontend_with_ca(context, state, temporal_worker_container):
    """With tls-root-cas set the workload gets the CA, which makes it dial TLS."""
    state = _host_info_state(state, tls=True, config={"tls-root-cas": CA_BUNDLE})

    state_out = context.run(context.on.pebble_ready(temporal_worker_container), state)

    assert isinstance(state_out.unit_status, ops.ActiveStatus)
    env = _get_plan_environment(state_out)
    assert env["TEMPORAL_HOST"] == f"{FRONTEND_HOST}:7233"
    assert env["TEMPORAL_TLS_ROOT_CAS"] == CA_BUNDLE
    assert env["TWC_TLS_ROOT_CAS"] == CA_BUNDLE


def test_host_info_tls_frontend_with_ca_from_environment(context, state, temporal_worker_container):
    """The CA can also come from the `environment` config, which overrides tls-root-cas."""
    # Escape the newlines so the bundle fits in a double-quoted YAML string.
    escaped_ca_bundle = CA_BUNDLE.replace("\n", "\\n")
    environment = textwrap.dedent(
        f"""
        env:
          - name: TEMPORAL_TLS_ROOT_CAS
            value: "{escaped_ca_bundle}"
        """
    )
    state = _host_info_state(state, tls=True, config={"environment": environment})

    state_out = context.run(context.on.pebble_ready(temporal_worker_container), state)

    assert isinstance(state_out.unit_status, ops.ActiveStatus)
    assert _get_plan_environment(state_out)["TEMPORAL_TLS_ROOT_CAS"] == CA_BUNDLE


def test_host_info_plaintext_frontend_with_ca_warns(context, state, temporal_worker_container, caplog):
    """A CA against a plaintext frontend makes the workload dial TLS: warn, but don't block."""
    state = _host_info_state(state, tls=False, config={"tls-root-cas": CA_BUNDLE})

    with caplog.at_level(logging.WARNING):
        state_out = context.run(context.on.pebble_ready(temporal_worker_container), state)

    assert isinstance(state_out.unit_status, ops.ActiveStatus)
    assert "the Temporal frontend does not serve TLS" in caplog.text


def test_deprecated_host_ignores_tls_check(context, state, temporal_worker_container):
    """Without temporal-host-info there is no TLS signal, so tls-root-cas is left to the operator."""
    state_out = context.run(context.on.pebble_ready(temporal_worker_container), state)

    assert isinstance(state_out.unit_status, ops.ActiveStatus)
    assert _get_plan_environment(state_out)["TEMPORAL_HOST"] == "test-host"


@pytest.mark.parametrize("leader", [True, False])
def test_waiting_for_database_credentials(context, state, temporal_worker_container, leader):
    incomplete_database_relation = ops.testing.Relation("database", remote_app_data={"endpoints": "myhost:5432"})
    relations = [relation for relation in state.relations if relation.endpoint != "database"]
    state = dataclasses.replace(state, leader=leader, relations=[*relations, incomplete_database_relation])
    state_out = context.run(context.on.pebble_ready(temporal_worker_container), state)

    assert state_out.unit_status == ops.WaitingStatus("waiting for database credentials")
    assert not state_out.get_container("temporal-worker").plan.services


def test_non_leader_applies_db_credentials_on_peer_relation_changed(
    context, state, temporal_worker_container, peer_relation
):
    state = dataclasses.replace(state, leader=False)
    state_out = context.run(context.on.relation_changed(peer_relation), state)

    environment = state_out.get_container("temporal-worker").plan.to_dict()["services"]["temporal-worker"][
        "environment"
    ]
    assert {k: environment[k] for k in DATABASE_CONFIG} == DATABASE_CONFIG
    assert isinstance(state_out.unit_status, ops.ActiveStatus)


def test_leader_ignores_peer_relation_changed(context, state, peer_relation):
    state_out = context.run(context.on.relation_changed(peer_relation), state)

    assert not state_out.get_container("temporal-worker").plan.services


ACTIVE_STATUS_MESSAGE = "worker listening to namespace 'test-namespace' on queue 'test-queue'"
LEGACY_DATABASE_CONNECTION = {
    "host": "myhost",
    "port": "5432",
    "password": "inner-light",
    "user": "jean-luc",
    "tls": "True",
}


def _with_relation(state, relation, **changes):
    """Return the state with the relation replaced by a copy of it with the changes applied."""
    updated = dataclasses.replace(relation, **changes)
    return dataclasses.replace(state, relations=[updated if r.id == relation.id else r for r in state.relations])


def _with_container(state, container, **changes):
    """Return the state with the container replaced by a copy of it with the changes applied."""
    return dataclasses.replace(state, containers={dataclasses.replace(container, **changes)})


@pytest.fixture
def user_secret():
    return ops.testing.Secret(tracked_content={"key": "value"})


@pytest.fixture
def replan_spy():
    original = ops.Container.replan
    with unittest.mock.patch("ops.Container.replan", autospec=True, side_effect=original) as spy:
        yield spy


def test_reconcile_does_not_replan_when_nothing_changed(
    context, state, temporal_worker_container, replan_spy, user_secret
):
    state = dataclasses.replace(state, secrets=[*state.secrets, user_secret])
    state_out = context.run(context.on.pebble_ready(temporal_worker_container), state)
    plan = state_out.get_container("temporal-worker").plan.to_dict()
    assert replan_spy.call_count == 1

    for event in (
        context.on.config_changed(),
        context.on.update_status(),
        context.on.secret_changed(user_secret),
        context.on.upgrade_charm(),
    ):
        state_out = context.run(event, state_out)
        assert state_out.unit_status == ops.ActiveStatus(ACTIVE_STATUS_MESSAGE)

    assert replan_spy.call_count == 1
    assert state_out.get_container("temporal-worker").plan.to_dict() == plan


def test_reconcile_replans_when_the_plan_changes(context, state, temporal_worker_container, replan_spy, config):
    state_out = context.run(context.on.pebble_ready(temporal_worker_container), state)

    state_out = dataclasses.replace(state_out, config={**config, "queue": "another-queue"})
    state_out = context.run(context.on.config_changed(), state_out)

    assert replan_spy.call_count == 2
    assert _get_plan_environment(state_out)["TEMPORAL_QUEUE"] == "another-queue"
    assert state_out.unit_status == ops.ActiveStatus(
        "worker listening to namespace 'test-namespace' on queue 'another-queue'"
    )


def test_reconcile_replans_when_the_service_is_not_running(context, state, temporal_worker_container, replan_spy):
    state_out = context.run(context.on.pebble_ready(temporal_worker_container), state)
    container = state_out.get_container("temporal-worker")
    state_out = _with_container(
        state_out, container, service_statuses={"temporal-worker": ops.pebble.ServiceStatus.INACTIVE}
    )

    state_out = context.run(context.on.config_changed(), state_out)

    assert replan_spy.call_count == 2
    assert (
        state_out.get_container("temporal-worker").service_statuses["temporal-worker"]
        == ops.pebble.ServiceStatus.ACTIVE
    )


@pytest.mark.parametrize(
    "event_name",
    ["pebble_ready", "config_changed", "update_status", "secret_changed", "upgrade_charm", "database_changed"],
)
def test_events_are_not_deferred_when_pebble_is_not_reachable(
    context, state, temporal_worker_container, user_secret, database_relation, event_name
):
    """The next event reconciles from the source of truth: nothing is deferred."""
    events = {
        "pebble_ready": context.on.pebble_ready(temporal_worker_container),
        "config_changed": context.on.config_changed(),
        "update_status": context.on.update_status(),
        "secret_changed": context.on.secret_changed(user_secret),
        "upgrade_charm": context.on.upgrade_charm(),
        "database_changed": context.on.relation_changed(database_relation),
    }
    state = dataclasses.replace(state, secrets=[*state.secrets, user_secret])
    state = _with_container(state, temporal_worker_container, can_connect=False)

    state_out = context.run(events[event_name], state)

    assert state_out.deferred == []
    assert state_out.unit_status == ops.WaitingStatus("waiting for pebble api")


@pytest.mark.parametrize("event_name", ["pebble_ready", "database_changed"])
def test_events_are_ignored_without_peer_relation(
    context, state, temporal_worker_container, database_relation, event_name
):
    events = {
        "pebble_ready": context.on.pebble_ready(temporal_worker_container),
        "database_changed": context.on.relation_changed(database_relation),
    }
    state = dataclasses.replace(
        state,
        relations=[relation for relation in state.relations if relation.endpoint != "peer"],
        unit_status=ops.MaintenanceStatus("previous status"),
    )

    state_out = context.run(events[event_name], state)

    assert state_out.deferred == []
    assert state_out.unit_status == ops.MaintenanceStatus("previous status")
    assert not state_out.get_container("temporal-worker").plan.services


def test_update_status_blocks_without_peer_relation(context, state):
    state = dataclasses.replace(
        state, relations=[relation for relation in state.relations if relation.endpoint != "peer"]
    )

    state_out = context.run(context.on.update_status(), state)

    assert state_out.deferred == []
    assert state_out.unit_status == ops.BlockedStatus("peer relation not ready")


def test_install_creates_the_vault_nonce_secret_and_keeps_the_status(context, state):
    state = dataclasses.replace(state, secrets=[], unit_status=ops.MaintenanceStatus("previous status"))

    state_out = context.run(context.on.install(), state)

    assert [secret.label for secret in state_out.secrets] == ["nonce"]
    assert state_out.unit_status == ops.MaintenanceStatus("previous status")
    assert not state_out.get_container("temporal-worker").plan.services


@pytest.mark.parametrize("leader", [True, False])
def test_database_credentials_are_read_from_the_database_relation(
    context, state, temporal_worker_container, database_relation, peer_relation, leader
):
    """Every unit reads the credentials from the relation, whatever the peer relation holds."""
    state = dataclasses.replace(state, leader=leader)

    state_out = context.run(context.on.relation_changed(database_relation), state)

    assert {k: _get_plan_environment(state_out)[k] for k in DATABASE_CONFIG} == DATABASE_CONFIG
    assert state_out.unit_status == ops.ActiveStatus(ACTIVE_STATUS_MESSAGE)
    assert set(state_out.get_relation(peer_relation.id).local_app_data) <= {"database_connection"}


def test_stale_peer_database_connection_is_ignored(context, state, temporal_worker_container, peer_relation):
    stale = {**LEGACY_DATABASE_CONNECTION, "host": "stale-host", "password": "stale-password"}
    state = _with_relation(state, peer_relation, local_app_data={"database_connection": json.dumps(stale)})

    state_out = context.run(context.on.pebble_ready(temporal_worker_container), state)

    assert {k: _get_plan_environment(state_out)[k] for k in DATABASE_CONFIG} == DATABASE_CONFIG


def test_leader_keeps_the_legacy_database_connection_up_to_date(context, state, database_relation, peer_relation):
    """The previous revisions read the connection from the peer relation during a rolling upgrade."""
    state_out = context.run(context.on.relation_changed(database_relation), state)

    peer_data = state_out.get_relation(peer_relation.id).local_app_data
    assert json.loads(peer_data["database_connection"]) == LEGACY_DATABASE_CONNECTION
    assert list(json.loads(peer_data["database_connection"])) == list(LEGACY_DATABASE_CONNECTION)


def test_non_leader_does_not_write_the_legacy_database_connection(context, state, database_relation, peer_relation):
    state = dataclasses.replace(state, leader=False)

    state_out = context.run(context.on.relation_changed(database_relation), state)

    assert state_out.get_relation(peer_relation.id).local_app_data == {}


def test_legacy_database_connection_is_kept_while_the_relation_has_no_credentials(
    context, state, temporal_worker_container, database_relation, peer_relation
):
    legacy = {"database_connection": json.dumps(LEGACY_DATABASE_CONNECTION)}
    state = _with_relation(state, peer_relation, local_app_data=legacy)
    state = _with_relation(state, database_relation, remote_app_data={"endpoints": "myhost:5432"})

    state_out = context.run(context.on.relation_changed(state.get_relation(database_relation.id)), state)

    assert state_out.get_relation(peer_relation.id).local_app_data == legacy
    assert state_out.unit_status == ops.WaitingStatus("waiting for database credentials")


def test_database_relation_broken(context, state, temporal_worker_container, database_relation, peer_relation):
    state_out = context.run(context.on.relation_changed(database_relation), state)
    assert "TEMPORAL_DB_HOST" in _get_plan_environment(state_out)

    state_out = context.run(context.on.relation_broken(state_out.get_relation(database_relation.id)), state_out)

    assert not set(DATABASE_CONFIG) & set(_get_plan_environment(state_out))
    assert state_out.unit_status == ops.ActiveStatus(ACTIVE_STATUS_MESSAGE)
    assert state_out.get_relation(peer_relation.id).local_app_data == {"database_connection": "null"}


@pytest.mark.parametrize("leader", [True, False])
@pytest.mark.parametrize(
    "relation_changes, expected_database_environment",
    [
        (
            {"username": "rotated-user"},
            {
                **DATABASE_CONFIG,
                "TEMPORAL_DB_USER": "rotated-user",
            },
        ),
        (
            {"password": "rotated-password"},
            {
                **DATABASE_CONFIG,
                "TEMPORAL_DB_PASSWORD": "rotated-password",
            },
        ),
        (
            {"endpoints": "rotated-host:5432,anotherhost:2345"},
            {
                **DATABASE_CONFIG,
                "TEMPORAL_DB_HOST": "rotated-host",
            },
        ),
        (
            {"endpoints": "myhost:6543,anotherhost:2345"},
            {
                **DATABASE_CONFIG,
                "TEMPORAL_DB_PORT": "6543",
            },
        ),
        (
            {"tls": "False"},
            {
                **DATABASE_CONFIG,
                "TEMPORAL_DB_TLS": "False",
            },
        ),
    ],
    ids=["username", "password", "host", "port", "tls"],
)
def test_update_status_applies_rotated_database_credentials(
    context,
    state,
    temporal_worker_container,
    database_relation,
    leader,
    replan_spy,
    relation_changes,
    expected_database_environment,
):
    state = dataclasses.replace(state, leader=leader)
    state_out = context.run(context.on.pebble_ready(temporal_worker_container), state)
    assert state_out.unit_status == ops.ActiveStatus(ACTIVE_STATUS_MESSAGE)
    assert replan_spy.call_count == 1

    rotated = {**database_relation.remote_app_data, **relation_changes}
    state_out = _with_relation(state_out, state_out.get_relation(database_relation.id), remote_app_data=rotated)
    state_out = context.run(context.on.update_status(), state_out)

    expected_environment = {
        **WANT_ENV,
        **expected_database_environment,
        "TEMPORAL_DB_NAME": "temporal-worker-k8s_db",
        "TWC_DB_NAME": "temporal-worker-k8s_db",
    }
    assert _get_plan_environment(state_out) == expected_environment
    assert replan_spy.call_count == 2
    assert state_out.unit_status == ops.ActiveStatus(ACTIVE_STATUS_MESSAGE)

    state_out = context.run(context.on.update_status(), state_out)

    assert _get_plan_environment(state_out) == expected_environment
    assert replan_spy.call_count == 2
    assert state_out.unit_status == ops.ActiveStatus(ACTIVE_STATUS_MESSAGE)


def test_update_status_removes_database_environment_when_relation_is_gone(
    context, state, temporal_worker_container, replan_spy
):
    state_out = context.run(context.on.pebble_ready(temporal_worker_container), state)
    assert set(DATABASE_CONFIG) <= set(_get_plan_environment(state_out))
    assert replan_spy.call_count == 1

    state_out = dataclasses.replace(
        state_out,
        relations=[relation for relation in state_out.relations if relation.endpoint != "database"],
    )
    state_out = context.run(context.on.update_status(), state_out)

    assert not set(DATABASE_CONFIG) & set(_get_plan_environment(state_out))
    assert state_out.unit_status == ops.ActiveStatus(ACTIVE_STATUS_MESSAGE)
    assert replan_spy.call_count == 2

    state_out = context.run(context.on.update_status(), state_out)

    assert not set(DATABASE_CONFIG) & set(_get_plan_environment(state_out))
    assert replan_spy.call_count == 2
    assert state_out.unit_status == ops.ActiveStatus(ACTIVE_STATUS_MESSAGE)


def test_update_status_keeps_the_active_status_when_the_plan_is_up_to_date(
    context, state, temporal_worker_container, replan_spy
):
    state_out = context.run(context.on.pebble_ready(temporal_worker_container), state)

    state_out = context.run(context.on.update_status(), state_out)

    assert replan_spy.call_count == 1
    assert state_out.unit_status == ops.ActiveStatus(ACTIVE_STATUS_MESSAGE)


def test_vault_relation_joined_requests_credentials_without_changing_the_status(context, state, vault_relation):
    state = dataclasses.replace(state, unit_status=ops.MaintenanceStatus("previous status"))

    state_out = context.run(context.on.relation_joined(vault_relation), state)

    unit_data = state_out.get_relation(vault_relation.id).local_unit_data
    assert unit_data["nonce"] == "test_nonce"
    assert unit_data["egress_subnet"]
    assert state_out.unit_status == ops.MaintenanceStatus("previous status")
    assert not state_out.get_container("temporal-worker").plan.services


def test_config_changed_requests_vault_credentials(context, state, vault_relation):
    state_out = context.run(context.on.config_changed(), state)

    assert state_out.get_relation(vault_relation.id).local_unit_data["nonce"] == "test_nonce"


def test_vault_ready_reconciles(context, state, vault_relation):
    state = _with_relation(state, vault_relation, local_unit_data={"nonce": "test_nonce"})

    state_out = context.run(context.on.relation_changed(state.get_relation(vault_relation.id)), state)

    assert state_out.unit_status == ops.ActiveStatus(ACTIVE_STATUS_MESSAGE)
    assert state_out.get_container("temporal-worker").plan.services


def test_vault_gone_away_reconciles(context, state, vault_relation):
    state_out = context.run(context.on.relation_broken(vault_relation), state)

    assert state_out.unit_status == ops.ActiveStatus(ACTIVE_STATUS_MESSAGE)
    assert state_out.get_container("temporal-worker").plan.services


def test_host_info_relation_changed_reconciles(context, state):
    state = _host_info_state(state, tls=False, config={"host": ""})
    host_info = state.get_relations("temporal-host-info")[0]

    state_out = context.run(context.on.relation_changed(host_info), state)

    assert state_out.unit_status == ops.ActiveStatus(ACTIVE_STATUS_MESSAGE)
    assert _get_plan_environment(state_out)["TEMPORAL_HOST"] == f"{FRONTEND_HOST}:7233"


def test_host_info_relation_changed_withdrawn_data_falls_back_to_host_config(context, state):
    state = _host_info_state(state, tls=False)
    host_info = state.get_relations("temporal-host-info")[0]
    state = context.run(context.on.relation_changed(host_info), state)
    assert _get_plan_environment(state)["TEMPORAL_HOST"] == f"{FRONTEND_HOST}:7233"

    state = _with_relation(state, state.get_relation(host_info.id), remote_app_data={})
    state_out = context.run(context.on.relation_changed(state.get_relation(host_info.id)), state)

    assert state_out.unit_status == ops.ActiveStatus(ACTIVE_STATUS_MESSAGE)
    assert _get_plan_environment(state_out)["TEMPORAL_HOST"] == state.config["host"]


def test_host_info_relation_changed_without_data_or_host_config_blocks(context, state):
    host_info = ops.testing.Relation("temporal-host-info", remote_app_data={})
    state = dataclasses.replace(state, relations=[*state.relations, host_info], config={**state.config, "host": ""})

    state_out = context.run(context.on.relation_changed(host_info), state)

    assert state_out.unit_status == ops.BlockedStatus(
        "temporal-host-info relation not established; set deprecated `host` config as fallback"
    )


def test_host_info_relation_broken_falls_back_to_the_host_config(context, state):
    state = _host_info_state(state, tls=False)
    host_info = state.get_relations("temporal-host-info")[0]
    state_out = context.run(context.on.relation_changed(host_info), state)
    assert _get_plan_environment(state_out)["TEMPORAL_HOST"] == f"{FRONTEND_HOST}:7233"

    state_out = context.run(context.on.relation_broken(host_info), state_out)

    assert state_out.unit_status == ops.ActiveStatus(ACTIVE_STATUS_MESSAGE)
    assert _get_plan_environment(state_out)["TEMPORAL_HOST"] == "test-host"


def test_host_info_relation_broken_without_host_config_blocks(context, state):
    state = _host_info_state(state, tls=False, config={"host": ""})
    host_info = state.get_relations("temporal-host-info")[0]

    state_out = context.run(context.on.relation_broken(host_info), state)

    assert state_out.unit_status == ops.BlockedStatus(
        "temporal-host-info relation not established; set deprecated `host` config as fallback"
    )


def test_upgrade_charm_reconciles(context, state):
    state_out = context.run(context.on.upgrade_charm(), state)

    assert state_out.unit_status == ops.ActiveStatus(ACTIVE_STATUS_MESSAGE)
    assert state_out.get_container("temporal-worker").plan.services
