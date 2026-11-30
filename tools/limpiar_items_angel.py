"""Vacia la lista de "tratamiento de objetos" del 天使守护精灵 (cliente).

DONDE ESTA. El cliente guarda la configuracion del angel guardia en
`<cliente>/save/data/RobotData_<servidor>_<cuenta>_<personaje>.data`. Es un
archivo binario propio del cliente (no del servidor): una secuencia de
registros `u32 clave + u8 tipo + valor`, sin cabecera ni checksum.

    tipo 1 -> u32
    tipo 2 -> u8 (booleano)
    tipo 4 -> u32 cantidad + cantidad * u32
    tipo 5 -> u32 cantidad + cantidad * (u32, u32)
    tipo 6 -> u32 cantidad + cantidad * (u32 longitud + texto GBK + NUL)

La seccion marcada en rojo en la ventana ("开启处理物品") son dos claves:

    1516 (0x05EC)  type 6  -> nombres de los objetos, en orden
    1518 (0x05EE)  type 4  -> codigo de accion de cada nombre (3 = 丢弃)

Borrar ambas claves deja la lista vacia, igual que en un personaje que
nunca la configuro; el resto de ajustes del robot no se toca.

OJO. El cliente reescribe este archivo mientras esta abierto (anade lineas
de registro en la clave 9000), asi que hay que cerrar el juego antes de
ejecutar; el script se niega si detecta `angel.dat` o `midage.exe`.

    python -I tools/limpiar_items_angel.py               # borra, con respaldo
    python -I tools/limpiar_items_angel.py --dry-run     # solo muestra
    python -I tools/limpiar_items_angel.py --file RUTA   # un archivo concreto
"""
import argparse
import datetime
import os
import shutil
import struct
import subprocess
import sys

# Claves del bloque "物品处理" de la ventana 天使守护精灵.
CLAVE_NOMBRES = 1516
CLAVE_ACCIONES = 1518

# Carpetas de guardado de los dos clientes que usa este proyecto. Se pueden
# sustituir con --dir o --file.
DIRS_POR_DEFECTO = (
    r'D:\天使之恋Online\save\data',
    r'D:\天使之恋OL\save\data',
)

ACCIONES = {3: '丢弃'}


def u32(buf, off):
    return struct.unpack_from('<I', buf, off)[0], off + 4


def parsear(buf):
    """Devuelve [(inicio, fin, clave, tipo), ...] y valida que llega al EOF."""
    recs = []
    off = 0
    while off < len(buf):
        inicio = off
        clave, off = u32(buf, off)
        if off >= len(buf):
            raise ValueError('registro truncado en la clave %d' % clave)
        tipo = buf[off]
        off += 1
        if tipo == 1:
            off += 4
        elif tipo == 2:
            off += 1
        elif tipo == 4:
            n, off = u32(buf, off)
            off += 4 * n
        elif tipo == 5:
            n, off = u32(buf, off)
            off += 8 * n
        elif tipo == 6:
            n, off = u32(buf, off)
            for _ in range(n):
                largo, off = u32(buf, off)
                off += largo + 1  # NUL final
        else:
            raise ValueError('clave %d: tipo %d desconocido' % (clave, tipo))
        if off > len(buf):
            raise ValueError('clave %d se sale del archivo' % clave)
        recs.append((inicio, off, clave, tipo))
    return recs


def leer_nombres(buf, inicio, fin, tipo):
    if tipo != 6:
        raise ValueError('se esperaba una lista de textos (tipo 6), hay %d' % tipo)
    n, off = u32(buf, inicio + 5)
    nombres = []
    for _ in range(n):
        largo, off = u32(buf, off)
        nombres.append(buf[off:off + largo].decode('gbk', 'replace'))
        off += largo + 1
    return nombres


def leer_enteros(buf, inicio, fin, tipo):
    if tipo != 4:
        raise ValueError('se esperaba una lista de enteros (tipo 4), hay %d' % tipo)
    n, off = u32(buf, inicio + 5)
    return list(struct.unpack_from('<%dI' % n, buf, off)) if n else []


def cliente_abierto():
    try:
        salida = subprocess.run(['tasklist', '/FO', 'CSV', '/NH'],
                                capture_output=True).stdout.decode('gbk', 'replace')
    except OSError:
        return None
    for exe in ('angel.dat', 'midage.exe'):
        if ('"%s"' % exe).lower() in salida.lower():
            return exe
    return None


