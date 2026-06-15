#!/usr/bin/env python3
"""
预处理脚本：将 all法律法规/ 中的法规文件解析、清洗、结构化分割、
关联标签，最终输出 corpus.json 供问答系统使用。

用法：在项目根目录 D:\语言处理\pre\ 下运行：
    python data_preparation/preprocess.py
"""

import os
import re
import sys
import json
from datetime import datetime
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import openpyxl
from backend.document_parser import parse_docx, parse_doc, parse_pdf, decode_doc_text


# ============================================================
# 全局配置
# ============================================================

BASE_DIR = Path(__file__).resolve().parent.parent  # D:\语言处理\pre
DATA_DIR = BASE_DIR / "all法律法规"
EXCEL_PATH = BASE_DIR / "法律法规标签.xlsx"
OUTPUT_DIR = BASE_DIR / "data"

# 中文数字正则（包含零，用于 一百零二 等）
CN_NUM = r"[零一二三四五六七八九十百千]+"
CHAPTER_RE = re.compile(rf"第{CN_NUM}章")
ARTICLE_RE = re.compile(rf"第{CN_NUM}条")
TITLE_ARTICLE_RE = re.compile(rf"^(第{CN_NUM}条)\s*(.*)")
YEAR_RE = re.compile(r"[（(](\d{4})[年）)]")


# ============================================================
# Step 1: 建立文件清单（去重 + 确定主格式）
# ============================================================

def step1_build_file_manifest(excel_path, data_dir):
    """建立权威的文件清单，处理去重。

    去重规则：.docx / .doc（如同时存在则选.docx；.pdf 备选）
    """
    wb = openpyxl.load_workbook(excel_path)
    ws = wb.active

    stems_seen = set()
    manifest = []

    for row in ws.iter_rows(min_row=2, values_only=True):
        fname = row[0]
        if fname is None:
            continue
        fname = str(fname).strip()

        # 确定扩展名和 stem
        ext = None
        stem = None
        for e in [".docx", ".doc", ".pdf"]:
            if fname.endswith(e):
                ext = e
                stem = fname[: -len(e)]
                break
        if stem is None:
            print(f"  [警告] 无法解析文件名: {fname}")
            continue

        if stem in stems_seen:
            continue
        stems_seen.add(stem)

        # 检查磁盘上存在哪些格式
        def exists(e):
            return (data_dir / f"{stem}{e}").exists()

        has_docx = exists(".docx")
        has_doc = exists(".doc")
        has_pdf = exists(".pdf")

        # 确定主格式（如果原始 Excel 中是 .pdf 但磁盘有 .docx，选 .docx）
        if has_docx:
            primary_ext = ".docx"
        elif has_doc:
            primary_ext = ".doc"
        elif has_pdf:
            primary_ext = ".pdf"
        else:
            # 文件不存在，但我们需要继续检查
            # 可能是文件名不完全匹配，模糊匹配
            print(f"  [警告] 未找到文件: {stem}（尝试了 .docx / .doc / .pdf）")
            primary_ext = ext  # 保持原始

        manifest.append({
            "stem": stem,
            "ext": primary_ext,
            "has_docx": has_docx,
            "has_pdf": has_pdf,
            "has_doc": has_doc,
        })

    wb.close()
    print(f"  [Step1] 建立清单: {len(manifest)} 个唯一法规")
    print(f"    .docx: {sum(1 for m in manifest if m['ext'] == '.docx')}")
    print(f"    .doc:  {sum(1 for m in manifest if m['ext'] == '.doc')}")
    print(f"    .pdf:  {sum(1 for m in manifest if m['ext'] == '.pdf')}")
    return manifest


# ============================================================
# Step 2: 多格式解析
# 解析函数 (parse_docx, parse_doc, parse_pdf, decode_doc_text)
# 从此模块顶部导入自 backend.document_parser
# ============================================================


