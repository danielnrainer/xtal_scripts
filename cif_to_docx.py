#!/usr/bin/env python3
"""
cif_to_docx.py

Generate crystallographic tables from CIF files for inclusion in reports.
Exports data to Word (.docx) format with configurable table/document styling.

Usage examples:
  python cif_to_docx.py structure.cif --output report.docx
  python cif_to_docx.py merged.cif --merged --exp-root ./data --output table.docx
  python cif_to_docx.py structure.cif  # auto-detect merged dataset
"""

from __future__ import annotations

import argparse
import math
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Tuple

try:
    from docx import Document
    from docx.enum.table import WD_ALIGN_VERTICAL
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    from docx.shared import RGBColor
    from docx.shared import Cm, Pt
except ImportError:
    print("Error: python-docx is required. Install with: pip install python-docx", file=sys.stderr)
    sys.exit(1)

try:
    from cif_to_table import (
        CIFParser,
        build_collection_stems_by_exp,
        collect_enantiomers_data,
        collect_absolute_structure_from_cif,
        collect_merged_data,
        create_alternative_table,
        create_aniso_table,
        create_atom_site_table,
        create_bond_angles_table,
        create_bond_lengths_table,
        create_hydrogen_atoms_table,
        create_hydrogen_bonds_table,
        create_main_table,
        create_merged_table,
        create_torsion_angles_table,
        find_all_exp_folders,
        find_exp_folders,
        is_sohncke_space_group,
        resolve_enantiomers_search_root,
    )
except ImportError:
    print("Error: cif_to_table.py must be in the same directory", file=sys.stderr)
    sys.exit(1)


@dataclass
class DocxStyleConfig:
    """Basic style configuration hooks for document/table formatting."""

    document_title: str = "Crystallographic Report"
    normal_font_name: str = "Cambria Math"
    normal_font_size_pt: float = 10.0
    heading_font_size_pt: float = 10.0
    subheading_font_size_pt: float = 10.0
    table_style: str = "Table Grid"
    label_column_width_cm: float = 6.0
    value_column_width_cm: float = 9.0


def _set_default_document_font(document: Document, style: DocxStyleConfig) -> None:
    normal_style = document.styles["Normal"]
    normal_style.font.name = style.normal_font_name
    normal_style.font.size = Pt(style.normal_font_size_pt)
    normal_style.font.color.rgb = RGBColor(0, 0, 0)

    if "Heading 1" in document.styles:
        heading1 = document.styles["Heading 1"]
        heading1.font.name = style.normal_font_name
        heading1.font.size = Pt(style.normal_font_size_pt)
        heading1.font.color.rgb = RGBColor(0, 0, 0)

    if "Heading 2" in document.styles:
        heading2 = document.styles["Heading 2"]
        heading2.font.name = style.normal_font_name
        heading2.font.size = Pt(style.normal_font_size_pt)
        heading2.font.color.rgb = RGBColor(0, 0, 0)

    if "Caption" in document.styles:
        caption = document.styles["Caption"]
        caption.font.name = style.normal_font_name
        caption.font.size = Pt(style.normal_font_size_pt)
        caption.font.color.rgb = RGBColor(0, 0, 0)


def _set_run_font(run, style: DocxStyleConfig, bold: Optional[bool] = None) -> None:
    run.font.name = style.normal_font_name
    run.font.size = Pt(style.normal_font_size_pt)
    run.font.color.rgb = RGBColor(0, 0, 0)
    if bold is not None:
        run.font.bold = bold


def _set_paragraph_font(paragraph, style: DocxStyleConfig, bold: Optional[bool] = None) -> None:
    if not paragraph.runs:
        paragraph.add_run("")

    paragraph.paragraph_format.space_before = Pt(0)
    paragraph.paragraph_format.space_after = Pt(0)
    paragraph.paragraph_format.line_spacing = 1.0

    for run in paragraph.runs:
        _set_run_font(run, style, bold)


def _apply_heading_format(paragraph, size_pt: float) -> None:
    if paragraph.runs:
        run = paragraph.runs[0]
        run.font.bold = True
        run.font.size = Pt(size_pt)


def _set_table_borders_none(table) -> None:
    tbl = table._tbl
    tbl_pr = tbl.tblPr
    tbl_borders = tbl_pr.find(qn("w:tblBorders"))
    if tbl_borders is None:
        tbl_borders = OxmlElement("w:tblBorders")
        tbl_pr.append(tbl_borders)

    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        edge_element = tbl_borders.find(qn(f"w:{edge}"))
        if edge_element is None:
            edge_element = OxmlElement(f"w:{edge}")
            tbl_borders.append(edge_element)
        edge_element.set(qn("w:val"), "nil")


