"""Abre el ayudante de render y una copia del cliente.

Se usa desde start-client-background.bat. El ayudante se queda en segundo
plano; el juego se lanza con el directorio del cliente como cwd, igual que
el lanzador actual.
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path


RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "server"))

import cliente_local  # noqa: E402


def _pythonw():
    ejecutable = Path(sys.executable)
    candidato = ejecutable.with_name("pythonw.exe")
    return candidato if candidato.exists() else ejecutable


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--no-client", action="store_true")
    parser.add_argument("--client", type=Path)
    args = parser.parse_args(argv)

    ayudante = RAIZ / "tools" / "cliente_fondo.py"
    if ayudante.exists():
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
        try:
            subprocess.Popen(
                [str(_pythonw()), str(ayudante)],
                cwd=str(RAIZ),
                close_fds=True,
                creationflags=flags,
            )
        except OSError as error:
            print("No se pudo iniciar el ayudante: %s" % error, file=sys.stderr)
    else:
        print("Falta %s" % ayudante, file=sys.stderr)

    ruta_cli = args.client or cliente_local.ruta_cliente()
    if args.no_client:
        print("Cliente: %s" % ruta_cli)
        return 0

    ejecutable = ruta_cli / "angel.dat"
    if not ejecutable.exists():
        ejecutable = ruta_cli / "Angel.exe"
    if not ejecutable.exists():
        print(
            "No se encontro angel.dat/Angel.exe en %s" % ruta_cli,
            file=sys.stderr,
        )
        return 1

    subprocess.Popen(
        [str(ejecutable)],
        cwd=str(ruta_cli),
        close_fds=True,
    )
    print("Cliente iniciado: %s" % ejecutable)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
