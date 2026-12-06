"""The packaged stack's files, read statically (no Docker needed): who gets which variable, what is published,
what the image build context leaves out, and how configure.py fills the stack's settings."""
import importlib.util
import re
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
COMPOSE = yaml.safe_load((ROOT / "compose.yaml").read_text(encoding="utf-8"))
SERVICES = COMPOSE["services"]

# Every variable each service may receive. A new one must be added here on purpose.
ALLOWED = {
    "db": {"POSTGRES_DB", "POSTGRES_PASSWORD", "POSTGRES_INITDB_ARGS", "LANG"},
    "migrate": {"QWIKLOG_MIGRATOR_DSN", "QWIKLOG_WRITER_DSN", "QWIKLOG_READER_DSN"},
    "manage": {"QWIKLOG_MIGRATOR_DSN", "QWIKLOG_WRITER_DSN", "QWIKLOG_READER_DSN", "QWIKLOG_DEMO_TOKEN"},
    "web": set(),
    "proxy": {"QWIKLOG_SITE", "QWIKLOG_TLS", "QWIKLOG_HTTP_PORT", "QWIKLOG_HTTPS_PORT"},
    "bot": set(),
}
SECRETISH = re.compile(r"KEY|TOKEN|PASSWORD|DSN|SECRET")


def environment(service):
    env = SERVICES[service].get("environment") or {}
    return set(env) if isinstance(env, dict) else {item.split("=", 1)[0] for item in env}


def test_every_service_gets_only_its_allowed_variables():
    for service, allowed in ALLOWED.items():
        assert environment(service) <= allowed, service
    api = environment("api")
    assert {"QWIKLOG_WRITER_DSN", "QWIKLOG_READER_DSN", "GROQ_API_KEY"} <= api
    assert not api & {"QWIKLOG_MIGRATOR_DSN", "POSTGRES_PASSWORD", "QWIKLOG_DEMO_TOKEN"}
    assert all(name == "GROQ_API_KEY" or name.startswith("QWIKLOG_") for name in api)


def test_the_model_key_reaches_the_api_only_and_the_web_gets_no_secret():
    assert [s for s in SERVICES if "GROQ_API_KEY" in environment(s)] == ["api"]
    assert [s for s in SERVICES if "QWIKLOG_MIGRATOR_DSN" in environment(s)] == ["migrate", "manage"]
    assert not any(SECRETISH.search(name) for name in environment("web"))
    assert not any("DSN" in name or "GROQ" in name for name in environment("db"))


def test_no_service_reads_env_file_or_names_the_native_database():
    assert not [name for name, service in SERVICES.items() if "env_file" in service]
    assert "127.0.0.1:55432" not in (ROOT / "compose.yaml").read_text(encoding="utf-8")
    for service in SERVICES.values():
        for value in (service.get("environment") or {}).values():
            if isinstance(value, str) and value.startswith("postgresql://"):
                assert "@db:5432/qwiklog" in value


def test_only_the_proxy_publishes_and_only_on_the_loopback_by_default():
    published = {name: s["ports"] for name, s in SERVICES.items() if s.get("ports")}
    assert list(published) == ["proxy"]
    for port in published["proxy"]:
        assert port.startswith("${QWIKLOG_BIND_ADDRESS:-127.0.0.1}:")


def test_no_privileged_container_host_network_or_docker_socket():
    for name, service in SERVICES.items():
        assert not service.get("privileged"), name
        assert service.get("network_mode") != "host", name
        for volume in service.get("volumes", []):
            assert "docker.sock" not in str(volume), name


def test_the_long_running_services_are_hardened_and_ready_checked():
    for name in ("api", "web", "proxy", "migrate", "manage"):
        service = SERVICES[name]
        assert "no-new-privileges:true" in service["security_opt"], name
        assert service["cap_drop"] == ["ALL"], name
        assert service.get("read_only") is True, name
    for name in ("db", "api", "web"):
        assert SERVICES[name]["healthcheck"]["test"], name
    assert "/api/ready" in " ".join(SERVICES["api"]["healthcheck"]["test"])
    assert SERVICES["api"]["depends_on"]["migrate"]["condition"] == "service_completed_successfully"


def test_the_database_has_a_utf8_locale_and_images_are_pinned():
    db = SERVICES["db"]
    assert "--locale=en_US.utf8" in db["environment"]["POSTGRES_INITDB_ARGS"]
    assert "alpine" not in db["image"]
    for name in ("db", "proxy"):
        assert re.search(r"@sha256:[0-9a-f]{64}$", SERVICES[name]["image"]), name
    for dockerfile in ("ops/Dockerfile.api", "ops/Dockerfile.web"):
        bases = re.findall(r"^FROM (\S+)", (ROOT / dockerfile).read_text(encoding="utf-8"), re.M)
        assert bases and all(re.search(r"@sha256:[0-9a-f]{64}$", base) for base in bases), dockerfile


def test_the_images_run_as_non_root_users():
    assert "USER 10001:10001" in (ROOT / "ops/Dockerfile.api").read_text(encoding="utf-8")
    assert "USER node" in (ROOT / "ops/Dockerfile.web").read_text(encoding="utf-8")


def test_the_bot_is_a_disabled_placeholder():
    bot = SERVICES["bot"]
    assert bot["profiles"] == ["telegram"]
    assert SERVICES["manage"]["profiles"] == ["tools"]


def test_the_build_context_leaves_out_secrets_and_local_state():
    ignored = {line.strip() for line in (ROOT / ".dockerignore").read_text(encoding="utf-8").splitlines()}
    assert {".env", ".env.*", "**/.env", ".local", ".venv", ".git", "**/node_modules"} <= ignored


def _configure():
    spec = importlib.util.spec_from_file_location("qwiklog_configure", ROOT / "scripts" / "configure.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)  # defines functions only; main() is not run
    return module


def test_configure_takes_the_stack_passwords_from_existing_dsns_and_adds_nothing_twice():
    configure = _configure()
    text = ("POSTGRES_PASSWORD=a\n"
            "QWIKLOG_WRITER_DSN=postgresql://qwiklog_writer:w1@127.0.0.1:55432/qwiklog\n"
            "QWIKLOG_READER_DSN=postgresql://qwiklog_reader:r1@127.0.0.1:55432/qwiklog\n")
    assert configure.missing_stack_values(text) == {"QWIKLOG_WRITER_PASSWORD": "w1", "QWIKLOG_READER_PASSWORD": "r1"}
    full = text + "QWIKLOG_WRITER_PASSWORD=w1\nQWIKLOG_READER_PASSWORD=r1\n"
    assert configure.missing_stack_values(full) == {}
    fresh = configure.new_values()
    assert fresh["QWIKLOG_WRITER_DSN"].split(":")[2].split("@")[0] == fresh["QWIKLOG_WRITER_PASSWORD"]
    assert fresh["QWIKLOG_READER_DSN"].split(":")[2].split("@")[0] == fresh["QWIKLOG_READER_PASSWORD"]