def _set_cell_border(cell, edge: str, value: str, size: str = "8") -> None:
    tc = cell._tc
    tc_pr = tc.get_or_add_tcPr()
    tc_borders = tc_pr.find(qn("w:tcBorders"))
    if tc_borders is None:
        tc_borders = OxmlElement("w:tcBorders")
        tc_pr.append(tc_borders)

    edge_element = tc_borders.find(qn(f"w:{edge}"))
    if edge_element is None:
        edge_element = OxmlElement(f"w:{edge}")
        tc_borders.append(edge_element)

    edge_element.set(qn("w:val"), value)
    if value != "nil":
        edge_element.set(qn("w:sz"), size)
        edge_element.set(qn("w:space"), "0")
        edge_element.set(qn("w:color"), "auto")


def _clear_cell_borders(cell) -> None:
    for edge in ("top", "left", "bottom", "right"):
        _set_cell_border(cell, edge, "nil")


def _apply_header_row_borders(table) -> None:
    _set_table_borders_none(table)
    header_cells = table.rows[0].cells
    for cell in header_cells:
        _set_cell_border(cell, "top", "single")
        _set_cell_border(cell, "bottom", "single")


def _apply_content_column_widths(
    table,
    headers: List[str],
    rows: List[List[str]],
    min_col_cm: float = 1.8,
    max_col_cm: float = 6.5,
    max_total_cm: float = 16.5,
) -> None:
    if not headers:
        return

    col_count = len(headers)
    max_lengths = [len(_safe_text(h)) for h in headers]

    for row in rows:
        for idx in range(col_count):
            value = row[idx] if idx < len(row) else ""
            max_lengths[idx] = max(max_lengths[idx], len(_safe_text(value)))

    widths = []
    for length in max_lengths:
        estimated = 0.17 * max(length, 1) + 0.9
        widths.append(max(min_col_cm, min(max_col_cm, estimated)))

    total_width = sum(widths)
    if total_width > max_total_cm and total_width > 0:
        scale = max_total_cm / total_width
        widths = [max(min_col_cm, width * scale) for width in widths]

        total_width = sum(widths)
        if total_width > max_total_cm:
            overflow = total_width - max_total_cm
            adjustable = [idx for idx, width in enumerate(widths) if width > min_col_cm]
            while overflow > 0.001 and adjustable:
                per_col = overflow / len(adjustable)
                next_adjustable = []
                for idx in adjustable:
                    reducible = widths[idx] - min_col_cm
                    reduction = min(per_col, reducible)
                    widths[idx] -= reduction
                    overflow -= reduction
                    if widths[idx] > min_col_cm + 1e-6:
                        next_adjustable.append(idx)
                adjustable = next_adjustable

    table.autofit = False
    if hasattr(table, "allow_autofit"):
        table.allow_autofit = False

    for col_idx, width_cm in enumerate(widths):
        table.columns[col_idx].width = Cm(width_cm)
        for row in table.rows:
            row.cells[col_idx].width = Cm(width_cm)


def _latex_command_to_text(command: str) -> str:
    mapping = {
        "times": "×",
        "pi": "π",
        "AA": "Å",
        "degree": "°",
    }
    return mapping.get(command, f"\\{command}")


def _replace_latex_commands(text: str) -> str:
    output = []
    i = 0
    while i < len(text):
        if text[i] == "\\":
            j = i + 1
            while j < len(text) and text[j].isalpha():
                j += 1
            command = text[i + 1 : j]
            output.append(_latex_command_to_text(command))
            i = j
        else:
            output.append(text[i])
            i += 1
    return "".join(output)


def _tokenize_caption(template: str) -> List[Dict[str, object]]:
    tokens: List[Dict[str, object]] = []
    buffer = []
    i = 0
    while i < len(template):
        if template.startswith("{sample}", i):
            if buffer:
                tokens.append({"text": _replace_latex_commands("".join(buffer)), "sup": False, "sub": False})
                buffer = []
            tokens.append({"text": "{sample}", "sup": False, "sub": False})
            i += len("{sample}")
            continue

        char = template[i]
        if char in ("^", "_"):
            if buffer:
                tokens.append({"text": _replace_latex_commands("".join(buffer)), "sup": False, "sub": False})
                buffer = []

            is_sup = char == "^"
            i += 1
            if i < len(template) and template[i] == "{":
                depth = 1
                i += 1
                start = i
                while i < len(template) and depth > 0:
                    if template[i] == "{":
                        depth += 1
                    elif template[i] == "}":
                        depth -= 1
                        if depth == 0:
                            break
                    i += 1
                content = template[start:i]
                tokens.append(
                    {
                        "text": _replace_latex_commands(content),
                        "sup": is_sup,
                        "sub": not is_sup,
                    }
                )
                i += 1
            else:
                buffer.append(char)
            continue

        buffer.append(char)
        i += 1

    if buffer:
        tokens.append({"text": _replace_latex_commands("".join(buffer)), "sup": False, "sub": False})

    return tokens