def step2_parse_all_documents(manifest, data_dir):
    """根据 manifest 中的扩展名选择解析引擎，解析全部文件。"""
    parsed_docs = {}
    fail_count = 0
    for i, entry in enumerate(manifest):
        stem = entry["stem"]
        ext = entry["ext"]
        filepath = data_dir / f"{stem}{ext}"

        if not filepath.exists():
            print(f"  [跳过] 文件不存在: {filepath}")
            fail_count += 1
            continue

        try:
            if ext == ".docx":
                text = parse_docx(str(filepath))
            elif ext == ".doc":
                text = parse_doc(str(filepath))
            elif ext == ".pdf":
                text = parse_pdf(str(filepath))
            else:
                print(f"  [警告] 未知格式: {ext} ({stem})")
                fail_count += 1
                continue
        except Exception as e:
            print(f"  [错误] 解析失败 {stem}: {e}")
            fail_count += 1
            continue

        parsed_docs[stem] = text

        if (i + 1) % 50 == 0 or i == len(manifest) - 1:
            print(f"  [Step2] 解析进度: {i + 1}/{len(manifest)}")

    print(f"  [Step2] 成功解析: {len(parsed_docs)}，失败: {fail_count}")
    return parsed_docs


# ============================================================
# Step 3: 按章节-条款结构化分割
# ============================================================

def find_title(lines):
    """从文本行中找到法规标题（第一个非空中文行）。"""
    for line in lines:
        stripped = line.strip()
        if stripped and re.search(r"[\u4e00-\u9fff]", stripped):
            return stripped
    return ""


def split_by_chapter(text):
    """按 '第X章' 分割文本，返回 [(章节标题, 章节内容), ...]。

    若没有章节结构，整文作为单个章节返回。
    """
    # 找到所有章节匹配
    matches = list(CHAPTER_RE.finditer(text))
    if not matches:
        return [("", text)]

    chapters = []
    # 章节前的内容（前置内容，如法规名称、通过日期等）
    preamble = text[: matches[0].start()]

    for i, m in enumerate(matches):
        start = m.start()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        chapter_title = m.group()
        chapter_content = text[start:end]
        chapters.append((chapter_title, chapter_content))

    return chapters, preamble


def extract_article_body(article_text):
    """从条款文本中提取正文（去掉条款编号前缀）。"""
    # 去掉开头的 "第X条  " 或 "第X条\n" 或 "第X条"
    cleaned = re.sub(rf"^第{CN_NUM}条[\s\u3000]*", "", article_text, count=1).strip()
    return cleaned


def split_articles(chapter_content):
    """在章节内容内按 '第X条' 分割条款。

    返回 (chapter_preamble: str, [(条款编号, 条款文本), ...])。
    若没有条款结构，整个内容作为一个 chunk 返回。
    """
    matches = list(ARTICLE_RE.finditer(chapter_content))
    if not matches:
        # 无条款结构 → 整体为一个 chunk
        title_head = chapter_content.split("\n")[0] if chapter_content else ""
        return chapter_content.strip(), [(title_head, chapter_content.strip())]

    # 章节前导内容（章节标题下的概述文本，在第一个条款之前）
    preamble = chapter_content[: matches[0].start()].strip()

    articles = []
    for i, m in enumerate(matches):
        start = m.start()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(chapter_content)
        article_label = m.group()
        article_text = chapter_content[start:end]
        cleaned = extract_article_body(article_text)
        articles.append((article_label, cleaned))

    return preamble, articles


def is_appendix(title):
    """判断是否为附件/附录。"""
    if not title:
        return False
    return bool(re.search(r"附[件则录表]|附件", title))


