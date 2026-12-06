from io import BytesIO
from pathlib import Path
import re

from docx import Document
from docx.table import Table
from docx.text.paragraph import Paragraph
from pypdf import PdfReader

M_NS = "http://schemas.openxmlformats.org/officeDocument/2006/math}"
W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


def _local_name(node):
    tag = getattr(node, "tag", "")
    return tag.rsplit("}", 1)[-1] if "}" in tag else tag


def _get_child(node, name):
    for child in node:
        if _local_name(child) == name:
            return child
    return None


def _get_descendant_text(node, name):
    for child in node.iter():
        if _local_name(child) == name:
            return "".join(child.itertext())
    return ""


def _math_text(node):
    """Chuyển các cấu trúc OMML thường gặp thành biểu thức văn bản dễ đọc."""
    local = _local_name(node)

    if local == "t":
        return node.text or ""

    if local == "r":
        return "".join(_math_text(child) for child in node if _local_name(child) not in {"rPr"})

    if local in {"oMath", "oMathPara", "e", "num", "den", "sup", "sub", "deg", "fName", "lim", "limUpp", "limLow", "arg", "mr", "mc", "eqArr"}:
        return "".join(_math_text(child) for child in node if _local_name(child) not in {"rPr", "ctrlPr", "fPr", "radPr", "sSupPr", "sSubPr", "sSubSupPr", "dPr", "naryPr", "accPr", "barPr", "groupChrPr", "funcPr", "limUppPr", "limLowPr", "eqArrPr"})

    if local == "f":
        num = _get_child(node, "num")
        den = _get_child(node, "den")
        return f"({_math_text(num) if num is not None else ''})/({_math_text(den) if den is not None else ''})"

    if local == "sSup":
        base = _get_child(node, "e")
        sup = _get_child(node, "sup")
        return f"{_math_text(base) if base is not None else ''}^{{{_math_text(sup) if sup is not None else ''}}}"

    if local == "sSub":
        base = _get_child(node, "e")
        sub = _get_child(node, "sub")
        return f"{_math_text(base) if base is not None else ''}_{{{_math_text(sub) if sub is not None else ''}}}"

    if local == "sSubSup":
        base = _get_child(node, "e")
        sub = _get_child(node, "sub")
        sup = _get_child(node, "sup")
        return f"{_math_text(base) if base is not None else ''}_{{{_math_text(sub) if sub is not None else ''}}}^{{{_math_text(sup) if sup is not None else ''}}}"

    if local == "rad":
        degree = _get_child(node, "deg")
        expr = _get_child(node, "e")
        degree_text = _math_text(degree).strip() if degree is not None else ""
        prefix = f"{degree_text}" if degree_text else ""
        return f"{prefix}√({_math_text(expr) if expr is not None else ''})"

    if local == "d":
        expr = _get_child(node, "e")
        props = _get_child(node, "dPr")
        begin = _get_descendant_text(props, "begChr") if props is not None else ""
        end = _get_descendant_text(props, "endChr") if props is not None else ""
        begin = begin or "("
        end = end or ")"
        return f"{begin}{_math_text(expr) if expr is not None else ''}{end}"

    if local == "nary":
        props = _get_child(node, "naryPr")
        operator = _get_descendant_text(props, "chr") if props is not None else ""
        sub = _get_child(node, "sub")
        sup = _get_child(node, "sup")
        expr = _get_child(node, "e")
        result = operator or "∑"
        if sub is not None and _math_text(sub).strip():
            result += f"_{{{_math_text(sub)}}}"
        if sup is not None and _math_text(sup).strip():
            result += f"^{{{_math_text(sup)}}}"
        if expr is not None:
            result += _math_text(expr)
        return result

    if local == "func":
        name = _get_child(node, "fName")
        expr = _get_child(node, "e")
        return f"{_math_text(name) if name is not None else ''}({_math_text(expr) if expr is not None else ''})"

    if local == "acc":
        expr = _get_child(node, "e")
        props = _get_child(node, "accPr")
        char = _get_descendant_text(props, "chr") if props is not None else ""
        return f"{_math_text(expr) if expr is not None else ''}{char or '̂'}"

    if local == "bar":
        expr = _get_child(node, "e")
        return f"overline({_math_text(expr) if expr is not None else ''})"

    if local == "groupChr":
        expr = _get_child(node, "e")
        props = _get_child(node, "groupChrPr")
        char = _get_descendant_text(props, "chr") if props is not None else ""
        return f"{_math_text(expr) if expr is not None else ''}{char}"

    if local in {"limUpp", "limLow"}:
        expr = _get_child(node, "e")
        lim = _get_child(node, "lim")
        marker = "^" if local == "limUpp" else "_"
        return f"{_math_text(expr) if expr is not None else ''}{marker}{{{_math_text(lim) if lim is not None else ''}}}"

    if local in {"tab", "br"}:
        return " "

    excluded = {
        "rPr", "ctrlPr", "fPr", "radPr", "sSupPr", "sSubPr", "sSubSupPr",
        "dPr", "naryPr", "accPr", "barPr", "groupChrPr", "funcPr",
        "limUppPr", "limLowPr", "eqArrPr", "jc", "lit", "nor", "scr", "sty"
    }
    if local in excluded:
        return ""

    return "".join(_math_text(child) for child in node)