def _add_caption_tokens(paragraph, tokens: List[Dict[str, object]], style: DocxStyleConfig, sample_name: str) -> None:
    for token in tokens:
        text = token["text"]
        if text == "{sample}":
            run = paragraph.add_run(sample_name)
            _set_run_font(run, style, bold=True)
            continue

        run = paragraph.add_run(text)
        _set_run_font(run, style, bold=False)
        run.font.superscript = bool(token["sup"])
        run.font.subscript = bool(token["sub"])


def add_table_caption(
    document: Document,
    caption_text: str,
    style: DocxStyleConfig,
    sample_name: Optional[str] = None,
) -> None:
    caption_para = document.add_paragraph(style="Caption")
    caption_para.alignment = WD_ALIGN_PARAGRAPH.LEFT

    prefix_run = caption_para.add_run("Table ")
    _set_run_font(prefix_run, style, bold=True)

    seq_field = OxmlElement("w:fldSimple")
    seq_field.set(qn("w:instr"), " SEQ Table \\* ARABIC ")
    seq_run = OxmlElement("w:r")
    seq_rpr = OxmlElement("w:rPr")
    seq_bold = OxmlElement("w:b")
    seq_rpr.append(seq_bold)
    seq_run.append(seq_rpr)
    seq_text = OxmlElement("w:t")
    seq_text.text = "1"
    seq_run.append(seq_text)
    seq_field.append(seq_run)
    caption_para._p.append(seq_field)

    suffix_run = caption_para.add_run(": ")
    _set_run_font(suffix_run, style, bold=False)

    tokens = _tokenize_caption(caption_text)
    _add_caption_tokens(caption_para, tokens, style, sample_name or "")


def _safe_text(value: str, empty_placeholder: str = "?") -> str:
    if value is None:
        return "?"
    stripped = str(value).strip()
    return stripped if stripped else empty_placeholder


def _extract_braced(text: str, start_index: int) -> Tuple[str, int]:
    if start_index >= len(text) or text[start_index] != "{":
        return "", start_index

    depth = 1
    i = start_index + 1
    content_start = i
    while i < len(text) and depth > 0:
        if text[i] == "{":
            depth += 1
        elif text[i] == "}":
            depth -= 1
            if depth == 0:
                break
        i += 1

    return text[content_start:i], i + 1


def _tokenize_latex_text(template: str, italic: bool = False, bold: bool = False) -> List[Dict[str, object]]:
    tokens: List[Dict[str, object]] = []
    buffer: List[str] = []

    def flush_buffer() -> None:
        if not buffer:
            return
        tokens.append(
            {
                "text": _replace_latex_commands("".join(buffer)),
                "sup": False,
                "sub": False,
                "italic": italic,
                "bold": bold,
            }
        )
        buffer.clear()

    i = 0
    while i < len(template):
        if template.startswith("\\textit{", i):
            flush_buffer()
            content, new_index = _extract_braced(template, i + len("\\textit"))
            tokens.extend(_tokenize_latex_text(content, italic=True, bold=bold))
            i = new_index
            continue

        if template.startswith("\\textbf{", i):
            flush_buffer()
            content, new_index = _extract_braced(template, i + len("\\textbf"))
            tokens.extend(_tokenize_latex_text(content, italic=italic, bold=True))
            i = new_index
            continue

        char = template[i]
        if char in ("^", "_"):
            flush_buffer()
            is_sup = char == "^"
            i += 1
            if i < len(template) and template[i] == "{":
                content, new_index = _extract_braced(template, i)
                styled_tokens = _tokenize_latex_text(content, italic=italic, bold=bold)
                for token in styled_tokens:
                    token["sup"] = is_sup
                    token["sub"] = not is_sup
                tokens.extend(styled_tokens)
                i = new_index
            else:
                buffer.append(char)
            continue

        if char == "\\":
            flush_buffer()
            j = i + 1
            while j < len(template) and template[j].isalpha():
                j += 1
            command = template[i + 1 : j]
            tokens.append(
                {
                    "text": _latex_command_to_text(command),
                    "sup": False,
                    "sub": False,
                    "italic": italic,
                    "bold": bold,
                }
            )
            i = j
            continue

        buffer.append(char)
        i += 1

    flush_buffer()
    return tokens


