from __future__ import annotations

import argparse
import csv
from pathlib import Path
from typing import Dict, List

from caso3.catalog_loader import (
    _split_pipe_tags,
    compute_intrinsic_game_archetypes,
    top_tied_archetypes,
)
from caso3.models import ArchetypeId
from caso3.steam_mapper import SteamTagMapper

PRECOMPUTED_ARCHETYPE_COLUMNS = (
    "score_heroi",
    "score_bobo",
    "score_explorador",
    "score_sabio",
    "arquetipo_dominante",
    "arquetipos_empatados_topo",
)


def precompute_catalog_archetype_columns(
    mapping_path: str | Path,
    catalog_csv_path: str | Path,
) -> Dict[str, int]:
    """
    Lê a planilha de tags mapeadas (`steam_tags_mapeadas`) e o catálogo (`catalogo_processado_tcc.csv`),
    calcula a pontuação arquetípica constante e imutável de cada jogo nos 4 arquétipos
    (`score_heroi`, `score_bobo`, `score_explorador`, `score_sabio`) e o `arquetipo_dominante`
    via fórmula canônica `3 * N_sem * (1 + N_mod) * (1 + N_ctg)`,
    (com desempate por N_sem, N_mod, N_ctg e a coluna `arquetipos_empatados_topo`),
    e grava o resultado de forma atômica no CSV.
    """
    map_file = Path(mapping_path)
    cat_file = Path(catalog_csv_path)

    mapper = SteamTagMapper.from_csv(map_file)

    with cat_file.open(mode="r", encoding="utf-8-sig", newline="") as f_in:
        reader = csv.DictReader(f_in)
        orig_fieldnames: List[str] = list(reader.fieldnames or [])
        fieldnames = [
            col for col in orig_fieldnames if col not in PRECOMPUTED_ARCHETYPE_COLUMNS
        ] + list(PRECOMPUTED_ARCHETYPE_COLUMNS)

        rows_out: List[dict] = []
        counts_by_dominant: Dict[str, int] = {
            ArchetypeId.HERO.value: 0,
            ArchetypeId.JESTER.value: 0,
            ArchetypeId.EXPLORER.value: 0,
            ArchetypeId.SAGE.value: 0,
            "N/A": 0,
        }

        for row in reader:
            raw_tags = _split_pipe_tags(row.get("tags_list"))
            mapped_tags = mapper.map_game_tags(raw_tags)
            scores, dom_arch = compute_intrinsic_game_archetypes(mapped_tags)

            dom_str = dom_arch.value if dom_arch is not None else "N/A"
            counts_by_dominant[dom_str] = counts_by_dominant.get(dom_str, 0) + 1

            row["score_heroi"] = f"{scores[ArchetypeId.HERO]:.2f}"
            row["score_bobo"] = f"{scores[ArchetypeId.JESTER]:.2f}"
            row["score_explorador"] = f"{scores[ArchetypeId.EXPLORER]:.2f}"
            row["score_sabio"] = f"{scores[ArchetypeId.SAGE]:.2f}"
            row["arquetipo_dominante"] = dom_str
            row["arquetipos_empatados_topo"] = "|".join(
                a.value for a in top_tied_archetypes(scores)
            )
            rows_out.append(row)

    tmp_file = cat_file.with_suffix(".csv.tmp")
    with tmp_file.open(mode="w", encoding="utf-8", newline="") as f_out:
        writer = csv.DictWriter(f_out, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows_out)

    tmp_file.replace(cat_file)
    return counts_by_dominant


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Pré-computa as colunas constantes de arquétipos dos jogos em catalogo_processado_tcc.csv."
    )
    parser.add_argument(
        "--mapping-csv",
        type=str,
        default="dados/steam_tags_mapeadas.xlsx",
        help="Caminho para steam_tags_mapeadas (.xlsx ou .csv)",
    )
    parser.add_argument(
        "--catalog-csv",
        type=str,
        default="dados/catalogo_processado_tcc.csv",
        help="Caminho para catalogo_processado_tcc.csv",
    )
    args = parser.parse_args()

    counts = precompute_catalog_archetype_columns(
        mapping_path=args.mapping_csv,
        catalog_csv_path=args.catalog_csv,
    )
    total = sum(counts.values())
    print(
        f"[OK] Catálogo atualizado com pontuações arquetípicas imutáveis ({total} jogos processados):"
    )
    for k, v in counts.items():
        pct = (v / total * 100.0) if total > 0 else 0.0
        print(f"  - {k:<12}: {v:>6} jogos ({pct:>5.1f}%)")


if __name__ == "__main__":
    main()
