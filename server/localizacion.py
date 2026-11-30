"""Optional display translations from the player's own Chinese client tables."""
import functools
import json
import logging
import os
import pathlib
import struct

from mensajes_zh_cn import MENSAJES_ZH_CN, traducir_mensaje


log = logging.getLogger(__name__)
DEFAULT_CATALOG = pathlib.Path(__file__).resolve().parents[1] / 'data' / 'localization' / 'zh_CN.json'
# A few NPC prototypes are shared by several event maps and therefore have no
# stable ID row in the client's npc.xml. Their display names still come from
# the packet, so keep only the names that the generated alias table cannot
# resolve unambiguously.
ALIASES_NOMBRE = {
    'Michael': '米迦勒',
}


def _locale():
    return os.environ.get('AO_LOCALE', '').strip().lower().replace('-', '_')


def _codificacion():
    locale = _locale()
    if locale.startswith(('zh_cn', 'zh_sg')):
        return 'gbk'
    if locale.startswith(('zh_tw', 'zh_hk')):
        return 'cp950'
    return None


def _traduccion_simplificada():
    """Solo el catalogo del servidor esta escrito en chino simplificado."""
    return _locale().startswith(('zh_cn', 'zh_sg'))


def activa():
    return _codificacion() is not None


def usa_simplificado():
    """Si el cliente es chino simplificado (GB).

    Los datos nativos de un cliente BIG5 ya vienen en su idioma; solo el
    cliente gb necesita que el servidor mande los nombres traducidos.
    """
    return _traduccion_simplificada()


@functools.lru_cache(maxsize=4)
def _leer_catalogo(path):
    try:
        data = json.loads(pathlib.Path(path).read_text(encoding='utf-8'))
        if not str(data.get('locale') or '').lower().startswith('zh'):
            raise ValueError('Expected a Chinese catalog')
        return data
    except (OSError, ValueError):
        log.exception('No se pudo cargar el catalogo local %s', path)
        return {}


def catalogo():
    return _leer_catalogo(os.environ.get('AO_LOCALE_FILE') or str(DEFAULT_CATALOG))


def traducir(texto):
    if not _traduccion_simplificada():
        return texto
    original = str(texto)
    if original in MENSAJES_ZH_CN:
        return MENSAJES_ZH_CN[original]
    aliases = catalogo().get('aliases', {})
    if original in aliases:
        return aliases[original]
    return traducir_mensaje(original, lambda name: aliases.get(name, MENSAJES_ZH_CN.get(name, name)))


def codificar(texto, *, limite=None, legacy='ascii'):
    encoding = _codificacion() or legacy
    encoded = str(texto).encode(encoding, 'replace')
    if limite is not None:
        encoded = encoded[:limite]
        if encoding in ('gbk', 'cp950'):
            encoded = encoded.decode(encoding, 'ignore').encode(encoding)
    return encoded


def decodificar(raw, *, legacy='latin-1'):
    """Decodifica texto del cliente usando la codificacion de su locale.

    Los clientes chinos pueden mandar GBK/CP950; si prueban una version mas
    nueva con UTF-8 tambien se acepta. Para ASCII, cualquiera de las dos
    codificaciones produce el mismo resultado.
    """
    if isinstance(raw, str):
        return raw
    data = bytes(raw or b'')
    if not data:
        return ''
    encoding = _codificacion()
    if not encoding:
        return data.decode(legacy, 'replace')
    alternativas = [encoding, 'utf-8']
    if encoding == 'gbk':
        alternativas.append('gb18030')
    elif encoding == 'cp950':
        alternativas.append('big5')
    for candidate in alternativas:
        try:
            return data.decode(candidate)
        except UnicodeDecodeError:
            continue
    return data.decode(legacy, 'replace')


def texto(texto_original, *, legacy='ascii'):
    return codificar(traducir(texto_original), legacy=legacy)


def nombre(tipo, identificador, original):
    # El catalogo incluido con el servidor esta escrito en chino
    # simplificado. Nunca se debe usar para un cliente BIG5/CP950: alli el
    # nombre nativo del XML ya es el correcto.
    if not _traduccion_simplificada():
        return original
    return catalogo().get(tipo, {}).get(str(identificador), original)


def paquete(packet):
    if not _traduccion_simplificada() or len(packet) < 2:
        return packet
    opcode = struct.unpack_from('<H', packet)[0]
    translated = None
    width = 17
    if opcode == 0x0008 and len(packet) >= 49:
        kind = struct.unpack_from('<I', packet, 42)[0]
        type_id = struct.unpack_from('<H', packet, 47)[0]
        if kind == 1:
            table = 'monster'
        elif kind in (199, 200, 400, 500):
            table = 'npc'
        else:
            return packet
        translated = catalogo().get(table, {}).get(str(type_id))
        if not translated:
            original = decodificar(
                packet[18:35].split(b'\x00', 1)[0], legacy='ascii').strip()
            translated = (catalogo().get('aliases', {}).get(original)
                          or ALIASES_NOMBRE.get(original))
    elif opcode == 0x000F and len(packet) == 46:
        width = 16
        original = decodificar(packet[18:34].split(b'\x00', 1)[0], legacy='ascii')
        translated = (catalogo().get('aliases', {}).get(original)
                      or ALIASES_NOMBRE.get(original))
    if not translated:
        return packet
    output = bytearray(packet)
    output[18:18 + width] = codificar(translated, limite=16).ljust(width, b'\x00')
    return bytes(output)


def paquetes(packets, rol):
    if rol != 'mundo' or not activa():
        return packets
    return tuple(paquete(packet) for packet in packets)