def _write_cell_text(
    cell,
    text: str,
    style: DocxStyleConfig,
    bold: bool = False,
    empty_placeholder: str = "?",
) -> None:
    display_text = _safe_text(text, empty_placeholder=empty_placeholder)
    has_latex = any(token in display_text for token in ("^", "_", "\\"))

    if not has_latex:
        cell.text = display_text
        paragraph = cell.paragraphs[0]
        _set_paragraph_font(paragraph, style, bold=bold)
        return

    cell.text = ""
    paragraph = cell.paragraphs[0]
    paragraph.text = ""
    for token in _tokenize_latex_text(display_text):
        run = paragraph.add_run(token["text"])
        _set_run_font(run, style, bold=token.get("bold", bold))
        run.font.superscript = bool(token["sup"])
        run.font.subscript = bool(token["sub"])
        run.font.italic = bool(token.get("italic", False))

    # Ensure paragraph spacing is explicitly set to 0, regardless of LaTeX content
    _set_paragraph_font(paragraph, style, bold=bold)


def add_formatted_paragraph(document: Document, text: str, style: DocxStyleConfig, bold: bool = False):
    paragraph = document.add_paragraph("")
    for token in _tokenize_latex_text(text):
        run = paragraph.add_run(token["text"])
        _set_run_font(run, style, bold=token.get("bold", bold))
        run.font.superscript = bool(token["sup"])
        run.font.subscript = bool(token["sub"])
        run.font.italic = bool(token.get("italic", False))
    return paragraph


def add_two_column_table(
    document: Document,
    heading: str,
    rows: List[Tuple[str, str]],
    style: DocxStyleConfig,
    sample_name: Optional[str] = None,
) -> None:
    add_table_caption(document, heading, style, sample_name=sample_name)

    if not rows:
        paragraph = add_formatted_paragraph(document, "No data available.", style)
        return

    table = document.add_table(rows=1, cols=2)

    header_cells = table.rows[0].cells
    _write_cell_text(header_cells[0], "Parameter", style, bold=True)
    _write_cell_text(header_cells[1], "Value", style, bold=True)
    for cell in header_cells:
        paragraph = cell.paragraphs[0]
        paragraph.alignment = WD_ALIGN_PARAGRAPH.LEFT
        cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER

    for row in rows:
        label, value = row
        data_cells = table.add_row().cells
        _write_cell_text(data_cells[0], label, style)
        _write_cell_text(data_cells[1], value, style)
        for cell in data_cells:
            paragraph = cell.paragraphs[0]
            paragraph.alignment = WD_ALIGN_PARAGRAPH.LEFT
            cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER

    _apply_header_row_borders(table)

    data_rows = [[label, value] for label, value in rows]
    _apply_content_column_widths(
        table,
        headers=["Parameter", "Value"],
        rows=data_rows,
        min_col_cm=2.5,
        max_col_cm=10.0,
    )

    document.add_paragraph("")


def add_matrix_table(
    document: Document,
    heading: str,
    headers: List[str],
    rows: List[List[str]],
    style: DocxStyleConfig,
    bold_first_column: bool = False,
    sample_name: Optional[str] = None,
) -> None:
    add_table_caption(document, heading, style, sample_name=sample_name)

    if not headers or not rows:
        paragraph = add_formatted_paragraph(document, "No data available.", style)
        return

    table = document.add_table(rows=1, cols=len(headers))

    header_cells = table.rows[0].cells
    for idx, header in enumerate(headers):
        _write_cell_text(header_cells[idx], header, style, bold=True, empty_placeholder="")
        header_cells[idx].paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.LEFT
        header_cells[idx].vertical_alignment = WD_ALIGN_VERTICAL.CENTER

    for row_data in rows:
        data_cells = table.add_row().cells
        for idx in range(len(headers)):
            value = row_data[idx] if idx < len(row_data) else "?"
            _write_cell_text(data_cells[idx], value, style, bold=(bold_first_column and idx == 0))
            data_cells[idx].paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.LEFT
            data_cells[idx].vertical_alignment = WD_ALIGN_VERTICAL.CENTER

    _apply_header_row_borders(table)

    _apply_content_column_widths(table, headers=headers, rows=rows)

    document.add_paragraph("")


