"""报告导出：Markdown / Word(.docx) / 打印友好 HTML（可存 PDF）。"""
import re
from io import BytesIO


def to_docx(markdown: str, title: str = "深度解读报告") -> bytes:
    """把 Markdown 报告转成 Word 文档，返回字节。"""
    from docx import Document
    from docx.shared import Pt, RGBColor, Inches
    from docx.enum.text import WD_ALIGN_PARAGRAPH

    doc = Document()
    # 基础样式
    normal = doc.styles["Normal"]
    normal.font.name = "Microsoft YaHei"
    normal.font.size = Pt(10.5)
    try:
        normal._element.rPr.rFonts.set("{http://schemas.openxmlformats.org/wordprocessingml/2006/main}eastAsia", "微软雅黑")
    except Exception:
        pass

    lines = markdown.split("\n")
    i = 0
    while i < len(lines):
        line = lines[i]

        # 表格
        if line.strip().startswith("|") and i + 1 < len(lines) and re.match(r"^\|[\s\-\|:]+\|$", lines[i+1].strip()):
            header = [c.strip() for c in line.strip().strip("|").split("|")]
            i += 2
            rows = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                rows.append([c.strip() for c in lines[i].strip().strip("|").split("|")])
                i += 1
            table = doc.add_table(rows=1, cols=len(header))
            table.style = "Light Grid Accent 1"
            for j, h in enumerate(header):
                table.rows[0].cells[j].text = _plain(h)
            for r in rows:
                cells = table.add_row().cells
                for j, c in enumerate(r[:len(header)]):
                    cells[j].text = _plain(c)
            doc.add_paragraph()
            continue

        # 标题
        if line.startswith("# "):
            p = doc.add_heading(_plain(line[2:]), level=0)
        elif line.startswith("## "):
            doc.add_heading(_plain(line[3:]), level=1)
        elif line.startswith("### "):
            doc.add_heading(_plain(line[4:]), level=2)
        # 引用
        elif line.startswith("> "):
            p = doc.add_paragraph()
            run = p.add_run(_plain(line[2:]))
            run.italic = True
            run.font.color.rgb = RGBColor(0x55, 0x55, 0x55)
            p.paragraph_format.left_indent = Inches(0.3)
        # 列表
        elif re.match(r"^\s*[-*] ", line):
            text = re.sub(r"^\s*[-*] ", "", line)
            p = doc.add_paragraph(style="List Bullet")
            _add_rich(p, text)
        elif re.match(r"^\s*\d+\. ", line):
            text = re.sub(r"^\s*\d+\. ", "", line)
            p = doc.add_paragraph(style="List Number")
            _add_rich(p, text)
        elif line.strip() == "---":
            doc.add_paragraph("_" * 40)
        elif line.strip() == "":
            pass
        else:
            p = doc.add_paragraph()
            _add_rich(p, line)
        i += 1

    buf = BytesIO()
    doc.save(buf)
    return buf.getvalue()


def _plain(text: str) -> str:
    """去掉 Markdown 标记。"""
    text = re.sub(r"\*\*(.+?)\*\*", r"\1", text)
    text = re.sub(r"`(.+?)`", r"\1", text)
    return text


def _add_rich(paragraph, text: str):
    """处理 **粗体** 与 `代码`。"""
    parts = re.split(r"(\*\*.+?\*\*|`.+?`)", text)
    for part in parts:
        if not part:
            continue
        if part.startswith("**") and part.endswith("**"):
            run = paragraph.add_run(part[2:-2])
            run.bold = True
        elif part.startswith("`") and part.endswith("`"):
            run = paragraph.add_run(part[1:-1])
            run.font.name = "Courier New"
        else:
            paragraph.add_run(part)


def to_html(markdown: str, title: str = "深度解读报告") -> str:
    """生成打印友好的 HTML，浏览器可直接另存为 PDF。"""
    import html as htmllib

    def inline(t):
        t = htmllib.escape(t)
        t = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", t)
        t = re.sub(r"`(.+?)`", r"<code>\1</code>", t)
        return t

    lines = markdown.split("\n")
    out = []
    out.append("<!DOCTYPE html><html lang='zh-CN'><head><meta charset='utf-8'>")
    out.append(f"<title>{htmllib.escape(title)}</title>")
    out.append("""<style>
    @page { size: A4; margin: 2cm; }
    body { font-family: -apple-system, 'Microsoft YaHei', 'PingFang SC', sans-serif;
           color: #1a1a1a; line-height: 1.75; max-width: 780px; margin: 0 auto; padding: 24px; font-size: 14px; }
    h1 { font-size: 26px; border-bottom: 3px solid #4F8EF7; padding-bottom: 12px; color:#1a1a1a; }
    h2 { font-size: 19px; margin-top: 32px; color: #2b5fa8; border-left: 4px solid #4F8EF7; padding-left: 10px; }
    blockquote { background: #f3f7fd; border-left: 3px solid #4F8EF7; margin: 12px 0; padding: 10px 16px; color:#444; border-radius: 4px; }
    table { border-collapse: collapse; width: 100%; margin: 14px 0; font-size: 13px; }
    th { background: #4F8EF7; color: white; padding: 8px 10px; text-align: left; }
    td { border: 1px solid #d9e2ef; padding: 7px 10px; }
    tr:nth-child(even) td { background: #f7f9fc; }
    li { margin: 4px 0; }
    strong { color: #1a4a8a; }
    code { background:#eef2f7; padding:1px 5px; border-radius:3px; }
    hr { border: none; border-top: 1px solid #ddd; margin: 24px 0; }
    @media print { body { padding:0; } }
    </style></head><body>""")

    i = 0
    while i < len(lines):
        line = lines[i]
        if line.strip().startswith("|") and i + 1 < len(lines) and re.match(r"^\|[\s\-\|:]+\|$", lines[i+1].strip()):
            header = [c.strip() for c in line.strip().strip("|").split("|")]
            i += 2
            out.append("<table><thead><tr>" + "".join(f"<th>{inline(c)}</th>" for c in header) + "</tr></thead><tbody>")
            while i < len(lines) and lines[i].strip().startswith("|"):
                cells = [c.strip() for c in lines[i].strip().strip("|").split("|")]
                out.append("<tr>" + "".join(f"<td>{inline(c)}</td>" for c in cells) + "</tr>")
                i += 1
            out.append("</tbody></table>")
            continue
        if line.startswith("# "):
            out.append(f"<h1>{inline(line[2:])}</h1>")
        elif line.startswith("## "):
            out.append(f"<h2>{inline(line[3:])}</h2>")
        elif line.startswith("### "):
            out.append(f"<h3>{inline(line[4:])}</h3>")
        elif line.startswith("> "):
            out.append(f"<blockquote>{inline(line[2:])}</blockquote>")
        elif re.match(r"^\s*[-*] ", line):
            out.append(f"<li>{inline(re.sub(r'^\\s*[-*] ', '', line))}</li>")
        elif re.match(r"^\s*\d+\. ", line):
            out.append(f"<li>{inline(re.sub(r'^\\s*\\d+\\. ', '', line))}</li>")
        elif line.strip() == "---":
            out.append("<hr>")
        elif line.strip():
            out.append(f"<p>{inline(line)}</p>")
        i += 1
    out.append("</body></html>")
    return "\n".join(out)
