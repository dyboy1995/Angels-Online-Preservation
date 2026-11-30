"""Build a read-only offline item index from the CN client, with the server DB as template.

数据来源（2026/11/22 与用户敲定）：
- 主数据 = 当前简中客户端 `D:\\天使之恋Online` 的 setting/gb/item*.xml（简中客户端
  只在 GB 目录携带 item 表，属性名仍为繁体；取每个表所在 pak 编号最高的一版，
  与客户端加载顺序一致），名称/说明/分类/重量/价格/绑定等字段全部取自客户端。
  客户端把活动、等级等前缀放在「原型名稱」，游戏内显示名为「原型名稱+基本名稱」，
  因此中文名按同样规则拼接（旧 items.html 的 name 字段也是 prefix+raw）。
- 服务端 `corpus/content.db` 只保留两个用途：英文原名对照（搜索用），以及补齐
  客户端里已经不存在的少量旧 ID。列名结构沿用该库的 item..item9 模板。
- 简体名按客户端全名（原型名稱+基本名稱）拼接；data/localization/zh_CN.json
  只有基本名稱，因此仅当其中是人工改名（与基本名稱不同）时才覆盖客户端全名，
  其余缺字由客户端名称经 LCMapStringEx 转换补齐。
- 图标：item 表的 原型介面 -> setting/itemicon*.xml -> shape/item/i####.SHP，
  与客户端同一套加载顺序；由 tools/shp_icon.py 解码成 icons/ 下的小 PNG。
  一张图常被成百个道具共用，客户端没收录的旧 ID 留空。
"""
import argparse
import contextlib
import ctypes
import datetime
import functools
import json
import mmap
import os
import pathlib
import re
import sqlite3
import sys
import zlib
import xml.etree.ElementTree as ET


ROOT = pathlib.Path(__file__).resolve().parents[1]
TABLES = ('item', 'item2', 'item3', 'item4', 'item5', 'item6', 'item7', 'item8', 'item9')
CLIENTE_PREDETERMINADO = pathlib.Path(r'D:\天使之恋Online')
sys.path.insert(0, str(ROOT / 'server'))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import paks_cliente
import shp_icon


_PLACEHOLDER = re.compile(r'^(?:/c\$\d+)?%s(?:/c\*)?$', re.IGNORECASE)
_HAN = re.compile(r'[\u3400-\u9fff]')
_JAPANESE_OR_KOREAN = re.compile(r'[\u3040-\u30ff\uac00-\ud7af]')
_COLOR_TAG = re.compile(r'/c(?:\$\d*)?')
_UNUSABLE_DESCRIPTIONS = {'none', 'null'}
_TRADITIONAL_FIXES = str.maketrans('後隻裡髮於', '后只里发于')
_PHRASE_FIXES = (
    (
        '可重复使用的道具，使用后效果时间内，将怪物掉好宝的机率调高至平时的三倍。',
        '可重复使用。有效时间内，将从怪物身上获得稀有物品的几率提高至平时的三倍。',
    ),
    (
        '可重复使用的道具，使用后效果时间内，获得的技能经验值加倍。',
        '可重复使用。有效时间内，击败怪物获得的技能经验值加倍。',
    ),
    ('蒐集', '收集'),
    ('机率', '几率'),
    ('乾淨', '干净'),
    ('乾燥', '干燥'),
    (
        'Open it to get one of the following things randomly:',
        '打开后可随机获得以下物品之一：',
    ),
    (
        'Only characters with level 220 or higher can use it.',
        '仅限220级及以上角色使用。',
    ),
    (
        'Equip to gain a spell effect that increases Skill EXP gained by 100%.',
        '装备后可获得法术效果：技能经验获取量提高100%。',
    ),
)


def normalize_description(value):
    text = str(value or '').replace('\\n', '\n').replace('\\r', '\r').strip()
    if not text or text.casefold() in _UNUSABLE_DESCRIPTIONS or _PLACEHOLDER.fullmatch(text):
        return ''
    return _COLOR_TAG.sub('', text.replace('/c*', '')).replace('%s', '……').strip()


_LCMAP = None


