"""Caso 3 sobre as personas sintéticas: lê as fichas e as respostas congeladas em
dados/personas/, executa o Algoritmo Base e grava casos/caso3/q<N>/resultados.json.

As fichas e as respostas não são geradas aqui: elas vieram das simulações stateless
descritas no README e ficam congeladas, com o SHA-256 de cada arquivo no manifesto.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from caso3.submission import parse_replay_submission
from caso3.pipeline import Case3RecommendationPipeline, RecommendationExecutionReport
from caso3.questionnaire_data import DEFAULT_QUESTIONNAIRE_ID, get_questionnaire

DEFAULT_PERSONAS_DIR = Path("dados/personas")
CASE3_RESULTS_DIR = Path("casos/caso3")
ANSWER_FIELDS = ("questionnaire_responses", "replay_string")


def case3_results_path(questionnaire_id: int) -> Path:
    return CASE3_RESULTS_DIR / f"q{questionnaire_id}" / "resultados.json"


def answers_rel_path(persona_id: str, questionnaire_id: int) -> str:
    return f"respostas/caso3_q{questionnaire_id}/{persona_id}.json"


def canonical_sha256(obj: Any) -> str:
    """SHA-256 do JSON canônico (chaves ordenadas, separadores padrão), a receita do manifesto.json."""
    raw = json.dumps(obj, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _read_optional(path: Path) -> Optional[Dict[str, Any]]:
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else None


def load_ficha(personas_dir: Path, persona_id: str) -> Optional[Dict[str, Any]]:
    return _read_optional(personas_dir / f"{persona_id}.json")


def load_answers(
    personas_dir: Path, persona_id: str, questionnaire_id: int
) -> Optional[Dict[str, Any]]:
    return _read_optional(personas_dir / answers_rel_path(persona_id, questionnaire_id))


def merge_persona(ficha: Dict[str, Any], answers: Dict[str, Any]) -> Dict[str, Any]:
    """Ficha + respostas de um questionário, no formato que o resto do código já usa."""
    if answers["ficha_sha256"] != canonical_sha256(ficha):
        raise ValueError(
            f"As respostas de {ficha['persona_id']} ({answers['questionnaire']}) "
            "foram geradas a partir de outra versão da ficha."
        )
    return {
        **ficha,
        **{k: answers[k] for k in ANSWER_FIELDS},
        "answers_sha256": canonical_sha256(answers),
    }

def _serialize_report(
    report: RecommendationExecutionReport,
    target_archetypes: List[str],
) -> Dict[str, Any]:
    profile = report.user_profile
    f_res = report.filter_result

    arch_scores = {
        arch_id.value: round(arch_eval.total_archetype_score, 2)
        for arch_id, arch_eval in profile.archetype_evaluations.items()
    }
    arch_multipliers = {
        arch_id.value: round(arch_eval.multiplier, 2)
        for arch_id, arch_eval in profile.archetype_evaluations.items()
    }
    arch_ctg_multipliers = {
        arch_id.value: round(arch_eval.ctg_multiplier, 2)
        for arch_id, arch_eval in profile.archetype_evaluations.items()
    }
    sorted_archs = sorted(arch_scores.items(), key=lambda kv: -kv[1])
    top1_calc_arch = sorted_archs[0][0] if sorted_archs else "N/A"
    top2_calc_archs = [kv[0] for kv in sorted_archs[:2]]

    # Verifica se o(s) arquétipo(s) alvo da persona aparecem no topo do perfil calculado
    if len(target_archetypes) == 1:
        archetype_match_exact = top1_calc_arch == target_archetypes[0]
        archetype_match_top2 = target_archetypes[0] in top2_calc_archs
    else:
        archetype_match_exact = set(target_archetypes) == set(top2_calc_archs)
        archetype_match_top2 = any(t in top2_calc_archs for t in target_archetypes)

    recommendations_list: List[Dict[str, Any]] = []
    for rec in report.top_recommendations:
        g = rec.game
        recommendations_list.append(
            {
                "rank": rec.rank,
                "app_id": g.app_id,
                "name": g.name,
                "release_date": g.release_date,
                "is_free": g.is_free,
                "review_score_description": g.review_score_description,
                "pos_ratio_pct": round(g.pos_ratio_normalized * 100.0, 1),
                "total_reviews": g.total,
                "raw_steam_tags": list(g.raw_tags_list[:12]),
                "dominant_game_archetype": (
                    rec.dominant_game_archetype.value
                    if rec.dominant_game_archetype
                    else "N/A"
                ),
                "intrinsic_game_archetypes": {
                    k.value: round(v, 2)
                    for k, v in g.intrinsic_archetype_scores.items()
                },
                "c_prox": round(rec.archetype_proximity_constant, 4),
                "total_score": round(rec.total_score, 3),
                "score_breakdown": {
                    "base_semantic": round(rec.base_semantic_score, 3),
                    "archetype_alignment": round(
                        rec.archetype_alignment_score, 3
                    ),
                    "ctg_match": round(rec.ctg_match_score, 3),
                    "mod_match": round(rec.mod_match_score, 3),
                    "positive_filter_bonus": round(
                        rec.positive_filter_bonus_score, 3
                    ),
                },
                "matched_ctg_tags": sorted(rec.matched_ctg_contributions.keys()),
                "matched_mod_tags": sorted(rec.matched_mod_contributions.keys()),
                "matched_positive_filters": sorted(rec.matched_positive_filters),
            }
        )

    return {
        "calculated_profile": {
            "archetype_scores": arch_scores,
            "archetype_multipliers": arch_multipliers,
            "archetype_ctg_multipliers": arch_ctg_multipliers,
            "dominant_archetype_top1": top1_calc_arch,
            "dominant_archetypes_top2": top2_calc_archs,
            "archetype_match_exact": archetype_match_exact,
            "archetype_match_top2": archetype_match_top2,
            "contradiction_annulments": dict(profile.contradiction_annulments),
            "activated_ctg_tags": {
                k: round(v, 2)
                for k, v in sorted(
                    profile.ctg_tag_weights.items(), key=lambda x: -x[1]
                )
            },
            "activated_mod_tags": {
                k: round(v, 2)
                for k, v in sorted(
                    profile.mod_tag_weights.items(), key=lambda x: -x[1]
                )
            },
            "top_semantic_tags": {
                k: round(v, 3)
                for k, v in sorted(
                    profile.semantic_final_scores.items(), key=lambda x: -x[1]
                )[:10]
            },
            "positive_filter_tags": sorted(profile.positive_filter_tags),
            "exclude_tags": sorted(profile.exclude_tags),
            "operational_flags": sorted(profile.operational_flags),
        },
        "filter_funnel": {
            "total_catalog_games": f_res.total_catalog_games,
            "survived_hard_exclusions": f_res.survived_hard_exclusions_count,
            "survived_positive_filters": f_res.survived_positive_filters_count,
            "relaxation_note": f_res.relaxation_note,
        },
        "top_10_candidates": recommendations_list,
        "top_3_recommendations": recommendations_list[:3],
    }


def _count_total_annulled_in_normal_questions(
    questionnaire_responses: Dict[str, Any],
    questionnaire_id: int = DEFAULT_QUESTIONNAIRE_ID,
) -> int:
    single_ids = get_questionnaire(questionnaire_id).single_choice_question_ids
    total = 0
    for q_id in range(1, 13):
        if q_id in single_ids:
            continue
        q_obj = questionnaire_responses.get(str(q_id)) or {}
        total += len(q_obj.get("annulled") or [])
    return total



def main() -> None:
    parser = argparse.ArgumentParser(
        description=(
            "Executa o Caso 3 sobre as respostas congeladas das 4 personas sintéticas "
            "(dados/personas/) a um questionário e grava casos/caso3/q<N>/resultados.json."
        )
    )
    parser.add_argument(
        "--personas-dir",
        type=str,
        default=str(DEFAULT_PERSONAS_DIR),
        help="Pasta do dataset congelado: fichas (PNN.json), respostas/ e manifesto.json.",
    )
    parser.add_argument(
        "--questionario",
        type=int,
        default=DEFAULT_QUESTIONNAIRE_ID,
        help="Questionário do Caso 3 respondido pelas personas (1 a 4; padrão: 1).",
    )
    parser.add_argument(
        "--results-file",
        type=str,
        default=None,
        help="JSON de saída (padrão: casos/caso3/q<N>/resultados.json).",
    )
    parser.add_argument(
        "--mapping-csv",
        type=str,
        default="dados/steam_tags_mapeadas.xlsx",
        help="Caminho da planilha de tags mapeadas.",
    )
    parser.add_argument(
        "--catalog-csv",
        type=str,
        default="dados/catalogo_processado_tcc.csv",
        help="Caminho do catálogo processado da Steam.",
    )
    args = parser.parse_args()

    personas_dir = Path(args.personas_dir)
    qid = args.questionario
    get_questionnaire(qid)  # falha cedo se o número não existir
    results_path = Path(args.results_file) if args.results_file else case3_results_path(qid)
    results_path.parent.mkdir(parents=True, exist_ok=True)

    all_personas: List[Dict[str, Any]] = []
    for ficha_path in sorted(personas_dir.glob("P*.json")):
        pid = ficha_path.stem
        answers = load_answers(personas_dir, pid, qid)
        if answers is None:
            raise FileNotFoundError(f"Sem respostas de {pid} ao questionário {qid} em '{personas_dir}'.")
        all_personas.append(merge_persona(load_ficha(personas_dir, pid), answers))

    print("Carregando Case3RecommendationPipeline e catálogo da Steam...")
    pipeline = Case3RecommendationPipeline.from_csv_files(
        mapping_csv_path=args.mapping_csv,
        catalog_csv_path=args.catalog_csv,
    )

    persona_runs: List[Dict[str, Any]] = []
    for persona in all_personas:
        submission = parse_replay_submission(persona["replay_string"], qid)
        report = pipeline.recommend_from_submission(submission, top_k=10)
        persona_runs.append(
            {
                "persona_id": persona["persona_id"],
                "name": persona["ficha"]["name"],
                "group": persona["group"],
                "group_label": persona["group_label"],
                "target_archetypes": persona["target_archetypes"],
                "replay_string": persona["replay_string"],
                "answers_sha256": persona["answers_sha256"],
                "normal_questions_annulled_count": _count_total_annulled_in_normal_questions(
                    persona["questionnaire_responses"], qid
                ),
                "case3_execution": _serialize_report(
                    report=report,
                    target_archetypes=persona["target_archetypes"],
                ),
            }
        )

    consolidated_output = {
        "experiment": "TCC_Caso3_Personas_Sinteticas",
        "questionnaire": f"caso3_q{qid}",
        "updated_at_utc": datetime.now(timezone.utc).isoformat(),
        "total_personas": len(persona_runs),
        "persona_runs": persona_runs,
    }
    results_path.write_text(
        json.dumps(consolidated_output, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(f"[CONCLUÍDO] Resultados do Caso 3 salvos em '{results_path}'.")
    print(f"Para gerar o relatório, as tabelas LaTeX, o CSV e os gráficos: python3 -m experimentos.export_results --questionario {qid}")


if __name__ == "__main__":
    main()
