import os
import json
import shutil
import tempfile
from pathlib import Path

from mempalace.config import MempalaceConfig, _default_config_dir


_ENV_KEYS = (
    "HOME",
    "USERPROFILE",
    "XDG_CONFIG_HOME",
    "MEMPALACE_CONFIG_DIR",
    "MEMPALACE_PALACE_PATH",
    "MEMPAL_PALACE_PATH",
)


def _set_home(home):
    """Set HOME and USERPROFILE so Path.home() resolves consistently cross-platform."""
    os.environ["HOME"] = home
    os.environ["USERPROFILE"] = home


def _save_env():
    return {k: os.environ.get(k) for k in _ENV_KEYS}


def _restore_env(saved):
    for k, v in saved.items():
        if v is None:
            os.environ.pop(k, None)
        else:
            os.environ[k] = v


def test_default_config():
    cfg = MempalaceConfig(config_dir=tempfile.mkdtemp())
    assert "palace" in cfg.palace_path
    assert cfg.collection_name == "mempalace_drawers"


def test_config_from_file():
    tmpdir = tempfile.mkdtemp()
    with open(os.path.join(tmpdir, "config.json"), "w") as f:
        json.dump({"palace_path": "/custom/palace"}, f)
    cfg = MempalaceConfig(config_dir=tmpdir)
    assert cfg.palace_path == "/custom/palace"


def test_env_override():
    saved = _save_env()
    try:
        os.environ["MEMPALACE_PALACE_PATH"] = "/env/palace"
        cfg = MempalaceConfig(config_dir=tempfile.mkdtemp())
        assert cfg.palace_path == "/env/palace"
    finally:
        _restore_env(saved)


def test_init():
    tmpdir = tempfile.mkdtemp()
    cfg = MempalaceConfig(config_dir=tmpdir)
    cfg.init()
    assert os.path.exists(os.path.join(tmpdir, "config.json"))


def test_default_config_dir_uses_xdg_when_set():
    saved = _save_env()
    fake_home = tempfile.mkdtemp()
    xdg = tempfile.mkdtemp()
    try:
        _set_home(fake_home)
        os.environ["XDG_CONFIG_HOME"] = xdg
        os.environ.pop("MEMPALACE_CONFIG_DIR", None)
        assert _default_config_dir() == Path(xdg) / "mempalace"

        cfg = MempalaceConfig()
        assert cfg.palace_path == str(Path(xdg) / "mempalace" / "palace")
    finally:
        _restore_env(saved)
        shutil.rmtree(fake_home, ignore_errors=True)
        shutil.rmtree(xdg, ignore_errors=True)


def test_default_config_dir_falls_back_to_dot_config():
    saved = _save_env()
    fake_home = tempfile.mkdtemp()
    try:
        _set_home(fake_home)
        os.environ.pop("XDG_CONFIG_HOME", None)
        os.environ.pop("MEMPALACE_CONFIG_DIR", None)
        assert _default_config_dir() == Path(fake_home) / ".config" / "mempalace"
    finally:
        _restore_env(saved)
        shutil.rmtree(fake_home, ignore_errors=True)


def test_legacy_mempalace_dir_respected_for_backcompat():
    saved = _save_env()
    fake_home = tempfile.mkdtemp()
    legacy = Path(fake_home) / ".mempalace"
    legacy.mkdir()
    # A marker file is required so that legacy detection distinguishes a real
    # install from an empty directory left behind by some other tool.
    (legacy / "config.json").write_text("{}")
    xdg = tempfile.mkdtemp()
    try:
        _set_home(fake_home)
        # XDG is set but legacy takes precedence — existing installs keep working.
        os.environ["XDG_CONFIG_HOME"] = xdg
        os.environ.pop("MEMPALACE_CONFIG_DIR", None)
        assert _default_config_dir() == legacy

        cfg = MempalaceConfig()
        assert cfg.palace_path == str(legacy / "palace")
    finally:
        _restore_env(saved)
        shutil.rmtree(fake_home, ignore_errors=True)
        shutil.rmtree(xdg, ignore_errors=True)


def test_empty_legacy_dir_does_not_hijack_xdg():
    saved = _save_env()
    fake_home = tempfile.mkdtemp()
    # Empty ~/.mempalace must not be treated as a real install.
    (Path(fake_home) / ".mempalace").mkdir()
    xdg = tempfile.mkdtemp()
    try:
        _set_home(fake_home)
        os.environ["XDG_CONFIG_HOME"] = xdg
        os.environ.pop("MEMPALACE_CONFIG_DIR", None)
        assert _default_config_dir() == Path(xdg) / "mempalace"
    finally:
        _restore_env(saved)
        shutil.rmtree(fake_home, ignore_errors=True)
        shutil.rmtree(xdg, ignore_errors=True)


def test_mempalace_config_dir_env_overrides_everything():
    saved = _save_env()
    fake_home = tempfile.mkdtemp()
    # Create a legacy dir with a marker that would otherwise win.
    legacy = Path(fake_home) / ".mempalace"
    legacy.mkdir()
    (legacy / "config.json").write_text("{}")
    xdg = tempfile.mkdtemp()
    override = tempfile.mkdtemp()
    try:
        _set_home(fake_home)
        os.environ["XDG_CONFIG_HOME"] = xdg
        os.environ["MEMPALACE_CONFIG_DIR"] = override
        assert _default_config_dir() == Path(override)

        cfg = MempalaceConfig()
        assert cfg.palace_path == str(Path(override) / "palace")
    finally:
        _restore_env(saved)
        shutil.rmtree(fake_home, ignore_errors=True)
        shutil.rmtree(xdg, ignore_errors=True)
        shutil.rmtree(override, ignore_errors=True)


def test_empty_xdg_config_home_falls_back_to_dot_config():
    saved = _save_env()
    fake_home = tempfile.mkdtemp()
    try:
        _set_home(fake_home)
        os.environ["XDG_CONFIG_HOME"] = ""
        os.environ.pop("MEMPALACE_CONFIG_DIR", None)
        assert _default_config_dir() == Path(fake_home) / ".config" / "mempalace"

        os.environ["XDG_CONFIG_HOME"] = "   "
        assert _default_config_dir() == Path(fake_home) / ".config" / "mempalace"
    finally:
        _restore_env(saved)
        shutil.rmtree(fake_home, ignore_errors=True)


def test_relative_xdg_config_home_is_ignored():
    # Per XDG spec, relative paths in XDG_CONFIG_HOME are invalid.
    saved = _save_env()
    fake_home = tempfile.mkdtemp()
    try:
        _set_home(fake_home)
        os.environ["XDG_CONFIG_HOME"] = "relative/path"
        os.environ.pop("MEMPALACE_CONFIG_DIR", None)
        assert _default_config_dir() == Path(fake_home) / ".config" / "mempalace"
    finally:
        _restore_env(saved)
        shutil.rmtree(fake_home, ignore_errors=True)


def test_init_writes_xdg_aware_palace_path():
    tmpdir = tempfile.mkdtemp()
    try:
        cfg = MempalaceConfig(config_dir=tmpdir)
        cfg.init()
        with open(Path(tmpdir) / "config.json") as f:
            written = json.load(f)
        assert written["palace_path"] == str(Path(tmpdir) / "palace")
    finally:
        shutil.rmtree(tmpdir, ignore_errors=True)
