"""Render model-facing YAML in a stable, readable shape."""

from __future__ import annotations

from typing import Any

import yaml


class _Dumper(yaml.SafeDumper):
    def represent_sequence(self, tag, sequence, flow_style=None):
        # Short scalar lists (e.g. tags) read better inline; lists of
        # mappings (jobs, blockers, rows) stay in block style.
        if sequence and all(not isinstance(value, (dict, list)) for value in sequence):
            flow_style = True
        return super().represent_sequence(tag, sequence, flow_style)


def _represent_str(dumper: yaml.SafeDumper, data: str):
    style = ">" if "\n" in data else None
    return dumper.represent_scalar("tag:yaml.org,2002:str", data, style=style)


_Dumper.add_representer(str, _represent_str)


def render(data: Any) -> str:
    return yaml.dump(
        data,
        Dumper=_Dumper,
        sort_keys=False,
        default_flow_style=False,
        allow_unicode=True,
        width=100,
    )