def step3_structure_law_text(parsed_docs):
    """将法规文本按法律结构分割为 chunk 列表。"""
    structured_chunks = []
    global_chunk_id = 0

    for stem, full_text in parsed_docs.items():
        if not full_text or len(full_text.strip()) < 10:
            continue

        lines = full_text.split("\n")
        title = find_title(lines)

        # 尝试按章节分割
        result = split_by_chapter(full_text)
        if len(result) == 2:
            chapters, preamble = result
        else:
            # 无章节结构
            chapters = [("", full_text)]
            preamble = ""

        # 处理前置内容（章前内容）
        preamble = preamble.strip()
        if preamble and len(preamble) > 10:
            chapter_title = find_title(preamble.split("\n"))
            chapter_label = chapter_title if chapter_title else "前言"
            chapter_label = chapter_label[:60]
            global_chunk_id += 1
            structured_chunks.append({
                "stem": stem,
                "chunk_id": global_chunk_id,
                "chapter": chapter_label,
                "article": "",
                "text": preamble.strip(),
                "text_length": len(preamble.strip()),
                "is_appendix": False,
            })

        # 分割每个章节
        for chapter_title, chapter_content in chapters:
            chapter_preamble, articles = split_articles(chapter_content)
            appendix_flag = is_appendix(chapter_title)

            # 章节前导内容（总则类概述文本）也保留为一个 chunk
            if chapter_preamble and len(chapter_preamble) > 10:
                preamble_clean = chapter_preamble.strip()
                # 如果章节前导内容主要是章节标题，且后面有正文，则标记为章概述
                global_chunk_id += 1
                structured_chunks.append({
                    "stem": stem,
                    "chunk_id": global_chunk_id,
                    "chapter": chapter_title[:80] if chapter_title else "",
                    "article": "",
                    "text": preamble_clean,
                    "text_length": len(preamble_clean),
                    "is_appendix": appendix_flag,
                })

            for article_label, article_text in articles:
                if not article_text or len(article_text.strip()) < 5:
                    continue
                global_chunk_id += 1
                structured_chunks.append({
                    "stem": stem,
                    "chunk_id": global_chunk_id,
                    "chapter": chapter_title[:80] if chapter_title else "",
                    "article": article_label[:20] if article_label else "",
                    "text": article_text.strip(),
                    "text_length": len(article_text.strip()),
                    "is_appendix": appendix_flag,
                })

    print(f"  [Step3] 结构化分割: {len(structured_chunks)} chunks")
    return structured_chunks


# ============================================================
# Step 4: 加载标签并关联
# ============================================================

def step4_load_and_merge_tags(excel_path, structured_chunks):
    """为每个 chunk 注入标签元数据（level, topic, year）。"""
    wb = openpyxl.load_workbook(excel_path)
    ws = wb.active

    tag_map = {}
    for row in ws.iter_rows(min_row=2, values_only=True):
        fname = row[0]
        if fname is None:
            continue
        fname = str(fname).strip()
        level = str(row[1]).strip() if row[1] else ""
        topic = str(row[2]).strip() if row[2] else ""
        # row[3] 发布机构 — 按计划排除

        # 去掉扩展名得到 stem
        stem = None
        for e in [".docx", ".doc", ".pdf"]:
            if fname.endswith(e):
                stem = fname[: -len(e)]
                break
        if stem is None:
            continue

        # 提取年份
        year_match = YEAR_RE.search(stem)
        year = int(year_match.group(1)) if year_match else 0

        tag_map[stem] = {
            "level": level,
            "topic": topic,
            "year": year,
        }

    wb.close()

    # 为每个 chunk 注入标签
    tagged = []
    missed = set()
    for chunk in structured_chunks:
        stem = chunk["stem"]
        if stem in tag_map:
            tags = tag_map[stem]
        else:
            missed.add(stem)
            tags = {"level": "", "topic": "", "year": 0}

        tagged.append({
            **chunk,
            "level": tags["level"],
            "topic": tags["topic"],
            "year": tags["year"],
        })

    if missed:
        print(f"  [Step4] 未匹配到标签的法规: {len(missed)} 个")

    topic_count = len(set(t["topic"] for t in tag_map.values() if t["topic"]))
    level_count = len(set(t["level"] for t in tag_map.values() if t["level"]))
    print(f"  [Step4] 标签关联完成，主题领域: {topic_count} 个，层级: {level_count} 个")
    return tagged


