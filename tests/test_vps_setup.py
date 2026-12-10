import importlib.util
import os
import subprocess
import sys
import tarfile
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[1]


def module(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "docker" / f"{name}.py")
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


def test_setup_generates_private_credentials_once_and_preserves_them(tmp_path):
    setup = module("setup_vps")
    env = setup.prepare_environment(tmp_path)
    first = env.read_text()
    values = setup.read_environment(env)
    assert len(values["MEDIA2API_INITIAL_ADMIN_PASSWORD"]) >= 32
    assert len(values["MEDIA2API_INITIAL_API_KEY"]) >= 32
    assert values["MEDIA2API_INITIAL_ADMIN_PASSWORD"] != values["MEDIA2API_INITIAL_API_KEY"]
    assert values["MEDIA2API_BIND_ADDRESS"] == "127.0.0.1"
    assert values["MEDIA2API_PORT"] == "8000"
    setup.prepare_environment(tmp_path)
    assert env.read_text() == first
    if os.name != "nt":
        assert env.stat().st_mode & 0o777 == 0o600


def test_setup_rejects_weak_existing_secrets_without_overwriting_them(tmp_path):
    setup = module("setup_vps")
    env = tmp_path / ".env.vps"
    before = "FLOW2API_INITIAL_ADMIN_PASSWORD=admin\nFLOW2API_INITIAL_API_KEY=weak\n"
    env.write_text(before)
    with pytest.raises(ValueError, match=".env.vps"):
        setup.prepare_environment(tmp_path)
    assert env.read_text() == before


@pytest.mark.parametrize("port,bind", [(0, "127.0.0.1"), (65536, "127.0.0.1"), (8000, "$(bad)")])
def test_setup_rejects_invalid_listen_configuration(tmp_path, port, bind):
    setup = module("setup_vps")
    with pytest.raises(ValueError):
        setup.prepare_environment(tmp_path, port=port, bind=bind)
    assert not (tmp_path / ".env.vps").exists()


def test_prepare_only_does_not_start_docker_or_print_secrets(tmp_path):
    result = subprocess.run(
        [sys.executable, str(ROOT / "docker/setup_vps.py"), "--project-dir", str(tmp_path), "--prepare-only"],
        text=True, capture_output=True,
    )
    assert result.returncode == 0, result.stderr
    values = module("setup_vps").read_environment(tmp_path / ".env.vps")
    assert values["MEDIA2API_INITIAL_ADMIN_PASSWORD"] not in result.stdout
    assert values["MEDIA2API_INITIAL_API_KEY"] not in result.stdout


def test_an_env_file_written_before_the_rename_is_accepted_untouched(tmp_path):
    setup = module("setup_vps")
    env = tmp_path / ".env.vps"
    before = "FLOW2API_INITIAL_ADMIN_PASSWORD=old-password-1234567890\nFLOW2API_INITIAL_API_KEY=old-api-key-1234567890\nFLOW2API_PORT=8123\n"
    env.write_text(before)
    setup.prepare_environment(tmp_path)
    assert env.read_text() == before
    assert setup.setting(setup.read_environment(env), "PORT", "8000") == "8123"


class FakeDocker:
    """Records docker calls; `volumes` are the names that exist, `running` the old project's container ids."""

    def __init__(self, volumes, running=(), fail_copy=False):
        self.volumes, self.running, self.fail_copy, self.calls = set(volumes), list(running), fail_copy, []

    def __call__(self, command, check=False, capture_output=True, text=True):
        self.calls.append(command)
        verb = command[1:3]
        if verb == ["volume", "inspect"]:
            return subprocess.CompletedProcess(command, 0 if command[3] in self.volumes else 1, "", "")
        if verb == ["volume", "create"]:
            self.volumes.add(command[-1])
        if verb == ["volume", "rm"]:
            self.volumes.discard(command[-1])
        if command[1] == "run" and self.fail_copy:
            raise subprocess.CalledProcessError(1, command)
        out = "\n".join(self.running) if command[1] == "ps" else ""
        return subprocess.CompletedProcess(command, 0, out, "")


