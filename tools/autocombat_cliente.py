"""Instala la rotacion F1-F6 como Lua del cliente local.

El cliente carga `setting/globalwnd.xml` al arrancar. Se agrega una linea
para cargar `script/autocombat.l`; ese Lua envuelve `OnUpdateCharMagicState`
y rota F1-F6 cada 550 ms solo con un monstruo seleccionado. Lee el ID de
entidad del control 510 del panel 509; no depende del interruptor del robot.
El panel de hover (520) y el panel PvP (947) no habilitan la rotacion.

No modifica ningun `.pak`, no parchea `wnd01.xml` y no envia teclas con
SendInput ni PostMessage. Se puede instalar con el juego abierto: los
clientes que ya estan corriendo cargan el plugin la proxima vez que se
inicien.

Uso:
    python tools/autocombat_cliente.py --status
    python tools/autocombat_cliente.py --install
    python tools/autocombat_cliente.py --uninstall
    python tools/autocombat_cliente.py --install --dry-run
"""
from __future__ import annotations

import argparse
import codecs
import csv
import hashlib
import json
import pathlib
import re
import subprocess
import sys
import time


RAIZ = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "server"))
sys.path.insert(0, str(RAIZ / "tools"))

import cliente_local  # noqa: E402
import pak_tool  # noqa: E402


PAQUETE = RAIZ / "packaging" / "autocombat"
LUA_COMPILADO = PAQUETE / "autocombat.l"
GLOBALWND_REL = pathlib.Path("setting") / "globalwnd.xml"
SCRIPT_REL = pathlib.Path("script") / "autocombat.l"
PAK_GLOBALWND = r"SETTING\GLOBALWND.XML"
BACKUP_NOMBRE = "autocombat_backup"
ESTADO_NOMBRE = "estado.json"
PROCESOS_CLIENTE = {"angel.dat", "angel.exe"}


def _norm(nombre: str) -> str:
    return nombre.replace("/", "\\").lstrip("\\").lower()


def _sha(datos: bytes) -> str:
    return hashlib.sha256(datos).hexdigest()


def _linea(texto: str) -> str:
    return "\r\n" if "\r\n" in texto else "\n"


def _decodificar_xml(raw: bytes) -> tuple[str, str]:
    if raw.startswith(codecs.BOM_UTF8):
        return raw.decode("utf-8-sig"), "utf-8-sig"
    return raw.decode("utf-8"), "utf-8"


def _codificar_xml(texto: str, encoding: str) -> bytes:
    return texto.encode(encoding)


def parchear_globalwnd(raw: bytes) -> bytes:
    """Anade `script\\autocombat.l` antes de `</root>` una sola vez."""
    texto, encoding = _decodificar_xml(raw)
    if "autocombat.l" in texto.lower():
        return raw
    if "</root>" not in texto.lower():
        raise ValueError("globalwnd.xml no contiene </root>")
    pos = texto.lower().rfind("</root>")
    nl = _linea(texto)
    linea = '\t<script file="script\\autocombat.l"/>' + nl
    texto = texto[:pos] + linea + texto[pos:]
    return _codificar_xml(texto, encoding)


def quitar_globalwnd(raw: bytes) -> bytes:
    """Quita la linea del plugin sin tocar las demas cargas de script."""
    texto, encoding = _decodificar_xml(raw)
    texto = re.sub(
        r'[ \t]*<script\s+file="script\\autocombat\.l"\s*/>\s*\r?\n?',
        "",
        texto,
        flags=re.IGNORECASE,
    )
    return _codificar_xml(texto, encoding)


def _candidatos_pak(cliente: pathlib.Path) -> list[pathlib.Path]:
    encontrados = []
    for archivo in cliente.glob("update*.pak"):
        m = re.fullmatch(r"update(\d+)\.pak", archivo.name, re.IGNORECASE)
        if m and archivo.stat().st_size > 1024:
            encontrados.append((int(m.group(1)), archivo))
    return [p for _, p in sorted(encontrados)]


def _leer_de_pak(pak: pathlib.Path, nombre: str) -> bytes | None:
    datos = pak.read_bytes()
    entradas, _ = pak_tool.leer_indice(datos)
    for entrada in entradas:
        if _norm(entrada["nombre"]) == _norm(nombre):
            return pak_tool.leer_entrada(datos, entrada)
    return None


