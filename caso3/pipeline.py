from __future__ import annotations

import argparse
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional, Set

from caso3.catalog_loader import CatalogLoader, SteamGameRecord
from caso3.filter_engine import FilterConfig, FilterEngine, FilterPipelineResult
from caso3.matching_engine import (
    MatchingEngine,
    MatchingWeightsConfig,
    ScoredGameRecommendation,
)
from caso3.models import (
    QuestionResponse,
    QuestionnaireSubmission,
    UserProfileVector,
)
from caso3.profile_builder import UserProfileBuilder
from caso3.scoring_rules import ScoringRuleBook
from caso3.steam_mapper import SteamTagMapper
from caso3.submission import make_question_response, normalize_single_choice


@dataclass(frozen=True)
class RecommendationExecutionReport:
    """Objeto consolidado de execução do Caso 3 (Etapa 1 + Etapa 2)."""

    user_profile: UserProfileVector
    filter_result: FilterPipelineResult
    top_recommendations: List[ScoredGameRecommendation]


class Case3RecommendationPipeline:
    """
    Orquestrador ponta a ponta do Algoritmo Base (Caso 3 do TCC):
    Conecta `UserProfileBuilder` ao `FilterEngine` e ao `MatchingEngine`.
    """

    def __init__(
        self,
        mapper: SteamTagMapper,
        catalog: List[SteamGameRecord],
        profile_builder: Optional[UserProfileBuilder] = None,
        filter_engine: Optional[FilterEngine] = None,
        matching_engine: Optional[MatchingEngine] = None,
    ) -> None:
        self.mapper = mapper
        self.catalog = catalog
        self.profile_builder = profile_builder or UserProfileBuilder()
        self.filter_engine = filter_engine or FilterEngine()
        self.matching_engine = matching_engine or MatchingEngine()

    @classmethod
    def from_csv_files(
        cls,
        mapping_csv_path: str | Path,
        catalog_csv_path: str | Path,
        rule_book: Optional[ScoringRuleBook] = None,
        filter_config: Optional[FilterConfig] = None,
        matching_config: Optional[MatchingWeightsConfig] = None,
    ) -> "Case3RecommendationPipeline":
        mapper = SteamTagMapper.from_csv(mapping_csv_path)
        loader = CatalogLoader(mapper=mapper, require_at_least_one_mapped_tag=True)
        catalog = loader.load_from_csv(catalog_csv_path)

        return cls(
            mapper=mapper,
            catalog=catalog,
            profile_builder=UserProfileBuilder(rule_book=rule_book),
            filter_engine=FilterEngine(config=filter_config),
            matching_engine=MatchingEngine(config=matching_config),
        )

    def recommend_from_submission(
        self,
        submission: QuestionnaireSubmission,
        top_k: int = 3,
    ) -> RecommendationExecutionReport:
        user_profile = self.profile_builder.build_profile(submission)
        return self.recommend_from_profile(user_profile, top_k=top_k)

    def recommend_from_profile(
        self,
        user_profile: UserProfileVector,
        top_k: int = 3,
    ) -> RecommendationExecutionReport:
        filter_result = self.filter_engine.filter_catalog(
            self.catalog, user_profile
        )
        top_recommendations = self.matching_engine.rank_candidates(
            candidate_games=filter_result.eligible_games,
            profile=user_profile,
            filter_evaluations=filter_result.evaluations_by_app_id,
            top_k=top_k,
        )
        return RecommendationExecutionReport(
            user_profile=user_profile,
            filter_result=filter_result,
            top_recommendations=top_recommendations,
        )


