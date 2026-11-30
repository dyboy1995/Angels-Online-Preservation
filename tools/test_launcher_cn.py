"""El START.EXE del cliente CN no debe recibir los offsets del de IGG."""
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'server'))
import cliente_local


def test_guard_rechaza_binarios_que_no_son_igg():
    # Tamano del START.EXE del cliente CN 8.6.5.7 y cualquier otro tamano.
    assert not cliente_local._start_exe_parcheable(b'\x00' * 1401856)
    assert not cliente_local._start_exe_parcheable(b'\x00' * cliente_local.START_EXE_IGG_TAM)


def test_guard_acepta_el_de_igg():
    raw = bytearray(cliente_local.START_EXE_IGG_TAM)
    raw[0x0688C8:0x0688C8 + 28] = b'http://ao.igg.com/patch.php\x00'
    assert cliente_local._start_exe_parcheable(bytes(raw))


def test_parchear_launcher_no_toca_un_cliente_cn(tmp_path, monkeypatch):
    (tmp_path / 'angel.dat').write_bytes(b'MZ')
    (tmp_path / 'data1.pak').write_bytes(b'OD\x05\x06')
    cn = b'\x00' * 1401856
    (tmp_path / 'START.EXE').write_bytes(cn)
    reg = b'[PROFILE]\r\nVersion = 8.6.5.7\r\nUpdateIP = 60.1.2.3\r\n'
    (tmp_path / 'reg.ini').write_bytes(reg)
    monkeypatch.setattr(cliente_local, 'ruta_cliente', lambda: tmp_path)
    cliente_local.parchear_launcher()
    assert (tmp_path / 'START.EXE').read_bytes() == cn
    assert (tmp_path / 'reg.ini').read_bytes() == reg
    assert not (tmp_path / 'START.EXE.bak').exists()
    assert not (tmp_path / 'reg.ini.bak').exists()
