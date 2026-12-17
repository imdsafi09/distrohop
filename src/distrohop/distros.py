"""ROS 2 versions this tool knows about, in release order."""

DISTROS = ["humble", "iron", "jazzy", "kilted", "lyrical"]

INFO = {
    "humble": {"released": "2022-05", "eol": "2027-05", "ubuntu": "22.04"},
    "iron": {"released": "2023-05", "eol": "2024-12", "ubuntu": "22.04"},
    "jazzy": {"released": "2024-05", "eol": "2029-05", "ubuntu": "24.04"},
    "kilted": {"released": "2025-05", "eol": "2026-11", "ubuntu": "24.04"},
    "lyrical": {"released": "2026-05", "eol": "2031-05", "ubuntu": "26.04"},
}


def index(name: str) -> int:
    try:
        return DISTROS.index(name.lower())
    except ValueError:
        raise ValueError(f"unknown ROS 2 version {name!r}; known: {', '.join(DISTROS)}") from None


def between(version, start: str, end: str) -> bool:
    """True if `version` is after `start` and no later than `end`."""
    if version is None:
        return False
    return index(start) < index(version) <= index(end)


def at_or_before(version, end: str) -> bool:
    return version is not None and index(version) <= index(end)
