"""House-specific client data. Read the latest IGG XML revision, never Global IDs."""
import functools
import os
import pathlib
import re
import sqlite3
import xml.etree.ElementTree as ET

ROOT = pathlib.Path(__file__).resolve().parent.parent
CLEAN_SECONDS_PER_POINT = 180.0  # Online character time; configurable pending IGG capture.
TOKEN_SECONDS = 8 * 60 * 60
TOKEN_COOLDOWN = 180
MAID_TILE = (44, 82)
MAID_SPRITE = 40262  # npc.obd: NPC1062 / house maid, directory npc/n262.
# update3.pak contains ONLY w014/w016, w024/w026, w034/w036.
# Keep a supported diagonal; turn the visible direction 3 through 180 degrees
# to face the doorway/down-left, as confirmed by the user's screenshot.
MAID_DIRECTION = 7
MAID_PORTRAIT = 1062
MAILBOX_TILE = (32, 31)
# default.mpc UPDATE18: event 20..24 -> OPEN_MAKE(3,1,6,5,2).
PRODUCTION = {
    500020: (60060, (19, 29), 29, 3, 695),
    500021: (60078, (16, 27), 27, 1, 693),
    500022: (60058, (10, 24), 26, 6, 691),
    500023: (60068, (12, 19), 31, 5, 696),
    500024: (60067, (17, 16), 28, 2, 694),
}
PRODUCTION_MIRROR = {500023: False, 500024: False}
ORDER_CATEGORIES = {7854: '武器', 7855: '防具', 7856: '工藝',
                    7857: '裁縫', 7858: '烹飪'}
# Sprite, tile and material ID read from the same map records (+22 u16).
RESOURCES = {
    500025: (60195, (28, 16), 329),
    500026: (60222, (32, 17), 305),
    500027: (60174, (35, 19), 317),
    500028: (60161, (38, 21), 281),
    500029: (60176, (42, 22), 293),
}

def idioma_tabla():
    """Idioma de las tablas que corresponde al cliente configurado.

    Sin variables de entorno se usa ``big5``: es la extraccion completa que
    viene con el proyecto y evita que herramientas o pruebas fuera de
    ``start-local.ps1`` vean todas las tablas vacias. El servidor real fija
    ``AO_LOCALE`` para elegir la variante del cliente.
    """
    locale = os.environ.get('AO_LOCALE', '').strip().lower().replace('-', '_')
    protocolo = os.environ.get('AO_CLIENT_PROTOCOL', '').strip().lower()
    if locale.startswith(('zh_cn', 'zh_sg')) or (
            not locale and protocolo.startswith('cn-')):
        return 'gb'
    if locale.startswith(('zh_tw', 'zh_hk')):
        return 'big5'
    if locale:
        return 'eng'
    return 'big5'


def _idiomas_tabla(include_big5, preferido):
    """Idiomas de menor a mayor prioridad.

    Siempre se conserva el ingles como respaldo. En un cliente chino la
    variante china manda, pero las filas que no tradujo se completan desde
    la otra tabla china y desde ``eng``/``setting``.
    """
    if preferido == 'gb':
        orden = ['', 'eng', 'big5', 'gb']
    elif preferido == 'big5':
        orden = ['', 'eng', 'gb', 'big5']
    elif preferido == 'eng':
        orden = ['', 'gb', 'big5', 'eng']
    elif include_big5:
        orden = ['', 'big5', 'eng']
    else:
        orden = ['', 'eng']
    return orden


def _updates_extraidos():
    raiz = ROOT / 'extracted_paks'
    if not raiz.is_dir():
        return []
    updates = []
    for carpeta in raiz.iterdir():
        if not carpeta.is_dir():
            continue
        low = carpeta.name.lower()
        if low == 'data1':
            updates.append((-1, carpeta))
            continue
        match = re.fullmatch(r'update(\d*)', low)
        if match:
            updates.append((int(match.group(1) or 0), carpeta))
    return sorted(updates, key=lambda item: item[0])