def format_tcc_audit_report(report: RecommendationExecutionReport) -> str:
    """
    Gera um relatório textual detalhado e 100% auditável da execução do Caso 3,
    ideal para anexar aos experimentos e tabelas comparativas do TCC.
    """
    profile = report.user_profile
    f_res = report.filter_result
    lines: List[str] = []

    lines.append("=" * 88)
    lines.append(
        "RELATÓRIO DE AUDITORIA DETERMINÍSTICA - CASO 3 (ALGORITMO BASE TCC)"
    )
    lines.append("=" * 88)

    # 1. Resumo do Perfil do Usuário (Etapa 1)
    lines.append("\n[1] PERFIL EXTRAÍDO DO QUESTIONÁRIO (ETAPA 1)")
    lines.append(
        f"  - CTG-TAGS Ativadas ({len(profile.activated_ctg_tags)}): "
        + ", ".join(
            f"{k} (peso máx.={v:.2f})"
            for k, v in sorted(
                profile.ctg_max_positional_weights.items(), key=lambda x: -x[1]
            )
        )
    )
    lines.append(
        f"  - MOD-TAGS Ativadas ({len(profile.activated_mod_tags)}): "
        + ", ".join(
            f"{k} (peso máx.={v:.2f})"
            for k, v in sorted(
                profile.mod_max_positional_weights.items(), key=lambda x: -x[1]
            )
        )
    )

    top_sem = sorted(
        profile.semantic_final_scores.items(), key=lambda x: -x[1]
    )
    lines.append("  - SEMANTIC-TAGS (Pontuação Líquida Final - Top 10):")
    for tag, val in top_sem[:10]:
        pos_val = profile.semantic_positive_scores.get(tag, 0.0)
        disc_val = profile.semantic_fourth_pos_discounts.get(tag, 0.0)
        occ = profile.semantic_occurrence_counts.get(tag, 0)
        lines.append(
            f"      * {tag:<18} = {val:>6.3f}  "
            f"(Positivo={pos_val:.3f}, Desconto 4ªPos=-{disc_val:.3f}, Ocorrências={occ})"
        )

    lines.append("  - Multiplicadores e Pontuações por Arquétipo:")
    for arch_id, arch_eval in profile.archetype_evaluations.items():
        mods_str = (
            ", ".join(sorted(arch_eval.triggered_reference_mod_tags)) or "Nenhuma"
        )
        lines.append(
            f"      * {arch_id.value:<10} ({arch_eval.temperament.value:<12}): "
            f"Mult. MOD = x{arch_eval.multiplier:.2f} | Mult. CTG = x{arch_eval.ctg_multiplier:.2f} "
            f"| Score Arquetípico = {arch_eval.total_archetype_score:>7.2f} "
            f"| MODs = [{mods_str}]"
        )

    for opt_id, cause_q in sorted(profile.contradiction_annulments.items()):
        lines.append(
            f"  - {opt_id} anulada automaticamente (contradiz a escolha da questão {cause_q}); "
            "não pontua nem ocupa posição; na escolha única, a questão fica sem efeito"
        )
    lines.append(
        f"  - Filtros Positivos Ativos : {sorted(profile.positive_filter_tags) or 'Nenhum'}"
    )
    lines.append(
        f"  - Exclusões Estritas Ativas: {sorted(profile.exclude_tags) or 'Nenhuma'}"
    )
    lines.append(
        f"  - Flags Operacionais       : {sorted(profile.operational_flags) or 'Nenhuma'}"
    )

    # 2. Funil de Elegibilidade (Etapa 2 - FilterEngine)
    lines.append("\n[2] FUNIL DE ELEGIBILIDADE DO CATÁLOGO (FILTER ENGINE)")
    lines.append(f"  - Total de jogos carregados no catálogo : {f_res.total_catalog_games}")
    lines.append(
        "  - Após restrições invioláveis (EXCLUDE-*, piso de reviews, só grátis): "
        f"{f_res.survived_hard_exclusions_count}"
    )
    # Cada jogo pode cair em mais de uma restrição, então os cortes se sobrepõem.
    triggered = [e.triggered_exclusions for e in f_res.evaluations_by_app_id.values()]
    lines.append(
        f"      (cortados por EXCLUDE-*: {sum(any(t.startswith('EXCLUDE-') for t in ts) for ts in triggered)}"
        f" | pelo piso de reviews: {sum(any(t.startswith('MIN-TOTAL-REVIEWS') for t in ts) for ts in triggered)}"
        f" | por só grátis: {sum('FREE-TO-PLAY-ONLY' in ts for ts in triggered)})"
    )
    lines.append(
        f"  - Candidatos elegíveis para pontuação   : {f_res.survived_positive_filters_count}"
    )
    lines.append(f"  - Nota de Filtragem                     : {f_res.relaxation_note}")

    # 3. Top 3 Recomendações Finais (Etapa 2 - MatchingEngine)
    lines.append(f"\n[3] TOP {len(report.top_recommendations)} RECOMENDAÇÕES FINAIS (ORDEM DECRESCENTE DE COMPATIBILIDADE)")
    if not report.top_recommendations:
        lines.append("  [!] Nenhum jogo elegível encontrado para os critérios informados.")
    else:
        for rec in report.top_recommendations:
            g = rec.game
            lines.append("-" * 88)
            lines.append(
                f"  #{rec.rank} | {g.name} (AppID: {g.app_id}) "
                f"| SCORE TOTAL = {rec.total_score:.3f}"
            )
            lines.append(
                f"     Metadados Steam : Grátis={'Sim' if g.is_free else 'Não'} | "
                f"Reviews='{g.review_score_description}' "
                f"({g.pos_ratio_normalized * 100:.1f}% de {g.total} avaliações)"
            )
            parts = [
                f"Semântico Base (auditoria, fora do score)={rec.base_semantic_score:.3f}",
                f"Alinhamento Arquetípico={rec.archetype_alignment_score:.3f}",
            ]
            # Parcelas aditivas desligadas em weights_config (0): só aparecem se alguém religar.
            for label, val in (("CTG", rec.ctg_match_score), ("MOD", rec.mod_match_score),
                               ("Bônus Filtros", rec.positive_filter_bonus_score)):
                if val:
                    parts.append(f"{label}={val:.3f}")
            lines.append(f"     Decomposição    : {' | '.join(parts)}")
            dom_arch_label = (
                rec.dominant_game_archetype.value
                if rec.dominant_game_archetype
                else "N/A"
            )
            arch_brk_str = ", ".join(
                f"{k.value}={v:.2f}"
                for k, v in rec.game_base_archetype_breakdown.items()
            )
            lines.append(
                f"     Arquétipo Jogo  : Dominante={dom_arch_label} ({arch_brk_str}) | C_prox={rec.archetype_proximity_constant:.4f}"
            )

            # Evidência da Regra Binária + Proveniência das Tags Originais da Steam
            ctg_details = [
                f"{tag} (peso_max={profile.ctg_max_positional_weights.get(tag, 1.0):.2f} via {list(g.mapped_tags.tag_provenance.get(f'CTG:{tag}', ()))})"
                for tag in rec.matched_ctg_contributions
            ]
            lines.append(
                f"     CTG-TAGS (Bin.) : {', '.join(ctg_details) if ctg_details else 'Nenhuma'}"
            )

            mod_details = list(rec.matched_mod_contributions.keys())
            lines.append(
                f"     MOD-TAGS (Bin.) : {', '.join(mod_details) if mod_details else 'Nenhuma'}"
            )

            sem_sorted = sorted(
                rec.matched_semantic_contributions.items(),
                key=lambda item: -item[1],
            )
            sem_details = [f"{tag} (+{pts:.2f})" for tag, pts in sem_sorted[:8]]
            lines.append(
                f"     SEMANTIC (Bin.) : {', '.join(sem_details) if sem_details else 'Nenhuma'}"
            )
            lines.append(
                f"     Filtros Atend.  : {list(rec.matched_positive_filters) or 'Nenhum'}"
            )

    lines.append("=" * 88)
    return "\n".join(lines)


