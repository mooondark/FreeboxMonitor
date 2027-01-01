import pytest

from freeboxmonitor.app.names import NameTable

MAC = "AA:BB:CC:00:00:01"


def test_names_are_saved_in_liveboxmonitor_format(tmp_path):
    path = tmp_path / "sub" / "MacAddrTable.txt"
    table = NameTable(str(path))
    table.set(MAC, "Nas")
    assert NameTable(str(path)).get(MAC) == "Nas"
    table.set(MAC, None)
    assert NameTable(str(path)).get(MAC) is None


def test_corrupted_file_is_reported_and_never_overwritten(tmp_path):
    path = tmp_path / "MacAddrTable.txt"
    path.write_text("{broken")
    table = NameTable(str(path))
    assert table.error
    with pytest.raises(OSError):
        table.set(MAC, "Nas")
    assert path.read_text() == "{broken"