def rutas_tabla(name, include_big5=False):
    """Rutas de tabla de menor a mayor prioridad, una por idioma.

    Se toma la ultima version de cada idioma. Asi una tabla china se puede
    completar con las filas de la otra variante sin que una copia antigua
    pise los datos del update mas reciente.
    """
    preferido = idioma_tabla()
    candidatos = []
    updates = _updates_extraidos()
    for idioma in _idiomas_tabla(include_big5, preferido):
        for orden, carpeta in reversed(updates):
            base = carpeta / 'setting'
            if idioma:
                base = base / idioma
            ruta = base / name
            if ruta.is_file():
                candidatos.append(ruta)
                break
    return candidatos


def ruta_tabla(name, include_big5=False):
    """Ruta de mayor prioridad para publicar una tabla al cliente."""
    rutas = rutas_tabla(name, include_big5=include_big5)
    return rutas[-1] if rutas else None


@functools.lru_cache(maxsize=None)
def _xml_rows_merge(name, include_big5, preferido):
    resultado = {}
    for ruta in rutas_tabla(name, include_big5=include_big5):
        try:
            for elemento in ET.parse(ruta).getroot():
                crudo = elemento.get('編號') or elemento.get('编号')
                if crudo is None or not str(crudo).strip().isdigit():
                    continue
                fila = resultado.setdefault(int(crudo), {})
                fila.update(elemento.attrib)
        except (OSError, ET.ParseError):
            continue
    return resultado


def xml_rows(name, include_big5=False):
    """Filas XML del idioma del cliente, completadas desde la otra variante.

    La fusion es por atributo: por ejemplo ``item9.xml`` en ``gb`` no trae
    1.112 filas que si existen en ``big5`` y que el servidor necesita para
    recetas, mascotas y objetos antiguos. Se conservan esas filas y, en las
    filas compartidas, se usa el texto chino preferido sin perder columnas
    que la traduccion no repite.
    """
    return _xml_rows_merge(name, bool(include_big5), idioma_tabla())


@functools.lru_cache(maxsize=None)
def _xml_ascii_names(name, preferido):
    """ASCII item names from every XML variant, parsed once per table.

    `misiones.nombre_item_en` used to walk the nine item tables with
    `xml_row_variants` for every new item, reparsing all XML files each time.
    The first potion of a session spent 1.3 s there (measured 2026-11-30).
    Keep the first ASCII name in the same low-to-high path order that
    `xml_row_variants` returned before, but build the map only once.
    """
    resultado = {}
    for ruta in rutas_tabla(name, include_big5=True):
        try:
            for elemento in ET.parse(ruta).getroot():
                crudo = elemento.get('編號') or elemento.get('编号')
                if crudo is None or not str(crudo).strip().isdigit():
                    continue
                nombre = str(elemento.get('基本名稱') or '').strip()
                if nombre and nombre.isascii():
                    resultado.setdefault(int(crudo), nombre)
        except (OSError, ET.ParseError):
            continue
    return resultado


def xml_ascii_names(name):
    """Cached `{item_id: first ASCII name}` for one item table."""
    return _xml_ascii_names(name, idioma_tabla())


@functools.lru_cache(maxsize=None)
def _xml_row_variants(name, identifier, include_big5, preferido):
    """Todas las versiones de una fila, de menor a mayor prioridad.

    Algunas traducciones omiten lineas de la descripcion que el servidor
    necesita para calcular efectos (por ejemplo, la mejora del cuarto
    intento en la bendicion de Eilian). Conservar las variantes permite
    usar la fila china para mostrar y la big5/inglesa como respaldo
    semantico sin pisar el texto visible.
    """
    filas = []
    for ruta in rutas_tabla(name, include_big5=include_big5):
        try:
            for elemento in ET.parse(ruta).getroot():
                crudo = elemento.get('編號') or elemento.get('编号')
                if crudo is not None and int(crudo) == int(identifier):
                    filas.append(dict(elemento.attrib))
        except (OSError, ET.ParseError, TypeError, ValueError):
            continue
    return tuple(filas)


def xml_row_variants(name, identifier, include_big5=False):
    return _xml_row_variants(name, int(identifier), bool(include_big5),
                             idioma_tabla())


def invalidar_tablas():
    """Limpia la cache compartida; util al cambiar AO_LOCALE en pruebas."""
    _xml_rows_merge.cache_clear()
    _xml_ascii_names.cache_clear()
    _xml_row_variants.cache_clear()


xml_rows.cache_clear = invalidar_tablas
xml_ascii_names.cache_clear = invalidar_tablas


