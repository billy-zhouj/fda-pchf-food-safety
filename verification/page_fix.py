#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""page_fix.py —— 按提取件权威页码，把卡内 [pdf-page N] 标注订正为实际命中页。

仅订正「引文能在提取件中命中、但标注页码不符」的情况（即 checkcard 的 ~~ 行），
不改动 MISS（内容找不到）的引文——那些需要人工判断，脚本不臆测。

用法:
    python verification/page_fix.py <card.md> <extracted.md> [--apply]
默认 dry-run 打印每处订正；--apply 才写盘。保留原文件换行风格（CRLF/LF）。
"""
import re, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from checkcard import load, segments, locate

def main():
    args = [a for a in sys.argv[1:] if a != '--apply']
    apply = '--apply' in sys.argv
    if len(args) < 2:
        print(__doc__); sys.exit(64)
    card, pdf = args
    pages = load(pdf)
    raw = open(card, encoding='utf-8', newline='').read()
    crlf = '\r\n' in raw
    lines = raw.split('\r\n' if crlf else '\n')

    # 逐条引文：命中片段 -> 计算 actual 页；回填到「紧随的出处行」里的 [pdf-page N]
    fixes = 0
    for i, ln in enumerate(lines):
        m = re.match(r'>\s+"(.+)"\s*$', ln.strip())
        if not m:
            continue
        segs = segments(m.group(1))
        hits = [locate(pages, s) for s in segs]
        if any(h is None for h in hits):
            continue  # MISS 不动
        actual = hits[0]
        # 出处行可能在 i+1..i+3；找含 pdf-page 的第一行
        for j in range(i, min(i + 4, len(lines))):
            pm = re.search(r'(\[pdf-page )(\d+)(\])', lines[j])
            if pm:
                if int(pm.group(2)) != actual:
                    old = lines[j]
                    lines[j] = old[:pm.start()] + '%s%d%s' % (pm.group(1), actual, pm.group(3)) + old[pm.end():]
                    fixes += 1
                    print('L%d: p%s -> p%s  [%s]' % (j + 1, pm.group(2), actual, m.group(1)[:40]))
                break
    print('\n共订正 %d 处页码标注%s' % (fixes, '' if apply else '（dry-run，加 --apply 写盘）'))
    if apply and fixes:
        open(card, 'w', encoding='utf-8', newline='').write(('\r\n' if crlf else '\n').join(lines))
        print('已写盘:', card)

if __name__ == '__main__':
    main()
