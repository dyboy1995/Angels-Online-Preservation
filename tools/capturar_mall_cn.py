"""Captura del Item Mall del servidor oficial CN (雅典娜 203.107.63.42).

Automatiza la cadena que el proyecto ya uso contra otros servidores oficiales:

  1. elige el cliente (por defecto el recien descargado D:\\天使之恋OL; se puede
     forzar con --cliente), y guarda una copia de su server.xml actual en
     work/ como punto de restauracion
  2. copia al server.xml la config oficial (la primera de server_bak.xml /
     server.xml.before-local.bak / server.xml que apunte fuera de 127.0.0.1)
  3. arranca tools/proxy.py sobre ese server.xml: apunta el cliente a
     127.0.0.1, reenvia al oficial y graba logs/proxy/ (c2s/s2c/orden.jsonl)
  4. al salir (Ctrl+C incluido) devuelve el server.xml guardado y avisa si la
     sesion dejo o no capturas nuevas

Uso:
    python tools/capturar_mall_cn.py               # capturar hasta Ctrl+C
    python tools/capturar_mall_cn.py --restaurar   # solo recuperar el server.xml
    python tools/capturar_mall_cn.py --cliente "D:\\天使之恋Online"

Que grabar en el juego (lo unico manual):
    abrir el Mall una vez; el catalogo 0x005F llega entero tras el C2S
    0x012D (cuerpo vacio). Recorrer las pestanas ayuda a correlacionar pero
    no hace falta para el catalogo. Esperar unos segundos entre acciones.

IMPORTANTE: arrancar el juego DESPUES de que el proxy escriba las tres
lineas LOGIN/MUNDO/ARCHIVOS, y siempre desde el mismo directorio de cliente
que esta script reescribe -- si el juego se abre antes o desde otra carpeta,
se conecta directo al oficial y la captura queda vacia (asi paso el 22/11).
"""
import argparse
import os
import pathlib
import shutil
import socket
import subprocess
import sys
import time

RAIZ = pathlib.Path(__file__).resolve().parents[1]
LOGS_PROXY = RAIZ / 'logs' / 'proxy'
PUERTOS = (22000, 22001, 22007)   # login, mundo (por defecto login+1), archivos
CLIENTES = (pathlib.Path(r'D:\天使之恋OL'),      # descarga oficial reciente
            pathlib.Path(r'D:\天使之恋Online'))  # instalacion previa (juego local)


def elegir_cliente(valor):
    if valor:
        cliente = pathlib.Path(valor)
        if not (cliente / 'server.xml').is_file():
            raise SystemExit('en %s no hay server.xml' % cliente)
        return cliente
    for cliente in CLIENTES:
        if (cliente / 'server.xml').is_file():
            return cliente
    raise SystemExit('no encuentro ningun cliente con server.xml: %s' %
                     ', '.join(str(c) for c in CLIENTES))


JUEGO = ('angel.dat', 'midage.exe', 'START.EXE')


def juego_abierto():
    """Nombres de proceso del juego/lanzador que siguen corriendo.

    Con el juego ya abierto el server.xml puede estar bloqueado (WinError 32)
    y ademas su conexion actual va directa al oficial: capturar entonces no
    sirve. Mejor rechazarlo con un aviso claro que fallar a mitad de camino.
    """
    abiertos = []
    for nombre in JUEGO:
        try:
            salida = subprocess.run(
                ['tasklist', '/FI', 'IMAGENAME eq %s' % nombre],
                capture_output=True).stdout
        except OSError:
            return []   # sin tasklist no bloqueamos por un error nuestro
        if nombre.lower().encode() in salida.lower():
            abiertos.append(nombre)
    return abiertos


def config_oficial(cliente):
    """La primera config conocida que apunte a un servidor real (no 127.0.0.1).

    server.xml.bak es la copia que deja el propio proxy antes de reescribir:
    sirve para recuperarse de una ejecucion interrumpida a mitad."""
    for nombre in ('server_bak.xml', 'server.xml.bak',
                   'server.xml.before-local.bak', 'server.xml'):
        candidato = cliente / nombre
        if not candidato.is_file():
            continue
        texto = candidato.read_text(encoding='utf-8-sig')
        if 'ip="127.0.0.1"' not in texto and 'ip="' in texto:
            return candidato
    raise SystemExit('en %s ninguna config apunta a un servidor real' % cliente)


