import argparse

import pytest

from ...__main__ import add_arguments


def parse(*argv: str) -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    add_arguments(parser)
    return parser.parse_args(argv)


def test_log_level_defaults_to_warning() -> None:
    assert parse().log_level == "WARNING"


def test_log_level_can_be_set() -> None:
    assert parse("--log-level=DEBUG").log_level == "DEBUG"


def test_log_level_rejects_unknown_level() -> None:
    with pytest.raises(SystemExit):
        parse("--log-level=TRACE")
