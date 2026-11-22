"""Compile the native item mall catalog from the CN client's own mall.xml.

2026/11/22 商城重构（用户要求"使用CN客户端里面的道具ID"）：

目录主体 = 当前简中客户端 `D:\\天使之恋Online` pak 内的 `setting/gb/mall.xml`
（官方简中商城，979 条，分类/标志位/价格全部是 CN 官方口径，客户端按道具编号
自查 item 表显示，全部为简体中文）。

旧目录（tools/audit_item_mall_sources.py 编译的 TW 时代快照）里，本服验证过、
且 CN 客户端能正常显示简体中文的商品予以保留：金牛座职业福袋 80489..80495
（补齐 CN 目录缺失的福袋热门/武器/防具页签）、新手礼盒 81972、十级红蓝药水
74136..74155。其余 TW 采集商品被替换：4 个道具（82270/82408/82660/82872）在
CN 客户端中根本不存在，2 个是客户端未翻译的英文行（12876/12877 Lucky Bag，
即商城里那个"Dragon EggLucky Bag"），10 个是客户端的日文残留行（XXの卵）。

运行时行为不变：server/item_mall.py 仍打包 0x005F；道具编号 < 40001 的客户端
限制（FUN_0061f700）与 7+57*n 的包体积上限都在此校验。
"""
import argparse
import json
import mmap
import pathlib
import shutil
import sys
import zlib
import xml.etree.ElementTree as ET
from collections import Counter

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'server'))
sys.path.insert(0, str(ROOT / 'tools'))
import paks_cliente
from build_item_catalog_zh_cn import looks_chinese

CLIENTE_PREDETERMINADO = pathlib.Path(r'D:\天使之恋Online')
BACKUP = ROOT / 'data/backups/item_mall.tw-era.json'
CLIENTE_ID_MAXIMO = 40000   # 客户端 0x005F 处理（FUN_0061f700）丢弃 id >= 40001
PACKET_BYTES_MAX = 65500    # 0x005F: 7 字节头 + 每行 57 字节
_FLAG_BITS = (
    ('最新商品', 0x01), ('熱賣商品', 0x02), ('立即計時', 0x08), ('限時特賣', 0x10),
    ('買就送', 0x20), ('限時搶購', 0x40), ('限量搶購', 0x80),
    ('每人一次', 0x100), ('不可贈送', 0x200),
)
# 保留的旧目录补充商品；必须能在 CN 客户端里显示简体名称。
KEEP_ITEM_RANGES = (range(80489, 80496), range(74136, 74156), (81972,))


def _read_mall_table(client):
    """客户端 loose setting/gb 优先，其次 pak 编号最高的 setting/gb|big5 版本。"""
    loose = pathlib.Path(client) / 'setting' / 'gb' / 'mall.xml'
    if loose.is_file():
        return ET.fromstring(loose.read_bytes()), str(loose)
    paks = sorted(
        (path for path in pathlib.Path(client).iterdir()
         if path.suffix.lower() == '.pak' and paks_cliente.numero(path.name) >= -1),
        key=lambda path: paks_cliente.numero(path.name))
    latest = None
    for pak in paks:
        try:
            with pak.open('rb') as stream, mmap.mmap(
                    stream.fileno(), 0, access=mmap.ACCESS_READ) as data:
                for name, _, compressed, _, offset in paks_cliente._directorio(data):
                    normalized = name.lower().replace('\\', '/')
                    if normalized not in ('setting/gb/mall.xml', 'setting/big5/mall.xml'):
                        continue
                    folder = normalized.split('/')[1]
                    rank = (0 if folder == 'gb' else 1, paks_cliente.numero(pak.name))
                    if latest is None or rank > latest[0]:
                        latest = (rank, pak, compressed, offset, normalized)
        except (OSError, ValueError, zlib.error):
            continue
    if latest is None:
        raise FileNotFoundError(f'客户端 {client} 里没有 setting/gb/mall.xml')
    _, pak, compressed, offset, normalized = latest
    with pak.open('rb') as stream:
        stream.seek(offset)
        raw = zlib.decompress(stream.read(compressed), -15)
    return ET.fromstring(raw), f'{pak.name} {normalized}'


def _flags(node):
    return sum(bit for attr, bit in _FLAG_BITS if node.get(attr) == '是')


