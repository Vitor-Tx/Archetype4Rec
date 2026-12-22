from __future__ import annotations

import argparse
import csv
import json
import zipfile
from pathlib import Path
from typing import Dict, List, Optional, Tuple
from xml.sax.saxutils import escape

from caso3.catalog_loader import (
    _split_pipe_tags,
    compute_intrinsic_game_archetypes,
    top_tied_archetypes,
)
from caso3.models import ArchetypeId
from caso3.steam_mapper import SteamTagMapper

ARCHETYPE_OUTPUT_COLUMNS = (
    "app_id",
    "nome_catalogo_steam",
    "origem_tags",
    "score_heroi",
    "score_bobo",
    "score_explorador",
    "score_sabio",
    "arquetipo_dominante",
    "arquetipos_empatados_topo",
)

# Aliases explícitos entre o nome citado pelo Gemini no PDF e o app_id exato em catalogo_processado_tcc.csv
PDF_NAME_TO_CATALOG_APP_ID: Dict[str, str] = {
    "apex legends": "1172470",
    "battlefield v": "1238810",
    "battlefield 2042": "1517290",
    "rocket league": "252950",
    "human: fall flat": "477160",
    "the talos principle ii": "835960",
    "dave the diver": "1868140",
    "just cause 3": "225540",
    "sid meier's civilization vi": "289070",
    "sid meier’s civilization vi": "289070",
    "civilization vi": "289070",
    "sekiro: shadows die twice": "814380",
    "age of empires iv": "1466860",
    "spiritfarer: farewell edition": "972660",
    "spiritfarer": "972660",
}

# Jogos da Steam citados nos PDFs que não constam no snapshot catalogo_processado_tcc.csv:
# - Fall Guys (1097150): removido de novas vendas na Steam em jun/2022
# - S.T.A.L.K.E.R. 2: Heart of Chornobyl (1643320): lançado em nov/2024 (após o snapshot)
EXTRA_STEAM_GAMES_TAGS: Dict[str, Tuple[str, str, str]] = {
    "fall guys": (
        "1097150",
        "Fall Guys",
        "Multiplayer|Party Game|Battle Royale|Family Friendly|Massively Multiplayer|Platformer|Cute|Funny|PvP|3D Platformer|Controller|Casual|Colorful|Action|Online Co-Op|Co-op|Comedy|Physics|Indie|Difficult",
    ),
    "s.t.a.l.k.e.r. 2: heart of chornobyl": (
        "1643320",
        "S.T.A.L.K.E.R. 2: Heart of Chornobyl",
        "Open World|FPS|Post-apocalyptic|Survival|Atmospheric|Singleplayer|Shooter|Exploration|RPG|Story Rich|First-Person|Action|Lore-Rich|Sci-fi|Multiple Endings|Nonlinear|Realistic|Choices Matter|Immersive Sim|Cinematic",
    ),
}

# Jogos citados pelo Gemini (Casos 1 e 2) que não existem na loja Steam (exclusivos de console ou de outro launcher)
NON_STEAM_GAMES = {
    "valorant",
    "pikmin 4",
    "warioware: move it!",
}


def _col_letter(col_idx_zero_based: int) -> str:
    result = ""
    n = col_idx_zero_based + 1
    while n > 0:
        n, rem = divmod(n - 1, 26)
        result = chr(65 + rem) + result
    return result


def write_xlsx_stdlib(xlsx_path: Path, fieldnames: List[str], rows: List[dict]) -> None:
    """Gera um arquivo Excel (.xlsx) válido usando apenas a biblioteca padrão do Python."""
    numeric_cols = {"questionario", "score_heroi", "score_bobo", "score_explorador", "score_sabio"}

    sheet_rows_xml: List[str] = []
    # Header row (row 1)
    header_cells: List[str] = []
    for c_idx, col_name in enumerate(fieldnames):
        ref = f"{_col_letter(c_idx)}1"
        header_cells.append(
            f'<c r="{ref}" t="inlineStr" s="1"><is><t>{escape(str(col_name))}</t></is></c>'
        )
    sheet_rows_xml.append(f'<row r="1">{"".join(header_cells)}</row>')

    # Data rows
    for r_idx, row in enumerate(rows, start=2):
        cells: List[str] = []
        for c_idx, col_name in enumerate(fieldnames):
            ref = f"{_col_letter(c_idx)}{r_idx}"
            val = str(row.get(col_name, ""))
            if col_name in numeric_cols and val not in ("", "N/A"):
                try:
                    float(val)
                    cells.append(f'<c r="{ref}"><v>{escape(val)}</v></c>')
                    continue
                except ValueError:
                    pass
            cells.append(f'<c r="{ref}" t="inlineStr"><is><t>{escape(val)}</t></is></c>')
        sheet_rows_xml.append(f'<row r="{r_idx}">{"".join(cells)}</row>')

    worksheet_xml = (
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
        '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
        '<Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
        '<Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>'
        "</Types>"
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
        '<sheets><sheet name="Recomendacoes" sheetId="1" r:id="rId1"/></sheets>'
        "</workbook>"
    )

    workbook_rels_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/>'
        '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>'
        "</Relationships>"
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
        zf.writestr("xl/worksheets/sheet1.xml", worksheet_xml)