# ============================================================
# Step 5: 文本清洗
# ============================================================

def step5_clean_text(tagged_chunks):
    """文本清洗：去页眉/页码/目录、空白压缩、标点统一、过滤。"""
    stats = {
        "header_lines_removed": 0,
        "page_numbers_removed": 0,
        "toc_paragraphs_removed": 0,
        "empty_chunks_discarded": 0,
    }

    # === 清洗阶段 ===

    for chunk in tagged_chunks:
        text = chunk["text"]
        lines = text.split("\n")
        original_line_count = len(lines)

        # 1. 去除页眉行：在文本中重复出现 3 次以上的行
        #    由于我们按 chunk 处理，这里检查当前 chunk 内部重复
        #    注意：法规名称常作为页眉重复，我们需要整体数据来识别
        #    这里先在 chunk 层面做：重复 3 次以上的非空行视为页眉
        line_counts = Counter(line.strip() for line in lines if line.strip())
        repeated_headers = {
            l for l, c in line_counts.items() if c >= 3 and len(l) > 2
        }
        lines = [
            line
            for line in lines
            if line.strip() not in repeated_headers
        ]
        stats["header_lines_removed"] += (original_line_count - len(lines))

        # 2. 去除页码
        #    纯数字行、或 "— 数字 —" 格式
        page_num_before = len(lines)
        lines = [
            line
            for line in lines
            if not re.match(r"^\s*(—\s*\d+\s*—|\d{1,4})\s*$", line.strip())
        ]
        stats["page_numbers_removed"] += (page_num_before - len(lines))

        # 3. 去除目录段落
        #    检测到"目录"关键词且后续包含"第一章"等章节标题
        #    目录行通常较短且包含 "..." 或连续空格
        toc_before = len(lines)
        toc_start = -1
        toc_end = -1
        for i, line in enumerate(lines):
            stripped = line.strip()
            if re.search(r"目\s*录", stripped) and len(stripped) < 10:
                toc_start = i
            if toc_start >= 0 and CHAPTER_RE.search(stripped) and len(stripped) < 30:
                toc_end = i + 1
                break

        if toc_start >= 0 and toc_end > toc_start:
            # 也去除目录行中经常包含的省略号行
            cleaned_lines = []
            for i, line in enumerate(lines):
                stripped = line.strip()
                if toc_start <= i < toc_end:
                    stats["toc_paragraphs_removed"] += 1
                    continue
                # 目录中常见的 "..." 省略号行
                if toc_start >= 0 and i < toc_end + 5 and (
                    "…" in stripped
                    or "..." in stripped
                    or re.match(r"^[\d\u3000\s\.…]+$", stripped)
                ):
                    stats["toc_paragraphs_removed"] += 1
                    continue
                cleaned_lines.append(line)
            lines = cleaned_lines
        else:
            # 没有找到目录，但可能有单独的"目录"行
            pass
        stats["toc_paragraphs_removed"] += (toc_before - len(lines))

        # 4. 空白压缩：连续空行 → 1 个换行
        collapsed = []
        prev_empty = False
        for line in lines:
            is_empty = not line.strip()
            if is_empty:
                if not prev_empty:
                    collapsed.append("")
                prev_empty = True
            else:
                collapsed.append(line)
                prev_empty = False
        text = "\n".join(collapsed)

        # 5. 标点统一（简化版）
        #    全角字母/数字 → 半角
        #    基本中文标点保侍统一
        #    这里做最必要的处理
        # 全角英文字母 → 半角
        for full, half in [
            ("Ａ", "A"), ("Ｂ", "B"), ("Ｃ", "C"), ("Ｄ", "D"), ("Ｅ", "E"),
            ("Ｆ", "F"), ("Ｇ", "G"), ("Ｈ", "H"), ("Ｉ", "I"), ("Ｊ", "J"),
            ("Ｋ", "K"), ("Ｌ", "L"), ("Ｍ", "M"), ("Ｎ", "N"), ("Ｏ", "O"),
            ("Ｐ", "P"), ("Ｑ", "Q"), ("Ｒ", "R"), ("Ｓ", "S"), ("Ｔ", "T"),
            ("Ｕ", "U"), ("Ｖ", "V"), ("Ｗ", "W"), ("Ｘ", "X"), ("Ｙ", "Y"),
            ("Ｚ", "Z"),
            ("ａ", "a"), ("ｂ", "b"), ("ｃ", "c"), ("ｄ", "d"), ("ｅ", "e"),
            ("ｆ", "f"), ("ｇ", "g"), ("ｈ", "h"), ("ｉ", "i"), ("ｊ", "j"),
            ("ｋ", "k"), ("ｌ", "l"), ("ｍ", "m"), ("ｎ", "n"), ("ｏ", "o"),
            ("ｐ", "p"), ("ｑ", "q"), ("ｒ", "r"), ("ｓ", "s"), ("ｔ", "t"),
            ("ｕ", "u"), ("ｖ", "v"), ("ｗ", "w"), ("ｘ", "x"), ("ｙ", "y"),
            ("ｚ", "z"),
            ("０", "0"), ("１", "1"), ("２", "2"), ("３", "3"), ("４", "4"),
            ("５", "5"), ("６", "6"), ("７", "7"), ("８", "8"), ("９", "9"),
            ("％", "%"), ("＠", "@"), ("＆", "&"),
        ]:
            text = text.replace(full, half)

        # 6. 两侧 trim
        text = text.strip()

        chunk["text"] = text
        chunk["text_length"] = len(text)

    # === 过滤阶段 ===
    # 7. 过滤空 chunk（清洗后为空或长度 < 10）
    filtered = []
    for chunk in tagged_chunks:
        if len(chunk["text"]) < 10:
            stats["empty_chunks_discarded"] += 1
        else:
            filtered.append(chunk)

    print(f"  [Step5] 清洗完成:")
    print(f"    去除页眉行: {stats['header_lines_removed']}")
    print(f"    去除页码: {stats['page_numbers_removed']}")
    print(f"    去除目录段落: {stats['toc_paragraphs_removed']}")
    print(f"    丢弃空 chunk: {stats['empty_chunks_discarded']}")
    print(f"    清洗后 chunk 数: {len(filtered)}")

    return filtered, stats