def compile_rows(root, defines):
    rows = []
    for node in root:
        ident = node.get('編號') or ''
        if not ident.isdigit():
            continue  # DEFINE/标志定义行与一条旧版英文属性遗留行
        category_name = node.get('分類類別') or ''
        if category_name not in defines:
            raise ValueError(f'商品 {ident} 的分类 {category_name!r} 不在客户端 DEFINE 里')
        price = int(node.get('售價') or 0)
        special_price = int(node.get('特價') or 0)
        if price <= 0 and special_price <= 0:
            continue  # 无价格的行在运行时永远买不了，只会占目录体积
        rows.append(dict(
            id=int(ident),
            item=int(node.get('道具編號') or 0),
            flags=_flags(node),
            sort=int(node.get('排序') or 0),
            category=defines[category_name],
            quantity=int(node.get('數量') or 1),
            price=price,
            special_price=special_price,
            duration=int(node.get('有效期限') or 0),
            start=node.get('上架時間', ''),
            end=node.get('下架時間', ''),
            limit=0,
            gift=int(node.get('贈品') or 0),
            gift_quantity=int(node.get('贈品數量') or 0),
        ))
    return rows


def _displayable_chinese(entry):
    if entry is None:
        return False
    return looks_chinese(entry[1].get('基本名稱') or '')


def keep_additions(old_rows, client_items):
    """旧目录里值得保留、且 CN 客户端能正常显示的补充商品。"""
    keep = {item for group in KEEP_ITEM_RANGES for item in group}
    kept, dropped = [], []
    for row in old_rows:
        if row['item'] not in keep:
            continue
        if _displayable_chinese(client_items.get(str(row['item']))):
            kept.append(row)
        else:
            dropped.append(row['item'])
    return kept, dropped


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--client', type=pathlib.Path, default=CLIENTE_PREDETERMINADO)
    parser.add_argument(
        '--output', type=pathlib.Path,
        default=ROOT / 'server/plantillas/item_mall.json')
    args = parser.parse_args()

    from build_item_catalog_zh_cn import read_client_items

    root, source = _read_mall_table(args.client)
    defines = {
        key: int(value)
        for node in root if node.tag == 'DEFINE'
        for key, value in node.attrib.items() if value.isdigit()
    }
    rows = compile_rows(root, defines)

    client_items = read_client_items(args.client)
    missing = sorted({row['item'] for row in rows if str(row['item']) not in client_items})
    if missing:
        raise ValueError(f'CN 官方商城引用了客户端 item 表没有的道具: {missing}')

    old = json.loads(args.output.read_text(encoding='utf-8'))
    additions, dropped = keep_additions(old['rows'], client_items)
    cn_keys = {(row['item'], row['category']) for row in rows}
    additions = [row for row in additions if (row['item'], row['category']) not in cn_keys]

    all_rows = rows + additions
    ids = [row['id'] for row in all_rows]
    if len(ids) != len(set(ids)):
        raise ValueError('商品 ID 重复')
    if any(not 0 < ident <= CLIENTE_ID_MAXIMO for ident in ids):
        raise ValueError('商品 ID 超出客户端 0x005F 表上限 40000')
    if 7 + 57 * len(all_rows) > PACKET_BYTES_MAX:
        raise ValueError('目录超出 0x005F 包体积上限')

    data = dict(
        source=str(source),
        client=str(args.client),
        historical_rows=len(old['rows']),
        superseded=(
            '2026/11/22 重构：目录主体替换为 CN 客户端 setting/gb/mall.xml；'
            'TW 时代目录（tools/audit_item_mall_sources.py 编译）备份在 '
            'data/backups/item_mall.tw-era.json。保留的补充商品见 keep_additions。'),
        recent_source=old.get('recent_source', 'plantillas/recent_mall.json'),
        purchases_enabled=old.get('purchases_enabled', True),
        initial_angel_gold=old.get('initial_angel_gold', 1000000),
        excluded=old.get('excluded', []),
        rows=all_rows,
        top_sale=old.get('top_sale', dict(
            source='local completed purchases over 30 days', days=30, limit=10)),
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    if not BACKUP.exists():
        BACKUP.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(args.output, BACKUP)

    temporary = args.output.with_suffix('.tmp')
    temporary.write_text(json.dumps(data, ensure_ascii=True) + '\n', encoding='utf8')
    temporary.replace(args.output)

    print(f'mall.xml 来源: {source}')
    print(f'CN 官方商品: {len(rows)}（分类 {dict(sorted(Counter(r["category"] for r in rows).items()))}）')
    print(f'保留补充商品: {len(additions)} 条 / {len({r["item"] for r in additions})} 个道具'
          f'（丢弃 {len(dropped)} 条: {sorted(set(dropped))}）')
    print(f'目录合计: {len(all_rows)} 条，包体积 {7 + 57 * len(all_rows)} B')
    print(f'旧目录备份: {BACKUP}')
    print(f'输出: {args.output}')


if __name__ == '__main__':
    main()
