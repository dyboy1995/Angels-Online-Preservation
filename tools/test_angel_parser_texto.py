"""用 Unicorn 复现并验证 CN 富文本解析器的页尾越界修复。

测试直接运行真实的 angel.dat 代码，不触碰客户端目录：

* 原版在 47 字节属性行结束于 4 KiB 页边界时，读取 index+2 崩溃。
* 补丁返回 -1，不产生任何未映射读取。
* 普通文本、GBK 文本和 /C#、/C$、/C* 标记的返回值及索引推进与原版一致。
"""
from __future__ import annotations

import faulthandler
import pathlib
import struct
import sys

import pefile
import pytest
from unicorn import (
    UC_ARCH_X86,
    UC_HOOK_MEM_READ_UNMAPPED,
    UC_HOOK_MEM_WRITE_UNMAPPED,
    UC_MODE_32,
    Uc,
    UcError,
)
from unicorn.x86_const import (
    UC_X86_REG_EAX,
    UC_X86_REG_EBP,
    UC_X86_REG_ESP,
)


ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import parchear_angel_parser_texto as patcher  # noqa: E402


# Unicorn 2.1.4 en Windows provoca un AV interno que captura y convierte en
# error de Python durante mem_map; con faulthandler activo pytest lo imprime
# como "Windows fatal exception" aunque la emulación continúa. No es del
# cliente ni del parche, así que se silencia solo en este módulo de pruebas.
faulthandler.disable()


CRASH_TEXT = '  防御力 1069 (597 /C#00FF00+ 472/C*) 星等：0.9'.encode('gbk')


def _sha(data: bytes) -> str:
    return patcher.sha256(data)


def _upx() -> pathlib.Path | None:
    try:
        return patcher.find_upx()
    except patcher.ErrorParche:
        return None


def _original_unpacked() -> bytes | None:
    ruta = ROOT / 'scratch' / 'angel_unpacked.dat'
    if ruta.is_file() and _sha(ruta.read_bytes()) == patcher.UNPACKED_SHA256:
        return ruta.read_bytes()

    upx = _upx()
    packed_candidatos = []
    for respaldo in sorted(
            (ROOT / 'work' / 'backup').glob('angel_texto_parser_*/angel.dat'),
            reverse=True):
        packed_candidatos.append(respaldo)
    try:
        packed_candidatos.append(patcher.cliente_por_defecto() / 'angel.dat')
    except patcher.ErrorParche:
        pass
    for ruta in packed_candidatos:
        if not ruta.is_file() or _sha(ruta.read_bytes()) != patcher.PACKED_SHA256:
            continue
        if upx is None:
            return None
        return patcher.unpack(ruta.read_bytes(), upx)
    return None


@pytest.fixture(scope='module')
def original_unpacked() -> bytes:
    data = _original_unpacked()
    if data is None:
        pytest.skip('没有原始 CN angel.dat 或 UPX，跳过真实二进制仿真')
    return data


@pytest.fixture(scope='module')
def patched_unpacked(original_unpacked: bytes) -> bytes:
    return patcher.patch_unpacked(original_unpacked)


class ParserVM:
    """映射一次镜像，反复重置参数区，避免每个断言都重映射 5.6 MB。"""

    def __init__(self, data: bytes, pages_buffer: int = 0x2000):
        self.pe = pefile.PE(data=data, fast_load=True)
        base = self.pe.OPTIONAL_HEADER.ImageBase
        assert base == patcher.BASE
        tam = (self.pe.OPTIONAL_HEADER.SizeOfImage + 0xFFF) // 0x1000 * 0x1000
        self.image = bytes(self.pe.get_memory_mapped_image())
        self.vm = Uc(UC_ARCH_X86, UC_MODE_32)
        self.vm.mem_map(base, tam)
        self.vm.mem_write(base, self.image)
        self.vm.mem_map(0x10000000, 0x20000)
        self.vm.mem_map(0x20000000, pages_buffer)
        self.paginas_buffer = pages_buffer
        self.faults: list[int] = []
        self.vm.hook_add(
            UC_HOOK_MEM_READ_UNMAPPED | UC_HOOK_MEM_WRITE_UNMAPPED,
            self._fallo)

    def _fallo(self, _vm, _tipo, direccion, _tam, _valor, _opaco):
        self.faults.append(direccion)
        return False

    def cerrar(self) -> None:
        self.pe.close()

    def ejecutar(self, texto: bytes, indice: int, limite: int):
        vm = self.vm
        vm.mem_write(patcher.BASE, self.image)
        vm.mem_write(0x20000000, b'\0' * self.paginas_buffer)
        buffer = 0x20001000 - (len(texto) + 1)
        vm.mem_write(buffer, texto + b'\0')
        puntero_indice = 0x10011000
        vm.mem_write(puntero_indice, struct.pack('<I', indice))
        esp = 0x10010000
        parada = 0x12345678
        vm.mem_write(esp, struct.pack(
            '<IIIII', parada, buffer, puntero_indice, 0x00FF00, limite))
        vm.reg_write(UC_X86_REG_ESP, esp)
        vm.reg_write(UC_X86_REG_EBP, 0xFEED1234)
        self.faults.clear()
        error = None
        try:
            vm.emu_start(patcher.HOOK, parada, timeout=1_000_000, count=20000)
        except UcError as exc:
            error = exc
        return {
            'eax': vm.reg_read(UC_X86_REG_EAX),
            'indice': struct.unpack('<I', vm.mem_read(puntero_indice, 4))[0],
            'esp': vm.reg_read(UC_X86_REG_ESP),
            'ebp': vm.reg_read(UC_X86_REG_EBP),
            'error': error,
            'faults': list(self.faults),
        }