def _globalwnd_original(cliente: pathlib.Path) -> tuple[bytes, bool]:
    """Devuelve (bytes, existia_suelto).

    Si el cliente no tiene `setting/globalwnd.xml` suelto, se toma la copia
    del update mas reciente. Al desinstalar se borrara el suelto y el cliente
    volvera a usar el del pak.
    """
    suelto = cliente / GLOBALWND_REL
    if suelto.exists():
        return suelto.read_bytes(), True
    for pak in reversed(_candidatos_pak(cliente)):
        raw = _leer_de_pak(pak, PAK_GLOBALWND)
        if raw is not None:
            return raw, False
    raise FileNotFoundError(
        "no hay setting/globalwnd.xml suelto ni SETTING\\GLOBALWND.XML en update*.pak"
    )


def _procesos_cliente() -> list[tuple[int, str]]:
    salida = subprocess.check_output(
        ["tasklist", "/FO", "CSV", "/NH"],
        text=True,
        encoding="mbcs",
        errors="replace",
    )
    pids = []
    for fila in csv.reader(salida.splitlines()):
        if len(fila) >= 2 and fila[0].lower() in PROCESOS_CLIENTE:
            try:
                pids.append((int(fila[1]), fila[0]))
            except ValueError:
                pass
    return pids


def _validar_lua(raw: bytes) -> None:
    if len(raw) < 12 or raw[:4] != b"\x1bLua" or raw[4] != 0x51:
        raise ValueError("autocombat.l no es bytecode Lua 5.1")
    if raw[5] != 0 or raw[6] != 1:
        raise ValueError("autocombat.l no es formato little-endian estandar")
    if raw[7:12] != b"\x04\x04\x04\x08\x00":
        raise ValueError("autocombat.l usa una ABI Lua distinta")


def _backup_dir(cliente: pathlib.Path) -> pathlib.Path:
    return cliente / BACKUP_NOMBRE


def _estado_path(cliente: pathlib.Path) -> pathlib.Path:
    return _backup_dir(cliente) / ESTADO_NOMBRE


def _leer_estado(cliente: pathlib.Path) -> dict | None:
    ruta = _estado_path(cliente)
    if not ruta.exists():
        return None
    return json.loads(ruta.read_text(encoding="utf-8"))


def _guardar_estado(cliente: pathlib.Path, estado: dict) -> None:
    ruta = _estado_path(cliente)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(
        json.dumps(estado, ensure_ascii=False, indent=1),
        encoding="utf-8",
    )


def _escribir_atomico(destino: pathlib.Path, raw: bytes) -> None:
    destino.parent.mkdir(parents=True, exist_ok=True)
    temporal = destino.with_name(destino.name + ".autocombat.tmp")
    temporal.write_bytes(raw)
    temporal.replace(destino)


def _crear_backup(cliente: pathlib.Path, global_raw: bytes, global_existia: bool,
                  script_raw: bytes | None) -> pathlib.Path:
    destino = _backup_dir(cliente)
    estado = _leer_estado(cliente)
    if estado is not None:
        return destino
    destino.mkdir(parents=True, exist_ok=True)
    guardados = {}
    if global_existia:
        archivo = destino / "globalwnd.xml"
        archivo.write_bytes(global_raw)
        guardados["setting\\globalwnd.xml"] = {
            "existia": True,
            "archivo": archivo.name,
            "sha256": _sha(global_raw),
        }
    else:
        guardados["setting\\globalwnd.xml"] = {"existia": False}
    if script_raw is not None:
        archivo = destino / "autocombat.l"
        archivo.write_bytes(script_raw)
        guardados["script\\autocombat.l"] = {
            "existia": True,
            "archivo": archivo.name,
            "sha256": _sha(script_raw),
        }
    else:
        guardados["script\\autocombat.l"] = {"existia": False}
    estado = {
        "version": 1,
        "activo": True,
        "fecha": time.strftime("%Y-%m-%d %H:%M:%S"),
        "cliente": str(cliente),
        "archivos": guardados,
    }
    _guardar_estado(cliente, estado)
    return destino


def _marcar_activo(cliente: pathlib.Path, activo: bool) -> None:
    estado = _leer_estado(cliente)
    if estado is None:
        return
    estado["activo"] = bool(activo)
    _guardar_estado(cliente, estado)


