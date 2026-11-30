"""Iconos de objeto (shape/item/i####.SHP) sacados de los .pak del cliente.

Los iconos NO se llaman como el objeto: `setting/itemicon*.xml` traduce el id
de icono (la columna 原型介面 de las tablas item*) al archivo de forma, y una
misma forma la comparten decenas de objetos. El cliente carga los itemicon en
orden (itemicon.xml, itemicon1.xml, itemicon2...), asi que el ultimo que trae
un id manda; se comprobo contra la extraccion publica de angelsonline.wiki:
32.480 objetos, 0 discrepancias.

Formato TLHS (comprobado pixel a pixel contra los PNG publicados):
- cabecera: ancho en 20, alto en 24, offset de datos en 44, paleta en 64
  (256 colores RGB565 = 512 bytes).
- tabla de `alto` offsets de fila a partir de 80; cada fila es una lista de
  tramos terminada en x == -1.
- cada tramo es (longitud:int16, x:int16, offset:int32): `longitud` bytes de
  indices de paleta consecutivos que se pintan desde `x`. El indice 0 es
  transparente.
"""
from __future__ import annotations

import mmap
import pathlib
import struct
import sys
import xml.etree.ElementTree as ET
import zlib

RAIZ = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / 'server'))
import paks_cliente

CLIENTE_PREDETERMINADO = pathlib.Path(r'D:\天使之恋Online')
TABLAS_ICONOS = ('itemicon.xml', 'itemicon1.xml', 'itemicon2.xml',
                 'itemicon3.xml', 'itemicon4.xml', 'itemicon5.xml')


def default_client() -> pathlib.Path:
    """El cliente instalado; si no esta donde siempre, lo busca el servidor."""
    if CLIENTE_PREDETERMINADO.is_dir():
        return CLIENTE_PREDETERMINADO
    try:
        import cliente_local
        return pathlib.Path(cliente_local.ruta_cliente())
    except Exception:
        return CLIENTE_PREDETERMINADO


def _paks(cliente: pathlib.Path):
    return sorted(
        (path for path in pathlib.Path(cliente).iterdir()
         if path.suffix.lower() == '.pak' and paks_cliente.numero(path.name) >= -1),
        key=lambda path: paks_cliente.numero(path.name),
    )


def _entradas(pak: pathlib.Path):
    with pak.open('rb') as stream, mmap.mmap(
            stream.fileno(), 0, access=mmap.ACCESS_READ) as data:
        return paks_cliente._directorio(data)


def _orden_tabla(nombre: str) -> tuple[int, int]:
    """itemicon.xml primero y despues itemiconN.xml por numero (orden del cliente)."""
    digits = ''.join(char for char in pathlib.PurePosixPath(nombre).stem if char.isdigit())
    return (0 if nombre == 'itemicon.xml' else 1, int(digits or 0))


def _leer_tabla(pak: pathlib.Path, csize: int, offset: int) -> dict[str, str]:
    with pak.open('rb') as stream:
        stream.seek(offset)
        blob = zlib.decompress(stream.read(csize), -15)
    mapping = {}
    for row in ET.fromstring(blob).iter('icon'):
        identifier = row.get('id')
        if identifier:
            mapping[identifier] = (row.get('normal') or '').lower()
    return mapping


def read_client_icons(cliente: pathlib.Path | None = None):
    """({id de icono: forma}, {forma: (pak, comprimido, offset)}) en una pasada.

    El mapa solo conserva los ids cuya forma existe de verdad en algun pak:
    el catalogo puede preguntar `icons.get(id)` sin comprobar nada mas.
    """
    cliente = pathlib.Path(cliente or default_client())
    icon_files: dict[str, tuple[pathlib.Path, int, int]] = {}
    shapes: dict[str, tuple[pathlib.Path, int, int]] = {}
    if not cliente.is_dir():
        return {}, shapes
    for pak in _paks(cliente):
        try:
            entries = _entradas(pak)
        except (OSError, ValueError, struct.error, zlib.error):
            continue
        for name, _crc, csize, _usize, offset in entries:
            normalized = name.lower().replace('\\', '/')
            base = pathlib.PurePosixPath(normalized).name
            if base in TABLAS_ICONOS:
                icon_files[base] = (pak, csize, offset)
            if normalized.startswith('shape/item/') and normalized.endswith('.shp'):
                shapes[pathlib.PurePosixPath(normalized).stem] = (pak, csize, offset)
    icons: dict[str, str] = {}
    for base in sorted(icon_files, key=_orden_tabla):
        pak, csize, offset = icon_files[base]
        try:
            icons.update(_leer_tabla(pak, csize, offset))
        except (OSError, ValueError, struct.error, zlib.error, ET.ParseError):
            continue
    return {key: value for key, value in icons.items() if value in shapes}, shapes