@functools.lru_cache(maxsize=131072)
def to_simplified(value):
    global _LCMAP
    text = str(value or '')
    if not text or not _HAN.search(text):
        return text
    if os.name == 'nt':
        if _LCMAP is None:
            kernel32 = ctypes.WinDLL('kernel32', use_last_error=True)
            _LCMAP = kernel32.LCMapStringEx
            _LCMAP.argtypes = (
                ctypes.c_wchar_p, ctypes.c_uint32, ctypes.c_wchar_p, ctypes.c_int,
                ctypes.c_wchar_p, ctypes.c_int, ctypes.c_void_p, ctypes.c_void_p,
                ctypes.c_void_p,
            )
            _LCMAP.restype = ctypes.c_int
        output = ctypes.create_unicode_buffer(len(text) * 2 + 16)
        written = _LCMAP(
            'zh-CN', 0x02000000, text, len(text), output, len(output),
            None, None, None,
        )
        if not written:
            raise ctypes.WinError(ctypes.get_last_error())
        text = output.value[:written]
    text = text.translate(_TRADITIONAL_FIXES)
    for original, replacement in _PHRASE_FIXES:
        text = text.replace(original, replacement)
    return text


def looks_chinese(value):
    text = str(value or '')
    han = len(_HAN.findall(text))
    latin = len(re.findall(r'[A-Za-z]', text))
    return bool(han) and not _JAPANESE_OR_KOREAN.search(text) and latin <= han * 4 + 20


def chinese_or(value):
    """繁体客户端文本转简体；不是中文就返回空。"""
    text = str(value or '')
    if not looks_chinese(text):
        return ''
    return to_simplified(text)


@functools.lru_cache(maxsize=8192)
def localize_official_description(value):
    text = normalize_description(value)
    if not looks_chinese(text):
        return ''
    return to_simplified(text)


def read_client_items(client):
    """{编号: (表名, 属性字典)}，取每个 item 表在 pak 编号最高一版的内容。

    与 paks_cliente.asegurar_extraidos 同样的选取规则：pak 编号越高越新，
    客户端按编号从低到高覆盖加载。简中客户端的 item 表在 setting/gb/（2026/11/22
    实测，data1..update29 全部如此；属性名仍是繁体，值已是简体），big5 作为
    其他客户端的兜底。客户端 loose setting/ 目前没有 item 表（只有 skill/msg
    等），所以只读 pak。
    """
    client = pathlib.Path(client)
    if not client.is_dir():
        return {}
    paks = sorted(
        (path for path in client.iterdir()
         if path.suffix.lower() == '.pak' and paks_cliente.numero(path.name) >= -1),
        key=lambda path: paks_cliente.numero(path.name),
    )
    latest = {}
    for pak in paks:
        try:
            with pak.open('rb') as stream, mmap.mmap(
                    stream.fileno(), 0, access=mmap.ACCESS_READ) as data:
                for name, _, compressed, _, offset in paks_cliente._directorio(data):
                    normalized = name.lower().replace('\\', '/')
                    if (normalized.startswith(('setting/gb/', 'setting/big5/'))
                            and pathlib.PurePosixPath(normalized).stem in TABLES):
                        latest[normalized] = (pak, compressed, offset)
        except (OSError, ValueError, zlib.error):
            continue
    items = {}
    for table in TABLES:
        entry = (latest.get(f'setting/gb/{table}.xml')
                 or latest.get(f'setting/big5/{table}.xml'))
        if entry is None:
            continue
        pak, compressed, offset = entry
        try:
            with pak.open('rb') as stream:
                stream.seek(offset)
                raw = zlib.decompress(stream.read(compressed), -15)
            root = ET.fromstring(raw)
        except (OSError, ValueError, zlib.error, ET.ParseError):
            continue
        for row in root:
            identifier = row.get('編號', '')
            if identifier.isdigit() and identifier not in items:
                items[identifier] = (table, dict(row.attrib))
    return items


def load_fallbacks(path):
    path = pathlib.Path(path)
    if not path.is_file():
        return {}
    data = json.loads(path.read_text(encoding='utf-8'))
    return {
        normalize_description(source): str(translation)
        for source, translation in data.get('by_source', {}).items()
    }


def fallback_description(value):
    text = normalize_description(value)
    if not text:
        return ''
    match = re.fullmatch(
        r'\(equipment level limited to Lv (\d+)\)', text, re.IGNORECASE)
    if match:
        return f'（装备等级限制：Lv {match.group(1)}）'
    match = re.fullmatch(
        r'Lv (\d+) Zionic (Armor|weapon)\.\s*'
        r'\(equipment level limited to Lv (\d+)\)',
        text, re.IGNORECASE | re.DOTALL,
    )
    if match:
        kind = '护甲' if match.group(2).casefold() == 'armor' else '武器'
        return f'Lv {match.group(1)} Zionic {kind}。\n（装备等级限制：Lv {match.group(3)}）'
    match = re.fullmatch(r'Lv (\d+) special ride\.', text, re.IGNORECASE)
    if match:
        return f'Lv {match.group(1)} 特殊坐骑。'
    match = re.fullmatch(r'Level (\d+) special mount\.', text, re.IGNORECASE)
    if match:
        return f'Lv {match.group(1)} 特殊坐骑。'
    match = re.fullmatch(r'A special ride with Level (\d+) stats\.', text, re.IGNORECASE)
    if match:
        return f'拥有 Lv {match.group(1)} 属性的特殊坐骑。'
    match = re.fullmatch(
        r'A Lv (\d+) special ride\. Requires Lv (\d+) and above\.', text, re.IGNORECASE)
    if match:
        return f'Lv {match.group(1)} 特殊坐骑，需 Lv {match.group(2)} 以上。'
    return ''


