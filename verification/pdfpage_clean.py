# -*- coding: utf-8 -*-
"""带 eCFR 页眉页脚清洗的分页提取，输出 0-based `<!-- pdf-page N -->`。
用法: python pdfpage_clean.py <in.pdf> <out.md>
清洗: 每页尾部重复的 running header/footer（eCFR 声明、标题+日期、"page N of M" 页码行）。
"""
import re, sys
from pypdf import PdfReader

src, dst = sys.argv[1], sys.argv[2]
r = PdfReader(src)
BOIL = [
    re.compile(r'^\s*This content is from the eCFR.*$'),
    re.compile(r'^\s*21 CFR .* \(up to date as of .*\)\s*$'),
    re.compile(r'^\s*.*21 CFR .* \(Nov\. \d+, \d{4}\)\s*$'),
    re.compile(r'^\s*Foreign Supplier Verification Programs for Food Importers( 21 CFR.*)?\s*$'),
    re.compile(r'^\s*21 CFR .* \(enhanced display\) page \d+ of \d+\s*$'),
    re.compile(r'^\s*page \d+ of \d+\s*$', re.I),
]
def clean(line):
    return any(p.match(line) for p in BOIL)

out = []
for i, page in enumerate(r.pages):
    txt = page.extract_text() or ""
    keep = [ln for ln in txt.split("\n") if not clean(ln)]
    out.append("<!-- pdf-page %d -->" % i)
    out.append("\n".join(keep).strip("\n"))
    out.append("")
open(dst, "w", encoding="utf-8", newline="\n").write("\n".join(out))
print("pages:", len(r.pages), "-> cleaned ->", dst)
