from __future__ import annotations

import argparse
import csv
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Dict, List, Optional, Tuple
from xml.sax.saxutils import escape

from experimentos.precompute_cases_archetypes import _col_letter, write_xlsx_stdlib

TOP3_POSITIONS = ("Top 1", "Top 2", "Top 3")
ARCH_ORDER = ("HERÓI", "BOBO", "EXPLORADOR", "SÁBIO")


def write_multisheet_xlsx_stdlib(
    xlsx_path: Path,
    sheets: List[Tuple[str, List[str], List[dict]]],
) -> None:
    """Gera um arquivo Excel (.xlsx) com múltiplas abas usando apenas a biblioteca padrão."""
    content_types_overrides = [
        '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>',
        '<Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>',
    ]
    workbook_sheets_xml: List[str] = []
    workbook_rels_items: List[str] = [
        '<Relationship Id="rIdStyles" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>'
    ]
    worksheet_files: Dict[str, str] = {}
    string_only_cols = {"app_id", "persona_id", "teste_id"}

    for idx, (sheet_name, fieldnames, rows) in enumerate(sheets, start=1):
        sheet_part = f"worksheets/sheet{idx}.xml"
        content_types_overrides.append(
            f'<Override PartName="/xl/{sheet_part}" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
        )
        workbook_sheets_xml.append(
            f'<sheet name="{escape(sheet_name)}" sheetId="{idx}" r:id="rId{idx}"/>'
        )
        workbook_rels_items.append(
            f'<Relationship Id="rId{idx}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="{sheet_part}"/>'
        )

        sheet_rows_xml: List[str] = []
        header_cells: List[str] = []
        for c_idx, col_name in enumerate(fieldnames):
            ref = f"{_col_letter(c_idx)}1"
            header_cells.append(
                f'<c r="{ref}" t="inlineStr" s="1"><is><t>{escape(str(col_name))}</t></is></c>'
            )
        sheet_rows_xml.append(f'<row r="1">{"".join(header_cells)}</row>')

        for r_idx, row in enumerate(rows, start=2):
            cells: List[str] = []
            for c_idx, col_name in enumerate(fieldnames):
                ref = f"{_col_letter(c_idx)}{r_idx}"
                raw_val = row.get(col_name, "")
                val = "" if raw_val is None else str(raw_val)
                if col_name not in string_only_cols and val not in ("", "N/A"):
                    try:
                        float(val)
                        cells.append(f'<c r="{ref}"><v>{escape(val)}</v></c>')
                        continue
                    except ValueError:
                        pass
                cells.append(f'<c r="{ref}" t="inlineStr"><is><t>{escape(val)}</t></is></c>')
            sheet_rows_xml.append(f'<row r="{r_idx}">{"".join(cells)}</row>')

        worksheet_files[f"xl/{sheet_part}"] = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
            f'<sheetData>{"".join(sheet_rows_xml)}</sheetData>'
            "</worksheet>"
        )

    content_types_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        + "".join(content_types_overrides)
        + "</Types>"
    )

    rels_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>'
        "</Relationships>"
    )

    workbook_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
        f'<sheets>{"".join(workbook_sheets_xml)}</sheets>'
        "</workbook>"
    )

    workbook_rels_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        + "".join(workbook_rels_items)
        + "</Relationships>"
    )

    styles_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
        '<fonts count="2">'
        '<font><sz val="11"/><name val="Calibri"/></font>'
        '<font><b/><sz val="11"/><name val="Calibri"/></font>'
        "</fonts>"
        '<fills count="2">'
        '<fill><patternFill patternType="none"/></fill>'
        '<fill><patternFill patternType="gray125"/></fill>'
        "</fills>"
        '<borders count="1"><border><left/><right/><top/><bottom/><diagonal/></border></borders>'
        '<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>'
        '<cellXfs count="2">'
        '<xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/>'
        '<xf numFmtId="0" fontId="1" fillId="0" borderId="0" xfId="0" applyFont="1"/>'
        "</cellXfs>"
        "</styleSheet>"
    )

    with zipfile.ZipFile(xlsx_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", content_types_xml)
        zf.writestr("_rels/.rels", rels_xml)
        zf.writestr("xl/workbook.xml", workbook_xml)
        zf.writestr("xl/_rels/workbook.xml.rels", workbook_rels_xml)
        zf.writestr("xl/styles.xml", styles_xml)
        for path_in_zip, xml_content in worksheet_files.items():
            zf.writestr(path_in_zip, xml_content)


def read_xlsx_rows_stdlib(xlsx_path: Path) -> Tuple[List[str], List[dict]]:
    """Lê a primeira aba de um arquivo .xlsx usando apenas a biblioteca padrão."""
    with zipfile.ZipFile(xlsx_path, "r") as zf:
        shared: List[str] = []
        if "xl/sharedStrings.xml" in zf.namelist():
            ss_xml = ET.fromstring(zf.read("xl/sharedStrings.xml"))
            for si in ss_xml:
                text = "".join(
                    t.text or "" for t in si.iter() if t.tag.endswith("}t") or t.tag == "t"
                )
                shared.append(text)

        ws_xml = ET.fromstring(zf.read("xl/worksheets/sheet1.xml"))
        raw_rows: List[List[str]] = []
        for row in ws_xml.iter("{http://schemas.openxmlformats.org/spreadsheetml/2006/main}row"):
            vals: List[str] = []
            for c in row:
                c_type = c.attrib.get("t", "")
                v_text = ""
                for child in c:
                    if child.tag.endswith("v") and child.text is not None:
                        v_text = child.text
                    elif child.tag.endswith("is"):
                        v_text = "".join(
                            t.text or "" for t in child.iter() if t.tag.endswith("t")
                        )
                if c_type == "s" and v_text.isdigit():
                    v_text = shared[int(v_text)]
                vals.append(v_text)
            raw_rows.append(vals)

    if not raw_rows:
        return [], []
    fieldnames = raw_rows[0]
    rows = [dict(zip(fieldnames, r)) for r in raw_rows[1:]]
    return fieldnames, rows


def build_accuracy_workbook(
    fieldnames: List[str],
    all_rows: List[dict],
    accuracy_xlsx: Path,
    case_labels: Tuple[str, ...],
    total_label: str,
    latex_path: Optional[Path] = None,
) -> None:
    # Filtra apenas os jogos do Top 3 de cada teste (sem recomendações bônus)
    top3_rows = [
        r for r in all_rows if r["is_bonus"] == "Não" and r["posicao_ou_tipo"] in TOP3_POSITIONS
    ]

    detalhe_cols = fieldnames + ["acertou_arquetipo", "resultado_acerto"]
    detalhe_rows: List[dict] = []
    tests_grouped: Dict[Tuple[str, str], List[dict]] = {}

    for r in top3_rows:
        acertou = 1 if r["arquetipo_dominante"] == r["arquetipo_alvo_persona"] else 0
        row_det = {
            **r,
            "acertou_arquetipo": str(acertou),
            "resultado_acerto": "Acerto" if acertou == 1 else "Erro",
        }
        detalhe_rows.append(row_det)
        key = (r["caso"], r["teste_id"])
        tests_grouped.setdefault(key, []).append(row_det)

    teste_cols = [
        "caso",
        "teste_id",
        "persona_id",
        "persona_nome",
        "arquetipo_alvo_persona",
        "questionario",
        "top1_jogo",
        "top1_arquetipo_dominante",
        "top1_acertou",
        "top2_jogo",
        "top2_arquetipo_dominante",
        "top2_acertou",
        "top3_jogo",
        "top3_arquetipo_dominante",
        "top3_acertou",
        "qtd_acertos",
        "total_jogos_top3",
        "porcentagem_acerto_pct",
    ]
    teste_rows: List[dict] = []

    for (caso, teste_id), items in tests_grouped.items():
        if len(items) != 3:
            raise ValueError(
                f"Esperados 3 jogos de Top 3 para ({caso}, {teste_id}), encontrados {len(items)}"
            )
        by_pos = {it["posicao_ou_tipo"]: it for it in items}
        t1, t2, t3 = by_pos["Top 1"], by_pos["Top 2"], by_pos["Top 3"]
        acertos_teste = sum(int(it["acertou_arquetipo"]) for it in items)
        pct_teste = (acertos_teste / 3.0) * 100.0
        first = items[0]
        teste_rows.append(
            {
                "caso": caso,
                "teste_id": teste_id,
                "persona_id": first["persona_id"],
                "persona_nome": first["persona_nome"],
                "arquetipo_alvo_persona": first["arquetipo_alvo_persona"],
                "questionario": first["questionario"],
                "top1_jogo": t1["jogo_recomendado_pdf"],
                "top1_arquetipo_dominante": t1["arquetipo_dominante"],
                "top1_acertou": "Sim" if t1["acertou_arquetipo"] == "1" else "Não",
                "top2_jogo": t2["jogo_recomendado_pdf"],
                "top2_arquetipo_dominante": t2["arquetipo_dominante"],
                "top2_acertou": "Sim" if t2["acertou_arquetipo"] == "1" else "Não",
                "top3_jogo": t3["jogo_recomendado_pdf"],
                "top3_arquetipo_dominante": t3["arquetipo_dominante"],
                "top3_acertou": "Sim" if t3["acertou_arquetipo"] == "1" else "Não",
                "qtd_acertos": str(acertos_teste),
                "total_jogos_top3": "3",
                "porcentagem_acerto_pct": f"{pct_teste:.2f}",
            }
        )

    resumo_caso_cols = [
        "caso",
        "qtd_testes",
        "total_jogos_top3",
        "total_acertos",
        "total_erros",
        "porcentagem_acerto_pct",
    ]
    resumo_caso_rows: List[dict] = []
    for caso_label in (*case_labels, total_label):
        sub_testes = (
            teste_rows
            if caso_label == total_label
            else [t for t in teste_rows if t["caso"] == caso_label]
        )
        qtd_testes = len(sub_testes)
        total_jogos = sum(int(t["total_jogos_top3"]) for t in sub_testes)
        total_acertos = sum(int(t["qtd_acertos"]) for t in sub_testes)
        total_erros = total_jogos - total_acertos
        pct_caso = (total_acertos / total_jogos) * 100.0 if total_jogos else 0.0
        resumo_caso_rows.append(
            {
                "caso": caso_label,
                "qtd_testes": str(qtd_testes),
                "total_jogos_top3": str(total_jogos),
                "total_acertos": str(total_acertos),
                "total_erros": str(total_erros),
                "porcentagem_acerto_pct": f"{pct_caso:.2f}",
            }
        )

    resumo_persona_cols = [
        "caso",
        "persona_id",
        "persona_nome",
        "arquetipo_alvo_persona",
        "qtd_testes",
        "total_jogos_top3",
        "total_acertos",
        "total_erros",
        "porcentagem_acerto_pct",
    ]
    resumo_persona_rows: List[dict] = []
    for caso_label in case_labels:
        for arch in ARCH_ORDER:
            sub_testes = [
                t
                for t in teste_rows
                if t["caso"] == caso_label and t["arquetipo_alvo_persona"] == arch
            ]
            qtd_testes = len(sub_testes)
            total_jogos = sum(int(t["total_jogos_top3"]) for t in sub_testes)
            total_acertos = sum(int(t["qtd_acertos"]) for t in sub_testes)
            total_erros = total_jogos - total_acertos
            pct = (total_acertos / total_jogos) * 100.0 if total_jogos else 0.0
            first = sub_testes[0]
            resumo_persona_rows.append(
                {
                    "caso": caso_label,
                    "persona_id": first["persona_id"],
                    "persona_nome": first["persona_nome"],
                    "arquetipo_alvo_persona": arch,
                    "qtd_testes": str(qtd_testes),
                    "total_jogos_top3": str(total_jogos),
                    "total_acertos": str(total_acertos),
                    "total_erros": str(total_erros),
                    "porcentagem_acerto_pct": f"{pct:.2f}",
                }
            )

    def acertos(items: List[dict], key: str) -> dict:
        total = len(items)
        ok = sum(int(it[key]) for it in items)
        pct = (ok / total) * 100.0 if total else 0.0
        return {"total_jogos_top3": str(total), "total_acertos": str(ok),
                "total_erros": str(total - ok), "porcentagem_acerto_pct": f"{pct:.2f}"}

    # Precisão por questionário (4 testes = 12 jogos por questionário em cada caso)
    resumo_quest_cols = ["caso", "questionario", "qtd_testes", "total_jogos_top3",
                         "total_acertos", "total_erros", "porcentagem_acerto_pct"]
    resumo_quest_rows: List[dict] = []
    for caso_label in case_labels:
        quests = sorted({d["questionario"] for d in detalhe_rows if d["caso"] == caso_label}, key=int)
        for q in quests:
            items = [d for d in detalhe_rows if d["caso"] == caso_label and d["questionario"] == q]
            n_testes = len({d["teste_id"] for d in items})
            resumo_quest_rows.append({"caso": caso_label, "questionario": q, "qtd_testes": str(n_testes),
                                      **acertos(items, "acertou_arquetipo")})

    # Precisão por posição no Top 3 (Top 1 = acerto da primeira recomendação)
    resumo_pos_cols = ["caso", "posicao", "total_jogos_top3", "total_acertos",
                       "total_erros", "porcentagem_acerto_pct"]
    resumo_pos_rows: List[dict] = [
        {"caso": caso_label, "posicao": pos,
         **acertos([d for d in detalhe_rows if d["caso"] == caso_label and d["posicao_ou_tipo"] == pos],
                   "acertou_arquetipo")}
        for caso_label in case_labels
        for pos in TOP3_POSITIONS
    ]

    # Repetição de títulos: o mesmo app_id recomendado mais de uma vez (grafias diferentes contam como um título)
    divers_cols = ["caso", "persona_id", "persona_nome", "arquetipo_alvo_persona", "recomendacoes_top3",
                   "titulos_distintos", "titulos_repetidos", "repeticoes"]
    divers_rows: List[dict] = []
    for caso_label in case_labels:
        pids = sorted({d["persona_id"] for d in detalhe_rows if d["caso"] == caso_label})
        groups = [(pid, [d for d in detalhe_rows if d["caso"] == caso_label and d["persona_id"] == pid]) for pid in pids]
        groups.append(("", [d for d in detalhe_rows if d["caso"] == caso_label]))
        for pid, items in groups:
            if not items:
                continue
            counts: Dict[str, int] = {}
            names: Dict[str, str] = {}
            for d in items:
                counts[d["app_id"]] = counts.get(d["app_id"], 0) + 1
                names.setdefault(d["app_id"], d["nome_catalogo_steam"])
            reps = sorted(((c, names[a]) for a, c in counts.items() if c > 1),
                          key=lambda x: (-x[0], x[1].casefold()))  # mais repetidos primeiro; empate por nome
            divers_rows.append({
                "caso": caso_label,
                "persona_id": pid or "Todas",
                "persona_nome": items[0]["persona_nome"] if pid else "Todas as personas",
                "arquetipo_alvo_persona": items[0]["arquetipo_alvo_persona"] if pid else "Todos",
                "recomendacoes_top3": str(len(items)),
                "titulos_distintos": str(len(counts)),
                "titulos_repetidos": str(len(reps)),
                "repeticoes": "; ".join(f"{n} ({c}x)" for c, n in reps),
            })

    iter_sheet_name = f"Por_Teste_{len(teste_rows)}_Iteracoes"
    sheets = [
        (iter_sheet_name, teste_cols, teste_rows),
        ("Resumo_Por_Caso", resumo_caso_cols, resumo_caso_rows),
        ("Resumo_Por_Persona", resumo_persona_cols, resumo_persona_rows),
        ("Jogos_Top3_Detalhado", detalhe_cols, detalhe_rows),
        ("Resumo_Por_Questionario", resumo_quest_cols, resumo_quest_rows),
        ("Resumo_Por_Posicao", resumo_pos_cols, resumo_pos_rows),
        ("Repeticao_Titulos", divers_cols, divers_rows),
    ]
    write_multisheet_xlsx_stdlib(accuracy_xlsx, sheets)

    if latex_path is not None:
        write_latex_tables(latex_path, case_labels, total_label, resumo_caso_rows, resumo_persona_rows,
                           resumo_quest_rows, resumo_pos_rows, divers_rows)

    with accuracy_xlsx.with_suffix(".csv").open("w", encoding="utf-8", newline="") as f_csv:
        writer = csv.DictWriter(f_csv, fieldnames=teste_cols)
        writer.writeheader()
        writer.writerows(teste_rows)


_TEX_ESCAPES = str.maketrans({"\\": r"\textbackslash{}", "&": r"\&", "%": r"\%", "$": r"\$",
                               "#": r"\#", "_": r"\_", "{": r"\{", "}": r"\}",
                               "~": r"\textasciitilde{}", "^": r"\textasciicircum{}"})


def _tex(text: str) -> str:
    return text.translate(_TEX_ESCAPES)


def _pct_tex(value: str) -> str:
    return f"{float(value):.1f}".replace(".", ",") + r"\%"


def _latex_table(label: str, caption: str, header: List[str], rows: List[List[str]], align: str) -> str:
    lines = [
        r"\begin{table}[htb]",
        r"\footnotesize",
        rf"\caption[{caption}]{{{caption}}}",
        rf"\label{{{label}}}",
        rf"\begin{{tabular}}{{{align}}}",
        r"   \hline",
        "   " + " & ".join(rf"\textbf{{{h}}}" for h in header) + r" \\",
        r"   \hline",
    ]
    lines += ["   " + " & ".join(r) + r" \\" for r in rows]
    lines += [r"   \hline", r"\end{tabular}", r"\legend{Fonte: Elaborada pelo autor (2026).}", r"\end{table}", ""]
    return "\n".join(lines)


def write_latex_tables(
    tex_path: Path,
    case_labels: Tuple[str, ...],
    total_label: str,
    resumo_caso_rows: List[dict],
    resumo_persona_rows: List[dict],
    resumo_quest_rows: List[dict],
    resumo_pos_rows: List[dict],
    divers_rows: List[dict],
) -> None:
    """Tabelas no padrão abnTeX2 / bsi.cls, geradas das mesmas linhas da planilha."""
    tables = [f"% Gerado por experimentos/compute_cases_accuracy.py a partir de {tex_path.with_suffix('.xlsx').name}; não edite à mão.\n"]
    tables.append(_latex_table(
        "tab-precisao-casos", "Precisão arquetípica do Top 3 por caso",
        ["Caso", "Testes", "Jogos", "Acertos", "Erros", "Precisão"],
        [[_tex("Total" if r["caso"] == total_label else r["caso"]), r["qtd_testes"], r["total_jogos_top3"],
          r["total_acertos"], r["total_erros"], _pct_tex(r["porcentagem_acerto_pct"])] for r in resumo_caso_rows],
        "lrrrrr"))
    by_persona: Dict[str, Dict[str, dict]] = {}
    for r in resumo_persona_rows:
        by_persona.setdefault(r["persona_id"], {})[r["caso"]] = r
    tables.append(_latex_table(
        "tab-precisao-personas", "Precisão arquetípica do Top 3 por persona e caso",
        ["Persona", "Alvo"] + list(case_labels),
        [[_tex(f"{pid} ({next(iter(d.values()))['persona_nome']})"), _tex(next(iter(d.values()))["arquetipo_alvo_persona"])]
         + [f"{_pct_tex(d[c]['porcentagem_acerto_pct'])} ({d[c]['total_acertos']}/{d[c]['total_jogos_top3']})" for c in case_labels]
         for pid, d in sorted(by_persona.items())],
        "ll" + "r" * len(case_labels)))
    quests = sorted({r["questionario"] for r in resumo_quest_rows}, key=int)
    q_idx = {(r["caso"], r["questionario"]): r for r in resumo_quest_rows}
    tables.append(_latex_table(
        "tab-precisao-questionarios", "Precisão arquetípica do Top 3 por questionário",
        ["Caso"] + [f"Q{q}" for q in quests],
        [[_tex(c)] + [f"{_pct_tex(q_idx[(c, q)]['porcentagem_acerto_pct'])} ({q_idx[(c, q)]['total_acertos']}/{q_idx[(c, q)]['total_jogos_top3']})"
                      for q in quests] for c in case_labels],
        "l" + "r" * len(quests)))
    p_idx = {(r["caso"], r["posicao"]): r for r in resumo_pos_rows}
    tables.append(_latex_table(
        "tab-precisao-posicoes", "Precisão arquetípica por posição no Top 3",
        ["Caso"] + list(TOP3_POSITIONS),
        [[_tex(c)] + [f"{_pct_tex(p_idx[(c, p)]['porcentagem_acerto_pct'])} ({p_idx[(c, p)]['total_acertos']}/{p_idx[(c, p)]['total_jogos_top3']})"
                      for p in TOP3_POSITIONS] for c in case_labels],
        "l" + "r" * len(TOP3_POSITIONS)))
    tables.append(_latex_table(
        "tab-repeticao-titulos", "Títulos distintos entre as recomendações do Top 3",
        ["Caso", "Persona", "Recomendações", "Títulos distintos"],
        [[_tex(r["caso"]), _tex(r["persona_id"]),
          r["recomendacoes_top3"], r["titulos_distintos"]] for r in divers_rows],
        "llrr"))
    tex_path.write_text("\n".join(tables), encoding="utf-8")


def compute_and_export(
    source_xlsx: Path,
    top1_xlsx: Path,
    accuracy_xlsx: Path,
    case3_xlsx: Path = Path("casos/caso3/recomendacoes_caso3.xlsx"),
    all_cases_accuracy_xlsx: Path = Path("casos/precisao_arquetipica_casos.xlsx"),
) -> None:
    fieldnames, c12_rows = read_xlsx_rows_stdlib(source_xlsx)

    # 1. Mantém a planilha apenas com os Top 1 (sem bônus) dos Casos 1 e 2
    top1_rows = [
        r for r in c12_rows if r["posicao_ou_tipo"] == "Top 1" and r["is_bonus"] == "Não"
    ]
    write_xlsx_stdlib(top1_xlsx, fieldnames, top1_rows)
    with top1_xlsx.with_suffix(".csv").open("w", encoding="utf-8", newline="") as f_top1:
        writer = csv.DictWriter(f_top1, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(top1_rows)

    # 2. Gera precisao_arquetipica_casos1_e_2.xlsx (Casos 1 e 2)
    build_accuracy_workbook(
        fieldnames=fieldnames,
        all_rows=c12_rows,
        accuracy_xlsx=accuracy_xlsx,
        case_labels=("Caso 1", "Caso 2"),
        total_label="Total Geral (Caso 1 + Caso 2)",
    )

    # 3. Gera precisao_arquetipica_casos.xlsx (Casos 1, 2 e 3)
    if case3_xlsx.is_file():
        _, c3_rows = read_xlsx_rows_stdlib(case3_xlsx)
        build_accuracy_workbook(
            fieldnames=fieldnames,
            all_rows=c12_rows + c3_rows,
            accuracy_xlsx=all_cases_accuracy_xlsx,
            case_labels=("Caso 1", "Caso 2", "Caso 3"),
            total_label="Total Geral (Caso 1 + Caso 2 + Caso 3)",
            latex_path=all_cases_accuracy_xlsx.with_suffix(".tex"),
        )


def main() -> None:
    parser = argparse.ArgumentParser(
        description=(
            "Calcula de forma determinística a porcentagem de acerto arquetípico "
            "(arquetipo_dominante do jogo == arquetipo_alvo_persona) do Top 3 de cada "
            "um dos 32 testes e o consolidado de cada Caso (Caso 1 e Caso 2)."
        )
    )
    parser.add_argument(
        "--source-xlsx",
        type=str,
        default="casos/recomendacoes_casos1_e_2.xlsx",
        help="Planilha base de entrada com as recomendações dos Casos 1 e 2",
    )
    parser.add_argument(
        "--top1-xlsx",
        type=str,
        default="casos/recomendacoes_casos1_e_2_top1.xlsx",
        help="Planilha de saída contendo apenas o Top 1 de cada teste",
    )
    parser.add_argument(
        "--accuracy-xlsx",
        type=str,
        default="casos/precisao_arquetipica_casos1_e_2.xlsx",
        help="Planilha de saída com a porcentagem de acerto do Top 3 por teste e por caso (Casos 1 e 2)",
    )
    parser.add_argument(
        "--case3-xlsx",
        type=str,
        default="casos/caso3/recomendacoes_caso3.xlsx",
        help="Planilha base de entrada com as recomendações do Caso 3",
    )
    parser.add_argument(
        "--all-cases-accuracy-xlsx",
        type=str,
        default="casos/precisao_arquetipica_casos.xlsx",
        help="Planilha de saída consolidada com a porcentagem de acerto dos Casos 1, 2 e 3",
    )
    args = parser.parse_args()

    compute_and_export(
        source_xlsx=Path(args.source_xlsx),
        top1_xlsx=Path(args.top1_xlsx),
        accuracy_xlsx=Path(args.accuracy_xlsx),
        case3_xlsx=Path(args.case3_xlsx),
        all_cases_accuracy_xlsx=Path(args.all_cases_accuracy_xlsx),
    )
    print(
        f"[OK] Planilhas atualizadas: {args.top1_xlsx}, {args.accuracy_xlsx} e {args.all_cases_accuracy_xlsx}"
    )


if __name__ == "__main__":
    main()
