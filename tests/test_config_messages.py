"""Mistyped values must give a `ConfigError` naming the setting, never a Python traceback."""

from __future__ import annotations

import copy
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
import yaml

from pypva.config import ConfigError, from_dict, load_config

EXAMPLES = sorted(
    [*Path("examples").glob("*.yaml"), *Path("studies/woodhen/configs").glob("*.yaml")]
)


def _leaves(node: Any, path: tuple[Any, ...] = ()) -> Iterator[tuple[Any, ...]]:
    items = node.items() if isinstance(node, dict) else enumerate(node)
    for key, value in items:
        yield (*path, key)
        if isinstance(value, (dict, list)):
            yield from _leaves(value, (*path, key))


@pytest.mark.parametrize("path", EXAMPLES, ids=lambda p: p.stem)
def test_mistyped_values_never_escape_as_python_errors(path: Path) -> None:
    original = yaml.safe_load(path.read_text(encoding="utf-8"))
    for leaf in _leaves(original):
        for bad in ("lots", None, [], {}, ["lots"], float("nan"), -1.5):
            data = copy.deepcopy(original)
            target = data
            for key in leaf[:-1]:
                target = target[key]
            target[leaf[-1]] = bad
            try:
                from_dict(data)
            except ConfigError as exc:
                assert str(exc)
            except Exception as exc:
                pytest.fail(f"{leaf} = {bad!r} raised {type(exc).__name__}: {exc}")


@pytest.mark.parametrize(
    ("section", "key", "value", "message"),
    [
        (
            "population",
            "carrying_capacity",
            "about 100",
            'model.population.carrying_capacity: expected a number, but got "about 100"',
        ),
        (
            "population",
            "initial_females",
            [9, 2.5, 2, 1, 1, 1, 1],
            "model.population.initial_females[1]: expected a whole number, but got 2.5",
        ),
        (
            "genetics",
            "enabled",
            "no thanks",
            'model.genetics.enabled: expected true or false, but got "no thanks"',
        ),
    ],
)
def test_messages_name_the_setting_and_the_value(
    section: str, key: str, value: object, message: str
) -> None:
    data = yaml.safe_load(
        Path("studies/woodhen/configs/02_pig_control.yaml").read_text(encoding="utf-8")
    )
    data["model"][section][key] = value
    with pytest.raises(ConfigError) as caught:
        from_dict(data)
    assert str(caught.value) == message


def test_broken_yaml_reports_the_line(tmp_path: Path) -> None:
    path = tmp_path / "config.yaml"
    path.write_text("simulation:\n  time_steps: 10\n replicates: [1\n", encoding="utf-8")
    with pytest.raises(ConfigError, match="not valid YAML near line 3"):
        load_config(path)