# ============================================================
# Step 6: 输出 corpus.json + 统计报告
# ============================================================

def step6_export_corpus(cleaned_chunks, manifest, output_dir):
    """输出最终知识库和统计报告。"""
    output_dir.mkdir(parents=True, exist_ok=True)

    # 统计
    topic_dist = Counter(c["topic"] for c in cleaned_chunks if c["topic"])
    level_dist = Counter(c["level"] for c in cleaned_chunks if c["level"])

    # 每个法规的 chunk 数统计
    chunk_per_doc = Counter(c["stem"] for c in cleaned_chunks)
    chunk_counts = list(chunk_per_doc.values())
    avg_chunks = sum(chunk_counts) / len(chunk_counts) if chunk_counts else 0
    max_chunk_doc = chunk_per_doc.most_common(1)[0] if chunk_per_doc else ("", 0)
    min_chunk = min(chunk_counts) if chunk_counts else 0

    # 构建 tag_map
    tag_map = {}
    seen_stems = set()
    for c in cleaned_chunks:
        stem = c["stem"]
        if stem not in seen_stems:
            seen_stems.add(stem)
            tag_map[stem] = {
                "level": c["level"],
                "topic": c["topic"],
                "year": c["year"],
            }

    # 构建 corpus.json
    corpus = {
        "meta": {
            "total_docs": len(manifest),
            "total_chunks": len(cleaned_chunks),
            "generated_at": datetime.now().isoformat(),
            "topic_distribution": dict(topic_dist.most_common()),
            "level_distribution": dict(level_dist.most_common()),
        },
        "chunks": cleaned_chunks,
        "tag_map": tag_map,
    }

    corpus_path = output_dir / "corpus.json"
    with open(corpus_path, "w", encoding="utf-8") as f:
        json.dump(corpus, f, ensure_ascii=False, indent=2)

    print(f"\n  [Step6] corpus.json 已输出: {corpus_path}")
    print(f"    文件大小: {corpus_path.stat().st_size / 1024 / 1024:.1f} MB")

    # 生成统计报告
    ext_counts = Counter(m["ext"] for m in manifest)

    report_lines = [
        "=== 预处理统计报告 ===",
        f"生成时间: {datetime.now().isoformat()}",
        "",
        "--- 文件处理 ---",
        f"总法规数: {len(manifest)}",
        f".docx: {ext_counts.get('.docx', 0)}",
        f".doc: {ext_counts.get('.doc', 0)}",
        f".pdf（备选，未被选为主文件）: {ext_counts.get('.pdf', 0)}",
        "",
        "--- 分割结果 ---",
        f"总chunk数: {len(cleaned_chunks):,}",
        f"平均每法规chunk数: {avg_chunks:.1f}",
        f"最长的法规chunk数: {max_chunk_doc[1]}（{max_chunk_doc[0]}）",
        f"最短的法规chunk数: {min_chunk}",
        "",
        "--- 标签分布 ---",
        f"主题领域: {len(topic_dist)} 个",
    ]
    for topic, count in topic_dist.most_common():
        report_lines.append(f"  {topic}: {count}")
    report_lines.append(f"文件层级: {len(level_dist)}")
    for level, count in level_dist.most_common():
        report_lines.append(f"  {level}: {count}")

    report_path = output_dir / "preprocessing_report.txt"
    with open(report_path, "w", encoding="utf-8") as f:
        f.write("\n".join(report_lines) + "\n")

    print(f"  [Step6] 统计报告已输出: {report_path}")
    return corpus_path, report_path


