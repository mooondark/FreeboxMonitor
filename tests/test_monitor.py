from freeboxmonitor.api import monitor
from freeboxmonitor.api.devices import Device

NOW = 1_800_000_000


def device(id_, active=True, link="Box", **extra):
    return Device(id=id_, mac=id_, name=id_, active=active, link=link if active else "", **extra)


def test_first_reading_creates_no_event():
    assert monitor.diff(None, [device("a")], NOW) == []


def test_connections_disconnections_link_changes_and_new_devices():
    old = {d.id: d for d in (device("a"), device("b", active=False), device("c", link="Port 1"))}
    new = [device("a", active=False), device("b"), device("c", link="Box - Wi-Fi 5G"), device("d")]
    events = monitor.diff(old, new, NOW)
    assert [(e.device_id, e.kind) for e in events] == [
        ("a", "Disconnected"), ("b", "Connected"), ("c", "Link changed"), ("d", "New device")]
    assert events[2].detail == "Port 1 → Box - Wi-Fi 5G"


def test_new_and_most_active_devices():
    devices = [device("old", first_seen=NOW - 30 * 86400, rx_rate=10, tx_rate=0, wifi=True),
               device("recent", first_seen=NOW - 86400, rx_rate=500, tx_rate=1, wifi=True),
               device("idle", first_seen=None)]
    assert [d.id for d in monitor.new_devices(devices, NOW)] == ["recent"]
    assert [d.id for d in monitor.top_active(devices)] == ["recent", "old"]


def test_series_are_seen_from_the_device_and_unused_ports_are_dropped():
    points = [{"time": 1, "rx_1": 5, "tx_1": 7, "rx_2": 0, "tx_2": 0, "rx_sfp_lan": 1, "tx_sfp_lan": 2}]
    assert monitor.series("switch", points) == {
        "Port 1 ↓": ([1], [7]), "Port 1 ↑": ([1], [5]), "Port SFP+ ↓": ([1], [2]), "Port SFP+ ↑": ([1], [1])}
    assert list(monitor.series("temp", [{"time": 1, "temp_t1": 55, "fan0_speed": 0}])) == ["temp_t1"]
    assert monitor.series("net", []) == {}


def test_history_request_and_missed_calls():
    class Box:
        def post(self, path, body):
            assert (path, body) == ("rrd/", {"db": "net", "date_start": NOW - 3600, "date_end": NOW})
            return {"data": None}

        def get(self, path):
            return [{"type": "missed", "datetime": NOW}, {"type": "accepted", "datetime": NOW},
                    {"type": "missed", "datetime": NOW - 90000}]
    assert monitor.history(Box(), "net", 3600, NOW) == []
    assert len(monitor.missed_calls(Box(), NOW - 3600)) == 1


def test_missing_fibre_information_is_not_an_error():
    class Box:
        def get(self, path):
            if path == "connection/ftth/":
                raise RuntimeError("no fibre")
            return {"state": "up"}
    assert monitor.internet(Box()) == ({"state": "up"}, {})


def test_generic_box_label_is_not_a_link_change():
    old = {"a": device("a", link="Port 2")}
    assert monitor.diff(old, [device("a", link="Box")], NOW) == []
    assert monitor.diff({"a": device("a", link="Box")}, [device("a", link="Port 2")], NOW) == []


def test_smoothing_averages_neighbours_without_shifting_the_curve():
    assert monitor.smooth([0, 0, 10, 0, 0], 5) == [10 / 3, 2.5, 2, 2.5, 10 / 3]
    assert monitor.smooth([7, 7, 7], 5) == [7, 7, 7] and monitor.smooth([], 5) == []
