"""Compila la captura de dialogos CN al formato de plantilla local.

Lee work/dialogos_cn.json (lo produce tools/extraer_dialogos_cn.py) y arma,
por NPC, el arbol con la forma que ya usa el servidor:

    {'m': mid, 'c': retrato, 'o': [[msg_opcion, nodo_destino], ...]}
    {'a': [[98, [grupo]]]}          hoja que abre un intercambio (0x0151)

Las aristas salen de la propia captura: la opcion elegida y el 0x0012 que
llega despues (o el 0x0151/0x0034 que llega en su lugar). Por eso conviene
pulsar TODAS las opciones y pasar TODAS las paginas antes de cerrar.

Informa de:
  - opciones nunca exploradas (aristas que faltan),
  - textos/opciones del arbol local frente a los capturados,
  - grupos de intercambio vistos y sus recetas segun exchange.xml.

    python tools/compilar_dialogos_cn.py
"""
import json
import pathlib
import re
import sys

RAIZ = pathlib.Path(__file__).resolve().parents[1]
ENTRADA = RAIZ / 'work' / 'dialogos_cn.json'
SALIDA = RAIZ / 'work' / 'dialogos_cn_arbol.json'
GB = RAIZ / 'extracted_paks' / 'update29' / 'setting' / 'gb'
PLANTILLAS = RAIZ / 'server' / 'plantillas'


def cargar_plantillas():
    """nodes/exchange_owners/npcs de recent_mall.json + tw_exchanges.json."""
    nodos, duenos, npcs = {}, {}, []
    for archivo in ('recent_mall.json', 'tw_exchanges.json'):
        ruta = PLANTILLAS / archivo
        if not ruta.is_file():
            continue
        d = json.loads(ruta.read_text(encoding='utf-8'))
        nodos.update(d.get('nodes', {}))
        duenos.update(d.get('exchange_owners', {}))
        npcs.extend(d.get('npcs', []))
    return nodos, duenos, npcs


def grupos_exchange():
    ruta = GB / 'exchange.xml'
    if not ruta.is_file():
        return {}
    t = ruta.read_text(encoding='utf-8')
    out = {}
    for cuerpo in re.findall(r'<exchange\b([^>]*)/>', t):
        a = dict(re.findall(r'(\S+?)="([^"]*)"', cuerpo))
        grupo = int(a['群組'])
        out.setdefault(grupo, []).append(dict(
            receta=int(a['編號']), desc=a.get('獎賞說明', ''),
            premio=a.get('獎賞1'), material=a.get('材料1'),
            cantidad=a.get('材料1數量')))
    return out


def compilar_npc(ficha):
    """Devuelve (nodos, informe) de un NPC a partir de sus interacciones."""
    nodos, avisos = {}, []
    vistos = set()
    for inter in ficha['interacciones']:
        for nodo in inter['nodos']:
            mid = nodo['mid']
            if mid in vistos:
                continue
            vistos.add(mid)
            if nodo['opciones']:
                opciones = []
                for i, o in enumerate(nodo['opciones']):
                    res = o.get('resultado') or {}
                    if 'siguiente' in res:
                        destino = res['siguiente']
                    elif 'grupo' in res:
                        hoja = 90_000_000 + res['grupo']
                        nodos[str(hoja)] = {'a': [[98, [res['grupo']]]]}
                        destino = hoja
                    else:
                        destino = 0
                        avisos.append('opcion %d de %d sin explorar' % (i, mid))
                    opciones.append([o['mid'], destino])
                nodos[str(mid)] = {'m': mid, 'c': nodo['retrato'] or 1006,
                                   'o': opciones}
            else:
                nodos[str(mid)] = {'m': mid, 'c': nodo['retrato'] or 1006}
    raiz = ficha['interacciones'][0]['nodos'][0]['mid'] if ficha['interacciones'] else None
    return nodos, avisos, raiz


def comparar_local(ficha, nodos_locales, raiz_local):
    """Textos del arbol local frente a lo capturado para el mismo NPC."""
    mid_capturado = next(iter(ficha['interacciones'][0]['nodos']), None) \
        if ficha['interacciones'] else None
    local = nodos_locales.get(str(raiz_local)) if raiz_local else None
    return dict(mid_capturado=mid_capturado, raiz_local=raiz_local,
                nodo_local=local)


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    if not ENTRADA.is_file():
        raise SystemExit('falta %s; corre antes tools/extraer_dialogos_cn.py' % ENTRADA)
    datos = json.loads(ENTRADA.read_text(encoding='utf-8'))
    nodos_locales, duenos, npcs_locales = cargar_plantillas()
    grupos = grupos_exchange()

    salida, lineas = [], []
    total_nodos = total_ops = 0
    for sesion in datos:
        for eid, ficha in sesion['npcs'].items():
            if not ficha['interacciones']:
                continue
            nodos, avisos, raiz = compilar_npc(ficha)
            total_nodos += len(nodos)
            total_ops += sum(len(n['o']) for n in nodos.values() if 'o' in n)
            local = next((n for n in npcs_locales if n.get('nombre') == ficha['nombre']), None)
            raiz_local = local.get('root') if local else None
            comparacion = comparar_local(ficha, nodos_locales, raiz_local)
            salida.append(dict(nombre=ficha['nombre'], entidad=int(eid),
                               npc_type=ficha['npc_type'], sprite=ficha['sprite'],
                               tile=[ficha['x'], ficha['y']], raiz=raiz,
                               raiz_local=raiz_local, nodos=nodos,
                               avisos=avisos, comparacion=comparacion,
                               grupos=sorted({g for i in ficha['interacciones']
                                              for g in i['grupos']})))
            lineas.append('=' * 70)
            lineas.append('%s  npc_type=%d  raiz capturada=%s  raiz local=%s'
                          % (ficha['nombre'], ficha['npc_type'], raiz, raiz_local))
            lineas.append('  nodos: %d | opciones: %d | grupos: %s'
                          % (len(nodos), sum(len(n['o']) for n in nodos.values() if 'o' in n),
                             sorted({g for i in ficha['interacciones'] for g in i['grupos']})))
            for aviso in avisos:
                lineas.append('  AVISO: %s' % aviso)
            if comparacion['nodo_local']:
                lineas.append('  nodo local de la raiz: %s'
                              % json.dumps(comparacion['nodo_local'], ensure_ascii=False))
            for g in sorted({g for i in ficha['interacciones'] for g in i['grupos']}):
                filas = grupos.get(g, [])
                lineas.append('  grupo %s: %d recetas (dueno local: %s)'
                              % (g, len(filas), duenos.get(str(g), '-')))
                for f in filas[:8]:
                    lineas.append('      %d  %s  material %s x%s'
                                  % (f['receta'], f['desc'], f['material'], f['cantidad']))

    SALIDA.write_text(json.dumps(salida, ensure_ascii=False, indent=1), encoding='utf-8')
    informe = RAIZ / 'work' / 'dialogos_cn_arbol.txt'
    informe.write_text('\n'.join(lineas), encoding='utf-8')
    print('NPCs con dialogo: %d | nodos: %d | opciones: %d'
          % (len(salida), total_nodos, total_ops))
    print('arbol: %s' % SALIDA)
    print('informe: %s' % informe)
    for linea in lineas[:40]:
        print(linea)


if __name__ == '__main__':
    main()
