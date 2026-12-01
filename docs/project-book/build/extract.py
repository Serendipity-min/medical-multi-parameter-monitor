import re, sys
from pathlib import Path
src = Path(sys.argv[1]).read_text(encoding='utf-8')
out = Path('mmd'); out.mkdir(exist_ok=True)
for i, m in enumerate(re.finditer(r'```mermaid\n(.*?)```', src, re.S), 1):
    (out / f'd{i:02d}.mmd').write_text(m.group(1), encoding='utf-8')
print(i)
