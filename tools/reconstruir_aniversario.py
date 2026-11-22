"""Reconstruye las conversaciones de los NPC de aniversario y del扭蛋 con
los arboles nativos del cliente CN (spmsg.xml), verificados contra la captura
del oficial del 2026-11-23.

Captura (mundo_004121_720016) -> spmsg:
  扭蛋兑换专员 (8814): raiz 504131
      504132 兑换券 -> nodo 2004003 (mid 504134)
          504135 武器/防具/坐骑 -> grupo 4
          504136 机甲/齿轮/核心 -> grupo 5
          504137 家具/装扮/附魔 -> grupo 6
          504138 法术V卷轴/饰品 -> grupo 7
          504139 强化道具/加倍卡 -> nodo 2004009 (mid 513800)
              513801 31星以上 -> 630 | 513802 20~30星 -> 515
              513803 19星以下 -> 514 | 514463 其他兑换券 -> 549
          5366 下一页 -> nodo 2007867 (mid 504134, segunda pagina)
      504133 集点券 -> nodo 2004004 (mid 504134)
          504142 装备类 -> 9 | 504141 宝石 -> 10 | 504140 一般道具 -> 11
      504574 -> grupo 25 | 504830 -> grupo 38 | 5020 离开
  周年庆天使 (14771): el oficial tiene SEIS raices (una por onda):
      514661 -> 683 (第一波徽章) | 514662 -> 684 (第二波武器)
      514663 -> 685 (第三波防具) | 514664 -> 686 | 514665 -> 687
      514666 -> todas las ondas
  En la captura, el NPC de (168,85) sirvio 684 y el de (165,86) sirvio 685:
  se les asigna 514662 y 514663 respectivamente.

    python tools/reconstruir_aniversario.py            # aplica
    python tools/reconstruir_aniversario.py --informe  # solo muestra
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
RESPALDOS = RAIZ / 'data' / 'backups'
RAIZ_FORTUNIA = 504131
# entidad -> (raiz, nombre propietario)
ANIVERSARIO = {71410141: (514662, 'Anniversary Angel'),    # (168,85) 第二波武器
               71410010: (514663, 'Anniversary Angel')}    # (165,86) 第三波防具
DUEÑO_FORTUNIA = 'Fortunia'


def spmsg():
    """id -> {mensaje, cara, opciones, grupo, siguiente} cortando por <對話."""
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
        siguiente = re.search(r'\s下一句="(\d+)"', bloque)
        nodos[int(cab.group(1))] = dict(
            mensaje=int(cab.group(2)),
            cara=int(cara.group(1)) if cara else 0,
            opciones=[(int(a), int(b)) for a, b in
                      re.findall(r'<選項\s+訊息="(\d+)"\s+下一句="(\d+)"', bloque)],
            grupo=int(grupo.group(1)) if grupo else None,
            siguiente=int(siguiente.group(1)) if siguiente else None)
    return nodos


def copiar(raiz, sp):
    """Subarbol oficial -> nodos locales + grupos usados."""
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
            # Nodo solo-texto ("2026商城纪念金币和银币？"): se muestra y sigue.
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


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--informe', action='store_true')
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding='utf-8')

    sp = spmsg()
    print('spmsg: %d nodos' % len(sp))

    tw = json.loads(TW.read_text(encoding='utf-8'))
    rm = json.loads(RECENT.read_text(encoding='utf-8'))
    merged = dict(rm.get('nodes', {}))
    merged.update(tw.get('nodes', {}))

    # plan
    planes = [(DUEÑO_FORTUNIA, RAIZ_FORTUNIA)] + \
             [(nombre, raiz) for raiz, nombre in ANIVERSARIO.values()]
    copiados, grupos_por_dueno = {}, {}
    for dueno, raiz in planes:
        if raiz not in sp:
            raise SystemExit('spmsg no tiene la raiz %d' % raiz)
        nodos, grupos = copiar(raiz, sp)
        copiados[raiz] = (dueno, nodos)
        grupos_por_dueno.setdefault(dueno, set()).update(grupos)
        print('raiz %-7d (%s): %d nodos, grupos %s'
              % (raiz, dueno, len(nodos), sorted(grupos)))

    # proteccion: no borrar nodos que otro NPC siga usando
    otras_raices = [n.get('root') for n in (rm.get('npcs', []) + tw.get('npcs', []))
                    if n.get('root') and n['root'] not in
                    (RAIZ_FORTUNIA, 514662, 514663)]
    protegidos = alcanzados(otras_raices, merged)
    viejos = alcanzados([RAIZ_FORTUNIA], merged) - {str(RAIZ_FORTUNIA)} - protegidos
    print('nodos viejos del arbol de 扭蛋 a borrar: %d (protegidos por otros NPC: %d)'
          % (len(viejos), len(protegidos)))

    if a.informe:
        for raiz, (dueno, nodos) in copiados.items():
            print('raiz %d ejemplo:' % raiz)
            for k in list(nodos)[:3]:
                print('   ', k, json.dumps(nodos[k], ensure_ascii=False)[:160])
        return

    marca = dt.datetime.now().strftime('%Y%m%d_%H%M%S')
    RESPALDOS.mkdir(parents=True, exist_ok=True)
    for ruta in (TW, RECENT):
        shutil.copy2(ruta, RESPALDOS / ('%s.pre-aniversario-%s.json' % (ruta.stem, marca)))

    for datos in (tw, rm):
        for nid in viejos:
            datos.get('nodes', {}).pop(nid, None)

    nodos_tw = tw.setdefault('nodes', {})
    duenos_nodo = tw.setdefault('node_owners', {})
    duenos_grupo = tw.setdefault('exchange_owners', {})
    for raiz, (dueno, nodos) in copiados.items():
        nodos_tw.update(nodos)
        for nid in nodos:
            duenos_nodo[nid] = dueno
        duenos_nodo[str(raiz)] = dueno
    for dueno, grupos in grupos_por_dueno.items():
        for grupo in grupos:
            duenos_grupo[str(grupo)] = dueno

    # raices de los NPC de aniversario
    for npc in tw.get('npcs', []):
        if npc.get('entity_id') in ANIVERSARIO:
            raiz, nombre = ANIVERSARIO[npc['entity_id']]
            npc['root'] = raiz
            duenos_nodo[str(raiz)] = nombre
            print('npc %s (eid %d, tile %s) -> raiz %d'
                  % (npc['nombre'], npc['entity_id'], npc.get('tile'), raiz))

    TW.write_text(json.dumps(tw, ensure_ascii=False, indent=1), encoding='utf-8')
    RECENT.write_text(json.dumps(rm, ensure_ascii=False, indent=1), encoding='utf-8')
    print('escrito %s y %s' % (TW.name, RECENT.name))
    print('grupos por dueno: %s' % {k: sorted(v) for k, v in grupos_por_dueno.items()})


if __name__ == '__main__':
    main()
