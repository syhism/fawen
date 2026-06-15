import re
from typing import List, Tuple

from docx import Document as DocxDocument
import olefile


def parse_docx(path: str) -> str:
    doc = DocxDocument(path)
    parts: List[str] = []

    def extract_paragraphs(body):
        for element in body:
            if hasattr(element, "text"):
                text = element.text
                if text is not None:
                    parts.append(text)
            if hasattr(element, "rows"):
                for row in element.rows:
                    for cell in row.cells:
                        extract_paragraphs(cell.paragraphs)

    extract_paragraphs(doc.element.body)
    return "\n".join(parts)


def decode_doc_text(data: bytes) -> str:
    MIN_CJK_RUN = 5
    best_start = 0

    i = 0
    while i < len(data) - 2:
        byte_low = data[i]
        byte_high = data[i + 1]
        codepoint = (byte_high << 8) | byte_low

        if 0x4E00 <= codepoint <= 0x9FFF:
            run_count = 1
            j = i + 2
            while j < len(data) - 1:
                bl = data[j]
                bh = data[j + 1]
                cp = (bh << 8) | bl
                if 0x4E00 <= cp <= 0x9FFF:
                    run_count += 1
                    j += 2
                else:
                    break
            if run_count >= MIN_CJK_RUN:
                best_start = i
                break
            i = j
        else:
            i += 2

    if best_start == 0:
        return data.decode("utf-16-le", errors="replace")

    start = best_start
    search_start = max(0, start - 200)
    chunk = data[search_start:start]
    last_newline = search_start
    k = search_start
    while k < start - 1:
        bl = data[k]
        bh = data[k + 1]
        cp = (bh << 8) | bl
        if cp == 0x000D or cp == 0x000A:
            last_newline = k + 2
        k += 2
    start = max(last_newline, start & ~1)

    text = data[start:].decode("utf-16-le", errors="replace")

    lines = text.split("\n")
    first_good = 0
    for idx, line in enumerate(lines):
        stripped = line.strip()
        if stripped and re.search(r"[\u4e00-\u9fff]", stripped):
            if len(stripped) >= 2:
                first_good = idx
                break
    return "\n".join(lines[first_good:])


def parse_doc(path: str) -> str:
    ole = olefile.OleFileIO(path)
    data = ole.openstream("WordDocument").read()
    ole.close()
    return decode_doc_text(data)


def parse_pdf(path: str) -> str:
    import fitz
    doc = fitz.open(path)
    parts = []
    for page in doc:
        parts.append(page.get_text())
    doc.close()
    return "\n".join(parts)
