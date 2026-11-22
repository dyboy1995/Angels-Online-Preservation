"""Reconstruye el arbol del NPC de encantamientos (Fashionable, npc 8994)
usando el arbol NATIVO que el propio cliente CN trae en spmsg.xml.

spmsg.xml trae las paginas del menu con las OPCIONES oficiales vigentes y el
GRUPO de intercambio de cada traje (los nodos hoja llevan <動作 編號="98">
<參數 數值="grupo"/> -- la misma convencion que ya usa el servidor para el
0x0151). Pagina 1 vigente = 2022780 (湛蓝祭典+魅影舞者+下一页), verificada en
el NPC oficial por el usuario el 2026-11-22.

El generador copia el subarbol oficial a los nodes de tw_exchanges.json
(que datos() superpone a recent_mall.json), borra el subarbol TW viejo de
recent_mall.json y anota exchange_owners para cada grupo. canjear no necesita
cambios: ya valida contra exchange.xml y exchange_owners.

    python tools/reconstruir_fumos.py            # genera y escribe
    python tools/reconstruir_fumos.py --informe  # solo el informe
"""
import argparse
import datetime as dt
import json
import pathlib
import re
import shutil
import sys

RAIZ = pathlib.Path(__file__).resolve().parents[1]
GB = RAIZ / 'extracted_paks' / 'update29' / 'setting' / 'gb'
RECENT = PLANTILLAS = RAIZ / 'server' / 'plantillas' / 'recent_mall.json'
TW = RAIZ / 'server' / 'plantillas' / 'tw_exchanges.json'
RESPALDOS = RAIZ / 'data' / 'backups'
ENTRADA = 2022780            # pagina 1 vigente del oficial (verificado)
RAIZ_LOCAL = '504816'        # raiz que pulsar() ya conoce
DUEÑO = 'Fashionable'
NAV = {5366, 5367, 5368, 500510, 500511, 514005}   # 下一页/上一页/离开/敬请期待


def spmsg_nodos():
    """id -> {'mensaje': int, 'opciones': [(msg, destino)], 'grupo': int|None}.

    Los bloques se cortan por el SIGUIENTE <對話 (algunos no cierran con
    </對話>), asi no se pierde ningun 選項 (pasaba con la version por
    </對話>: la pagina 2022291 perdia su 下一页)."""
    texto = (GB / 'spmsg.xml').read_text(encoding='utf-8', errors='ignore')
    cortes = [m.start() for m in re.finditer(r'<對話\b', texto)]
    cortes.append(len(texto))
    nodos = {}
    for i in range(len(cortes) - 1):
        bloque = texto[cortes[i]:cortes[i + 1]]
        cab = re.match(r'<對話\s+編號="(\d+)"\s+訊息="(\d+)"', bloque)
        if not cab:
            continue
        nid, mensaje = int(cab.group(1)), int(cab.group(2))
        opciones = [(int(a), int(b)) for a, b in
                    re.findall(r'<選項\s+訊息="(\d+)"\s+下一句="(\d+)"', bloque)]
        grupo = None
        g = re.search(r'<動作\s+編號="98">\s*<參數\s+數值="(\d+)"', bloque)
        if g:
            grupo = int(g.group(1))
        nodos[nid] = dict(mensaje=mensaje, opciones=opciones, grupo=grupo)
    return nodos


def mensajes_xml():
    msg = (GB / 'msg.xml').read_text(encoding='utf-8')
    return dict((int(a), b) for a, b in re.findall(r'編號="(\d+)"\s+文字="([^"]*)"', msg))


def copiar_subarbol(inicio, spmsg, mensajes):
    """Copia recursiva del arbol oficial. Devuelve ({id: nodo}, orden_paginas,
    avisos). Los nodos hoja con 動作 98 se quedan con su grupo; las hojas sin
    grupo quedan como opcion muerta y se avisan."""
    nodos, avisos, orden = {}, [], []
    pendiente, vistos = [inicio], set()
    while pendiente:
        nid = pendiente.pop(0)
        if nid in vistos or nid not in spmsg:
            if nid not in spmsg:
                avisos.append('nodo oficial %d no existe en spmsg' % nid)
            continue
        vistos.add(nid)
        oficial = spmsg[nid]
        if oficial['grupo'] is not None:
            nodos[str(nid)] = {'a': [[98, [oficial['grupo']]]]}
            continue
        if oficial['opciones']:
            opciones = [[mid, destino] for mid, destino in oficial['opciones']
                        if destino or mid not in NAV]
            nav = [o for o in oficial['opciones'] if o[0] in NAV and o[1]]
            texto = mensajes.get(oficial['mensaje'], '')
            if '附魔' in texto or nid == inicio:
                orden.append((nid, [mid for mid, _ in opciones if mid not in NAV]))
            nodos[str(nid)] = {'m': oficial['mensaje'], 'c': 1006, 'o': opciones}
            pendiente.extend(destino for _, destino in opciones if destino)
        elif oficial['grupo'] is None and not oficial['opciones']:
            avisos.append('nodo %d sin opciones ni grupo (mensaje %s)'
                          % (nid, oficial['mensaje']))
    return nodos, orden, avisos


