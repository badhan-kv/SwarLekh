import importlib.util
from pathlib import Path

_spec = importlib.util.spec_from_file_location("scan_build", Path(__file__).parent / "tools" / "scan_build.py")
scan_build = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(scan_build)


def test_scan_reports_keys_and_user_name(tmp_path, monkeypatch):
    monkeypatch.setenv("USERNAME", "Some.Builder")
    (tmp_path / "clean.bin").write_bytes(b"nothing to see")
    assert scan_build.scan(tmp_path) == []
    (tmp_path / "key.bin").write_bytes(b"x gsk_" + b"a1" * 20)
    (tmp_path / "path.bin").write_bytes("C:\\Users\\some.builder\\app".encode("utf-16-le"))
    assert [(p.name, what) for p, what in scan_build.scan(tmp_path)] == [
        ("key.bin", "Groq API key"),
        ("path.bin", "user name (UTF-16)"),
    ]