def describir(buf, recs):
    """Imprime el contenido actual del bloque de tratamiento de objetos."""
    por_clave = {clave: (ini, fin, tipo) for ini, fin, clave, tipo in recs}
    if CLAVE_NOMBRES not in por_clave:
        return None
    ini, fin, tipo = por_clave[CLAVE_NOMBRES]
    nombres = leer_nombres(buf, ini, fin, tipo)
    acciones = []
    if CLAVE_ACCIONES in por_clave:
        ai, af, at = por_clave[CLAVE_ACCIONES]
        acciones = leer_enteros(buf, ai, af, at)
    print('  共 %d 项：' % len(nombres))
    for i, nombre in enumerate(nombres):
        codigo = acciones[i] if i < len(acciones) else None
        etiqueta = ACCIONES.get(codigo, '动作 %s' % codigo if codigo is not None else '?')
        print('    %2d. %s — %s' % (i + 1, nombre, etiqueta))
    if len(acciones) != len(nombres):
        print('  注意：%d 个名称但 %d 个动作' % (len(nombres), len(acciones)))
    return len(nombres)


def limpiar_archivo(ruta, dry_run):
    with open(ruta, 'rb') as f:
        buf = f.read()
    recs = parsear(buf)
    claves = {clave for _, _, clave, _ in recs}
    if CLAVE_NOMBRES not in claves and CLAVE_ACCIONES not in claves:
        print('  没有「物品处理」数据，跳过')
        return False

    print('  存档: %s' % ruta)
    total = describir(buf, recs)
    if dry_run:
        print('  [dry-run] 将删除记录 %d / %d，不改文件' % (CLAVE_NOMBRES, CLAVE_ACCIONES))
        return True

    # Respaldo antes de tocar nada.
    sello = datetime.datetime.now().strftime('%Y%m%d-%H%M%S')
    respaldo = '%s.bak-%s' % (ruta, sello)
    shutil.copy2(ruta, respaldo)

    nuevo = b''.join(buf[ini:fin] for ini, fin, clave, _ in recs
                     if clave not in (CLAVE_NOMBRES, CLAVE_ACCIONES))
    # Verificacion: el resultado se vuelve a parsear entero y ya no tiene
    # las dos claves; no queda ningun byte suelto.
    nuevas = parsear(nuevo)
    if len(nuevas) != len(recs) - len([1 for _, _, c, _ in recs
                                       if c in (CLAVE_NOMBRES, CLAVE_ACCIONES)]):
        raise ValueError('numero de registros inesperado tras limpiar')
    if any(c in (CLAVE_NOMBRES, CLAVE_ACCIONES) for _, _, c, _ in nuevas):
        raise ValueError('las claves no se borraron')

    temporal = ruta + '.tmp'
    with open(temporal, 'wb') as f:
        f.write(nuevo)
    os.replace(temporal, ruta)

    print('  已备份: %s' % respaldo)
    print('  已清空 %s 项「物品处理」设置（其余设置未动）'
          % (total if total is not None else '?'))
    return True


def main():
    ap = argparse.ArgumentParser(
        description='清空天使守护精灵「物品处理」列表（客户端 RobotData 存档）')
    ap.add_argument('--file', action='append', default=[],
                    help='RobotData 存档路径，可重复')
    ap.add_argument('--dir', action='append', default=[],
                    help='额外扫描的 save/data 目录，可重复')
    ap.add_argument('--character', default=None,
                    help='只处理文件名包含该角色名的存档')
    ap.add_argument('--dry-run', action='store_true', help='只显示，不写入')
    ap.add_argument('--force', action='store_true',
                    help='客户端仍在运行时也强行写入（不推荐）')
    args = ap.parse_args()

    rutas = list(args.file)
    if not rutas:
        dirs = list(DIRS_POR_DEFECTO) + list(args.dir)
        for d in dirs:
            if not os.path.isdir(d):
                continue
            for nombre in sorted(os.listdir(d)):
                if nombre.startswith('RobotData_') and nombre.endswith('.data'):
                    rutas.append(os.path.join(d, nombre))
    if args.character:
        filtro = args.character.lower()
        rutas = [r for r in rutas if filtro in os.path.basename(r).lower()]
    if not rutas:
        print('没有找到 RobotData_*.data；用 --file 或 --dir 指定位置。')
        return 2

    if not args.dry_run:
        exe = cliente_abierto()
        if exe and not args.force:
            print('检测到 %s 正在运行。请先完全关闭游戏客户端再执行。' % exe)
            print('（客户端运行时会不断重写该存档，写入会被覆盖。）')
            return 1

    print('=== 天使守护精灵 · 物品处理 ===')
    tocados = 0
    for ruta in rutas:
        print('\n[%s]' % os.path.basename(ruta))
        try:
            if limpiar_archivo(ruta, args.dry_run):
                tocados += 1
        except (OSError, ValueError) as e:
            print('  错误: %s' % e)
            return 2
    print('\n完成：%d 个存档%s。' % (tocados, '待清空' if args.dry_run else '已清空'))
    return 0


if __name__ == '__main__':
    sys.exit(main())