@functools.lru_cache(maxsize=None)
def monster_identity(identifier):
    try:
        row = xml_rows('monster.xml').get(int(identifier))
    except FileNotFoundError:
        row = None
    if row:
        return row['名稱'], int(row['圖號'])
    database = ROOT / 'corpus' / 'content.db'
    with sqlite3.connect(database.resolve().as_uri() + '?mode=ro', uri=True) as connection:
        row = connection.execute('SELECT name,sprite_id FROM monster WHERE id=?',
                                 (str(int(identifier)),)).fetchone()
    if row and row[0] and row[1]:
        return row[0], int(row[1])
    raise ValueError('Missing monster identity: %s' % identifier)

@functools.lru_cache(maxsize=1)
def mercenaries():
    return sorted((dict(row, id=ident) for ident, row in xml_rows('monster.xml').items()
                   if row.get('名稱', '').strip().lower().startswith(
                       ('mercenary', '\u50ad\u5175', '\u4f63\u5175'))
                   and 'brett' not in row.get('名稱', '').lower()
                   and '\u5e03\u96f7\u7279' not in row.get('名稱', '')),
                  key=lambda row: (int(row.get('等級') or 1), -row['id']))

def mercenary_for(player_level):
    candidates = [r for r in mercenaries() if int(r.get('等級') or 1) <= player_level]
    return candidates[-1] if candidates else None

def summon_stats(row):
    def number(key, default=0):
        return int(row.get(key) or default)
    return {
        'nombre': row.get('名稱', 'Mercenary'), 'sprite': number('圖號'),
        'hp': number('HP', 1), 'atk': number('平均攻擊'),
        'def': number('防禦'), 'matk': number('魔攻'), 'mdef': number('魔防'),
        'level': number('等級', 1), 'accuracy': number('精準'),
        'agility': number('靈敏'), 'crit_rate': number('重擊機率'),
        'atk_range': number('攻擊範圍', 1), 'move_speed': number('移動速度', 70),
        'atk_speed': number('攻擊速度', 70),
        'skills': [number('攻擊法術%d' % n) for n in range(1, 5)
                   if number('攻擊法術%d' % n)],
    }

@functools.lru_cache(maxsize=1)
def monster_eggs():
    return {ident: row for i in range(1, 10)
            for ident, row in xml_rows('item%s.xml' % (i if i > 1 else '')).items()
            if row.get('物品類別') == '怪物蛋'}

# Keep these names escaped so this protocol/data bridge is independent of the
# Windows console code page used to launch the server.
_ITEM_CATEGORY = '\u7269\u54c1\u985e\u5225'
_ITEM_NAME = '\u57fa\u672c\u540d\u7a31'
_DYNAMIC_1 = '\u52d5\u614b\u8cc7\u65991'
_USE_FORMULA = '\u4f7f\u7528\u516c\u5f0f'
_EMPTY_CAPTURE_EGG = '\u6293\u5bf5\u7a7a\u86cb'


_DYNAMIC_2 = '\u52d5\u614b\u8cc7\u65992'


@functools.lru_cache(maxsize=1)
def capture_eggs():
    """Released Poke Eggs and their XML capture strength.

    The row is identified by its structural fields, not by ``基本名稱``.
    Chinese clients translate this name (for example ``抓寵空蛋`` or
    ``抓宠空蛋``), so comparing it with the English ``Poke Egg`` made the
    whole capture system disappear under AO_LOCALE=zh_CN.
    """
    result = {}
    for i in range(1, 10):
        rows = xml_rows('item%s.xml' % (i if i > 1 else ''))
        for ident, row in rows.items():
            if (row.get(_ITEM_CATEGORY) != _EMPTY_CAPTURE_EGG
                    or str(row.get(_USE_FORMULA) or '') != '19'):
                continue
            try:
                result[ident] = int(row.get(_DYNAMIC_1) or 0)
            except (TypeError, ValueError):
                continue
    return result