def pillow_available() -> bool:
    """Pillow es la unica dependencia externa; sin ella no se exporta nada."""
    try:
        import PIL.Image  # noqa: F401
        return True
    except ImportError:
        return False


def _rgb565(color: int) -> tuple[int, int, int]:
    return (((color >> 11) & 31) * 255 // 31,
            ((color >> 5) & 63) * 255 // 63,
            (color & 31) * 255 // 31)


def decode_shp_bytes(data: bytes):
    """Blob .SHP -> imagen RGBA (o None si no es un TLHS valido)."""
    from PIL import Image

    if data[:4] != b'TLHS' or len(data) < 80:
        return None
    _frames, _pal_size, _flag, width, height = struct.unpack_from('<IIIII', data, 8)
    pixel_offset = struct.unpack_from('<I', data, 44)[0]
    palette_offset = struct.unpack_from('<I', data, 64)[0]
    if not (0 < width <= 512 and 0 < height <= 512):
        return None
    if palette_offset >= len(data) or 80 + height * 4 > len(data):
        return None
    palette = [(0, 0, 0)] * 256
    palette_end = pixel_offset if pixel_offset > palette_offset else min(
        len(data), palette_offset + 512)
    count = min(256, max(0, (palette_end - palette_offset) // 2))
    for index in range(count):
        palette[index] = _rgb565(
            struct.unpack_from('<H', data, palette_offset + index * 2)[0])

    offsets = [struct.unpack_from('<I', data, 80 + index * 4)[0]
               for index in range(height)]
    image = Image.new('RGBA', (width, height), (0, 0, 0, 0))
    pixels = image.load()
    for y, start in enumerate(offsets):
        end = offsets[y + 1] if y + 1 < height else palette_offset
        end = min(end, len(data))
        position = start
        while position + 8 <= end:
            run, x0 = struct.unpack_from('<hh', data, position)
            source = struct.unpack_from('<I', data, position + 4)[0]
            position += 8
            if x0 == -1:
                break
            if run <= 0:
                continue
            for step in range(run):
                source_index = source + step
                if source_index >= len(data):
                    break
                color_index = data[source_index]
                if not color_index:
                    continue
                x = x0 + step
                if 0 <= x < width:
                    pixels[x, y] = (*palette[color_index], 255)
    return image


def decode_shp(path: pathlib.Path):
    return decode_shp_bytes(pathlib.Path(path).read_bytes())


def icon_png(shapes, stem: str) -> bytes | None:
    """PNG en memoria de una forma, o None si no se puede leer."""
    import io

    entry = shapes.get(str(stem).lower())
    if not entry:
        return None
    pak, csize, offset = entry
    try:
        with pak.open('rb') as stream:
            stream.seek(offset)
            image = decode_shp_bytes(zlib.decompress(stream.read(csize), -15))
    except (OSError, ValueError, struct.error, zlib.error):
        return None
    if image is None:
        return None
    buffer = io.BytesIO()
    image.save(buffer, format='PNG', optimize=True)
    return buffer.getvalue()


def export_icons(shapes, stems, destination: pathlib.Path) -> tuple[int, int]:
    """Escribe `<forma>.png` de cada forma pedida. (escritos, que faltan)."""
    destination = pathlib.Path(destination)
    destination.mkdir(parents=True, exist_ok=True)
    written = missing = 0
    for stem in sorted({str(stem).lower() for stem in stems if stem}):
        blob = icon_png(shapes, stem)
        if blob is None:
            missing += 1
            continue
        (destination / f'{stem}.png').write_bytes(blob)
        written += 1
    return written, missing


def main():
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cliente', type=pathlib.Path, default=None)
    parser.add_argument('--destino', type=pathlib.Path, default=None,
                        help='carpeta donde dejar los PNG (todas las formas)')
    parser.add_argument('--icono', default=None,
                        help='id de icono (原型介面) para exportar uno solo')
    parser.add_argument('--png', type=pathlib.Path, default=None,
                        help='ruta del PNG cuando se usa --icono')
    args = parser.parse_args()
    cliente = args.cliente or default_client()
    icons, shapes = read_client_icons(cliente)
    print(f'{len(icons)} ids de icono -> {len(shapes)} formas en {cliente}')
    if args.icono:
        stem = icons.get(str(args.icono))
        if not stem:
            raise SystemExit(f'el id {args.icono} no tiene forma utilizable')
        blob = icon_png(shapes, stem)
        if blob is None:
            raise SystemExit(f'la forma {stem} no se pudo descodificar')
        target = args.png or pathlib.Path(f'{stem}.png')
        target.write_bytes(blob)
        print(f'{args.icono} -> {stem} -> {target}')
    if args.destino:
        written, missing = export_icons(shapes, shapes, args.destino)
        print(f'{written} PNG en {args.destino} ({missing} sin descodificar)')


if __name__ == '__main__':
    main()
