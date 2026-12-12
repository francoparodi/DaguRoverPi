import itertools

import pytest

from dagurover.gps import GpsTracker, parse_fix, simulated_sentences

GGA = "$GPGGA,123519,4807.038,N,01131.000,E,1,08,0.9,545.4,M,46.9,M,,*47"
NO_FIX = "$GPGGA,123520,,,,,0,00,,,M,,M,,*61"


def test_parse_valid_sentence():
    fix = parse_fix(GGA)
    assert fix.latitude == pytest.approx(48.1173)
    assert fix.longitude == pytest.approx(11.516667)
    assert fix.altitude == pytest.approx(545.4)
    assert fix.satellites == 8
    assert fix.has_position
    assert fix.to_dict()["timestamp"].startswith("12:35:19")


def test_parse_sentence_without_fix():
    fix = parse_fix(NO_FIX)
    assert fix is not None
    assert not fix.has_position


@pytest.mark.parametrize(
    "line",
    [
        "",
        "garbage",
        "$GPRMC,123519,A,4807.038,N,01131.000,E,022.4,084.4,230394,003.1,W*6A",
        GGA[:-2] + "00",
    ],
)
def test_parse_ignores_other_lines(line):
    assert parse_fix(line) is None


def test_simulated_sentences_are_valid():
    sentences = simulated_sentences(seed=1)
    fixes = [parse_fix(next(sentences)) for _ in range(5)]
    assert all(fix is not None and fix.has_position for fix in fixes)
    assert fixes[0].latitude == pytest.approx(45.6037, abs=0.001)


def test_tracker_keeps_latest_fix_and_notifies_positions():
    received = []
    tracker = GpsTracker(lambda: "", received.append)
    tracker.process(GGA)
    tracker.process(NO_FIX)
    tracker.process("garbage")
    assert not tracker.latest.has_position
    assert len(received) == 1


def test_tracker_survives_failing_handler():
    def boom(_fix):
        raise RuntimeError("database down")

    tracker = GpsTracker(lambda: "", boom)
    assert tracker.process(GGA) is not None


def test_tracker_thread_reads_until_source_ends():
    lines = iter([GGA, "", NO_FIX, None])
    tracker = GpsTracker(lambda: next(lines))
    tracker.start()
    tracker._thread.join(timeout=2)
    tracker.stop()
    assert tracker.latest is not None
    assert not tracker.latest.has_position


def test_tracker_stop_interrupts_endless_source():
    tracker = GpsTracker(itertools.repeat(GGA).__next__)
    tracker.start()
    tracker.stop()
    assert tracker._thread is None