def alcanzados_desde(raiz, nodos):
    vistos, pendiente = set(), [str(raiz)]
    while pendiente:
        nid = pendiente.pop()
        if nid in vistos or nid not in nodos:
            continue
        vistos.add(nid)
        for opcion in nodos[nid].get('o', []):
            if len(opcion) > 1 and opcion[1]:
                pendiente.append(str(opcion[1]))
    return vistos


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--informe', action='store_true')
    a = ap.parse_args()

    spmsg = spmsg_nodos()
    mensajes = mensajes_xml()
    print('nodos spmsg: %d' % len(spmsg))
    if ENTRADA not in spmsg:
        raise SystemExit('la pagina de entrada %d no esta en spmsg' % ENTRADA)

    nuevos, orden, avisos = copiar_subarbol(ENTRADA, spmsg, mensajes)
    paginas = [(nid, opciones) for nid, opciones in orden]
    total_trajes = sum(len(opciones) for _, opciones in paginas)
    print('paginas copiadas: %d | opciones de traje: %d' % (len(orden), total_trajes))

    conectados, muertos = [], []
    for nid, nodo in nuevos.items():
        if 'a' in nodo:
            conectados.append(nodo['a'][0][1][0])
        elif nodo.get('o') and all(o[0] in NAV for o in nodo['o']):
            pass
    for nid, opciones in paginas:
        for mid in opciones:
            texto = mensajes.get(mid, '?')
            print('  pagina %-8d opcion %-7d %s' % (nid, mid, texto[:20]))
    print('grupos conectados: %d unicos' % len(set(conectados)))
    for aviso in avisos[:20]:
        print('  AVISO: %s' % aviso)
    print('avisos: %d' % len(avisos))
    if a.informe:
        return

    respaldo_tw = RESPALDOS / ('tw_exchanges.pre-fumos-cn-%s.json'
                               % dt.datetime.now().strftime('%Y%m%d_%H%M%S'))
    respaldo_rm = RESPALDOS / ('recent_mall.pre-fumos-cn-%s.json'
                               % dt.datetime.now().strftime('%Y%m%d_%H%M%S'))
    RESPALDOS.mkdir(parents=True, exist_ok=True)

    datos_tw = json.loads(TW.read_text(encoding='utf-8'))
    datos_rm = json.loads(RECENT.read_text(encoding='utf-8'))
    shutil.copy2(TW, respaldo_tw)
    shutil.copy2(RECENT, respaldo_rm)
    print('respaldos: %s | %s' % (respaldo_tw.name, respaldo_rm.name))

    # borrar el subarbol viejo (alcanzado desde el 504816 fusionado), salvo la
    # raiz, que se reescribe
    fusion = dict(datos_rm.get('nodes', {}))
    fusion.update(datos_tw.get('nodes', {}))
    viejos = alcanzados_desde(RAIZ_LOCAL, fusion)
    viejos.discard(RAIZ_LOCAL)
    borrados_tw = borrados_rm = 0
    for nid in viejos:
        if nid in datos_tw.get('nodes', {}):
            datos_tw['nodes'].pop(nid); borrados_tw += 1
        if nid in datos_rm.get('nodes', {}):
            datos_rm['nodes'].pop(nid); borrados_rm += 1
    print('nodos viejos borrados: %d (tw %d, recent_mall %d)'
          % (len(viejos), borrados_tw, borrados_rm))

    nodos = datos_tw.setdefault('nodes', {})
    duenos = datos_tw.setdefault('exchange_owners', {})
    propietarios = datos_tw.setdefault('node_owners', {})
    nodos.update(nuevos)
    # la raiz local ES la pagina 1: copiar sus opciones al nodo 504816
    pagina1 = nodos.pop(str(ENTRADA))
    nodos[RAIZ_LOCAL] = pagina1
    for nid, nodo in nodos.items():
        if nodo.get('o'):
            for opcion in nodo['o']:
                if opcion[1] == ENTRADA:
                    opcion[1] = int(RAIZ_LOCAL)
    # antes_dialogo exige node_owners para CADA nodo del arbol (si falta,
    # KeyError y el dialogo muere al abrir la hoja)
    for nid in list(nuevos) + [RAIZ_LOCAL]:
        propietarios[str(nid)] = DUEÑO
    for grupo in set(conectados):
        duenos[str(grupo)] = DUEÑO

    TW.write_text(json.dumps(datos_tw, ensure_ascii=False, indent=1), encoding='utf-8')
    RECENT.write_text(json.dumps(datos_rm, ensure_ascii=False, indent=1), encoding='utf-8')
    print('escrito %s (%d nodos nuevos, %d grupos) y %s' %
          (TW.name, len(nuevos), len(set(conectados)), RECENT.name))


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    main()