def _make_question_response(
    question_id: int,
    ordered_option_numbers: List[int],
    annulled_option_numbers: Optional[Set[int]] = None,
) -> QuestionResponse:
    return make_question_response(question_id, *normalize_single_choice(
        question_id, ordered_option_numbers, set(annulled_option_numbers or ())
    ))


def _build_demo_submission() -> QuestionnaireSubmission:
    """
    Cria uma submissão de exemplo das 12 questões (8 questões ordenadas com até 2
    alternativas anuladas por questão + 4 questões de escolha única Q6, Q8, Q10 e Q11
    onde apenas 1 alternativa é escolhida e as outras 3 são anuladas).
    """
    return QuestionnaireSubmission(
        responses=(
            _make_question_response(1, [3, 2, 1, 4]),
            _make_question_response(2, [2, 1, 4, 3]),
            _make_question_response(3, [3, 2, 4, 1]),
            _make_question_response(4, [2, 3, 4, 1], annulled_option_numbers={1}),
            _make_question_response(5, [1, 3, 2, 4]),
            _make_question_response(6, [3, 4, 2, 1], annulled_option_numbers={1, 2, 4}),
            _make_question_response(7, [3, 2, 1, 4]),
            _make_question_response(8, [3, 2, 4, 1], annulled_option_numbers={1, 2, 4}),
            _make_question_response(9, [2, 1, 3, 4]),
            _make_question_response(10, [3, 1, 2, 4], annulled_option_numbers={1, 2, 4}),
            _make_question_response(11, [1, 3, 2, 4], annulled_option_numbers={2, 3, 4}),
            _make_question_response(12, [2, 3, 1, 4]),
        )
    )


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Executa o Algoritmo Base Determinístico (Caso 3 do TCC)."
    )
    parser.add_argument(
        "--mapping-csv",
        type=str,
        default="dados/steam_tags_mapeadas.xlsx",
        help="Caminho para a planilha/CSV steam_tags_mapeadas",
    )
    parser.add_argument(
        "--catalog-csv",
        type=str,
        default="dados/catalogo_processado_tcc.csv",
        help="Caminho para catalogo_processado_tcc.csv",
    )
    parser.add_argument(
        "--top-k",
        type=int,
        default=3,
        help="Quantidade de recomendações finais (padrão = 3)",
    )
    args = parser.parse_args()

    pipeline = Case3RecommendationPipeline.from_csv_files(
        mapping_csv_path=args.mapping_csv,
        catalog_csv_path=args.catalog_csv,
    )
    submission = _build_demo_submission()
    report = pipeline.recommend_from_submission(submission, top_k=args.top_k)
    print(format_tcc_audit_report(report))


if __name__ == "__main__":
    main()