def add_bond_lengths_table(
    document: Document,
    heading: str,
    headers: List[str],
    rows: List[List[str]],
    style: DocxStyleConfig,
    sample_name: Optional[str] = None,
) -> None:
    split_threshold = 40
    if not headers or not rows:
        add_matrix_table(document, heading, headers, rows, style, sample_name=sample_name)
        return

    if len(rows) <= split_threshold:
        add_matrix_table(document, heading, headers, rows, style, sample_name=sample_name)
        return

    add_table_caption(document, heading, style, sample_name=sample_name)

    chunk_size = math.ceil(len(rows) / 2)
    left_rows = rows[:chunk_size]
    right_rows = rows[chunk_size:]

    spacer = ""
    combined_headers = headers + [spacer] + headers
    combined_rows: List[List[str]] = []

    for idx in range(chunk_size):
        left = left_rows[idx] if idx < len(left_rows) else ["", "", ""]
        right = right_rows[idx] if idx < len(right_rows) else ["", "", ""]
        combined_rows.append(left + [""] + right)

    table = document.add_table(rows=1, cols=len(combined_headers))

    header_cells = table.rows[0].cells
    spacer_col_index = len(headers)
    for idx, header in enumerate(combined_headers):
        if idx == spacer_col_index:
            header_cells[idx].text = ""
            _set_paragraph_font(header_cells[idx].paragraphs[0], style)
            header_cells[idx].paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.LEFT
            header_cells[idx].vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        else:
            _write_cell_text(header_cells[idx], header, style, bold=True, empty_placeholder="")
            header_cells[idx].paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.LEFT
            header_cells[idx].vertical_alignment = WD_ALIGN_VERTICAL.CENTER

    for row_data in combined_rows:
        data_cells = table.add_row().cells
        for idx, value in enumerate(row_data):
            if idx == spacer_col_index:
                data_cells[idx].text = ""
                data_cells[idx].paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.LEFT
                data_cells[idx].vertical_alignment = WD_ALIGN_VERTICAL.CENTER
                _set_paragraph_font(data_cells[idx].paragraphs[0], style)
            else:
                _write_cell_text(data_cells[idx], value, style)
                data_cells[idx].paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.LEFT
                data_cells[idx].vertical_alignment = WD_ALIGN_VERTICAL.CENTER

    _apply_header_row_borders(table)
    _apply_content_column_widths(
        table,
        headers=combined_headers,
        rows=combined_rows,
        min_col_cm=1.6,
        max_col_cm=3.2,
        max_total_cm=16.8,
    )

    table.columns[spacer_col_index].width = Cm(1.0)
    for row in table.rows:
        row.cells[spacer_col_index].width = Cm(1.0)
        _clear_cell_borders(row.cells[spacer_col_index])

    document.add_paragraph("")


def add_bond_angles_table(
    document: Document,
    heading: str,
    headers: List[str],
    rows: List[List[str]],
    style: DocxStyleConfig,
    sample_name: Optional[str] = None,
) -> None:
    split_threshold = 40
    if not headers or not rows:
        add_matrix_table(document, heading, headers, rows, style, sample_name=sample_name)
        return

    if len(rows) <= split_threshold:
        add_matrix_table(document, heading, headers, rows, style, sample_name=sample_name)
        return

    add_table_caption(document, heading, style, sample_name=sample_name)

    chunk_size = math.ceil(len(rows) / 2)
    left_rows = rows[:chunk_size]
    right_rows = rows[chunk_size:]

    spacer = ""
    combined_headers = headers + [spacer] + headers
    combined_rows: List[List[str]] = []

    for idx in range(chunk_size):
        left = left_rows[idx] if idx < len(left_rows) else ["", "", "", ""]
        right = right_rows[idx] if idx < len(right_rows) else ["", "", "", ""]
        combined_rows.append(left + [""] + right)

    table = document.add_table(rows=1, cols=len(combined_headers))

    header_cells = table.rows[0].cells
    spacer_col_index = len(headers)
    for idx, header in enumerate(combined_headers):
        if idx == spacer_col_index:
            header_cells[idx].text = ""
            _set_paragraph_font(header_cells[idx].paragraphs[0], style)
            header_cells[idx].paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.LEFT
            header_cells[idx].vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        else:
            _write_cell_text(header_cells[idx], header, style, bold=True, empty_placeholder="")
            header_cells[idx].paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.LEFT
            header_cells[idx].vertical_alignment = WD_ALIGN_VERTICAL.CENTER

    for row_data in combined_rows:
        data_cells = table.add_row().cells
        for idx, value in enumerate(row_data):
            if idx == spacer_col_index:
                data_cells[idx].text = ""
                data_cells[idx].paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.LEFT
                data_cells[idx].vertical_alignment = WD_ALIGN_VERTICAL.CENTER
                _set_paragraph_font(data_cells[idx].paragraphs[0], style)
            else:
                _write_cell_text(data_cells[idx], value, style)
                data_cells[idx].paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.LEFT
                data_cells[idx].vertical_alignment = WD_ALIGN_VERTICAL.CENTER

    _apply_header_row_borders(table)
    _apply_content_column_widths(
        table,
        headers=combined_headers,
        rows=combined_rows,
        min_col_cm=1.6,
        max_col_cm=3.0,
        max_total_cm=16.8,
    )

    table.columns[spacer_col_index].width = Cm(1.0)
    for row in table.rows:
        row.cells[spacer_col_index].width = Cm(1.0)
        _clear_cell_borders(row.cells[spacer_col_index])

    document.add_paragraph("")


