"""Mantiene el dibujo del cliente de Angels Online al perder el foco.

El cliente (angel.dat, DirectDraw) sigue simulando y luchando en segundo
plano, pero deja de dibujar cuando recibe WM_ACTIVATEAPP FALSE. Este
ayudante busca sus ventanas y les manda WM_ACTIVATEAPP TRUE mientras no
sean la ventana en primer plano.

No cambia el foco real, no toca angel.dat y no habla con el servidor.

Uso:
    python tools/cliente_fondo.py
    python tools/cliente_fondo.py --verbose
    python tools/cliente_fondo.py --status
    python tools/cliente_fondo.py --stop
"""
from __future__ import annotations

import argparse
import atexit
import ctypes
import ctypes.wintypes as wt
import logging
import os
import pathlib
import signal
import sys
import time
from logging.handlers import RotatingFileHandler


RAIZ = pathlib.Path(__file__).resolve().parent.parent
LOG_PATH = RAIZ / "logs" / "cliente_fondo.log"
PID_PATH = RAIZ / "logs" / "cliente_fondo.pid"
STOP_PATH = RAIZ / "logs" / "cliente_fondo.stop"
MUTEX_NAME = "Local\\AngelsOnline-ClienteFondo"

CLASE_VENTANA = "_MIDAGEONL_"
PROCESOS_CLIENTE = {"angel.dat", "angel.exe"}
WM_ACTIVATEAPP = 0x001C

ERROR_ALREADY_EXISTS = 183
PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
SYNCHRONIZE = 0x00100000


user32 = ctypes.WinDLL("user32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

WNDENUMPROC = ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)

user32.EnumWindows.argtypes = [WNDENUMPROC, wt.LPARAM]
user32.EnumWindows.restype = wt.BOOL
user32.GetWindowTextLengthW.argtypes = [wt.HWND]
user32.GetWindowTextLengthW.restype = ctypes.c_int
user32.GetWindowTextW.argtypes = [wt.HWND, wt.LPWSTR, ctypes.c_int]
user32.GetWindowTextW.restype = ctypes.c_int
user32.GetClassNameW.argtypes = [wt.HWND, wt.LPWSTR, ctypes.c_int]
user32.GetClassNameW.restype = ctypes.c_int
user32.GetWindowThreadProcessId.argtypes = [wt.HWND, ctypes.POINTER(wt.DWORD)]
user32.GetWindowThreadProcessId.restype = wt.DWORD
user32.IsWindowVisible.argtypes = [wt.HWND]
user32.IsWindowVisible.restype = wt.BOOL
user32.IsIconic.argtypes = [wt.HWND]
user32.IsIconic.restype = wt.BOOL
user32.IsWindow.argtypes = [wt.HWND]
user32.IsWindow.restype = wt.BOOL
user32.GetForegroundWindow.restype = wt.HWND
user32.PostMessageW.argtypes = [wt.HWND, wt.UINT, ctypes.c_size_t, ctypes.c_ssize_t]
user32.PostMessageW.restype = wt.BOOL

kernel32.OpenProcess.argtypes = [wt.DWORD, wt.BOOL, wt.DWORD]
kernel32.OpenProcess.restype = wt.HANDLE
kernel32.CloseHandle.argtypes = [wt.HANDLE]
kernel32.CloseHandle.restype = wt.BOOL
kernel32.QueryFullProcessImageNameW.argtypes = [
    wt.HANDLE,
    wt.DWORD,
    wt.LPWSTR,
    ctypes.POINTER(wt.DWORD),
]
kernel32.QueryFullProcessImageNameW.restype = wt.BOOL
kernel32.CreateMutexW.argtypes = [ctypes.c_void_p, wt.BOOL, wt.LPCWSTR]
kernel32.CreateMutexW.restype = wt.HANDLE
kernel32.OpenMutexW.argtypes = [wt.DWORD, wt.BOOL, wt.LPCWSTR]
kernel32.OpenMutexW.restype = wt.HANDLE


