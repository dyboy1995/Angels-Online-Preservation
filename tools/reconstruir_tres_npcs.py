"""Da de alta los tres NPC de la captura del 2026-11-23 (mundo_073231).

Datos medidos en el oficial:
  回馈小天使   npc_type 11427  sprite 40003  tile (77,75)   dir 5 klass 200
  学习天使     npc_type 14697  sprite 40195  tile (201,76)  dir 5 klass 200
  菁英兑换员   npc_type 14209  sprite 40003  tile (115,35)  dir 5 klass 200

Arboles:
  - 回馈小天使 y 学习天使 salen de spmsg.xml (raices 507117 y 142405); la
    captura coincide opcion por opcion (回馈 pagina 1 = 圣诞晶球耳饰 -> grupo
    692 + dos huecos + 下一页; 学习 法术 -> 喧闹市集 = tienda 220).
  - 菁英兑换员 NO esta en spmsg (mid 507415 no existe): se arma con la
    captura: 兑换武器 -> grupo 181, 兑换防具 -> grupo 182, 离开.

Las hojas de 学习天使 llevan 動作 14 (abrir tienda) y el servidor ya traduce
esa accion a un 0x0034. Los grupos de 回馈 y 菁英 se registran en
exchange_owners y cada nodo en node_owners (canjear deduce duenos de ahi).

    python tools/reconstruir_tres_npcs.py [--informe]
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
PLANTILLAS = RAIZ / 'server' / 'plantillas'
TW = PLANTILLAS / 'tw_exchanges.json'
RECENT = PLANTILLAS / 'recent_mall.json'
RESPALDOS = RAIZ / 'data' / 'backups'

NPCS = (
    dict(nombre='Feedback Angel', npc_type=11427, sprite=40003, tile=[77, 75],
         root=507117, face=3, eid=71410142, fuente='spmsg'),
    dict(nombre='Learning Angel', npc_type=14697, sprite=40195, tile=[201, 76],
         root=142405, face=195, eid=71410143, fuente='spmsg'),
    dict(nombre='Elite Clerk', npc_type=14209, sprite=40003, tile=[115, 35],
         root=507415, face=3, eid=71410144, fuente='captura'),
)
# Arbol del 菁英兑换员 armado con la captura (no esta en spmsg).
ELITE = {
    '507415': {'m': 507415, 'c': 3,
               'o': [[507416, 91410181], [507417, 91410182], [507418, 0]]},
    '91410181': {'a': [[98, [181]]]},
    '91410182': {'a': [[98, [182]]]},
}


def spmsg():
    texto = (GB / 'spmsg.xml').read_text(encoding='utf-8', errors='ignore')
    cortes = [m.start() for m in re.finditer(r'<對話\b', texto)]
    cortes.append(len(texto))
    nodos = {}
    for i in range(len(cortes) - 1):
        bloque = texto[cortes[i]:cortes[i + 1]]
        cab = re.match(r'<對話\s+編號="(\d+)"\s+訊息="(\d+)"', bloque)
        if not cab:
            continue
        cara = re.search(r'臉譜="(\d+)"', bloque)
        sig = re.search(r'\s下一句="(\d+)"', bloque)
        acciones = [[int(n), [int(x) for x in re.findall(r'數值="(\d+)"', cuerpo)]]
                    for n, cuerpo in re.findall(
                        r'<動作\s+編號="(\d+)">(.*?)</動作>', bloque, re.S)]
        nodos[int(cab.group(1))] = dict(
            mensaje=int(cab.group(2)),
            cara=int(cara.group(1)) if cara else 0,
            opciones=[(int(a), int(b)) for a, b in
                      re.findall(r'<選項\s+訊息="(\d+)"\s+下一句="(\d+)"', bloque)],
            acciones=acciones,
            siguiente=int(sig.group(1)) if sig else None)
    return nodos


def copiar(raiz, sp):
    """Subarbol oficial -> formato local. Devuelve (nodos, grupos, tiendas)."""
    nuevos, grupos, tiendas = {}, set(), set()
    pendiente, vistos = [raiz], set()
    while pendiente:
        nid = pendiente.pop()
        if nid in vistos or nid not in sp:
            continue
        vistos.add(nid)
        n = sp[nid]
        if n['acciones']:
            nodo = {'a': n['acciones']}
            if n['mensaje']:
                nodo['m'] = n['mensaje']
                nodo['c'] = n['cara'] or 1006
            for num, parms in n['acciones']:
                if num == 98 and parms:
                    grupos.add(parms[0])
                elif num == 14 and parms:
                    tiendas.add(parms[0])
            nuevos[str(nid)] = nodo
            continue
        if n['opciones']:
            nuevos[str(nid)] = {'m': n['mensaje'], 'c': n['cara'] or 1006,
                                'o': [[m, d] for m, d in n['opciones']]}
            pendiente.extend(d for _, d in n['opciones'] if d)
        elif n['siguiente']:
            nuevos[str(nid)] = {'m': n['mensaje'], 'c': n['cara'] or 1006,
                                's': n['siguiente']}
            pendiente.append(n['siguiente'])
        elif n['mensaje']:
            nuevos[str(nid)] = {'m': n['mensaje'], 'c': n['cara'] or 1006}
    return nuevos, grupos, tiendas


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--informe', action='store_true')
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding='utf-8')

    sp = spmsg()
    tw = json.loads(TW.read_text(encoding='utf-8'))
    rm = json.loads(RECENT.read_text(encoding='utf-8'))
    nodos = tw.setdefault('nodes', {})

    plan = {}
    for npc in NPCS:
        if npc['fuente'] == 'spmsg':
            nuevos, grupos, tiendas = copiar(npc['root'], sp)
        else:
            nuevos, grupos, tiendas = dict(ELITE), {181, 182}, set()
        choques = sorted(n for n in nuevos if n in nodos and nodos[n] != nuevos[n])
        print('%-15s raiz %-6d %3d nodos | grupos %s | tiendas %d | choques %d'
              % (npc['nombre'], npc['root'], len(nuevos), sorted(grupos),
                 len(tiendas), len(choques)))
        if choques:
            print('   AVISO choques:', choques[:8])
        plan[npc['nombre']] = (npc, nuevos, grupos)

    if a.informe:
        return

    marca = dt.datetime.now().strftime('%Y%m%d_%H%M%S')
    RESPALDOS.mkdir(parents=True, exist_ok=True)
    for ruta in (TW, RECENT):
        shutil.copy2(ruta, RESPALDOS / ('%s.pre-tres-npc-%s.json' % (ruta.stem, marca)))

    duenos_nodo = tw.setdefault('node_owners', {})
    duenos_grupo = tw.setdefault('exchange_owners', {})
    for nombre, (npc, nuevos, grupos) in plan.items():
        # limpiar entradas previas del mismo NPC (idempotente)
        rm['npcs'] = [n for n in rm.get('npcs', []) if n.get('nombre') != nombre]
        tw['npcs'] = [n for n in tw.get('npcs', []) if n.get('nombre') != nombre]
        nodos.update(nuevos)
        for nid in nuevos:
            duenos_nodo[nid] = nombre
        for grupo in grupos:
            duenos_grupo.setdefault(str(grupo), nombre)
        tw['npcs'].append(dict(nombre=nombre, entity_id=npc['eid'],
                               npc_type=npc['npc_type'], sprite=npc['sprite'],
                               tile=list(npc['tile']), root=npc['root'],
                               face=npc['face'], direccion=5, klass=200))
        print('alta: %-15s eid=%d tipo=%d sprite=%d tile=%s root=%d'
              % (nombre, npc['eid'], npc['npc_type'], npc['sprite'],
                 npc['tile'], npc['root']))

    TW.write_text(json.dumps(tw, ensure_ascii=False, indent=1), encoding='utf-8')
    RECENT.write_text(json.dumps(rm, ensure_ascii=False, indent=1), encoding='utf-8')
    print('escrito tw_exchanges.json y recent_mall.json')


if __name__ == '__main__':
    main()
