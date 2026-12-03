#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""checkcard.py —— 能力卡引文逐字回归校验器（随包分发，可移植）。

用法:
    python verification/checkcard.py <card.md> <extracted.md> [--fix]

约定:
  - 提取件用 `<!-- pdf-page N -->` 标记分页，N 为 **0-based** 物理页序号
    （与 pypdf / PyMuPDF 的 page index 一致；卡内 [pdf-page N] 应引用同一基准）。
  - 卡内每条引文写成一行：`> "被引原文"`，紧随其后 1~3 行内给出处（含 `[pdf-page N]`）。
  - 引文可用 `...` / `……` 省略中间内容：校验器按省略号切成多段，**每段都必须逐字命中**。

norm(): 去 <u>/星号、Unicode 引号破折号转 ASCII、连字符断行合并、空白折叠、小写。
--fix: 对页码不符的引文，打印建议的 0-based 页码，便于订正卡内标注。
退出码: 有 MISS(内容找不到) 返回 1；仅页码不符返回 2；全命中返回 0。
"""
import re, sys

def norm(s):
    s = s.replace('<u>', '').replace('</u>', '')
    s = s.replace('**', '').replace('*', '')
    s = re.sub(r'(?<!\w)_|_(?!\w)', '', s)     # markdown 下划线强调 _word_ / _ 分隔保留词内下划线
    s = s.replace('_', '')                       # 词内下划线（URL/字段名）也忽略
    s = s.replace('\u2019', "'").replace('\u201c', '"').replace('\u201d', '"')
    s = s.replace('\u2014', '--').replace('\u2013', '-')
    s = s.replace('\u00a0', ' ').replace('\u200b', '').replace('\ufeff', '')
    s = re.sub(r'-\s*\n\s*', '', s)          # 连字符断行合并（跨行词）
    s = re.sub(r'\s*-{1,3}\s*', '-', s)      # 任意横线两侧空白+长度归一（em/en/hyphen 与 pypdf 空格差异）
    s = re.sub(r'\s*/\s*', '/', s)           # 斜杠两侧空白（pypdf 把 manufactures/processes 拆成 "manufactures/ processes"）
    s = re.sub(r'\s*§\s*', '§', s)           # § 符号旁空白不稳定
    s = re.sub(r'\s*([(（])\s*', r'\1', s)     # 左括号旁空白（pypdf 常插 "( e.g."）
    s = re.sub(r'\s*([)）])\s*', r'\1 ', s)    # 右括号旁空白归一
    s = re.sub(r'\s*[:,]\s*', lambda m: m.group(0).strip()[0] + ' ', s)  # 冒号/逗号前不留空
    s = re.sub(r'\s+', ' ', s)
    s = re.sub(r'\s*-\s+(?=\()', '-', s)     # "- (1)" 类编号引导
    s = re.sub(r'\s+', ' ', s)
    return s.strip().lower()

def load(fn):
    txt = open(fn, encoding='utf-8').read()
    parts = re.split(r'<!-- pdf-page (\d+) -->', txt)
    pages = [(int(parts[i]), norm(parts[i + 1])) for i in range(1, len(parts), 2)]
    # 两种提取件约定并存：
    #  A) 前置标记式（pypdf 管线，如 cfr-part121）：`<!-- pdf-page N -->` 之后是第 N 页内容，
    #     首标记为 0，标记前的头部是少量垃圾，忽略。
    #  B) 后置标记式（pdf2md-pro 管线，如 cfr-part101/172）：标记排在所辖页内容**之后**，
    #     且前置无用页（封面/目录）被裁掉，故首标记 N>0 时，其之前的正文属于第 N 页。
    head = norm(parts[0])
    if pages and len(head) > 40:
        first = pages[0][0]
        if first > 0:
            pages.insert(0, (first, head))
    return pages

def locate(pages, frag):
    """返回该片段命中的 0-based 页码；先页内、再跨页拼接。找不到返回 None。"""
    n = norm(frag)
    if not n:
        return None
    for pno, body in pages:
        if n in body:
            return pno
    joined = ' '.join(b for _, b in pages)
    if n in joined:
        idx = joined.find(n); acc = 0
        for pno, body in pages:
            acc += len(body) + 1
            if acc > idx:
                return pno
    return None

def segments(q):
    """按省略号切段；无省略号则整条一段。"""
    segs = re.split(r'\.{3,}|\u2026+', q)
    return [s for s in (x.strip() for x in segs) if s]

def main():
    args = [a for a in sys.argv[1:] if a != '--fix']
    fix = '--fix' in sys.argv
    if len(args) < 2:
        print(__doc__); sys.exit(64)
    card, pdf = args[0], args[1]
    pages = load(pdf)
    lines = open(card, encoding='utf-8').read().replace('\r', '').split('\n')

    miss = off = ok = total = 0
    for i, ln in enumerate(lines):
        m = re.match(r'>\s+"(.+)"\s*$', ln.strip())
        if not m:
            continue
        q = m.group(1)
        cite = ''
        for j in range(i + 1, min(i + 4, len(lines))):
            if lines[j].strip().startswith('>'):
                cite = lines[j]
                break
        # 页码可写成单值 [pdf-page 7] 或区间 [pdf-page 7–9]（引文跨页）。
        rm = re.search(r'pdf-page (\d+)\s*[–—-]\s*(\d+)', cite)
        pm = re.search(r'pdf-page (\d+)', cite) or re.search(r'\[pdf-page (\d+)\]', q)
        declared = int(pm.group(1)) if pm else None
        declared_hi = int(rm.group(2)) if rm else None
        total += 1

        segs = segments(q)
        hit_pages = [locate(pages, s) for s in segs]
        if any(h is None for h in hit_pages):
            miss += 1
            badseg = segs[hit_pages.index(None)]
            print('XX  quote#%d MISS  declared=p%s  «%s» …%s'
                  % (total, declared, badseg[:50], q[60:]))
            continue
        actual = hit_pages[0]
        in_range = (declared is not None and declared_hi is not None
                    and declared <= actual <= declared_hi)
        if declared is not None and not in_range and actual != declared:
            off += 1
            tail = ' -> 建议改为 [pdf-page %d]' % actual if fix else ''
            print('~~  quote#%d PAGE  declared=p%d actual=p%d  %s%s'
                  % (total, declared, actual, q[:50], tail))
        else:
            ok += 1

    print('\n总计 %d 条引文：命中且页码正确 %d，页码待订正 %d，未命中 %d'
          % (total, ok, off, miss))
    sys.exit(1 if miss else (2 if off else 0))

if __name__ == '__main__':
    main()