def _titulo(hwnd):
    largo = user32.GetWindowTextLengthW(hwnd)
    if largo <= 0:
        return ""
    buffer = ctypes.create_unicode_buffer(largo + 1)
    user32.GetWindowTextW(hwnd, buffer, largo + 1)
    return buffer.value


def _clase(hwnd):
    buffer = ctypes.create_unicode_buffer(256)
    user32.GetClassNameW(hwnd, buffer, 256)
    return buffer.value


def _nombre_proceso(pid):
    handle = kernel32.OpenProcess(
        PROCESS_QUERY_LIMITED_INFORMATION, False, pid
    )
    if not handle:
        return ""
    try:
        buffer = ctypes.create_unicode_buffer(32768)
        largo = wt.DWORD(len(buffer))
        if not kernel32.QueryFullProcessImageNameW(
            handle, 0, buffer, ctypes.byref(largo)
        ):
            return ""
        return pathlib.Path(buffer.value).name.lower()
    finally:
        kernel32.CloseHandle(handle)


def ventanas_cliente():
    """Las ventanas visibles del juego, como [(hwnd, titulo), ...]."""
    encontradas = []

    @WNDENUMPROC
    def _recorrer(hwnd, _):
        if not user32.IsWindowVisible(hwnd):
            return True
        if _clase(hwnd) != CLASE_VENTANA:
            return True
        pid = wt.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        nombre = _nombre_proceso(pid.value)
        if nombre and nombre not in PROCESOS_CLIENTE:
            return True
        encontradas.append((int(hwnd), _titulo(hwnd)))
        return True

    user32.EnumWindows(_recorrer, 0)
    return encontradas


def _activar(hwnd, activo):
    return bool(
        user32.PostMessageW(hwnd, WM_ACTIVATEAPP, 1 if activo else 0, 0)
    )


def helper_vivo():
    """True si ya hay una instancia del ayudante en esta sesion."""
    handle = kernel32.OpenMutexW(SYNCHRONIZE, False, MUTEX_NAME)
    if not handle:
        return False
    kernel32.CloseHandle(handle)
    return True


def _tomar_mutex():
    ctypes.set_last_error(0)
    handle = kernel32.CreateMutexW(None, False, MUTEX_NAME)
    if not handle:
        raise ctypes.WinError(ctypes.get_last_error())
    if ctypes.get_last_error() == ERROR_ALREADY_EXISTS:
        kernel32.CloseHandle(handle)
        return None
    return handle


def _configurar_log(verbose):
    LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    logger = logging.getLogger("cliente_fondo")
    logger.setLevel(logging.DEBUG if verbose else logging.INFO)
    logger.propagate = False
    for handler in list(logger.handlers):
        logger.removeHandler(handler)
    formato = logging.Formatter("%(asctime)s %(levelname)s %(message)s")
    file_handler = RotatingFileHandler(
        str(LOG_PATH), maxBytes=256 * 1024, backupCount=2, encoding="utf-8"
    )
    file_handler.setFormatter(formato)
    logger.addHandler(file_handler)
    if verbose and sys.stderr is not None:
        console = logging.StreamHandler(sys.stderr)
        console.setFormatter(formato)
        logger.addHandler(console)
    return logger


def _escribir_pid():
    PID_PATH.parent.mkdir(parents=True, exist_ok=True)
    PID_PATH.write_text(str(os.getpid()), encoding="ascii")


def _borrar_pid():
    try:
        if PID_PATH.exists() and PID_PATH.read_text(encoding="ascii").strip() == str(os.getpid()):
            PID_PATH.unlink()
    except OSError:
        pass