def localize_description(client, server, fallbacks):
    """说明优先级：客户端官方中文 > 服务端英文的已知翻译 > 客户端文本 > 缺。"""
    official_text = localize_official_description(client)
    if official_text:
        return official_text
    text = ''
    for candidate in (server, client):
        text = normalize_description(candidate)
        if not text:
            continue
        if text in fallbacks:
            return fallbacks[text]
        translated = fallback_description(text)
        if translated:
            return translated
        if looks_chinese(text):
            return to_simplified(text)
        break
    if text:
        return '暂无官方中文说明。'
    return ''


# 装备数值摘要：客户端属性 -> 简短标签（用于说明下方的一行属性）。
_CLIENT_ATTR_LABELS = (
    ('平均攻擊', '攻击'), ('防禦', '防御'), ('魔攻', '魔攻'), ('魔防', '魔防'),
    ('精準', '精准'), ('靈敏', '灵敏'), ('HP', 'HP'), ('MP', 'MP'),
    ('重擊機率', '重击'), ('攻擊速度', '攻速'), ('移動速度', '移速'),
    ('火焰攻擊', '火攻'), ('寒冰攻擊', '冰攻'), ('雷電攻擊', '雷攻'),
    ('腐蝕攻擊', '腐攻'), ('火焰防禦', '火防'), ('寒冰防禦', '冰防'),
    ('雷電防禦', '雷防'), ('腐蝕防禦', '腐防'), ('負重', '负重'), ('耐久', '耐久'),
)
# 服务端 content.db 的英文列名版本（仅补齐客户端没有的旧 ID）。
_SERVER_ATTR_LABELS = (
    ('atk_avg', '攻击'), ('def', '防御'), ('matk', '魔攻'), ('mdef', '魔防'),
    ('accuracy', '精准'), ('agility', '灵敏'), ('hp', 'HP'), ('mp', 'MP'),
    ('crit_rate', '重击'), ('atk_speed', '攻速'), ('move_speed', '移速'),
    ('火焰攻擊', '火攻'), ('寒冰攻擊', '冰攻'), ('雷電攻擊', '雷攻'),
    ('腐蝕攻擊', '腐攻'), ('res_fire', '火防'), ('res_ice', '冰防'),
    ('res_lightning', '雷防'), ('res_corrosion', '腐防'), ('負重', '负重'),
    ('耐久', '耐久'),
)


def attribute_summary(row, mapping):
    parts = []
    for key, label in mapping:
        value = str(row.get(key) or '').strip()
        if not value or value == '0':
            continue
        parts.append(f'{label} {value}')
    if not parts:
        return ''
    return to_simplified(' · '.join(parts))


def _clean_text(value):
    return re.sub(r'\s+', ' ', str(value or '')).strip()


def _english_name(name, prefix):
    name = _clean_text(name)
    prefix = _clean_text(prefix)
    if not name:
        return ''
    if prefix and prefix.casefold() not in name.casefold():
        return _clean_text(f'{prefix} {name}')
    return name


_CJK = re.compile(r'[\u3400-\u9fff\u3040-\u30ff\uac00-\ud7af]')


def display_name(prefix, base):
    """客户端显示名：原型名稱 + 基本名稱（中文直接相连，西文用空格分隔）。

    客户端道具表把「仲夏海滩」这类活动/等级前缀放在原型名稱，基本名稱只存
    「附魔服饰券」。游戏内提示框显示的是两者拼接后的全名，所以目录也必须
    拼接，否则按游戏里看到的名字搜不到对应条目。
    """
    prefix = re.sub(r'\s+', ' ', str(prefix or '')).strip()
    base = re.sub(r'\s+', ' ', str(base or '')).strip()
    if not base:
        return prefix
    if not prefix or prefix.casefold() in base.casefold():
        return base
    if _CJK.search(prefix) or _CJK.search(base):
        return f'{prefix}{base}'
    return f'{prefix} {base}'


