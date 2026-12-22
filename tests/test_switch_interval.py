"""The interpreter's switch interval (`threads.quick_switch`): short from the start of every command, a shorter one
already set kept, and what a thread waits for the interpreter beside a busy one."""
from __future__ import annotations

import sys

import pytest

from taslation import cli, threads


@pytest.fixture(autouse=True)
def as_it_was():
    before = sys.getswitchinterval()
    yield
    sys.setswitchinterval(before)


def test_the_interval_is_shortened_and_a_shorter_one_stays():
    sys.setswitchinterval(0.005)
    threads.quick_switch()
    assert sys.getswitchinterval() == pytest.approx(threads.SWITCH_INTERVAL_S)
    sys.setswitchinterval(0.0001)
    threads.quick_switch()
    assert sys.getswitchinterval() == pytest.approx(0.0001)


def test_every_command_starts_with_it(monkeypatch):
    seen = []

    def stop(_args):
        seen.append(sys.getswitchinterval())
        raise cli.ConfigError("far enough")

    monkeypatch.setattr(cli, "load_settings", stop)
    sys.setswitchinterval(0.005)
    assert cli.main(["doctor"]) == 2
    assert seen == [pytest.approx(threads.SWITCH_INTERVAL_S)]