class Captura:
    def __init__(self, cliente):
        self.cliente = cliente
        self.server_xml = cliente / 'server.xml'
        self.restauracion = (RAIZ / 'work' /
                             ('server.xml.local.%s.bak' % cliente.name))
        self.oficial = config_oficial(cliente)

    def guardar_punto(self):
        if not self.restauracion.is_file():
            shutil.copy2(self.server_xml, self.restauracion)
            print('punto de restauracion guardado: %s' % self.restauracion)

    def restaurar(self):
        if not self.restauracion.is_file():
            print('ATENCION: no existe %s; dejo el server.xml como esta'
                  % self.restauracion)
            return
        shutil.copy2(self.restauracion, self.server_xml)
        print('server.xml de %s restaurado' % self.cliente)

    def capturas_nuevas(self, antes):
        nuevos = sorted(p for p in LOGS_PROXY.glob('*')
                        if p not in antes and p.is_file())
        if nuevos:
            print('capturas nuevas en logs/proxy/:')
            for ruta in nuevos:
                print('  %s (%d bytes)' % (ruta.name, ruta.stat().st_size))
        else:
            print('AVISO: cero capturas nuevas -- el juego no paso por el '
                  'proxy. Cierra el juego, corre esta script y SOLO DESPUES '
                  'abre el juego desde %s' % self.cliente)
        return nuevos


def copiar_oficial(cap):
    """Copia la config oficial al server.xml, salvo que ya SEA el mismo fichero.

    En el cliente recien descargado (天使之恋OL) no hay server_bak.xml: su
    propia server.xml es la config oficial, y copy2 de un fichero sobre si
    mismo con Python 3.13 (via _winapi.CopyFile2) revienta con WinError 32 --
    fue el fallo del 22/11, nada que ver con un bloqueo externo."""
    mismo = (os.path.normcase(os.path.abspath(cap.oficial))
             == os.path.normcase(os.path.abspath(cap.server_xml)))
    if mismo:
        print('la config oficial ya es el propio server.xml; nada que copiar')
        return
    for intento in range(1, 4):
        try:
            shutil.copy2(cap.oficial, cap.server_xml)
            return
        except PermissionError as exc:
            if intento == 3:
                raise SystemExit('server.xml sigue ocupado por otro programa '
                                 '(%s); cierra el juego/lanzador y reintenta' % exc)
            time.sleep(1.0)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--cliente', help='directorio del cliente a usar')
    ap.add_argument('--restaurar', action='store_true',
                    help='devuelve el server.xml guardado y sale')
    a = ap.parse_args()
    cap = Captura(elegir_cliente(a.cliente))
    if a.restaurar:
        cap.restaurar()
        return 0

    ocupados = []
    for puerto in PUERTOS:
        prueba = socket.socket()
        try:
            prueba.bind(('127.0.0.1', puerto))
        except OSError:
            ocupados.append(puerto)
        finally:
            prueba.close()
    if ocupados:
        raise SystemExit('puerto(s) %s ya ocupado(s): cierra el juego, un '
                         'proxy anterior u otro programa que los use' % ocupados)
    abiertos = juego_abierto()
    if abiertos:
        raise SystemExit('el juego o el lanzador siguen abiertos (%s): '
                         'cierralo del todo y vuelve a ejecutar'
                         % ', '.join(abiertos))

    cap.guardar_punto()
    LOGS_PROXY.mkdir(parents=True, exist_ok=True)
    antes = set(LOGS_PROXY.glob('*'))
    copiar_oficial(cap)
    print('cliente : %s' % cap.cliente)
    print('oficial : %s (%s)' % (cap.oficial.name, cap.oficial.parent))
    print('server.xml apuntado al oficial via proxy 127.0.0.1:22000/22007.')
    print('AHORA abre el juego desde %s, entra al mundo y abre el MALL.' % cap.cliente)
    print('Ctrl+C aqui para terminar y recuperar la config.')
    codigo = 0
    try:
        codigo = subprocess.call([sys.executable, str(RAIZ / 'tools' / 'proxy.py'),
                                  '--server-xml', str(cap.server_xml)])
    except KeyboardInterrupt:
        print('')
        print('Ctrl+C: deteniendo y restaurando...')
        codigo = 0
    finally:
        cap.restaurar()
        cap.capturas_nuevas(antes)
    return codigo


if __name__ == '__main__':
    sys.exit(main())