def _shared_fields(kind, level, quality, weight, price, sell, attribs, server_row):
    row = {}
    if kind:
        row['kind'] = kind
    if level:
        row['level'] = str(level)
    if quality:
        row['quality'] = str(quality)
    if weight not in (None, ''):
        row['weight'] = str(weight)
    if price not in (None, ''):
        row['price'] = str(price)
    if sell not in (None, ''):
        row['sell'] = str(sell)
    if str(attribs.get('不可交易') or server_row.get('不可交易') or '') == '是':
        row['notrade'] = 1
    if str(attribs.get('裝備綁定') or server_row.get('裝備綁定') or '') == '是':
        row['bind'] = 1
    if str(attribs.get('可堆疊') or server_row.get('可堆疊') or '') == '是':
        row['stack'] = 1
    return row


def item_from_client(identifier, table, attribs, server, translations, fallbacks,
                     icons=None):
    """客户端行 + 服务端对照（英文名、兜底等级/价格）。server 为 None 表示服务端库里没有。"""
    server_row = server[1] if server else {}
    name = _clean_text(attribs.get('基本名稱'))
    client_prefix = _clean_text(attribs.get('原型名稱'))
    official = _clean_text(translations.get(str(identifier)))
    # 官方映射表只保存基本名稱；客户端游戏内显示的是原型名稱 + 基本名稱。
    # 只有人工改过的映射（与基本名稱不同）才优先，否则按客户端全名显示。
    if official and official != name:
        chinese = official
    else:
        chinese = chinese_or(display_name(client_prefix, name)) or official or chinese_or(name)
    english = _english_name(
        server_row.get('基本名稱'), server_row.get('原型名稱'))
    if not english and client_prefix and not _HAN.search(client_prefix):
        english = client_prefix
    item = {
        'id': int(identifier),
        'zh': chinese,
        'en': english,
        'kind': str(attribs.get('物品類別') or server_row.get('物品類別') or '') or '未分类',
        'level': str(attribs.get('等級限制') or attribs.get('物品等級')
                     or server_row.get('等級限制') or server_row.get('物品等級') or ''),
        'quality': str(attribs.get('顏色') or server_row.get('顏色') or ''),
        'description': localize_description(
            attribs.get('說明定義') or '', server_row.get('說明定義') or '', fallbacks),
        'table': table,
    }
    icon = (icons or {}).get(str(attribs.get('原型介面') or server_row.get('原型介面') or ''))
    if icon:
        item['icon'] = icon
    item.update(_shared_fields(
        item['kind'], item['level'], item['quality'],
        attribs.get('重量') or server_row.get('weight'),
        attribs.get('價格') or server_row.get('price'),
        attribs.get('收購價格') or server_row.get('收購價格'),
        attribs, server_row,
    ))
    if not server:
        item['noserver'] = 1
    summary = attribute_summary(attribs, _CLIENT_ATTR_LABELS)
    if summary:
        item['attrs'] = summary
    return item


def item_from_server(identifier, table, row, translations, fallbacks, icons=None):
    """服务端独有的旧 ID（客户端已删）：沿用 content.db 的列结构。"""
    item = {
        'id': int(identifier),
        'zh': _clean_text(translations.get(str(identifier), '')),
        'en': _english_name(row.get('基本名稱'), row.get('原型名稱')),
        'kind': str(row.get('物品類別') or '') or '未分类',
        'level': str(row.get('等級限制') or row.get('物品等級') or ''),
        'quality': str(row.get('顏色') or ''),
        'description': localize_description('', row.get('說明定義') or '', fallbacks),
        'table': table,
        'client_missing': 1,
    }
    icon = (icons or {}).get(str(row.get('原型介面') or ''))
    if icon:
        item['icon'] = icon
    item.update(_shared_fields(
        item['kind'], item['level'], item['quality'],
        row.get('weight'), row.get('price'), row.get('收購價格'),
        row, row,
    ))
    summary = attribute_summary(row, _SERVER_ATTR_LABELS)
    if summary:
        item['attrs'] = summary
    return item