def test_texto_de_47_bytes_en_borde_de_pagina_crashea_el_original(original_unpacked):
    assert len(CRASH_TEXT) == 47
    sim = ParserVM(original_unpacked, pages_buffer=0x1000)
    try:
        resultado = sim.ejecutar(CRASH_TEXT, 46, 47)
    finally:
        sim.cerrar()
    assert resultado['error'] is not None
    assert resultado['faults'] == [0x20001000]


def test_parche_devuelve_menos_uno_sin_leer_la_pagina_siguiente(patched_unpacked):
    sim = ParserVM(patched_unpacked, pages_buffer=0x1000)
    try:
        resultado = sim.ejecutar(CRASH_TEXT, 46, 47)
    finally:
        sim.cerrar()
    assert resultado['error'] is None
    assert resultado['faults'] == []
    assert resultado['eax'] == 0xFFFFFFFF
    assert resultado['indice'] == 46
    assert resultado['esp'] == 0x10010004
    assert resultado['ebp'] == 0xFEED1234


@pytest.mark.parametrize('texto', [
    b'hello',
    '防御力 1069'.encode('gbk'),
    CRASH_TEXT,
    b'/C#00FF00red',
    b'red/C*',
    b'/C#00FF00+ red/C*',
    b'/C$1x',
    b'a/C#123456b/C*c',
    b'/',
    b'/C',
    b'/C#',
    b'/C#00FF00',
    b'/C*',
    b'',
])
def test_markup_valido_conserva_el_comportamiento(original_unpacked,
                                                  patched_unpacked, texto):
    original = ParserVM(original_unpacked)
    parcheado = ParserVM(patched_unpacked)
    try:
        for indice in range(len(texto) + 1):
            antes = original.ejecutar(texto, indice, len(texto))
            despues = parcheado.ejecutar(texto, indice, len(texto))
            assert antes['error'] is None
            assert despues['error'] is None
            assert antes['faults'] == despues['faults'] == []
            assert antes['eax'] == despues['eax']
            assert antes['indice'] == despues['indice']
            assert antes['esp'] == despues['esp']
            assert antes['ebp'] == despues['ebp']
    finally:
        original.cerrar()
        parcheado.cerrar()


def test_parche_es_idempotente_y_solo_cambia_hook_cueva_y_tamano(original_unpacked):
    original = original_unpacked
    parcheado = patcher.patch_unpacked(original)
    pe = pefile.PE(data=original, fast_load=True)
    try:
        base = pe.OPTIONAL_HEADER.ImageBase
        text = patcher._seccion_texto(pe)
        hook_offset = pe.get_offset_from_rva(patcher.HOOK - base)
        cave_offset = pe.get_offset_from_rva(patcher.CAVE - base)
        texto_header = text.get_file_offset()
    finally:
        pe.close()

    permitidos = set(range(hook_offset, hook_offset + len(patcher.HOOK_CODE)))
    permitidos |= set(range(cave_offset, cave_offset + len(patcher.PATCH_CODE)))
    permitidos |= set(range(texto_header + 8, texto_header + 12))
    diferencias = {
        i for i, (antes, despues) in enumerate(zip(original, parcheado))
        if antes != despues
    }
    assert diferencias
    assert diferencias <= permitidos
    assert len(original) == len(parcheado)
    assert parcheado[hook_offset:hook_offset + len(patcher.HOOK_CODE)] == patcher.HOOK_CODE
    assert parcheado[cave_offset:cave_offset + len(patcher.PATCH_CODE)] == patcher.PATCH_CODE
    assert patcher.patch_unpacked(parcheado) == parcheado

    nuevo = pefile.PE(data=parcheado, fast_load=True)
    try:
        nueva_text = patcher._seccion_texto(nuevo)
        necesario = (patcher.CAVE + len(patcher.PATCH_CODE) - patcher.BASE
                     - nueva_text.VirtualAddress)
        assert nueva_text.Misc_VirtualSize == necesario
        siguiente = next(
            s for s in nuevo.sections if s.VirtualAddress > nueva_text.VirtualAddress)
        assert nueva_text.VirtualAddress + nueva_text.Misc_VirtualSize <= siguiente.VirtualAddress
    finally:
        nuevo.close()


def test_reempaquetado_upx_conserva_los_bytes(patched_unpacked):
    upx = _upx()
    if upx is None:
        pytest.skip('没有 UPX')
    packed = patcher.pack(patched_unpacked, upx)
    assert packed[:2] == b'MZ'
    assert len(packed) < len(patched_unpacked)
    vuelta = patcher.unpack(packed, upx, esperado=None)
    assert vuelta == patched_unpacked
    assert patcher._es_patch(vuelta)