@functools.lru_cache(maxsize=1)
def capture_egg_animation_types():
    """Client capture subtype for each Poke Egg (``dynamic_2`` in item.xml).

    This is not a visual-effect directory. Poke Eggs use subtype 197 to
    select the client's dedicated capture sequence; its artwork lives in
    ``m02.obd`` as ``抓寵-*`` under ``shape/magic/036``.
    """
    result = {}
    for i in range(1, 10):
        rows = xml_rows('item%s.xml' % (i if i > 1 else ''))
        for ident, row in rows.items():
            if (row.get(_ITEM_CATEGORY) != _EMPTY_CAPTURE_EGG
                    or str(row.get(_USE_FORMULA) or '') != '19'):
                continue
            try:
                result[ident] = int(row.get(_DYNAMIC_2) or 197)
            except (TypeError, ValueError):
                result[ident] = 197
    return result


# Compatibility for external callers. The former name was misleading and led
# to 197 being sent as a graphic effect (the sword Splitting Attack AOE).
capture_egg_effects = capture_egg_animation_types


_CATCH_MONSTER_ID = '\u602a\u7269\u7de8\u865f'
_CATCH_PET_ITEM = '\u5bf5\u7269\u7de8\u865f'
_CATCH_PROBABILITY = '\u88dc\u6349\u6a5f\u7387'
_MONSTER_NAME = '\u540d\u7a31'
_MONSTER_SPRITE = '\u5716\u865f'
_MONSTER_LEVEL = '\u7b49\u7d1a'


@functools.lru_cache(maxsize=1)
def monster_catch_probabilities():
    """Base catch probability (out of 10000) from serv_catch.xml."""
    probs = {}
    for row in xml_rows('serv_catch.xml').values():
        try:
            mid = int(row.get(_CATCH_MONSTER_ID) or 0)
            rate = int(row.get(_CATCH_PROBABILITY) or 4000)
        except (TypeError, ValueError):
            continue
        if mid > 0:
            probs[mid] = rate
    return probs


def captured_monster_identity(npc_type):
    """Visible identity and level of one monster from the latest monster.xml."""
    row = xml_rows('monster.xml').get(int(npc_type), {})
    try:
        sprite = int(row.get(_MONSTER_SPRITE) or 0)
    except (TypeError, ValueError):
        sprite = 0
    try:
        level = int(row.get(_MONSTER_LEVEL) or 0)
    except (TypeError, ValueError):
        level = 0
    return {
        'nombre': str(row.get(_MONSTER_NAME) or '').strip(),
        'sprite': sprite,
        'nivel': level,
    }


@functools.lru_cache(maxsize=1)
def capturable_monsters():
    """Official monster template -> captured-pet item mapping.

    ``catch.xml`` is the client catalogue and ``serv_catch.xml`` is its server
    counterpart.  The item selected there is the pet's stat/skill archetype;
    it must not be guessed from words in the monster name.  Monster eggs used
    by the house hatching machine are a different system and are deliberately
    excluded, because not every monster is capturable.
    """
    mappings = {}
    for xml_name in ('catch.xml', 'serv_catch.xml'):
        for row in xml_rows(xml_name).values():
            try:
                mid = int(row.get(_CATCH_MONSTER_ID) or 0)
                pid = int(row.get(_CATCH_PET_ITEM) or 0)
            except (TypeError, ValueError):
                continue
            if mid > 0 and pid > 0:
                # serv_catch.xml is visited last and therefore wins if an old
                # client row and the server row ever disagree.
                mappings[mid] = pid
    return mappings


def capture_chance(strength, hp, hp_max, npc_type=None):
    """Capture percentage from XML base rate, egg modifier and remaining HP.

    Tuned so captures are challenging and not near-100%, requiring strategy
    and weakening the target.
    """
    strength = max(0.0, float(strength or 0))
    maximum = max(1.0, float(hp_max or 1))
    ratio = min(1.0, max(0.0, float(hp or 0) / maximum))
    base_rate = 30.0
    if npc_type:
        sc_rate = monster_catch_probabilities().get(int(npc_type))
        if sc_rate:
            base_rate = float(sc_rate) / 100.0  # e.g. 4000 -> 40.0%, 2000 -> 20.0%, 500 -> 5.0%
    # Egg tier modifier:
    # 30 (Store): 0.40
    # 45 (Leader): 0.50
    # 60 (Craftsman): 0.60
    # 300 (Item Mall): 1.00
    egg_mult = 0.35 + 0.65 * min(1.0, strength / 300.0)
    # Wounded target bonus: from 0.4 at full HP to 1.1 at near-zero HP
    hp_mult = (1.1 - 0.7 * ratio)
    chance = base_rate * egg_mult * hp_mult
    return min(45.0, max(1.0, chance))