def read_items(database, catalog, client_items=None, fallbacks=None, icons=None):
    """客户端为主、服务端补齐的完整道具目录，按 ID 升序。"""
    translations = json.loads(catalog.read_text(encoding='utf-8'))['item']
    client_items = client_items or {}
    fallbacks = fallbacks or {}
    server_rows = {}
    with contextlib.closing(sqlite3.connect(database.resolve().as_uri() + '?mode=ro', uri=True)) as connection:
        connection.row_factory = sqlite3.Row
        for table in TABLES:
            for record in connection.execute(f'SELECT * FROM "{table}"'):
                row = dict(record)
                identifier = str(row.get('id', ''))
                if not identifier.isdigit():
                    continue
                server_rows.setdefault(int(identifier), (table, row))
    items = {}
    for identifier, value in client_items.items():
        # read_client_items 返回 (表名, 属性)；手写的字典测试/调用允许省略表名。
        table, attribs = value if isinstance(value, tuple) else ('', value)
        ident = int(identifier)
        items[ident] = item_from_client(
            ident, table, attribs, server_rows.get(ident),
            translations, fallbacks, icons,
        )
    for identifier, (table, row) in server_rows.items():
        if identifier not in items:
            items[identifier] = item_from_server(
                identifier, table, row, translations, fallbacks, icons,
            )
    return sorted(items.values(), key=lambda row: row['id'])


def default_client():
    """当前客户端位置；不在默认位置时交给服务端同一套查找逻辑。"""
    if CLIENTE_PREDETERMINADO.is_dir():
        return CLIENTE_PREDETERMINADO
    try:
        import cliente_local
        return cliente_local.ruta_cliente()
    except Exception:
        return CLIENTE_PREDETERMINADO


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--database', type=pathlib.Path, default=ROOT / 'corpus/content.db')
    parser.add_argument('--catalog', type=pathlib.Path, default=ROOT / 'data/localization/zh_CN.json')
    parser.add_argument('--output', type=pathlib.Path, default=ROOT / 'data/localization/items.zh-CN.html')
    parser.add_argument(
        '--json-output', type=pathlib.Path, default=None,
        help='同时导出的原始数据 JSON（默认与 --output 同名的 .json）')
    parser.add_argument('--client', type=pathlib.Path, default=None)
    parser.add_argument(
        '--fallbacks', type=pathlib.Path,
        default=ROOT / 'tools/item_description_fallbacks_zh_cn.json',
    )
    parser.add_argument(
        '--icons-dir', type=pathlib.Path, default=None,
        help='图标 PNG 输出目录（默认与 --output 同级的 icons/）')
    parser.add_argument('--no-client', action='store_true')
    args = parser.parse_args()
    client = args.client or default_client()
    json_output = args.json_output or args.output.with_suffix('.json')
    icons, shapes = {}, {}
    if not args.no_client:
        if not shp_icon.pillow_available():
            print('警告：未安装 Pillow，目录将不含图标（pip install pillow 后重建）', file=sys.stderr)
        else:
            try:
                icons, shapes = shp_icon.read_client_icons(client)
            except Exception as error:      # 图标是可选装饰，坏了也照样出目录
                print(f'警告：无法读取客户端图标（{error}），目录将不含图标', file=sys.stderr)
    client_items = {} if args.no_client else read_client_items(client)
    items = read_items(
        args.database, args.catalog, client_items, load_fallbacks(args.fallbacks), icons)
    data = json.dumps(items, ensure_ascii=False, separators=(',', ':')).replace('<', '\\u003c')
    template = (ROOT / 'tools/item_catalog_zh_cn.html').read_text(encoding='utf-8')
    output = template.replace('__GENERATED_AT__', datetime.datetime.now().strftime('%Y-%m-%d %H:%M'))
    output = output.replace('__ITEM_DATA__', data)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    temporary = args.output.with_suffix('.tmp')
    temporary.write_text(output, encoding='utf-8')
    temporary.replace(args.output)
    json_output.parent.mkdir(parents=True, exist_ok=True)
    json_output.write_text(
        json.dumps(items, ensure_ascii=False, separators=(',', ':')),
        encoding='utf-8',
    )
    icon_report = ''
    if icons:
        destination = args.icons_dir or (args.output.parent / 'icons')
        try:
            written, missing = shp_icon.export_icons(
                shapes, {row['icon'] for row in items if row.get('icon')}, destination)
        except ImportError:
            icon_report = '; icons skipped (Pillow not installed)'
        else:
            icon_report = f'; {written} icons in {destination}' + (
                f' ({missing} unreadable)' if missing else '')
    print(
        f'{len(items)} items; {sum(bool(row["zh"]) for row in items)} CN names; '
        f'{sum(bool(row.get("description")) and row["description"] != "暂无官方中文说明。" for row in items)} CN descriptions; '
        f'{sum(not row.get("description") for row in items)} without description; '
        f'{sum(row.get("description") == "暂无官方中文说明。" for row in items)} pending translation; '
        f'{sum(bool(row.get("noserver")) for row in items)} client-only ids; '
        f'{sum(bool(row.get("icon")) for row in items)} with icon; '
        f'{args.output} + {json_output}{icon_report}'
    )


if __name__ == '__main__':
    main()
