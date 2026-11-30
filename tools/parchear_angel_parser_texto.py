"""修复 CN 8.6.5.7 客户端富文本解析器的越界读取。

现象：宠物进化后打开属性浮窗，客户端弹出
``Exception / This program will be terminated because an error occur.``。
崩溃转储 ``D:\\天使之恋Online\\err6b053dda.dmp`` 的关键现场：

    EIP=0x004DE50B  EXCEPTION_ACCESS_VIOLATION  read 0x2E979000

``0x4DE4E0`` 在检查长度之前无条件读取 ``buffer[index]``、
``buffer[index+1]`` 和 ``buffer[index+2]``。这次 47 字节的 GBK 属性行
``  防御力 1069 (597 /C#00FF00+ 472/C*) 星等：0.9`` 正好结束在 4 KiB
页边界，``index=46`` 时读取 ``index+2`` 落到了未映射的下一页。

补丁把 6 字节函数序言改成跳转，跳到 ``.text`` 末尾的空洞：

* ``index >= limit`` 或 ``index+2 > limit`` 时返回 ``-1``。调用者
  ``0x4DEDD0`` 收到 ``-1`` 后会把剩余文本按普通文字渲染，因此最后一
  个字符不会丢失。
* 其余情况执行原序言并跳回 ``0x4DE4E6``，``/C#``、``/C$``、``/C*``
  的行为不变。

服务端没有异常：日志显示 Succubus 的进化和 ``0x015E`` 属性包都已正常
发送。这里修的是客户端解析器本身。

用法（安装前必须关闭游戏客户端）::

    python tools/parchear_angel_parser_texto.py status
    python tools/parchear_angel_parser_texto.py build
    python tools/parchear_angel_parser_texto.py install
    python tools/parchear_angel_parser_texto.py restore

默认客户端目录取自 ``AO_CLIENTE`` 或 ``server/configuracion.py`` 的
``RUTA_CLIENTE``；也可以用 ``--client`` 指定。原文件备份在
``work/backup/angel_texto_parser_<时间>/``，安装状态写入
``work/angel_texto_parser_patch.json``。
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import os
import shutil
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

import pefile


RAIZ = Path(__file__).resolve().parents[1]
ESTADO = RAIZ / 'work' / 'angel_texto_parser_patch.json'
SALIDA = RAIZ / 'work' / 'salida' / 'angel_texto_parser_patched.dat'

BASE = 0x400000
HOOK = 0x4DE4E0
CAVE = 0x8BBB50
ORIGINAL = bytes.fromhex('558bec83ec14')

# Cliente CN 8.6.5.7 distribuido con este proyecto.
PACKED_SHA256 = '133949b83a57fbbd0322afa50e321d9e2db83291a01a82c2d9fd81d12c580e6f'
UNPACKED_SHA256 = '23e5c6831f8597dd76be16c560f4ed9f4aa02066403d20801809e6388c517e93'
PATCHED_UNPACKED_SHA256 = '006f55ee2d6315616c58ca49a6322b79a48009d7b4b657f9fc2730039f4d1328'


class ErrorParche(Exception):
    """El archivo no es el angel.dat medido o UPX no está disponible."""


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _codigo_parche() -> bytes:
    """序言 + 边界检查 + 返回 -1 或跳回原函数。"""
    codigo = bytearray(ORIGINAL)
    codigo += bytes.fromhex('8b450c8b088b55143bca')
    salto_indice = len(codigo)
    codigo += b'\x73\x00'                       # jae invalido
    codigo += bytes.fromhex('8d41023bc2')
    salto_fin = len(codigo)
    codigo += b'\x77\x00'                       # ja invalido
    salto_vuelta = len(codigo)
    codigo += b'\xe9' + b'\x00' * 4             # jmp HOOK+6
    invalido = len(codigo)
    codigo += bytes.fromhex('b8ffffffff8be55dc3')  # mov eax,-1; leave; ret
    codigo[salto_indice + 1] = (invalido - (salto_indice + 2)) & 0xFF
    codigo[salto_fin + 1] = (invalido - (salto_fin + 2)) & 0xFF
    struct.pack_into('<i', codigo, salto_vuelta + 1,
                     (HOOK + len(ORIGINAL)) - (CAVE + salto_vuelta + 5))
    return bytes(codigo)


PATCH_CODE = _codigo_parche()
HOOK_CODE = b'\xe9' + struct.pack('<i', CAVE - (HOOK + 5)) + b'\x90'


def _pe(data: bytes) -> pefile.PE:
    try:
        return pefile.PE(data=data, fast_load=True)
    except pefile.PEFormatError as exc:
        raise ErrorParche('不是有效的 PE 文件: %s' % exc) from exc


def _seccion_texto(pe: pefile.PE):
    try:
        return next(s for s in pe.sections if s.Name.rstrip(b'\0') == b'.text')
    except StopIteration as exc:
        raise ErrorParche('PE 中没有 .text 段') from exc


def _validar_imagen(pe: pefile.PE) -> None:
    if pe.OPTIONAL_HEADER.ImageBase != BASE:
        raise ErrorParche('ImageBase 不是 0x400000，不能使用固定地址补丁')
    if pe.OPTIONAL_HEADER.DllCharacteristics & 0x40:
        raise ErrorParche('可执行文件启用了 ASLR/重定位，不能使用固定地址补丁')
    if any(s.Name.rstrip(b'\0') == b'.reloc' for s in pe.sections):
        raise ErrorParche('可执行文件带 .reloc，不能使用固定地址补丁')


def patch_unpacked(data: bytes) -> bytes:
    """给解包后的 angel.dat 打补丁；已打过同一补丁时原样返回。"""
    pe = _pe(data)
    try:
        _validar_imagen(pe)
        text = _seccion_texto(pe)
        try:
            hook_offset = pe.get_offset_from_rva(HOOK - BASE)
            cave_offset = pe.get_offset_from_rva(CAVE - BASE)
        except pefile.PEFormatError as exc:
            raise ErrorParche('钩子或代码洞不在 PE 映射范围内') from exc
        if cave_offset + len(PATCH_CODE) > len(data):
            raise ErrorParche('代码洞超出文件末尾')
        if cave_offset + len(PATCH_CODE) > text.PointerToRawData + text.SizeOfRawData:
            raise ErrorParche('代码洞超出 .text 的原始数据范围')

        actual = data[hook_offset:hook_offset + len(ORIGINAL)]
        if actual == HOOK_CODE:
            if data[cave_offset:cave_offset + len(PATCH_CODE)] != PATCH_CODE:
                raise ErrorParche('已有跳转，但代码洞内容不是本工具的补丁')
        elif actual == ORIGINAL:
            if any(data[cave_offset:cave_offset + len(PATCH_CODE)]):
                raise ErrorParche('代码洞不是空的，拒绝覆盖其他补丁')
            data = bytearray(data)
            data[hook_offset:hook_offset + len(HOOK_CODE)] = HOOK_CODE
            data[cave_offset:cave_offset + len(PATCH_CODE)] = PATCH_CODE
        else:
            raise ErrorParche(
                '0x%X 的函数序言不是预期的 %s，可能是其他客户端版本'
                % (HOOK, ORIGINAL.hex(' ')))

        result = bytearray(data)
        texto_header = text.get_file_offset()
        virtual_size = struct.unpack_from('<I', result, texto_header + 8)[0]
        necesario = CAVE + len(PATCH_CODE) - BASE - text.VirtualAddress
        if virtual_size < necesario:
            struct.pack_into('<I', result, texto_header + 8, necesario)
        return bytes(result)
    finally:
        pe.close()


def _es_patch(data: bytes) -> bool:
    """返回 True 表示解包文件已带本补丁且完整；否则 False。"""
    pe = _pe(data)
    try:
        _validar_imagen(pe)
        text = _seccion_texto(pe)
        hook_offset = pe.get_offset_from_rva(HOOK - BASE)
        cave_offset = pe.get_offset_from_rva(CAVE - BASE)
        virtual_size = struct.unpack_from(
            '<I', data, text.get_file_offset() + 8)[0]
        necesario = CAVE + len(PATCH_CODE) - BASE - text.VirtualAddress
        return (data[hook_offset:hook_offset + len(HOOK_CODE)] == HOOK_CODE
                and data[cave_offset:cave_offset + len(PATCH_CODE)] == PATCH_CODE
                and virtual_size >= necesario)
    finally:
        pe.close()


def find_upx(explicit: str | Path | None = None) -> Path:
    candidatos = []
    if explicit:
        candidatos.append(Path(explicit))
    candidatos += [
        RAIZ / 'scratch' / 'upx' / 'upx-5.3.0-win64' / 'upx.exe',
        RAIZ / 'tools' / 'upx' / 'upx.exe',
    ]
    encontrado = shutil.which('upx')
    if encontrado:
        candidatos.append(Path(encontrado))
    for ruta in candidatos:
        if ruta.is_file():
            return ruta.resolve()
    raise ErrorParche(
        '找不到 UPX。请用 --upx 指定 upx.exe，'
        '或把 UPX 放到 scratch/upx/upx-5.3.0-win64/upx.exe')


def _upx(upx: Path, *args: str) -> None:
    flags = 0
    if os.name == 'nt':
        flags = getattr(subprocess, 'CREATE_NO_WINDOW', 0)
    proceso = subprocess.run(
        [str(upx), *args],
        capture_output=True,
        text=True,
        errors='replace',
        creationflags=flags,
    )
    if proceso.returncode:
        detalle = (proceso.stderr or proceso.stdout).strip()
        raise ErrorParche('UPX 失败 (%d): %s' % (proceso.returncode, detalle))


def unpack(packed: bytes, upx: str | Path, esperado: str | None = UNPACKED_SHA256) -> bytes:
    """用 UPX 解包内存中的 PE；默认要求是原始 CN 客户端。"""
    ejecutable = find_upx(upx)
    with tempfile.TemporaryDirectory(prefix='angel_parser_') as carpeta:
        ruta = Path(carpeta) / 'angel_unpacked.dat'
        ruta.write_bytes(packed)
        _upx(ejecutable, '-d', '-q', str(ruta))
        data = ruta.read_bytes()
    if esperado is not None and sha256(data) != esperado:
        raise ErrorParche(
            '解包后的 SHA256 不符：%s（预期 %s）' % (sha256(data), esperado))
    return data


def pack(unpacked: bytes, upx: str | Path) -> bytes:
    """按原客户端的压缩档位（UPX --best）重新打包。"""
    ejecutable = find_upx(upx)
    with tempfile.TemporaryDirectory(prefix='angel_parser_') as carpeta:
        ruta = Path(carpeta) / 'angel_patched.dat'
        ruta.write_bytes(unpacked)
        _upx(ejecutable, '--best', '-q', str(ruta))
        return ruta.read_bytes()


def build_patched(original_packed: bytes, upx: str | Path | None = None) -> tuple[bytes, bytes]:
    """返回 (打包后的补丁文件, 解包后的补丁文件)，并做完整往返校验。"""
    if sha256(original_packed) != PACKED_SHA256:
        raise ErrorParche(
            'angel.dat 不是本项目核对的 CN 8.6.5.7 原版：%s'
            % sha256(original_packed))
    ejecutable = find_upx(upx)
    original_unpacked = unpack(original_packed, ejecutable)
    parcheado = patch_unpacked(original_unpacked)
    if sha256(parcheado) != PATCHED_UNPACKED_SHA256:
        raise ErrorParche('补丁后的解包 SHA256 不符，代码可能已被修改')
    empaquetado = pack(parcheado, ejecutable)
    vuelta = unpack(empaquetado, ejecutable, esperado=None)
    if vuelta != parcheado:
        raise ErrorParche('UPX 重新打包后解包内容不一致，已中止')
    if not _es_patch(vuelta):
        raise ErrorParche('重新打包后的文件丢失了补丁，已中止')
    return empaquetado, parcheado


def cliente_por_defecto() -> Path:
    candidatos = []
    env = os.environ.get('AO_CLIENTE')
    if env:
        candidatos.append(Path(env))
    try:
        sys.path.insert(0, str(RAIZ / 'server'))
        import configuracion  # noqa: PLC0415
        ruta = getattr(configuracion, 'RUTA_CLIENTE', '')
        if ruta:
            candidatos.append(Path(ruta))
    except Exception:
        pass
    candidatos += [Path(r'D:\天使之恋Online'), Path(r'C:\AO\Angels Online')]
    for ruta in candidatos:
        if (ruta / 'angel.dat').is_file():
            return ruta
    raise ErrorParche(
        '找不到客户端目录。请设置 AO_CLIENTE 或用 --client 指定包含 angel.dat 的目录')


def _cliente(args) -> Path:
    return Path(args.client) if args.client else cliente_por_defecto()


def _leer_estado() -> dict:
    try:
        return json.loads(ESTADO.read_text(encoding='utf-8'))
    except FileNotFoundError:
        return {}
    except (OSError, ValueError) as exc:
        raise ErrorParche('无法读取状态 %s: %s' % (ESTADO, exc)) from exc


def _escribir_atomico(ruta: Path, data: bytes) -> None:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    temporal = ruta.with_name(ruta.name + '.tmp')
    with temporal.open('wb') as fh:
        fh.write(data)
        fh.flush()
        os.fsync(fh.fileno())
    os.replace(temporal, ruta)


def _comprobar_cerrado(target: Path) -> None:
    try:
        with target.open('r+b'):
            pass
    except PermissionError as exc:
        raise ErrorParche('客户端正在运行，请先完全退出游戏再安装或恢复') from exc
    except OSError as exc:
        raise ErrorParche('无法写入 %s: %s' % (target, exc)) from exc


def _clasificar(target: Path, upx: str | Path | None) -> tuple[str, bytes | None]:
    data = target.read_bytes()
    if sha256(data) == PACKED_SHA256:
        return 'original', None
    estado = _leer_estado()
    if estado.get('patched_sha256') == sha256(data):
        return 'parcheado', None
    try:
        descomprimido = unpack(data, upx, esperado=None)
    except ErrorParche:
        return 'desconocido', None
    if sha256(descomprimido) == UNPACKED_SHA256:
        return 'original', descomprimido
    if _es_patch(descomprimido):
        return 'parcheado', descomprimido
    return 'desconocido', descomprimido


def _backup(cliente: Path) -> Path:
    base = RAIZ / 'work' / 'backup' / (
        'angel_texto_parser_' + datetime.datetime.now().strftime('%Y%m%d_%H%M%S'))
    ruta = base
    n = 1
    while ruta.exists():
        n += 1
        ruta = base.with_name(base.name + '_%d' % n)
    ruta.mkdir(parents=True)
    return ruta


def instalar(args) -> int:
    cliente = _cliente(args)
    target = cliente / 'angel.dat'
    if not target.is_file():
        raise ErrorParche('没有找到 %s' % target)
    _comprobar_cerrado(target)
    estado_actual, _ = _clasificar(target, args.upx)
    if estado_actual == 'parcheado':
        print('已经安装过该补丁：%s' % target)
        return 0
    if estado_actual != 'original':
        raise ErrorParche('angel.dat 不是已核对的 CN 8.6.5.7 原版，拒绝安装')

    original = target.read_bytes()
    empaquetado, parcheado = build_patched(original, args.upx)
    carpeta = _backup(cliente)
    (carpeta / 'angel.dat').write_bytes(original)
    (carpeta / 'angel_parcheado.dat').write_bytes(empaquetado)
    (carpeta / 'sha256.txt').write_text(
        'original_packed   %s\n'
        'patched_packed    %s\n'
        'patched_unpacked  %s\n'
        % (sha256(original), sha256(empaquetado), sha256(parcheado)),
        encoding='ascii')

    estado = {
        'version': 1,
        'target': str(target.resolve()),
        'backup': str(carpeta.relative_to(RAIZ)),
        'original_sha256': sha256(original),
        'unpacked_sha256': UNPACKED_SHA256,
        'patched_sha256': sha256(empaquetado),
        'patched_unpacked_sha256': sha256(parcheado),
        'hook_va': '0x%X' % HOOK,
        'cave_va': '0x%X' % CAVE,
        'created_at': datetime.datetime.now().isoformat(timespec='seconds'),
    }
    _escribir_atomico(
        ESTADO, (json.dumps(estado, ensure_ascii=False, indent=2) + '\n').encode('utf-8'))
    try:
        _escribir_atomico(target, empaquetado)
    except OSError as exc:
        raise ErrorParche(
            '替换 angel.dat 失败，原文件未动；备份在 %s: %s' % (carpeta, exc)) from exc
    if sha256(target.read_bytes()) != estado['patched_sha256']:
        raise ErrorParche('安装后校验失败，请用 restore 恢复：%s' % carpeta)
    print('已安装富文本越界修复。')
    print('  客户端: %s' % target)
    print('  备份:   %s' % carpeta)
    print('  SHA256: %s' % estado['patched_sha256'])
    print('请用“启动客户端.bat”重新启动游戏；下次客户端更新后需重新安装。')
    return 0


def restaurar(args) -> int:
    estado = _leer_estado()
    if not estado:
        raise ErrorParche('没有安装记录 %s，无法自动恢复' % ESTADO)
    target = Path(args.client) / 'angel.dat' if args.client else Path(estado['target'])
    if not target.is_file():
        raise ErrorParche('没有找到 %s' % target)
    _comprobar_cerrado(target)
    respaldo = Path(estado['backup'])
    if not respaldo.is_absolute():
        respaldo = RAIZ / respaldo
    original = (respaldo / 'angel.dat').read_bytes()
    if sha256(original) != estado['original_sha256']:
        raise ErrorParche('备份文件的 SHA256 不符：%s' % respaldo)
    actual = sha256(target.read_bytes())
    if actual == estado['original_sha256']:
        print('当前已经是原版，无需恢复。')
        return 0
    if actual not in (estado['patched_sha256'], estado['original_sha256']):
        raise ErrorParche('当前 angel.dat 既不是原版也不是本工具的补丁，拒绝覆盖')
    _escribir_atomico(target, original)
    if sha256(target.read_bytes()) != estado['original_sha256']:
        raise ErrorParche('恢复后校验失败：%s' % target)
    print('已恢复原版 angel.dat：%s' % target)
    return 0


def estado(args) -> int:
    cliente = _cliente(args)
    target = cliente / 'angel.dat'
    if not target.is_file():
        raise ErrorParche('没有找到 %s' % target)
    tipo, _ = _clasificar(target, args.upx)
    print('客户端: %s' % target)
    print('大小:   %d' % target.stat().st_size)
    print('SHA256: %s' % sha256(target.read_bytes()))
    print('状态:   %s' % {'original': '原版', 'parcheado': '已安装补丁',
                          'desconocido': '无法识别'}[tipo])
    guardado = _leer_estado()
    if guardado:
        respaldo = Path(guardado['backup'])
        if not respaldo.is_absolute():
            respaldo = RAIZ / respaldo
        print('备份:   %s' % respaldo)
        print('记录:   %s' % ESTADO)
    return 0


def construir(args) -> int:
    cliente = _cliente(args)
    target = cliente / 'angel.dat'
    if not target.is_file():
        raise ErrorParche('没有找到 %s' % target)
    tipo, descomprimido = _clasificar(target, args.upx)
    if tipo == 'parcheado':
        raise ErrorParche('当前客户端已经安装补丁；如需重新生成请先 restore')
    if tipo != 'original':
        raise ErrorParche('angel.dat 不是已核对的 CN 8.6.5.7 原版')
    original = target.read_bytes()
    empaquetado, parcheado = build_patched(original, args.upx)
    salida = Path(args.out) if args.out else SALIDA
    _escribir_atomico(salida, empaquetado)
    print('已生成: %s' % salida)
    print('  packed SHA256:   %s' % sha256(empaquetado))
    print('  unpacked SHA256: %s' % sha256(parcheado))
    return 0


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if not stream.isatty():
            try:
                stream.reconfigure(encoding='utf-8')
            except (AttributeError, OSError):
                pass
    comun = argparse.ArgumentParser(add_help=False)
    comun.add_argument('--client', help='包含 angel.dat 的客户端目录')
    comun.add_argument('--upx', help='upx.exe 的路径')

    parser = argparse.ArgumentParser(
        description='修复 CN 8.6.5.7 客户端富文本解析器的页尾越界读取')
    sub = parser.add_subparsers(dest='comando', required=True)
    sub.add_parser('status', parents=[comun], help='查看客户端与补丁状态')
    p_build = sub.add_parser('build', parents=[comun], help='生成补丁文件但不安装')
    p_build.add_argument('--out', help='输出路径（默认 work/salida/...）')
    sub.add_parser('install', parents=[comun], help='备份并安装补丁')
    sub.add_parser('restore', parents=[comun], help='用安装时的备份恢复原版')
    args = parser.parse_args(argv)
    try:
        return {'status': estado, 'build': construir,
                'install': instalar, 'restore': restaurar}[args.comando](args)
    except ErrorParche as exc:
        print('错误: %s' % exc, file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
