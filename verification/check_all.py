#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""check_all.py —— 全包引文回归（一键）。

两类来源：
  PAGED   : verification/extracted/paged/*.md  带 `<!-- pdf-page N -->`，校验逐字命中 + 页码标注。
  PAGELESS: verification/extracted/pageless/*.md 无页标记（旧管线/整篇文档），只校验逐字命中。

MANIFEST 把每张能力卡映射到其权威提取件。新增来源时在此登记即可。
未列入 MANIFEST 的卡 = 无可复核提取件（如纯综合卡），跳过。

用法:
    python verification/check_all.py            # 全量
    python verification/check_all.py CAP-39     # 只跑某卡（id 或文件名子串）
    python verification/check_all.py --strict    # 页码待订正也视为失败(退出码非0)
"""
import re, os, sys, glob
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
from checkcard import load, segments, locate, norm  # noqa: E402

C = 'references/capabilities'
P = 'verification/extracted/paged'
Q = 'verification/extracted/pageless'

# (卡相对路径, 提取件相对路径, 模式)  模式: 'paged' | 'pageless'
MANIFEST = [
    # ---- 分页提取件（逐字 + 页码）----
    (C + '/intentional-adulteration-defense.md',   P + '/cfr-part121-2026.md',            'paged'),
    (C + '/intentional-adulteration-secg.md',      P + '/secg-part121-ia-2020.md',        'paged'),
    (C + '/intentional-adulteration-draft-2019.md',P + '/draft-ia-2018-part1.md',         'paged'),
    (C + '/intentional-adulteration-draft-2020.md',P + '/draft-ia-2016.md',               'paged'),
    (C + '/food-traceability-records.md',          [P + '/cfr-part1-subpartS-2026.md',
                                                     P + '/secg-part1-subpartS-2023.md',
                                                     P + '/draft-qa-traceability-2026.md'], 'paged'),
    (C + '/sanitary-transportation.md',            P + '/cfr-part1-subpartO-2026.md',     'paged'),
    (C + '/fsvp-statutory-requirements.md',        P + '/cfr-part1-subpartL-2026.md',     'paged'),
    (C + '/fsvp-guidance-2023.md',                 P + '/fsvp-guidance-2023.md',          'paged'),
    # CAP-30 / CAP-31：入口卡「硬数字速查」表 + 表后引文块（22 段，含 2 段非逐字引用行不设引文块）
    (C + '/food-labeling-requirements.md',         P + '/cfr-part101-2026.md',            'paged'),
    (C + '/direct-food-additives.md',              P + '/cfr-part172-2026.md',            'paged'),
    (C + '/labeling/labeling-architecture.md',             P + '/cfr-part101-2026.md',    'paged'),
    (C + '/labeling/claims-authorization-gates.md',        P + '/cfr-part101-2026.md',    'paged'),
    (C + '/labeling/nutrition-labeling-serving-size.md',   P + '/cfr-part101-2026.md',    'paged'),
    (C + '/labeling/labeling-exemptions-effect-level.md',  P + '/cfr-part101-2026.md',    'paged'),
    (C + '/labeling/specific-foods-warning-statements.md', P + '/cfr-part101-2026.md',    'paged'),
    (C + '/additives/effect-level-ibr-boundary.md',        P + '/cfr-part172-2026.md',    'paged'),
    (C + '/additives/permission-gate-limitation-forms.md', P + '/cfr-part172-2026.md',    'paged'),
    (C + '/additives/preservatives-antimicrobials.md',     P + '/cfr-part172-2026.md',    'paged'),
    (C + '/additives/quality-functionals-longtail-index.md',P + '/cfr-part172-2026.md',   'paged'),
    (C + '/additives/sweeteners-fat-substitutes.md',       P + '/cfr-part172-2026.md',    'paged'),
    # ---- 无页提取件（仅逐字命中，不校验页码）----
    # 综合卡可映射到多个提取件（并集）：引文只要命中任一来源即可。
    (C + '/cgmp-compliance-guide.md',               [Q + '/21-CFR-Part-117-2025.md',
                                                     Q + '/source-secg.md'],            'pageless'),
    (C + '/fsvp-inspection-program.md',             [Q + '/source-cp-7303-878-2023.md'],'pageless'),
    (C + '/seafood-haccp-statutory-requirements.md',[Q + '/source-cfr-part123-2025.md',
                                                     Q + '/source-seafood-hazards-guide-2022.md'],'pageless'),
]


def card_quotes(card_path):
    out = []
    lines = open(os.path.join(ROOT, card_path), encoding='utf-8', newline='') \
        .read().replace('\r\n', '\n').split('\n')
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
        out.append((q, cite))
    return out


def hard(s):
    """只留 [a-z0-9]：忽略一切排版噪声（词内断行空格、连字、引号字形、尾标点）。
    真实引文在字母数字层必然一致；仅当卡内文本被改写/编造时硬匹配才会失败。"""
    return re.sub(r'[^a-z0-9]', '', norm(s))


def run_one(card, ex, mode):
    exs = ex if isinstance(ex, (list, tuple)) else [ex]
    if mode == 'paged':
        # 多来源：每个来源各自一组 pages。命中任一来源即算通过；
        # 仅当命中「首个来源（页码基准件）」时才校验页码——其余来源
        # （SECG、草案指南等）页码基准不同，只作命中判断，不比对页码。
        srcs = [load(os.path.join(ROOT, e)) for e in exs]
        pages = srcs[0]
        joined = ' '.join(' '.join(b for _, b in s) for s in srcs)
        checkpage = True
    else:
        # pageless：文件无 `<!-- pdf-page N -->`，load() 会返回空；读全文归一，多源取并集。
        joined = ' '.join(
            norm(open(os.path.join(ROOT, e), encoding='utf-8', newline='')
                 .read().replace('\r\n', '\n'))
            for e in exs)
        pages = []
        srcs = []
    hardhay = re.sub(r'[^a-z0-9]', '', joined)
    ok = off = miss = known = total = 0
    for q, cite in card_quotes(card):
        total += 1
        segs = segments(q)
        if mode == 'paged':
            # 逐来源尝试：先找基准件，再找其余来源。
            hit_src = None
            hits = None
            for si, s in enumerate(srcs):
                hs = [locate(s, seg) for seg in segs]
                if all(h is not None for h in hs):
                    hit_src, hits = si, hs
                    break
            got = hit_src is not None
            actual = hits[0] if got else None
            # 页码与该引文实际命中的来源比对（各来源页码基准各自独立）。
            verify_page = got
        else:  # pageless：整篇子串
            got = all(norm(s) in joined for s in segs)
            actual = None
            verify_page = False
        if not got:
            if mode == 'paged':
                bad = segs[0]
                for seg in segs:
                    if all(locate(s, seg) is None for s in srcs):
                        bad = seg
                        break
            else:
                bad = next((s for s in segs if norm(s) not in joined), segs[0])
            hb = hard(bad)
            if hb and hb in hardhay:
                # 字母数字层完全一致 → 纯排版伪影（词内断行/连字/引号字形/尾标点），非引文失真
                known += 1
                print('    .. HARD 字母层命中（源转换排版伪影）: %s' % bad[:46])
                continue
            miss += 1
            print('    XX MISS «%s»' % bad[:60])
            continue
        if verify_page:
            rm = re.search(r'pdf-page (\d+)\s*[–—-]\s*(\d+)', cite)
            pm = re.search(r'pdf-page (\d+)', cite)
            declared = int(pm.group(1)) if pm else None
            hi = int(rm.group(2)) if rm else None
            inr = declared is not None and hi is not None and declared <= actual <= hi
            if declared is not None and not inr and actual != declared:
                off += 1
                print('    ~~ PAGE declared=p%d actual=p%d  %s' % (declared, actual, q[:45]))
                continue
        ok += 1
    return total, ok, off, miss, known


def main():
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    strict = '--strict' in sys.argv
    filt = args[0] if args else None
    grand_miss = grand_off = grand_known = 0
    ran = 0
    for card, ex, mode in MANIFEST:
        if filt and filt not in card and filt.replace('CAP-', '').upper() not in card.upper():
            continue
        exs = ex if isinstance(ex, (list, tuple)) else [ex]
        missing = [e for e in exs if not os.path.exists(os.path.join(ROOT, e))]
        if missing:
            print('[SKIP] 提取件缺失 %s' % ', '.join(missing))
            continue
        ran += 1
        total, ok, off, miss, known = run_one(card, ex, mode)
        flag = 'OK ' if (miss == 0 and off == 0) else ('BAD' if miss else 'PAGE')
        kn = ' +已知%d' % known if known else ''
        print('[%s] %-52s %d/%d 命中 (页码待订正%d%s)' % (flag, card.replace(C + '/', ''), ok, total, off, kn))
        grand_miss += miss
        grand_off += off
        grand_known += known
    print('\n共 %d 张卡；未命中 %d 处，页码待订正 %d 处，字母层命中(源排版伪影) %d 处'
          % (ran, grand_miss, grand_off, grand_known))
    bad = grand_miss > 0 or (strict and grand_off > 0)
    sys.exit(1 if bad else 0)


if __name__ == '__main__':
    main()