def load_catalog_lookup(
    catalog_csv_path: Path,
) -> Tuple[Dict[str, dict], Dict[str, dict]]:
    by_name: Dict[str, dict] = {}
    by_app_id: Dict[str, dict] = {}
    with catalog_csv_path.open(mode="r", encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            by_name[row["name"].strip().lower()] = row
            by_app_id[row["app_id"].strip()] = row
    return by_name, by_app_id


def compute_scores_from_tags(
    mapper: SteamTagMapper, tags_list_str: str
) -> Tuple[str, str, str, str, str, str]:
    raw_tags = _split_pipe_tags(tags_list_str)
    mapped_tags = mapper.map_game_tags(raw_tags)
    scores, dom_arch = compute_intrinsic_game_archetypes(mapped_tags)
    dom_str = dom_arch.value if dom_arch is not None else "N/A"
    return (
        f"{scores[ArchetypeId.HERO]:.2f}",
        f"{scores[ArchetypeId.JESTER]:.2f}",
        f"{scores[ArchetypeId.EXPLORER]:.2f}",
        f"{scores[ArchetypeId.SAGE]:.2f}",
        dom_str,
        "|".join(a.value for a in top_tied_archetypes(scores)),
    )


def enrich_recommendations_file(
    csv_path: Path,
    mapper: SteamTagMapper,
    by_name: Dict[str, dict],
    by_app_id: Dict[str, dict],
) -> Dict[str, int]:
    with csv_path.open(mode="r", encoding="utf-8-sig", newline="") as f_in:
        reader = csv.DictReader(f_in)
        orig_cols = [
            c for c in (reader.fieldnames or []) if c not in ARCHETYPE_OUTPUT_COLUMNS
        ]
        fieldnames = orig_cols + list(ARCHETYPE_OUTPUT_COLUMNS)
        rows = list(reader)

    stats = {"catalogo": 0, "steam_extra": 0, "nao_steam": 0}

    for row in rows:
        pdf_title = row["jogo_recomendado_pdf"].strip()
        key = pdf_title.lower()

        cat_row: Optional[dict] = None
        if key in by_name:
            cat_row = by_name[key]
        elif key in PDF_NAME_TO_CATALOG_APP_ID:
            cat_row = by_app_id[PDF_NAME_TO_CATALOG_APP_ID[key]]

        if cat_row is not None:
            sh, sb, se, ss, dom, tied = compute_scores_from_tags(
                mapper, cat_row.get("tags_list", "")
            )
            # Confere consistência com o pré-cálculo de catalogo_processado_tcc.csv
            assert sh == cat_row["score_heroi"], f"Divergência HERÓI em {pdf_title}"
            assert sb == cat_row["score_bobo"], f"Divergência BOBO em {pdf_title}"
            assert se == cat_row["score_explorador"], f"Divergência EXPLORADOR em {pdf_title}"
            assert ss == cat_row["score_sabio"], f"Divergência SÁBIO em {pdf_title}"
            assert dom == cat_row["arquetipo_dominante"], f"Divergência DOM em {pdf_title}"
            assert tied == cat_row["arquetipos_empatados_topo"], f"Divergência EMPATE em {pdf_title}"

            row["app_id"] = cat_row["app_id"]
            row["nome_catalogo_steam"] = cat_row["name"]
            row["origem_tags"] = "catalogo_processado_tcc.csv"
            row["score_heroi"] = sh
            row["score_bobo"] = sb
            row["score_explorador"] = se
            row["score_sabio"] = ss
            row["arquetipo_dominante"] = dom
            row["arquetipos_empatados_topo"] = tied
            stats["catalogo"] += 1

        elif key in EXTRA_STEAM_GAMES_TAGS:
            app_id, official_name, tags_str = EXTRA_STEAM_GAMES_TAGS[key]
            sh, sb, se, ss, dom, tied = compute_scores_from_tags(mapper, tags_str)
            row["app_id"] = app_id
            row["nome_catalogo_steam"] = official_name
            row["origem_tags"] = "steam_store_tags (fora do snapshot)"
            row["score_heroi"] = sh
            row["score_bobo"] = sb
            row["score_explorador"] = se
            row["score_sabio"] = ss
            row["arquetipo_dominante"] = dom
            row["arquetipos_empatados_topo"] = tied
            stats["steam_extra"] += 1

        elif key in NON_STEAM_GAMES:
            row["app_id"] = "N/A"
            row["nome_catalogo_steam"] = "N/A (Fora da Steam)"
            row["origem_tags"] = "N/A (Não existe na Steam)"
            row["score_heroi"] = "N/A"
            row["score_bobo"] = "N/A"
            row["score_explorador"] = "N/A"
            row["score_sabio"] = "N/A"
            row["arquetipo_dominante"] = "N/A"
            row["arquetipos_empatados_topo"] = ""
            stats["nao_steam"] += 1
        else:
            raise KeyError(f"Jogo não mapeado: {pdf_title!r}")

    tmp_file = csv_path.with_suffix(".csv.tmp")
    with tmp_file.open(mode="w", encoding="utf-8", newline="") as f_out:
        writer = csv.DictWriter(f_out, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)
    tmp_file.replace(csv_path)

    xlsx_path = csv_path.with_suffix(".xlsx")
    write_xlsx_stdlib(xlsx_path, fieldnames, rows)

    return stats


CASE3_FIELDNAMES = (
    "caso",
    "teste_id",
    "arquivo_pdf",
    "persona_id",
    "persona_nome",
    "arquetipo_alvo_persona",
    "questionario",
    "posicao_ou_tipo",
    "is_bonus",
    "jogo_recomendado_pdf",
    "app_id",
    "nome_catalogo_steam",
    "origem_tags",
    "score_heroi",
    "score_bobo",
    "score_explorador",
    "score_sabio",
    "arquetipo_dominante",
    "arquetipos_empatados_topo",
)

ARCH_TO_INITIAL = {
    "HERÓI": "H",
    "BOBO": "B",
    "EXPLORADOR": "E",
    "SÁBIO": "S",
}


def build_case3_recommendations_file(
    case3_dir: Path,
    csv_out_path: Path,
    mapper: SteamTagMapper,
    by_app_id: Dict[str, dict],
) -> int:
    """Constrói casos/caso3/recomendacoes_caso3.{csv,xlsx} diretamente dos resultados determinísticos do Caso 3 (Q1 a Q4)."""
    by_pid_qid: Dict[Tuple[str, int], dict] = {}
    for qid in (1, 2, 3, 4):
        res_path = case3_dir / f"q{qid}" / "resultados.json"
        if not res_path.is_file():
            raise FileNotFoundError(f"Resultado do Caso 3 ausente: {res_path}")
        res_data = json.loads(res_path.read_text(encoding="utf-8"))
        for run in res_data.get("persona_runs", []):
            by_pid_qid[(run["persona_id"], qid)] = run

    rows: List[dict] = []
    for pid in ("P01", "P02", "P03", "P04"):
        for qid in (1, 2, 3, 4):
            run = by_pid_qid[(pid, qid)]
            target_arch = run["target_archetypes"][0]
            arch_initial = ARCH_TO_INITIAL[target_arch]
            teste_id = f"{arch_initial}_Q{qid}_C3"
            short_name = run["name"].split(" (")[0].strip()
            top3 = run["case3_execution"]["top_3_recommendations"]
            if len(top3) != 3:
                raise ValueError(f"Esperados 3 jogos no Top 3 de {teste_id}, encontrados {len(top3)}")

            for rec in top3:
                rank = int(rec["rank"])
                app_id = str(rec["app_id"]).strip()
                cat_row = by_app_id.get(app_id)
                if cat_row is None:
                    raise KeyError(f"AppID {app_id!r} ({rec['name']!r}) de {teste_id} não encontrado no catálogo")

                sh, sb, se, ss, dom, tied = compute_scores_from_tags(
                    mapper, cat_row.get("tags_list", "")
                )
                assert sh == cat_row["score_heroi"], f"Divergência HERÓI em {app_id}"
                assert sb == cat_row["score_bobo"], f"Divergência BOBO em {app_id}"
                assert se == cat_row["score_explorador"], f"Divergência EXPLORADOR em {app_id}"
                assert ss == cat_row["score_sabio"], f"Divergência SÁBIO em {app_id}"
                assert dom == cat_row["arquetipo_dominante"], f"Divergência DOM em {app_id}"
                assert tied == cat_row["arquetipos_empatados_topo"], f"Divergência EMPATE em {app_id}"
                assert dom == rec["dominant_game_archetype"], f"Divergência DOM vs resultados.json em {app_id}"

                rows.append(
                    {
                        "caso": "Caso 3",
                        "teste_id": teste_id,
                        "arquivo_pdf": f"q{qid}/resultados.json",
                        "persona_id": pid,
                        "persona_nome": short_name,
                        "arquetipo_alvo_persona": target_arch,
                        "questionario": str(qid),
                        "posicao_ou_tipo": f"Top {rank}",
                        "is_bonus": "Não",
                        "jogo_recomendado_pdf": cat_row["name"],
                        "app_id": app_id,
                        "nome_catalogo_steam": cat_row["name"],
                        "origem_tags": "catalogo_processado_tcc.csv",
                        "score_heroi": sh,
                        "score_bobo": sb,
                        "score_explorador": se,
                        "score_sabio": ss,
                        "arquetipo_dominante": dom,
                        "arquetipos_empatados_topo": tied,
                    }
                )

    csv_out_path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = list(CASE3_FIELDNAMES)
    tmp_file = csv_out_path.with_suffix(".csv.tmp")
    with tmp_file.open(mode="w", encoding="utf-8", newline="") as f_out:
        writer = csv.DictWriter(f_out, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)
    tmp_file.replace(csv_out_path)

    write_xlsx_stdlib(csv_out_path.with_suffix(".xlsx"), fieldnames, rows)

    return len(rows)


def main() -> None:
    parser = argparse.ArgumentParser(
        description=(
            "Preenche as pontuações arquetípicas base (score_heroi, score_bobo, "
            "score_explorador, score_sabio e arquetipo_dominante) nas planilhas de "
            "recomendações dos Casos 1 e 2 usando a fórmula canônica do Caso 3."
        )
    )
    parser.add_argument(
        "--mapping-csv",
        type=str,
        default="dados/steam_tags_mapeadas.xlsx",
        help="Caminho para steam_tags_mapeadas.xlsx",
    )
    parser.add_argument(
        "--catalog-csv",
        type=str,
        default="dados/catalogo_processado_tcc.csv",
        help="Caminho para catalogo_processado_tcc.csv",
    )
    parser.add_argument(
        "--targets",
        nargs="*",
        default=[
            "casos/caso1/recomendacoes_caso1.csv",
            "casos/caso2/recomendacoes_caso2.csv",
            "casos/recomendacoes_casos1_e_2.csv",
        ],
        help="Arquivos CSV de recomendações a enriquecer com as pontuações arquetípicas",
    )
    args = parser.parse_args()

    mapper = SteamTagMapper.from_csv(args.mapping_csv)
    by_name, by_app_id = load_catalog_lookup(Path(args.catalog_csv))

    for target in args.targets:
        t_path = Path(target)
        stats = enrich_recommendations_file(
            csv_path=t_path,
            mapper=mapper,
            by_name=by_name,
            by_app_id=by_app_id,
        )
        total = sum(stats.values())
        print(
            f"[OK] {t_path} (+ {t_path.with_suffix('.xlsx')}) atualizado ({total} linhas): "
            f"catálogo={stats['catalogo']}, steam_extra={stats['steam_extra']}, não_steam={stats['nao_steam']}"
        )

    c3_csv = Path("casos/caso3/recomendacoes_caso3.csv")
    c3_total = build_case3_recommendations_file(
        case3_dir=Path("casos/caso3"),
        csv_out_path=c3_csv,
        mapper=mapper,
        by_app_id=by_app_id,
    )
    print(
        f"[OK] {c3_csv} (+ {c3_csv.with_suffix('.xlsx')}) atualizado ({c3_total} linhas): "
        f"catálogo={c3_total}, steam_extra=0, não_steam=0"
    )


if __name__ == "__main__":
    main()