def add_enantiomers_section(
    document: Document,
    enantiomers_data: Optional[List[Dict[str, str]]],
    style: DocxStyleConfig,
) -> None:
    # heading_para = document.add_heading("Absolute Structure", level=1)
    # _apply_heading_format(heading_para, style.heading_font_size_pt)

    if not enantiomers_data:
        paragraph = add_formatted_paragraph(document, "No absolute structure determination data available.", style)
        return

    # subheading = document.add_heading("Summary", level=2)
    # _apply_heading_format(subheading, style.subheading_font_size_pt)

    headers = ["Experiment", "Z-Score \nraw (noise-adjusted)", "ΔR1 (%)", "Source"]
    rows = [
        [
            item.get("exp_name", "?"),
            item.get("z_score_display", item.get("z_score_raw", "?")),
            item.get("dR1", "?"),
            item.get("source_path", ""),
        ]
        for item in enantiomers_data
    ]
    add_matrix_table(
        document=document,
        heading="Absolute Structure Determination (Olex2 Enantiomers Analysis) of {sample}.",
        headers=headers,
        rows=rows,
        style=style,
    )

    subheading = document.add_heading("Full Analysis Output", level=2)
    _apply_heading_format(subheading, style.subheading_font_size_pt)

    for item in enantiomers_data:
        source_label = item.get("source_path", item.get("exp_name", "Unknown source"))
        source_paragraph = add_formatted_paragraph(document, f"Source: {source_label}", style, bold=True)

        block = item.get("full_block", "")
        code_paragraph = document.add_paragraph(block)
        _set_paragraph_font(code_paragraph, style)


