"""Reconstruye el 产包兑换员 (Gear Clerk, entidad 406) con el arbol oficial CN.

Captura 2026-11-23 (mundo_014731_552720): el NPC oficial es npc_type 11282
"产包兑换员", sprite 40042, y su menu cuelga de la raiz 511139 de spmsg:

    511139 我要兑换 -> 2022563
        欢庆新生 - 天使突破礼盒 -> 2014455
            装备与装扮礼盒 组400 | 技能招式 -> 生命401 死灵402 混乱403 大地404 剑术405
            下一页 -> 斧锤406 枪术407 弓箭408 影刃409 共享/幻化/奇袭410 | 配方 -> 26级411 25级412
        跃进冲刺 - 成长晋升礼盒 -> 2022564
            装备693 | 技能招式694 | 配方695
        下一页 -> 旧期数包 (流焰绯语 261-272, 灵动幻境 297-310, 时光幻域 333-344,
                 樱雨 147-149, 伴植/莎瓦蒂卡/花园夜事 174-344 ...)
    total: 98 nodos, 74 grupos

La captura confirmo 400/401/402/403/411/693/149/333; el resto sale de spmsg.
Los grupos compartidos con otros NPC se resuelven solos: canjear deduce los
duenos desde node_owners (recent_mall.duenos_de_grupo).

    python tools/reconstruir_canbao.py [--informe]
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
RECENT = PLANTILLAS / 'recent_mall.json'
TW = PLANTILLAS / 'tw_exchanges.json'
LYCEUM = PLANTILLAS / 'lyceum.json'
RESPALDOS = RAIZ / 'data' / 'backups'
RAIZ_NUEVA = 511139
RAIZ_VIEJA = 505823
DUENO = 'Gear Clerk'
NPC_VIEJO, NPC_NUEVO = 14319, 11282      # 新手产包兑换员(欧印) -> 产包兑换员
SPRITE_VIEJO, SPRITE_NUEVO = 40046, 40042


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
        grupo = re.search(r'<動作\s+編號="98">\s*<參數\s+數值="(\d+)"', bloque)
        sig = re.search(r'\s下一句="(\d+)"', bloque)
        nodos[int(cab.group(1))] = dict(
            mensaje=int(cab.group(2)),
            cara=int(cara.group(1)) if cara else 0,
            opciones=[(int(a), int(b)) for a, b in
                      re.findall(r'<選項\s+訊息="(\d+)"\s+下一句="(\d+)"', bloque)],
            grupo=int(grupo.group(1)) if grupo else None,
            siguiente=int(sig.group(1)) if sig else None)
    return nodos


def copiar(raiz, sp):
    nuevos, grupos = {}, set()
    pendiente, vistos = [raiz], set()
    while pendiente:
        nid = pendiente.pop()
        if nid in vistos or nid not in sp:
            continue
        vistos.add(nid)
        n = sp[nid]
        if n['grupo'] is not None:
            nuevos[str(nid)] = {'a': [[98, [n['grupo']]]]}
            grupos.add(n['grupo'])
            continue
        if n['opciones']:
            nuevos[str(nid)] = {'m': n['mensaje'], 'c': n['cara'] or 1006,
                                'o': [[mid, destino] for mid, destino in n['opciones']]}
            pendiente.extend(d for _, d in n['opciones'] if d)
        elif n['siguiente']:
            nuevos[str(nid)] = {'m': n['mensaje'], 'c': n['cara'] or 1006,
                                's': n['siguiente']}
            pendiente.append(n['siguiente'])
        elif n['mensaje']:
            nuevos[str(nid)] = {'m': n['mensaje'], 'c': n['cara'] or 1006}
    return nuevos, grupos


def alcanzados(raices, nodos):
    vistos, pendiente = set(), [str(r) for r in raices]
    while pendiente:
        nid = pendiente.pop()
        if nid in vistos or nid not in nodos:
            continue
        vistos.add(nid)
        for opcion in nodos[nid].get('o', []):
            if len(opcion) > 1 and opcion[1]:
                pendiente.append(str(opcion[1]))
    return vistos


def arreglar_spawn(datos):
    """npc_type y sprite del spawn (hex de lyceum y plantilla) al oficial."""
    cambios = []
    for e in datos.get('spawns', []):
        if e.get('entity_id') != 406 or not e.get('hex'):
            continue
        crudo = bytearray(bytes.fromhex(e['hex']))
        antes = (int.from_bytes(crudo[45:47], 'little'),
                 int.from_bytes(crudo[34:38], 'little'))
        crudo[34:38] = SPRITE_NUEVO.to_bytes(4, 'little')
        crudo[45:47] = NPC_NUEVO.to_bytes(2, 'little')
        assert len(crudo) == 63, len(crudo)
        e['hex'] = bytes(crudo).hex()
        e['npc_type'] = NPC_NUEVO
        e['sprite'] = SPRITE_NUEVO
        cambios.append(('lyceum.json', antes, (NPC_NUEVO, SPRITE_NUEVO)))
    return cambios


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--informe', action='store_true')
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding='utf-8')

    sp = spmsg()
    nuevos, grupos = copiar(RAIZ_NUEVA, sp)
    print('spmsg: %d nodos | arbol nuevo: %d nodos, %d grupos'
          % (len(sp), len(nuevos), len(grupos)))
    if a.informe:
        for k in list(nuevos)[:5]:
            print('  ', k, json.dumps(nuevos[k], ensure_ascii=False)[:130])
        return

    tw = json.loads(TW.read_text(encoding='utf-8'))
    rm = json.loads(RECENT.read_text(encoding='utf-8'))
    ly = json.loads(LYCEUM.read_text(encoding='utf-8'))
    merged = dict(rm.get('nodes', {}))
    merged.update(tw.get('nodes', {}))

    otras = [n.get('root') for n in (rm.get('npcs', []) + tw.get('npcs', []))
             if n.get('root') and n['root'] not in (RAIZ_VIEJA, RAIZ_NUEVA)]
    protegidos = alcanzados(otras, merged)
    viejos = alcanzados([RAIZ_VIEJA], merged) - protegidos
    print('subarbol viejo a borrar: %d nodos (protegidos: %d)'
          % (len(viejos), len(protegidos)))

    marca = dt.datetime.now().strftime('%Y%m%d_%H%M%S')
    RESPALDOS.mkdir(parents=True, exist_ok=True)
    for ruta in (TW, RECENT, LYCEUM):
        shutil.copy2(ruta, RESPALDOS / ('%s.pre-canbao-%s.json' % (ruta.stem, marca)))
    print('respaldos en %s' % RESPALDOS)

    for datos in (tw, rm):
        for nid in viejos:
            datos.get('nodes', {}).pop(nid, None)

    nodos = tw.setdefault('nodes', {})
    duenos_nodo = tw.setdefault('node_owners', {})
    duenos_grupo = tw.setdefault('exchange_owners', {})
    nodos.update(nuevos)
    for nid in nuevos:
        duenos_nodo[nid] = DUENO

    for datos in (tw, rm):
        for npc in datos.get('npcs', []):
            if npc.get('entity_id') == 406:
                npc['root'] = RAIZ_NUEVA
                npc['npc_type'] = NPC_NUEVO
                npc['sprite'] = SPRITE_NUEVO
                duenos_nodo[str(RAIZ_NUEVA)] = DUENO
                print('npc %s (eid 406, en %s) -> raiz %d, tipo %d, sprite %d'
                      % (npc['nombre'], 'tw' if datos is tw else 'recent_mall',
                         RAIZ_NUEVA, NPC_NUEVO, SPRITE_NUEVO))

    ocupados = {g: duenos_grupo[str(g)] for g in grupos if str(g) in duenos_grupo}
    for grupo in grupos:
        duenos_grupo.setdefault(str(grupo), DUENO)
    print('grupos nuevos registrados: %d | compartidos (node_owners manda): %s'
          % (len(grupos), ocupados))

    cambios = arreglar_spawn(ly)
    print('spawn de lyceum actualizado: %s' % cambios)

    TW.write_text(json.dumps(tw, ensure_ascii=False, indent=1), encoding='utf-8')
    RECENT.write_text(json.dumps(rm, ensure_ascii=False, indent=1), encoding='utf-8')
    LYCEUM.write_text(json.dumps(ly, ensure_ascii=False, indent=1), encoding='utf-8')
    print('escrito tw_exchanges.json, recent_mall.json y lyceum.json')


if __name__ == '__main__':
    main()
