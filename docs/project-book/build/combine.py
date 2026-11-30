"""把 01–05 合成一个 Markdown 大文档：书名、说明、目录，然后按顺序拼接各板块。"""
import re, sys
from pathlib import Path
d = Path(sys.argv[1])
parts = ['01-项目概述.md', '02-硬件设计.md', '03-软件设计.md', '04-总结.md', '05-附录.md']
head = ['# 五板多参数监护仪 · 项目书', '',
        '> 工程样机，非临床用途。内容依据仓库手册 `docs/handbook/`、验收报告和各轮复核记录；冻结日期 2026-11-30。', '',
        '**目录**', '']
for p in parts:
    title = (d / p).read_text(encoding='utf-8').splitlines()[0].lstrip('# ').strip()
    head.append(f'- {title}')
body = []
for p in parts:
    text = (d / p).read_text(encoding='utf-8').rstrip() + '\n'
    body += ['', '---', '', text]
(d / '项目书.md').write_text('\n'.join(head) + '\n' + '\n'.join(body), encoding='utf-8')
print('lines', sum(1 for _ in (d / '项目书.md').open(encoding='utf-8')))