def write_docx(
    output_path: Path,
    cif: CIFParser,
    main_table: List[Tuple[str, str]],
    style: DocxStyleConfig,
    merged_table: Optional[Tuple[List[str], List[List[str]]]] = None,
    enantiomers_data: Optional[List[Dict[str, str]]] = None,
) -> None:
    document = Document()
    _set_default_document_font(document, style)

    title = document.add_heading(style.document_title, level=1)
    _apply_heading_format(title, style.heading_font_size_pt)
    _set_paragraph_font(title, style, bold=True)

    sample_name = _safe_text(cif.get("_chemical_name_common", cif.get("_data_name", "Unknown sample")))
    sample_paragraph = add_formatted_paragraph(document, f"Sample: \\textbf{{{sample_name}}}", style)

    add_two_column_table(document, "Crystallographic Data  of {sample}.", main_table, style)

    if merged_table:
        headers, rows = merged_table
        add_matrix_table(
            document=document,
            heading="Unit cell parameters and index ranges of individual data collections used for the merged dataset of {sample}.",
            headers=headers,
            rows=rows,
            style=style,
            bold_first_column=False,
            sample_name=sample_name,
        )

    add_two_column_table(document, "Crystallographic Data (alternative format) of {sample}.", create_alternative_table(cif), style)

    atom_headers, atom_rows = create_atom_site_table(cif)
    add_matrix_table(
        document,
        "Fractional Atomic Coordinates (\\times10^{4}) and Equivalent Isotropic Displacement Parameters (\\AA^{2}\\times10^{3}) for {sample}. Ueq is defined as 1/3 of the trace of the orthogonalised U_{ij}.",
        atom_headers,
        atom_rows,
        style,
        sample_name=sample_name,
    )

    aniso_headers, aniso_rows = create_aniso_table(cif)
    add_matrix_table(
        document,
        "Anisotropic Displacement Parameters (\\times10^{4}) for {sample}. The anisotropic displacement factor exponent takes the form: -2\\pi^{2}[h^{2}a*^{2} \\times U_{11} + ... + 2hka* \\times b* \\times U_{12}].",
        aniso_headers,
        aniso_rows,
        style,
        sample_name=sample_name,
    )

    bond_headers, bond_rows = create_bond_lengths_table(cif)
    add_bond_lengths_table(
        document,
        "Bond Lengths in \\AA for {sample}.",
        bond_headers,
        bond_rows,
        style,
        sample_name=sample_name,
    )

    angle_headers, angle_rows = create_bond_angles_table(cif)
    add_bond_angles_table(
        document,
        "Bond Angles in \\degree for {sample}.",
        angle_headers,
        angle_rows,
        style,
        sample_name=sample_name,
    )

    torsion_headers, torsion_rows = create_torsion_angles_table(cif)
    add_matrix_table(
        document,
        "Torsion angles in \\degree for {sample}.",
        torsion_headers,
        torsion_rows,
        style,
        sample_name=sample_name,
    )

    h_headers, h_rows = create_hydrogen_atoms_table(cif)
    add_matrix_table(
        document,
        "Hydrogen Fractional Atomic Coordinates (\\times10^{4}) and Equivalent Isotropic Displacement Parameters (\\AA^{2}\\times10^{3}) for {sample}. Ueq is defined as 1/3 of the trace of the orthogonalised U_{ij}.",
        h_headers,
        h_rows,
        style,
        sample_name=sample_name,
    )

    hbond_headers, hbond_rows = create_hydrogen_bonds_table(cif)
    add_matrix_table(
        document,
        "Hydrogen Bond information for {sample}.",
        hbond_headers,
        hbond_rows,
        style,
        sample_name=sample_name,
    )

    add_enantiomers_section(document, enantiomers_data, style)

    document.save(output_path)
    print(f"Word document saved to: {output_path}")