def instalar(cliente: pathlib.Path, dry_run: bool = False) -> int:
    if not cliente.is_dir():
        print("No existe el cliente: %s" % cliente, file=sys.stderr)
        return 2

    lua = LUA_COMPILADO.read_bytes()
    _validar_lua(lua)
    global_original, global_existia = _globalwnd_original(cliente)
    global_nuevo = parchear_globalwnd(global_original)
    script_destino = cliente / SCRIPT_REL
    script_original = script_destino.read_bytes() if script_destino.exists() else None

    backup = _backup_dir(cliente)
    print("Cliente : %s" % cliente)
    print("Archivo : %s" % (cliente / GLOBALWND_REL))
    print("Script  : %s (%d bytes)" % (cliente / SCRIPT_REL, len(lua)))
    print("Backup  : %s" % backup)
    if dry_run:
        print(
            "Dry run : globalwnd=%s  script=%s  backup=%s"
            % (
                "cambiaria" if global_nuevo != global_original else "ya estaba",
                "cambiaria" if script_original != lua else "ya estaba",
                "se conservaria" if _leer_estado(cliente) else "se crearia",
            )
        )
        return 0

    _crear_backup(cliente, global_original, global_existia, script_original)
    _escribir_atomico(cliente / GLOBALWND_REL, global_nuevo)
    _escribir_atomico(script_destino, lua)
    _marcar_activo(cliente, True)

    if _sha((cliente / GLOBALWND_REL).read_bytes()) != _sha(global_nuevo):
        print("globalwnd.xml no quedo bien escrito", file=sys.stderr)
        return 4
    if _sha(script_destino.read_bytes()) != _sha(lua):
        print("autocombat.l no quedo bien escrito", file=sys.stderr)
        return 4

    print("Instalado. No hace falta cerrar el juego para instalar.")
    print("Reinicia cada cliente cuando quieras cargar el plugin.")
    print("F1-F6: solo con monstruo seleccionado, en la pagina visible de la barra.")
    print("Funciona con seleccion manual o del robot. Sin objetivo no lanza nada.")
    return 0


def _restaurar_archivo(cliente: pathlib.Path, clave: str, info: dict,
                       destino: pathlib.Path) -> None:
    if info.get("existia"):
        archivo = _backup_dir(cliente) / info["archivo"]
        _escribir_atomico(destino, archivo.read_bytes())
    elif destino.exists():
        destino.unlink()


def desinstalar(cliente: pathlib.Path, dry_run: bool = False) -> int:
    estado = _leer_estado(cliente)
    if estado is None:
        print("No hay backup de autocombat en %s" % _backup_dir(cliente),
              file=sys.stderr)
        return 2
    archivos = estado.get("archivos", {})
    destinos = {
        "setting\\globalwnd.xml": cliente / GLOBALWND_REL,
        "script\\autocombat.l": cliente / SCRIPT_REL,
    }
    if dry_run:
        for clave, destino in destinos.items():
            info = archivos.get(clave, {})
            accion = "restauraria" if info.get("existia") else "borraria"
            print("Dry run : %s %s" % (accion, destino))
        return 0

    for clave, destino in destinos.items():
        _restaurar_archivo(cliente, clave, archivos.get(clave, {}), destino)
    _marcar_activo(cliente, False)
    print("Desinstalado. Los clientes ya abiertos lo quitaran al reiniciarse.")
    return 0


def estado(cliente: pathlib.Path) -> int:
    print("Cliente: %s" % cliente)
    globalwnd = cliente / GLOBALWND_REL
    script = cliente / SCRIPT_REL
    if globalwnd.exists():
        try:
            texto = globalwnd.read_text(encoding="utf-8-sig")
            cargado = "autocombat.l" in texto.lower()
        except UnicodeDecodeError:
            cargado = False
        print("Global : SI  plugin=%s" % ("SI" if cargado else "NO"))
    else:
        print("Global : NO  (usaria el del pak)")
    if script.exists():
        raw = script.read_bytes()
        try:
            _validar_lua(raw)
            valido = "SI"
        except ValueError:
            valido = "NO"
        print("Script : SI  %d bytes  bytecode=%s" % (len(raw), valido))
    else:
        print("Script : NO")
    backup = _leer_estado(cliente)
    if backup is None:
        print("Estado : sin instalar")
    else:
        print("Estado : %s" % ("instalado" if backup.get("activo") else "desinstalado"))
    procesos = _procesos_cliente()
    print("Clientes abiertos: %s" % (procesos or "ninguno"))
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    grupo = parser.add_mutually_exclusive_group(required=True)
    grupo.add_argument("--install", action="store_true")
    grupo.add_argument("--uninstall", action="store_true")
    grupo.add_argument("--status", action="store_true")
    parser.add_argument("--client", type=pathlib.Path)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)

    cliente = args.client or cliente_local.ruta_cliente()
    if args.status:
        return estado(cliente)
    if args.install:
        return instalar(cliente, args.dry_run)
    return desinstalar(cliente, args.dry_run)


if __name__ == "__main__":
    raise SystemExit(main())
