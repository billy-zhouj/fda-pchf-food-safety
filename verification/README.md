# verification/ — 引文逐字回归工具链

本目录是技能包的**可移植复核层**：任何一张能力卡的英文引文，都能在这里对着权威提取件逐字、逐页重新验证，不再依赖会话外的临时目录。

## 目录结构

```
verification/
├── check_all.py        一键全包回归（21 张已收来源卡 → 0 未命中）
├── checkcard.py        单卡校验器：逐字命中 + 页码标注核对，支持 `...` 省略号分段
├── page_fix.py         按提取件权威页码，批量订正卡内 [pdf-page N] 标注（dry-run 默认）
├── pdfpage_clean.py    从 PDF 生成带 `<!-- pdf-page N -->`(0-based) 的提取件，清洗 eCFR 页眉页脚
└── extracted/
    ├── paged/          9 份**带页标**提取件（cfr-part121 / subpartL·O·S / part101 / part172 /
    │                   secg-part121-ia / draft-ia-2016 / draft-ia-2018 / fsvp-guidance-2023）
    └── pageless/       20 份**无页标**来源正文（旧管线 source-*.md + books/_inbox 的 Part 117 件）
```

## 日常用法

```bash
python verification/check_all.py            # 全量回归；退出码 0 = 无未命中
python verification/check_all.py CAP-39     # 只跑某卡（按文件名子串过滤）
python verification/check_all.py --strict   # 页码待订正也判失败（退出码非 0）

# 单卡细查（给出页码建议）
python verification/checkcard.py references/capabilities/fsvp-guidance-2023.md \
       verification/extracted/paged/fsvp-guidance-2023.md --fix

# 某来源加了新页码标注后，批量订正
python verification/page_fix.py <卡.md> <提取件.md>          # 先看 dry-run
python verification/page_fix.py <卡.md> <提取件.md> --apply  # 再写盘
```

## 页码口径（全包统一）

- 提取件用 `<!-- pdf-page N -->`，**N 为 0-based 物理页序号**（与 pypdf / PyMuPDF 的 page index 一致）。
- 卡内 `[pdf-page N]` 应引用同一基准；引文跨页可写区间 `[pdf-page 7–9]`，校验器判「落在区间内即命中」。
- 历史坑（本次已修）：CAP-33(§1.5xx)、CAP-32(§121.xxx) 曾按 PDF 页脚「page N of M」的 **1-based 印刷页码**标注，与其余卡差 1；已统一到 0-based。

## checkcard / check_all 的容错设计

PDF 转 Markdown 不可避免引入排版噪声。校验器在 `norm()` 里归一以下**伪影**（不影响法律忠实度）：

- 连/短/长横线（em/en/hyphen）与斜杠、`§`、括号旁的空白漂移；
- 词内断行连字（`botu-linum`、`smoke-\nflavored`）；
- Markdown 强调符号 `*`/`_`、Unicode 引号与弯撇；
- 卡内有意用 `...`/`……` 省略中段 —— 校验器按省略号**切段，每段都必须逐字命中**。

若某条引文 exact 匹配失败，`check_all` 还会做一次**字母数字层硬匹配**（只留 `[a-z0-9]`）：
命中则标注为「源排版伪影」（当前 5 处，均为转换噪声，非引文失真）；
硬匹配也失败才是真 MISS，须人工核对卡文是否忠于原文。

## 关于 pageless/ 的重复

`extracted/pageless/` 里的 20 份正文，与仓库根 `source-*.md`、`books/_inbox/21-CFR-Part-117-2025.md` 内容相同（后者受 sparse-checkout 遮挡、不在安装态工作树）。这里放副本，是为了让**新克隆 + sparse 收敛后仍能一键回归**，不必先 `--full` 还原完整工作树。若将来瘦身，可改为脚本从 `git show HEAD:<path>` 现取。
