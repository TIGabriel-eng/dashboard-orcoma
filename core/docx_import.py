"""Converte um arquivo Word (.docx) em HTML para o editor de conteúdo do blog.

Preserva parágrafos, títulos, negrito/itálico/sublinhado/tachado, alinhamento,
listas, links, tabelas e imagens (as imagens são salvas no storage padrão).
"""
import html
import re
import uuid

from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from docx import Document
from docx.oxml.ns import qn
from docx.table import Table
from docx.text.paragraph import Paragraph
from docx.text.run import Run
from docx.enum.text import WD_ALIGN_PARAGRAPH

R_NS = 'http://schemas.openxmlformats.org/officeDocument/2006/relationships'
HEADING_RE = re.compile(r'^(heading|título|titulo)\s*(\d)$', re.IGNORECASE)
ALIGN = {
    WD_ALIGN_PARAGRAPH.CENTER: 'center',
    WD_ALIGN_PARAGRAPH.RIGHT: 'right',
    WD_ALIGN_PARAGRAPH.JUSTIFY: 'justify',
}
IMAGE_EXT = {
    'image/png': 'png', 'image/jpeg': 'jpg', 'image/gif': 'gif',
    'image/bmp': 'bmp', 'image/webp': 'webp', 'image/tiff': 'tif',
    'image/x-emf': 'emf', 'image/x-wmf': 'wmf',
}


def _save_image(part):
    ext = IMAGE_EXT.get(part.content_type, 'png')
    name = f'blog/conteudo/{uuid.uuid4().hex}.{ext}'
    saved = default_storage.save(name, ContentFile(part.blob))
    return default_storage.url(saved)


def _run_html(run_el, parent, doc_part, out):
    """Adiciona ao `out` o HTML de um w:r (texto, quebras, imagens)."""
    run = Run(run_el, parent)
    text = html.escape(run.text) if run.text else ''
    text = text.replace('\n', '<br>')
    fragment = ''
    if text:
        if run.font.strike:
            fragment = f'<s>{text}</s>'
        else:
            fragment = text
        if run.underline:
            fragment = f'<u>{fragment}</u>'
        if run.italic:
            fragment = f'<em>{fragment}</em>'
        if run.bold:
            fragment = f'<strong>{fragment}</strong>'
    for blip in run_el.iter(qn('a:blip')):
        rid = blip.get(qn('r:embed'))
        if rid and rid in doc_part.rels:
            part = doc_part.rels[rid].target_part
            fragment += f'<img src="{_save_image(part)}" alt="">'
    out.append(fragment)


def _paragraph_inline_html(p_el, paragraph, doc_part):
    """HTML do conteúdo inline de um parágrafo (runs e hyperlinks)."""
    out = []
    for child in p_el:
        if child.tag == qn('w:r'):
            _run_html(child, paragraph, doc_part, out)
        elif child.tag == qn('w:hyperlink'):
            rid = child.get(qn('r:id'))
            href = None
            if rid and rid in doc_part.rels:
                href = doc_part.rels[rid].target_ref
            inner = []
            for r in child.findall(qn('w:r')):
                _run_html(r, paragraph, doc_part, inner)
            content = ''.join(inner)
            if href and content:
                out.append(f'<a href="{html.escape(href, quote=True)}">{content}</a>')
            else:
                out.append(content)
    return ''.join(out)


def _table_html(tbl_el, table, doc_part):
    rows_html = []
    for r_idx, row in enumerate(table.rows):
        cells = []
        seen = set()
        for cell in row.cells:
            if id(cell._tc) in seen:  # células mescladas aparecem repetidas
                continue
            seen.add(id(cell._tc))
            parts = []
            for p in cell.paragraphs:
                inner = _paragraph_inline_html(p._p, p, doc_part)
                if inner.strip():
                    parts.append(f'<p>{inner}</p>')
            tag = 'th' if r_idx == 0 else 'td'
            cells.append(f'<{tag}>{"".join(parts) or "&nbsp;"}</{tag}>')
        rows_html.append(f'<tr>{"".join(cells)}</tr>')
    return f'<table><tbody>{"".join(rows_html)}</tbody></table>'


def _paragraph_block(paragraph, doc_part):
    """Retorna (tipo, html). tipo: 'heading', 'bullet', 'number' ou 'p'."""
    style_name = (paragraph.style.name or '') if paragraph.style is not None else ''
    inner = _paragraph_inline_html(paragraph._p, paragraph, doc_part)
    if not inner.strip():
        return 'p', ''
    m = HEADING_RE.match(style_name.strip())
    if style_name.strip().lower() in ('title', 'título', 'titulo'):
        return 'heading', f'<h1>{inner}</h1>'
    if m:
        level = min(max(int(m.group(2)), 1), 6)
        return 'heading', f'<h{level}>{inner}</h{level}>'
    lower = style_name.lower()
    if lower.startswith('list bullet') or lower.startswith('lista com marcadores'):
        return 'bullet', f'<li>{inner}</li>'
    if lower.startswith('list number') or lower.startswith('lista numerada'):
        return 'number', f'<li>{inner}</li>'
    align = ALIGN.get(paragraph.alignment)
    style = f' style="text-align:{align}"' if align else ''
    return 'p', f'<p{style}>{inner}</p>'


def docx_to_html(file_obj):
    """Recebe um arquivo .docx (file-like) e devolve o HTML do conteúdo."""
    document = Document(file_obj)
    body = document.element.body
    doc_part = document.part
    blocks = []  # lista de (tipo, html)

    for child in body.iterchildren():
        if child.tag == qn('w:p'):
            blocks.append(_paragraph_block(Paragraph(child, document), doc_part))
        elif child.tag == qn('w:tbl'):
            blocks.append(('table', _table_html(child, Table(child, document), doc_part)))

    # Agrupa itens consecutivos de lista dentro de <ul>/<ol>.
    out = []
    list_tag = None
    list_items = []

    def flush():
        nonlocal list_tag, list_items
        if list_tag and list_items:
            out.append(f'<{list_tag}>{"".join(list_items)}</{list_tag}>')
        list_tag, list_items = None, []

    for kind, fragment in blocks:
        if kind in ('bullet', 'number'):
            tag = 'ul' if kind == 'bullet' else 'ol'
            if list_tag != tag:
                flush()
                list_tag = tag
            list_items.append(fragment)
            continue
        flush()
        if fragment:
            out.append(fragment)
    flush()
    return '\n'.join(out)