def _bucle(args, log):
    spoofed = set()
    sin_clientes = None
    try:
        while True:
            if STOP_PATH.exists():
                try:
                    STOP_PATH.unlink()
                except OSError:
                    pass
                log.info("parada solicitada")
                break

            ventanas = ventanas_cliente()
            foreground = user32.GetForegroundWindow()
            presentes = set()

            for hwnd, titulo in ventanas:
                presentes.add(hwnd)
                if hwnd == foreground:
                    if hwnd in spoofed:
                        spoofed.discard(hwnd)
                        log.debug("pasa a primer plano: %s", hex(hwnd))
                    continue
                if user32.IsIconic(hwnd) and not args.minimizados:
                    if hwnd in spoofed:
                        _activar(hwnd, False)
                        spoofed.discard(hwnd)
                        log.debug("minimizado, se pausa: %s", hex(hwnd))
                    continue
                if hwnd not in spoofed:
                    if _activar(hwnd, True):
                        spoofed.add(hwnd)
                        log.info("render activado: %s %s", hex(hwnd), titulo)
                    else:
                        log.warning("no se pudo activar %s", hex(hwnd))

            for hwnd in list(spoofed):
                if hwnd not in presentes:
                    if user32.IsWindow(hwnd):
                        _activar(hwnd, False)
                    spoofed.discard(hwnd)

            if ventanas:
                sin_clientes = None
            elif sin_clientes is None:
                sin_clientes = time.monotonic()
            elif (
                args.idle_exit
                and time.monotonic() - sin_clientes >= args.idle_exit
            ):
                log.info("sin clientes durante %s s; salgo", args.idle_exit)
                break

            time.sleep(args.interval)
    finally:
        for hwnd in list(spoofed):
            if user32.IsWindow(hwnd):
                _activar(hwnd, False)
        spoofed.clear()
        log.info("ayudante detenido")


def _parar():
    if not helper_vivo():
        print("cliente_fondo no esta corriendo")
        try:
            STOP_PATH.unlink()
        except OSError:
            pass
        return 0
    STOP_PATH.parent.mkdir(parents=True, exist_ok=True)
    STOP_PATH.write_text("stop", encoding="ascii")
    limite = time.monotonic() + 5.0
    while time.monotonic() < limite:
        if not helper_vivo():
            print("cliente_fondo detenido")
            return 0
        time.sleep(0.2)
    print("cliente_fondo no se detuvo a tiempo")
    return 1


def _estado():
    print("corriendo:", "si" if helper_vivo() else "no")
    for hwnd, titulo in ventanas_cliente():
        print(hex(hwnd), titulo)
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Mantiene el dibujo del cliente al perder el foco."
    )
    parser.add_argument("--interval", type=float, default=0.2)
    parser.add_argument("--idle-exit", type=float, default=300.0)
    parser.add_argument("--minimizados", action="store_true")
    parser.add_argument("--verbose", "-v", action="store_true")
    parser.add_argument("--status", action="store_true")
    parser.add_argument("--stop", action="store_true")
    args = parser.parse_args(argv)
    args.interval = max(0.05, min(5.0, args.interval))

    if args.stop:
        return _parar()
    if args.status:
        return _estado()

    log = _configurar_log(args.verbose)
    mutex = _tomar_mutex()
    if mutex is None:
        log.info("ya hay otra instancia; salgo")
        return 0

    try:
        _escribir_pid()
        atexit.register(_borrar_pid)
        try:
            signal.signal(signal.SIGINT, signal.default_int_handler)
        except (ValueError, OSError):
            pass
        log.info(
            "inicio pid=%s intervalo=%.2f idle_exit=%s",
            os.getpid(),
            args.interval,
            args.idle_exit,
        )
        _bucle(args, log)
        return 0
    except KeyboardInterrupt:
        log.info("interrumpido")
        return 0
    except Exception:
        log.exception("error fatal")
        return 1
    finally:
        _borrar_pid()
        kernel32.CloseHandle(mutex)


if __name__ == "__main__":
    raise SystemExit(main())
