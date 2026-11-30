from __future__ import annotations

import pathlib
import sys
import xml.etree.ElementTree as ET

import pytest


RAIZ = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "tools"))

import autocombat_cliente as ac


@pytest.fixture
def client(tmp_path):
    original = b'<?xml version="1.0"?>\r\n<root>\r\n\t<script file="script\\global.l"/>\r\n</root>\r\n'
    (tmp_path / "setting").mkdir()
    (tmp_path / ac.GLOBALWND_REL).write_bytes(original)
    return tmp_path, original


def test_globalwnd_idempotente():
    original = b'<?xml version="1.0"?>\r\n<root>\r\n</root>\r\n'
    patched = ac.parchear_globalwnd(original)
    assert ac.parchear_globalwnd(patched) == patched
    assert patched.count(b"autocombat.l") == 1
    assert ac.quitar_globalwnd(patched) == original
    ET.fromstring(patched)


def test_instalar_reinstalar_y_restaurar(client):
    folder, original = client
    assert ac.instalar(folder) == 0
    backup = (folder / ac.BACKUP_NOMBRE / "globalwnd.xml").read_bytes()
    assert backup == original
    assert (folder / ac.SCRIPT_REL).read_bytes() == ac.LUA_COMPILADO.read_bytes()
    assert ac.instalar(folder) == 0
    assert (folder / ac.BACKUP_NOMBRE / "globalwnd.xml").read_bytes() == backup
    assert ac.desinstalar(folder) == 0
    assert (folder / ac.GLOBALWND_REL).read_bytes() == original
    assert not (folder / ac.SCRIPT_REL).exists()
    assert ac._leer_estado(folder)["activo"] is False


def test_dry_run_no_escribe(client):
    folder, original = client
    assert ac.instalar(folder, dry_run=True) == 0
    assert (folder / ac.GLOBALWND_REL).read_bytes() == original
    assert not (folder / ac.SCRIPT_REL).exists()
    assert not (folder / ac.BACKUP_NOMBRE).exists()


def test_restaurar_script_preexistente(client):
    folder, original = client
    (folder / "script").mkdir()
    (folder / ac.SCRIPT_REL).write_bytes(b"previous script")
    ac.instalar(folder)
    ac.desinstalar(folder)
    assert (folder / ac.SCRIPT_REL).read_bytes() == b"previous script"
    assert (folder / ac.GLOBALWND_REL).read_bytes() == original


def test_globalwnd_del_pak(tmp_path, monkeypatch):
    monkeypatch.setattr(ac, "_globalwnd_original", lambda folder: (b"<root>\n</root>\n", False))
    ac.instalar(tmp_path)
    assert (tmp_path / ac.GLOBALWND_REL).exists()
    ac.desinstalar(tmp_path)
    assert not (tmp_path / ac.GLOBALWND_REL).exists()


def test_lua_compilado():
    ac._validar_lua(ac.LUA_COMPILADO.read_bytes())
    with pytest.raises(ValueError):
        ac._validar_lua(b"not bytecode")
