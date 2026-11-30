# -*- coding: utf-8 -*-
import io
import json
import urllib.request
import sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
req = urllib.request.Request(
    'https://api.github.com/repos/SoulOfKarma/Angels-Online-Preservation/pulls/21',
    headers={'Accept': 'application/vnd.github+json', 'User-Agent': 'dyboy1995-local'})
with urllib.request.urlopen(req, timeout=30) as r:
    d = json.loads(r.read().decode('utf-8'))
print('titulo:', d['title'])
print('estado:', d['state'], '| draft:', d['draft'], '| mergeable:', d.get('mergeable'))
print('head:', d['head']['label'], '@', d['head']['sha'][:8])
print('base:', d['base']['label'])
print('commits:', d['commits'], '| files:', d['changed_files'],
      '| +', d['additions'], '/ -', d['deletions'])
print('url:', d['html_url'])
