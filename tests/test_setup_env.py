from pathlib import Path

from scripts.setup_env import GENERATED, update_env


def read(path: Path) -> dict[str, str]:
    lines = path.read_text().splitlines()
    return dict(line.split("=", 1) for line in lines if "=" in line and line[0] != "#")


def test_creates_env_with_distinct_tokens(tmp_path: Path) -> None:
    env = tmp_path / ".env"
    update_env(env, Path(".env.example"))
    values = read(env)
    assert values.keys() == read(Path(".env.example")).keys()
    tokens = [values[name] for name in GENERATED]
    assert all(len(token) == 64 for token in tokens)
    assert len(set(tokens)) == len(tokens)
    assert env.stat().st_mode & 0o077 == 0


def test_keeps_what_is_set_and_settles(tmp_path: Path) -> None:
    env = tmp_path / ".env"
    env.write_text("PORT=9000\nADMIN_TOKEN=mine")
    update_env(env, Path(".env.example"))
    assert read(env)["PORT"] == "9000"
    assert read(env)["ADMIN_TOKEN"] == "mine"
    assert update_env(env, Path(".env.example")) == []