def clean_bonus(cleanliness):
    # IGG sub_66A8B0: >100 -> +20%; 90..100 -> +10%; otherwise hidden.
    return 20 if cleanliness > 100 else 10 if cleanliness >= 90 else 0

def blessing_profile(house_level):
    tier = 4 if house_level >= 15 else 3 if house_level >= 12 else 2 if house_level >= 9 else 1
    magic_id = 2291 + tier
    row = xml_rows('magic.xml')[magic_id]
    # magic.xml durations are minutes. No EXP bonus exists on these spells.
    result = {'magic_id': magic_id, 'tier': tier,
              'nombre': row['名稱'], 'duration_seconds': int(row['持續時間']) * 60}
    descripciones = [fila.get('說明', '') for fila in
                     xml_row_variants('magic.xml', magic_id)]
    descripciones.append(row.get('說明', ''))
    desc = '\n'.join(descripciones)
    enhance = re.search(r'4th time.*?by (\d+)%', desc)
    if not enhance:
        salto = re.search(
            r'(?:強化|强化)第\s*4\s*次.*?(?:從|从)\s*(\d+)%\s*'
            r'(?:上升到|上升至|提高到)\s*(\d+)%', desc)
        if salto:
            result['enhance_fourth_pct'] = (
                int(salto.group(2)) - int(salto.group(1)))
    pierce = re.search(r'first hole.*?by (\d+)%', desc)
    if not pierce:
        pierce = re.search(r'打孔第一孔.*?(?:上升|提高)\s*(\d+)%', desc)
    lucky = re.search(r'(\d+)% chance to add', desc)
    if not lucky:
        lucky = re.search(r'(?:幸運錘|幸运锤).*?(\d+)%', desc)
    if enhance and 'enhance_fourth_pct' not in result:
        result['enhance_fourth_pct'] = int(enhance.group(1))
    for key, match in [('enhance_fourth_pct', enhance), ('pierce_first_pct', pierce),
                       ('lucky_extra_pct', lucky)]:
        if match and key not in result:
            result[key] = int(match.group(1))
    return result

def recipe(ident):
    return xml_rows('make.xml', include_big5=True).get(int(ident))


def resource_for(entity_id, player_level):
    """The twelve client house tiers (L), capped at the last defined tier."""
    sprite, tile, first = RESOURCES[entity_id]
    rows = xml_rows('material.xml')
    tiers = [(mid, rows[mid]) for mid in range(first, first + 12)
             if mid in rows and int(rows[mid].get('等級限制') or 1) <= max(1, player_level)]
    mid, row = max(tiers, key=lambda pair: int(pair[1].get('等級限制') or 1))
    return dict(entity_id=entity_id, sprite=int(row.get('圖號') or sprite),
                tile=tile, px=(tile[0] * 32 + 16, tile[1] * 32 + 16),
                material=mid, nombre_visible=row['名稱'])


def producer_order_plan(option, inventory, quantities, last_slot):
    """One complete owned order, never items from equipment/bank/other bags."""
    from collections import Counter
    category = ORDER_CATEGORIES.get(option)
    if category is None:
        return None
    bag = {int(s): int(i) for s, i in inventory.items() if 20 <= int(s) <= last_slot}
    counts = Counter()
    for slot, item in bag.items():
        counts[item] += max(1, int(quantities.get(slot, 1)))
    for row in xml_rows('order.xml').values():
        receipt = int(row.get('訂單原型') or 0)
        if row.get('訂單類別') != category or not receipt or not counts[receipt]:
            continue
        required = Counter({receipt: 1})
        required[int(row['成品編號'])] += int(row['成品數量'])
        if any(counts[item] < qty for item, qty in required.items()):
            continue
        consume = []
        for item, qty in required.items():
            for slot, candidate in sorted(bag.items()):
                if candidate == item:
                    take = min(qty, max(1, int(quantities.get(slot, 1))))
                    consume.append((slot, take))
                    qty -= take
                    if qty == 0:
                        break
        return row, consume
    return None

