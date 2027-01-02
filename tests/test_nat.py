import pytest

from freeboxmonitor.tabs.nat import NatTab
from freeboxmonitor.api import nat
from test_dhcp import Session

RULE = nat.Redirection(None, True, "tcp", 8000, 8010, "192.168.1.20", 80, "", "web; test")


@pytest.mark.parametrize("change", [{"wan_start": 0}, {"wan_end": 70000}, {"wan_end": 7999}, {"lan_port": 0},
                                    {"lan_ip": "nas"}, {"src_ip": "zz"}, {"proto": "icmp"}])
def test_bad_values_are_refused(change):
    assert nat.validate(nat.replace(RULE, **change))


def test_csv_round_trip():
    assert nat.from_csv(nat.to_csv([RULE])) == [RULE]


def test_one_bad_csv_line_rejects_all():
    text = nat.to_csv([RULE, nat.replace(RULE, wan_start=0)])
    with pytest.raises(ValueError, match="3"):
        nat.from_csv(text)
    with pytest.raises(ValueError):
        nat.from_csv("something;else\n")


def test_requests():
    s = Session()
    body = {"enabled": True, "ip_proto": "tcp", "wan_port_start": 8000, "wan_port_end": 8010,
            "lan_ip": "192.168.1.20", "lan_port": 80, "src_ip": "0.0.0.0", "comment": "web; test"}
    nat.save(s, RULE)
    nat.save(s, nat.replace(RULE, id=4))
    nat.set_enabled(s, 4, False)
    nat.delete(s, 4)
    assert s.calls == [("post", "fw/redir/", body), ("put", "fw/redir/4", body),
                       ("put", "fw/redir/4", {"enabled": False}), ("delete", "fw/redir/4")]


def test_exported_file_tells_excel_it_is_utf8(tmp_path, monkeypatch):
    from types import SimpleNamespace

    from PyQt6 import QtWidgets
    path = tmp_path / "r.csv"
    monkeypatch.setattr(QtWidgets.QFileDialog, "getSaveFileName", lambda *a: (str(path), ""))
    NatTab.export_click(SimpleNamespace(rules=[nat.Redirection(1, True, "tcp", 80, 80, "192.168.1.9", 80,
                                                               comment="Caméra")]))
    assert path.read_bytes().startswith(b"\xef\xbb\xbf") and "Caméra" in path.read_text(encoding="utf-8-sig")
