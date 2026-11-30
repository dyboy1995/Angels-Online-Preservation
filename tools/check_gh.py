# -*- coding: utf-8 -*-
import io
import os
import subprocess
import sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
GH = None
for cand in (r'C:\Program Files\GitHub CLI\gh.exe',
             r'C:\Program Files (x86)\GitHub CLI\gh.exe',
             os.path.expandvars(r'%LOCALAPPDATA%\Programs\GitHub CLI\gh.exe')):
    if os.path.exists(cand):
        GH = cand
        break
print('gh:', GH or 'no encontrado')
print('GH_TOKEN:', 'set' if os.environ.get('GH_TOKEN') else 'no')
print('GITHUB_TOKEN:', 'set' if os.environ.get('GITHUB_TOKEN') else 'no')
# credencial guardada del push (helper de credenciales de git)
GIT = r'C:\Program Files\WindowsApps\OpenAI.CodexPrimaryRuntime.v26-1119-907-0_26.1119.907.0_x64__3k8sg7r9htsxt\dependencies\native\git\cmd\git.exe'
r = subprocess.run([GIT, 'credential', 'fill'],
                   input='protocol=https\nhost=github.com\n\n',
                   capture_output=True, text=True, cwd=r'D:\Angels-Online-Preservation',
                   timeout=30, shell=True if os.name == 'nt' else False)
out = r.stdout
has_pass = 'password=' in out
user = ''
for l in out.splitlines():
    if l.startswith('username='):
        user = l.split('=', 1)[1]
print('credencial git: usuario=%s password=%s' % (user or '?', 'PRESENTE' if has_pass else 'NO'))