def _extract_run_or_inline(node):
    local = _local_name(node)

    if local in {"oMath", "oMathPara"}:
        value = _math_text(node).strip()
        return f" {value} " if value else ""

    if local == "t" and node.tag.startswith("{" + W_NS):
        return node.text or ""

    if local == "tab":
        return "\t"

    if local == "br":
        return "\n"

    if local in {"drawing", "pict", "object"}:
        return " [Hình ảnh/đối tượng] "

    return "".join(_extract_run_or_inline(child) for child in node)


def _paragraph_text(paragraph):
    parts = []
    for child in paragraph._p:
        parts.append(_extract_run_or_inline(child))
    text = "".join(parts)
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r" *\n *", "\n", text)
    return text.strip()


def _iter_block_items(parent):
    """Duyệt paragraph và table theo đúng thứ tự xuất hiện trong DOCX."""
    parent_element = parent.element.body if hasattr(parent, "element") and hasattr(parent.element, "body") else parent._tc
    for child in parent_element.iterchildren():
        tag = _local_name(child)
        if tag == "p":
            yield Paragraph(child, parent)
        elif tag == "tbl":
            yield Table(child, parent)


def _table_to_text(table):
    rows = []
    for row in table.rows:
        cells = []
        for cell in row.cells:
            cell_parts = []
            for block in _iter_block_items(cell):
                if isinstance(block, Paragraph):
                    value = _paragraph_text(block)
                    if value:
                        cell_parts.append(value)
                elif isinstance(block, Table):
                    nested = _table_to_text(block)
                    if nested:
                        cell_parts.append(nested)
            cells.append(" / ".join(cell_parts).strip())
        if any(cells):
            rows.append(" | ".join(cells))
    if not rows:
        return ""
    return "\n[BẢNG]\n" + "\n".join(rows) + "\n[/BẢNG]"


def _docx_to_text(doc):
    parts = []
    for block in _iter_block_items(doc):
        if isinstance(block, Paragraph):
            value = _paragraph_text(block)
            if value:
                parts.append(value)
        elif isinstance(block, Table):
            value = _table_to_text(block)
            if value:
                parts.append(value)
    return "\n".join(parts).strip()


def doc_noi_dung(noi_dung, duoi_file):
    if not isinstance(noi_dung, (bytes, bytearray)) or not noi_dung:
        raise ValueError("Nội dung file rỗng hoặc không hợp lệ.")

    duoi_file = str(duoi_file).lower()

    if duoi_file == ".pdf":
        pdf = PdfReader(BytesIO(noi_dung))
        van_ban = []
        for trang in pdf.pages:
            van_ban.append(trang.extract_text() or "")
        return "\n".join(van_ban).strip()

    if duoi_file == ".docx":
        doc = Document(BytesIO(noi_dung))
        return _docx_to_text(doc)

    raise ValueError("Định dạng file không được hỗ trợ. Chỉ chấp nhận PDF và DOCX.")
