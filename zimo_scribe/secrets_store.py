"""API keys live in Windows Credential Manager (via keyring).

If keyring is unavailable (developer machines), a local file is used instead and flagged as not secure.
"""
from __future__ import annotations

from . import log, paths
from .util import read_json, write_json

SERVICE = "ZimoScribe"


def _file():
    return paths.data_dir() / "secrets.json"


def get(name: str) -> str:
    try:
        import keyring
        v = keyring.get_password(SERVICE, name)
        if v:
            return v
    except Exception as e:  # noqa: BLE001
        log.get().info("keyring read failed: %s", e)
    return (read_json(_file(), {}) or {}).get(name, "")


def set(name: str, value: str) -> None:
    value = (value or "").strip()
    try:
        import keyring
        if value:
            keyring.set_password(SERVICE, name, value)
        else:
            try:
                keyring.delete_password(SERVICE, name)
            except Exception:  # noqa: BLE001
                pass
        data = read_json(_file(), {}) or {}
        if name in data:
            data.pop(name)
            write_json(_file(), data)
        return
    except Exception as e:  # noqa: BLE001
        log.get().warning("keyring write failed, using local file: %s", e)
    data = read_json(_file(), {}) or {}
    if value:
        data[name] = value
    else:
        data.pop(name, None)
    write_json(_file(), data)


def has(name: str) -> bool:
    return bool(get(name))