def test_old_volumes_are_copied_once_into_the_new_ones_and_never_removed():
    setup = module("setup_vps")
    old = [item[0] for item in setup.VOLUME_MIGRATIONS]
    docker = FakeDocker(old, running=["abc123"])
    messages = setup.migrate_legacy_volumes("media2api:vps", run=docker)
    assert len(messages) == 3 and "abc123" not in " ".join(messages)
    assert ["docker", "stop", "abc123"] in docker.calls
    copies = [call for call in docker.calls if call[1] == "run"]
    assert len(copies) == 2 and all(f"{item[0]}:/from:ro" in call for item, call in zip(setup.VOLUME_MIGRATIONS, copies))
    assert not any(call[1:3] == ["volume", "rm"] for call in docker.calls)
    assert all(item[1] in docker.volumes for item in setup.VOLUME_MIGRATIONS)
    docker.calls.clear()
    assert setup.migrate_legacy_volumes("media2api:vps", run=docker) == []
    assert not any(call[1] in {"run", "stop"} for call in docker.calls)


def test_nothing_is_copied_over_an_existing_new_volume_or_when_there_is_no_old_one():
    setup = module("setup_vps")
    both = FakeDocker([name for item in setup.VOLUME_MIGRATIONS for name in item[:2]])
    assert setup.migrate_legacy_volumes("media2api:vps", run=both) == []
    fresh = FakeDocker([])
    assert setup.migrate_legacy_volumes("media2api:vps", run=fresh) == []
    assert not any(call[1] in {"run", "stop", "volume"} and call[2:3] != ["inspect"] for call in fresh.calls + both.calls)


def test_a_failed_copy_leaves_no_half_copied_volume_to_be_trusted_later():
    setup = module("setup_vps")
    docker = FakeDocker([item[0] for item in setup.VOLUME_MIGRATIONS], fail_copy=True)
    with pytest.raises(subprocess.CalledProcessError):
        setup.migrate_legacy_volumes("media2api:vps", run=docker)
    assert setup.VOLUME_MIGRATIONS[0][1] not in docker.volumes
    assert setup.VOLUME_MIGRATIONS[0][0] in docker.volumes


def test_deployment_archive_excludes_profiles_credentials_and_runtime_data(tmp_path):
    package = module("package_vps")
    source = tmp_path / "source"
    files = {
        "src/main.py": "app = True",
        "Dockerfile.vps": "FROM python",
        "docker-compose.vps.yml": "services: {}",
        "config/setting_example.toml": "[global]",
        "config/setting.toml": "PRIVATE_PASSWORD",
        ".env.vps": "PRIVATE_PASSWORD",
        "data/flow.db": "PRIVATE_COOKIE",
        "data/managed_browser_profiles/token-1/Cookies": "PRIVATE_COOKIE",
        "browser_data/Profile/Cookies": "PRIVATE_COOKIE",
        ".git/config": "PRIVATE_REMOTE",
        "tmp/result.png": "PRIVATE_OUTPUT",
        "logs.txt": "PRIVATE_LOG",
        "session.db-wal": "PRIVATE_WAL",
    }
    for name, value in files.items():
        path = source / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(value)
    archive = package.create_archive(source, tmp_path / "deploy.tar.gz")
    with tarfile.open(archive) as tar:
        names = set(tar.getnames())
        assert {"src/main.py", "Dockerfile.vps", "docker-compose.vps.yml", "config/setting_example.toml"} <= names
        assert not any(name.startswith(("data/", "tmp/", "browser_data/", ".git/")) for name in names)
        assert ".env.vps" not in names and "config/setting.toml" not in names
        assert "logs.txt" not in names and "session.db-wal" not in names
        assert all(not name.startswith("/") and ".." not in Path(name).parts for name in names)