def parse_args(argv: List[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Generate crystallographic tables from CIF files as a Word document",
        epilog='The script auto-detects merged datasets from "List of Runs" in the CIF.',
    )
    parser.add_argument("cif_file", type=Path, help="Input CIF file")
    parser.add_argument("--output", "-o", type=Path, help="Output Word file (default: <cif_name>_table.docx)")
    parser.add_argument(
        "--merged",
        "-m",
        action="store_true",
        help="Force treat as merged dataset (auto-detected by default)",
    )
    parser.add_argument(
        "--exp-root",
        type=Path,
        default=Path("."),
        help="Root directory containing exp_# folders (default: current directory)",
    )
    parser.add_argument(
        "--no-merged-table",
        action="store_true",
        help="Skip generating the merged collections table",
    )
    parser.add_argument(
        "--all-enantiomers",
        action="store_true",
        help="Search ALL exp_#### folders for Enantiomers data, not just those in the CIF filename",
    )

    # Style hooks for future formatting/styling customization
    parser.add_argument("--title", default="Crystallographic Report", help="Document title")
    parser.add_argument("--font-name", default="Cambria Math", help="Base font name")
    parser.add_argument("--font-size", type=float, default=10.0, help="Base font size (pt)")
    parser.add_argument("--heading-size", type=float, default=10.0, help="Main heading size (pt)")
    parser.add_argument("--subheading-size", type=float, default=10.0, help="Subheading size (pt)")
    parser.add_argument("--table-style", default="Table Grid", help="Word table style name")
    parser.add_argument("--label-col-cm", type=float, default=6.0, help="Label column width for two-column tables (cm)")
    parser.add_argument("--value-col-cm", type=float, default=9.0, help="Value column width for two-column tables (cm)")

    return parser.parse_args(argv)


def main(argv: List[str] | None = None) -> int:
    if argv is None:
        argv = sys.argv[1:]

    args = parse_args(list(argv))

    if not args.cif_file.exists():
        print(f"Error: CIF file not found: {args.cif_file}", file=sys.stderr)
        return 1

    print(f"Parsing CIF file: {args.cif_file}")
    cif = CIFParser(args.cif_file)

    main_table = create_main_table(cif)

    is_merged = args.merged or cif.has_merged_runs()
    merged_table = None
    collections: List[Tuple[str, Dict[str, str]]] = []
    exp_root = args.exp_root if args.exp_root.exists() else None
    exp_numbers: List[int] = []

    if is_merged and not args.no_merged_table:
        print("\n" + "=" * 60)
        print("Detected merged dataset (contains 'List of Runs')")
        print("=" * 60)

        exp_root = args.exp_root
        if exp_root == Path("."):
            print("\nTo generate the 'Distinct Data Collections' table, please provide")
            print("the root directory containing exp_# folders with .cif_od files.")
            user_input = input("Enter root directory path (or press Enter to skip): ").strip()

            if user_input:
                exp_root = Path(user_input)
                if not exp_root.exists():
                    print(f"Warning: Directory does not exist: {exp_root}", file=sys.stderr)
                    print("Skipping merged collections table.", file=sys.stderr)
                    exp_root = None
            else:
                print("Skipping merged collections table.")
                exp_root = None

        if exp_root:
            print(f"\nLooking for individual collections in: {exp_root}")
            cif_stem = args.cif_file.stem
            exp_numbers = find_exp_folders(exp_root, cif_stem)

            if exp_numbers:
                print(f"Found {len(exp_numbers)} experiment folders: {exp_numbers}")
                collections = collect_merged_data(exp_root, exp_numbers)
            else:
                collections = collect_merged_data(exp_root, None)

            if collections:
                merged_table = create_merged_table(collections)
                print(f"Collected data from {len(collections)} individual collections")
            else:
                print("Warning: No .cif_od files found", file=sys.stderr)
                print(f"  Expected folders like: exp_971, exp_973, etc. in {exp_root}", file=sys.stderr)

    space_group = cif.get("_space_group_name_H-M_alt")
    space_group_number = cif.get("_space_group_IT_number")
    is_chiral = is_sohncke_space_group(space_group, space_group_number)

    enantiomers_data = None
    if is_chiral:
        if exp_root:
            print(f"\nSpace group {space_group} is chiral (Sohncke).")
            print("Looking for Enantiomers (absolute structure) data...")
            enantiomers_root = resolve_enantiomers_search_root(exp_root, is_merged)
            collection_stems_by_exp = build_collection_stems_by_exp(collections)

            if args.all_enantiomers:
                enantiomers_exp_numbers = find_all_exp_folders(enantiomers_root)
                print(f"  Scanning ALL {len(enantiomers_exp_numbers)} exp_#### folders in {enantiomers_root}")
            elif exp_numbers:
                enantiomers_exp_numbers = exp_numbers
            else:
                enantiomers_exp_numbers = find_all_exp_folders(enantiomers_root)
                print(f"  Scanning ALL {len(enantiomers_exp_numbers)} exp_#### folders in {enantiomers_root}")

            if enantiomers_exp_numbers:
                enantiomers_data = collect_enantiomers_data(
                    enantiomers_root,
                    enantiomers_exp_numbers,
                    collection_stems_by_exp,
                )
                if enantiomers_data:
                    print(f"Collected absolute structure data from {len(enantiomers_data)} Enantiomers folder(s)")
                else:
                    print("  No Enantiomers data found.")
                    print("  (This is normal if absolute structure determination was not performed)")
            else:
                print("  No exp_#### folders found to search.")
        else:
            print(f"\n** Note: Space group {space_group} is chiral (Sohncke). **", file=sys.stderr)
            print("** Absolute structure determination may be relevant. **", file=sys.stderr)
            if is_merged:
                print("** Use --exp-root to include Enantiomers analysis in the output. **", file=sys.stderr)
            else:
                print("** Specify --exp-root to search for Enantiomers analysis data. **", file=sys.stderr)

        if not enantiomers_data:
            cif_abs_data = collect_absolute_structure_from_cif(cif)
            if cif_abs_data:
                enantiomers_data = cif_abs_data
                print("Using absolute-structure values from CIF tags.")

    output_path = args.output if args.output else args.cif_file.parent / f"{args.cif_file.stem}_table.docx"

    style = DocxStyleConfig(
        document_title=args.title,
        normal_font_name=args.font_name,
        normal_font_size_pt=args.font_size,
        heading_font_size_pt=args.heading_size,
        subheading_font_size_pt=args.subheading_size,
        table_style=args.table_style,
        label_column_width_cm=args.label_col_cm,
        value_column_width_cm=args.value_col_cm,
    )

    write_docx(
        output_path=output_path,
        cif=cif,
        main_table=main_table,
        style=style,
        merged_table=merged_table,
        enantiomers_data=enantiomers_data,
    )

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