# ============================================================
# Main
# ============================================================

def main():
    print("=" * 60)
    print("预处理脚本启动")
    print(f"数据目录: {DATA_DIR}")
    print(f"标签文件: {EXCEL_PATH}")
    print(f"输出目录: {OUTPUT_DIR}")
    print("=" * 60)

    # Step 1: 建立文件清单
    print("\n[Step 1] 建立文件清单...")
    manifest = step1_build_file_manifest(EXCEL_PATH, DATA_DIR)

    # 保存 manifest 中间产物
    manifest_path = OUTPUT_DIR / "file_manifest.json"
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    with open(manifest_path, "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)
    print(f"  manifest 已保存: {manifest_path}")

    # Step 2: 解析所有文档
    print("\n[Step 2] 解析所有文档...")
    parsed_docs = step2_parse_all_documents(manifest, DATA_DIR)

    # Step 3: 结构化分割
    print("\n[Step 3] 结构化分割...")
    structured_chunks = step3_structure_law_text(parsed_docs)

    # Step 4: 加载标签
    print("\n[Step 4] 加载并关联标签...")
    tagged_chunks = step4_load_and_merge_tags(EXCEL_PATH, structured_chunks)

    # Step 5: 文本清洗
    print("\n[Step 5] 文本清洗...")
    cleaned_chunks, clean_stats = step5_clean_text(tagged_chunks)

    # Step 6: 导出
    print("\n[Step 6] 导出知识库...")
    corpus_path, report_path = step6_export_corpus(cleaned_chunks, manifest, OUTPUT_DIR)

    print("\n" + "=" * 60)
    print("预处理完成！")
    print(f"  corpus.json: {corpus_path}")
    print(f"  统计报告:    {report_path}")
    print("=" * 60)


if __name__ == "__main__":
    main()
