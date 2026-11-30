# -*- coding: utf-8 -*-
"""Crea el PR upstream/main <- dyboy1995:fix/banco-alquiler usando la
credencial guardada del helper de git (nunca imprime el token)."""
import io
import json
import subprocess
import sys
import urllib.request

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
GIT = r'C:\Program Files\WindowsApps\OpenAI.CodexPrimaryRuntime.v26-1119-907-0_26.1119.907.0_x64__3k8sg7r9htsxt\dependencies\native\git\cmd\git.exe'
REPO = r'D:\Angels-Online-Preservation'
API = 'https://api.github.com/repos/SoulOfKarma/Angels-Online-Preservation/pulls'

r = subprocess.run([GIT, 'credential', 'fill'],
                   input='protocol=https\nhost=github.com\n\n',
                   capture_output=True, text=True, cwd=REPO)
token = None
for l in r.stdout.splitlines():
    if l.startswith('password='):
        token = l.split('=', 1)[1]
if not token:
    print('sin credencial guardada')
    sys.exit(1)

TITULO = 'fix(banco): alquiler de cofres del banco personal'
CUERPO = """## Problema

El dialogo "Rent" del banco personal manda C2S 0x002F con cuerpo
`[u8 0x17][LE32 cofre 0..23][LE32 periodo 0..3]` (0=1 dia, 1=7 dias,
2=30 dias, 3=permanente). Ese paquete caia en el camino del arrastre
(contenedor 23) y el servidor nunca contestaba: el cofre no se alquilaba
y cada intento quedaba registrado como `banco: movimiento 0 -> 3 no
resuelto`.

## REA del cliente

- `game.sendrentbank` (0x613700 en el cliente CN; 0x614E20 en el de IGG
  segun `opcodes_cliente.json`, que ya apunta esta nativa al 0x002F con
  cuerpo de 9 bytes) es el unico emisor de C2S 0x002F con ese cuerpo.
- El estado "alquilado" no se sincroniza con una respuesta dedicada: el
  cliente consulta el array de registros de cuenta (stage+0x61d0) con
  `game.isbankrent` (0x58b530) / `game.getbankbagmsg` (0x58b1f0) en la
  posicion `0x74+cofre` (cofres 1..6) o `0x186+cofre` (cofres 7..24).
- Los registros viajan en 0x001B/0x004E; el 0x004E tipo 2 BORRA todo el
  array de cuenta al abrir el banco (0x605480 -> FUN_005117a0), asi que
  los alquileres vigentes deben viajar dentro de ese paquete.
- Llaves fijadas por el propio cliente (0x5d4050 / 0x58b000): 1 dia
  1999/79744, 7 dias 2000/19243, 30 dias 2001/79743, permanente
  2734/79742 (+35771 en cofres 7..24 via el rango 0x8bbb..0x8bcc).

## Cambios

- `server/app.py`: `_alquilar_banco` reconoce el paquete (0x17 + 9 bytes)
  antes del camino del arrastre, valida cofre libre y llave, consume la
  llave del inventario, persiste el alquiler y envia el registro por
  0x001B. `_paquete_banco_personal` y el camino de dialogo reenvian los
  registros vigentes en el 0x004E.
- `server/inventario.py`: `registro_alquiler_banco` /
  `registros_alquiler_banco` (entrada de 86 bytes con la ranura del
  cofre, la llave y el fin del alquiler) y parametro `extra` para
  `almacen`.
- `server/login.py` / `server/cuentas.py`: `banco_alquileres` por
  personaje, con carga y guardado.
- `tools/test_banco_alquiler.py`: pruebas de regresion (alquiler
  permanente y limitado, llave ausente, cofre ya alquilado, arrastres no
  confundidos, y el 0x004E con los registros vigentes y los vencidos
  fuera).

## Verificacion

- `tools/test_banco_alquiler.py` + `server/test_equipo_misiones.py` +
  `tools/test_card_use_route.py` + `tools/test_item_mall.py`: 37 pruebas
  en verde sobre la rama limpia de `main`.
"""

payload = json.dumps({'title': TITULO, 'body': CUERPO,
                      'head': 'dyboy1995:fix/banco-alquiler',
                      'base': 'main'}).encode('utf-8')
req = urllib.request.Request(API, data=payload, method='POST', headers={
    'Authorization': 'Bearer ' + token,
    'Accept': 'application/vnd.github+json',
    'Content-Type': 'application/json',
    'User-Agent': 'dyboy1995-local',
})
try:
    with urllib.request.urlopen(req, timeout=60) as resp:
        data = json.loads(resp.read().decode('utf-8'))
        print('PR creada: #%d %s' % (data.get('number'), data.get('html_url')))
        print('estado:', data.get('state'))
except urllib.error.HTTPError as e:
    cuerpo = e.read().decode('utf-8', 'replace')
    print('HTTP %d: %s' % (e.code, cuerpo[:800]))
