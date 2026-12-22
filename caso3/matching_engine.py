from __future__ import annotations

from dataclasses import dataclass, field, replace
import math
from typing import Dict, Iterable, List, Optional, Tuple

from caso3.catalog_loader import SteamGameRecord
from caso3.filter_engine import GameFilterEvaluation
from caso3.models import ArchetypeId, UserProfileVector
from caso3.questionnaire_data import ARCHETYPE_MATRIX
from caso3.weights_config import (
    ADDITIVE_CTG_BASE_POINTS,
    ADDITIVE_MOD_BASE_POINTS,
    APPLY_ARCHETYPE_CTG_MULTIPLIER,
    ARCHETYPE_PROXIMITY_EXPONENT,
    CTG_MULTIPLIER_BASE,
    CTG_MULTIPLIER_STEP_PER_TAG,
    DIVERSIFY_SECONDARY_TAGS_BOOST,
    DIVERSIFY_TOP_TAGS_DAMPING,
    MATCHING_ARCHETYPE_WEIGHT,
    POSITIVE_FILTER_BONUS_POINTS,
    PRESERVE_PREFERENCES_TOP_TAGS_BOOST,
    TAG_SPONGE_DAMPING_EXPONENT,
    TAG_SPONGE_PIVOT_COUNT,
    TOP_DOMINANT_SEMANTIC_TAGS_COUNT,
    USE_POSITIONAL_WEIGHT_IN_MULTIPLIERS,
)


@dataclass(frozen=True)
class MatchingWeightsConfig:
    """
    Pesos e parâmetros isolados (importados de `weights_config.py`) para facilitar
    experimentação e análise matemática de sensibilidade no TCC.
    """

    # Peso do alinhamento arquetípico no score final (Equação 8 do TCC)
    archetype_semantic_weight: float = MATCHING_ARCHETYPE_WEIGHT

    # Regra do Multiplicador 1 + N para CTG-TAGS (Categorias):
    # 0 tags = 1.0 (base), cada tag distinta soma `step_per_tag`
    apply_archetype_ctg_multiplier: bool = APPLY_ARCHETYPE_CTG_MULTIPLIER
    ctg_multiplier_base: float = CTG_MULTIPLIER_BASE
    ctg_multiplier_step_per_tag: float = CTG_MULTIPLIER_STEP_PER_TAG
    use_positional_weight_in_multipliers: bool = USE_POSITIONAL_WEIGHT_IN_MULTIPLIERS

    # Expoente da Constante de Proximidade Arquetípica (C_prox, Equação 6)
    archetype_proximity_exponent: float = ARCHETYPE_PROXIMITY_EXPONENT

    # Amortecimento de "Jogos Esponja de Tags"
    tag_sponge_pivot_count: int = TAG_SPONGE_PIVOT_COUNT
    tag_sponge_damping_exponent: float = TAG_SPONGE_DAMPING_EXPONENT

    # Pontuação aditiva opcional por correspondência binária de CTG-TAG e MOD-TAG
    # (0.0 por padrão, pois CTG-TAGS e MOD-TAGS atuam como multiplicadores 1 + N)
    ctg_base_points: float = ADDITIVE_CTG_BASE_POINTS
    use_positional_ctg_weights: bool = True

    mod_base_points: float = ADDITIVE_MOD_BASE_POINTS
    use_positional_mod_weights: bool = True

    # Bônus por filtro positivo atendido (LOW-DIFFICULTY, SHORT-PLAYTIME, etc.)
    positive_filter_bonus_points: float = POSITIVE_FILTER_BONUS_POINTS

    # Ajuste do semântico base por preservação ou diversificação (só para auditoria, fora do score)
    preserve_preferences_top_tags_boost: float = PRESERVE_PREFERENCES_TOP_TAGS_BOOST
    diversify_top_tags_damping: float = DIVERSIFY_TOP_TAGS_DAMPING
    diversify_secondary_tags_boost: float = DIVERSIFY_SECONDARY_TAGS_BOOST
    top_dominant_semantic_tags_count: int = TOP_DOMINANT_SEMANTIC_TAGS_COUNT


@dataclass(frozen=True)
class ArchetypeAlignment:
    """Alinhamento arquetípico de um jogo e o que entrou nele."""

    score: float
    proximity_constant: float  # C_prox
    game_archetype_scores: Dict[ArchetypeId, float]  # pontuação arquetípica do jogo (CSV)


# Reforça as tags dominantes (preservação) ou as secundárias (diversificação) no semântico base,
# que fica só para auditoria, fora do score.
def _adjust_semantic_vector(
    profile: UserProfileVector,
    config: MatchingWeightsConfig,
) -> Dict[str, float]:
    base_scores = dict(profile.semantic_final_scores)
    if not base_scores:
        return base_scores

    flags = {f.upper() for f in profile.operational_flags}
    preserve = "PRESERVE-PREVIOUS-PREFERENCES" in flags
    diversify = "DIVERSIFY-RECOMMENDATIONS" in flags

    sorted_tags = sorted(
        base_scores.items(), key=lambda item: item[1], reverse=True
    )
    top_k_tags = {
        tag for tag, _ in sorted_tags[: config.top_dominant_semantic_tags_count]
    }

    if diversify and not preserve:
        adjusted = {}
        for tag, score in base_scores.items():
            if tag in top_k_tags and score > 0:
                adjusted[tag] = score * config.diversify_top_tags_damping
            elif score > 0:
                adjusted[tag] = score * config.diversify_secondary_tags_boost
            else:
                adjusted[tag] = score
        return adjusted

    if preserve and not diversify:
        return {
            tag: (
                score * config.preserve_preferences_top_tags_boost
                if tag in top_k_tags and score > 0
                else score
            )
            for tag, score in base_scores.items()
        }

    return base_scores


# Soma uma única vez (presença binária) o valor semântico líquido de cada
# SEMANTIC-TAG presente no jogo (`game.mapped_tags.semantic_tags`).
def _semantic_contributions(
    game: SteamGameRecord,
    effective_semantic_scores: Dict[str, float],
) -> Tuple[float, Dict[str, float]]:
    contributions: Dict[str, float] = {}
    for sem_tag in sorted(game.mapped_tags.semantic_tags):
        if sem_tag in effective_semantic_scores:
            val = effective_semantic_scores[sem_tag]
            if val != 0.0:
                contributions[sem_tag] = val

    total_sem_score = sum(contributions.values())
    return total_sem_score, contributions


def _proximity_constant(
    profile: UserProfileVector,
    game_base_scores: Dict[ArchetypeId, float],
    exponent: float = 1.0,
) -> float:
    """
    Calcula a Constante de Proximidade Simultânea nos 4 Arquétipos (C_prox in [0.0, 1.0])
    via Similaridade de Cosseno entre o vetor arquetípico do jogador (S_H, S_B, S_E, S_S)
    e o vetor arquetípico constante/imutável do jogo (B_H, B_B, B_E, B_S).
    """
    ordered_archs = (
        ArchetypeId.HERO,
        ArchetypeId.JESTER,
        ArchetypeId.EXPLORER,
        ArchetypeId.SAGE,
    )
    u_vec = [
        max(
            0.0,
            profile.archetype_evaluations[a].total_archetype_score
            if a in profile.archetype_evaluations
            else 0.0,
        )
        for a in ordered_archs
    ]
    g_vec = [max(0.0, game_base_scores.get(a, 0.0)) for a in ordered_archs]

    dot_product = sum(u * g for u, g in zip(u_vec, g_vec))
    norm_u = math.sqrt(sum(u * u for u in u_vec))
    norm_g = math.sqrt(sum(g * g for g in g_vec))

    if norm_u <= 0.0 or norm_g <= 0.0:
        return 0.0

    cos_sim = max(0.0, min(1.0, dot_product / (norm_u * norm_g)))
    return float(cos_sim ** exponent) if exponent > 0.0 else float(cos_sim)


# Score(J), a Equação 8 do TCC. O multiplicador M_a já vem aplicado em `weighted_semantic_scores`;
# aqui entram o amortecimento D(J), o multiplicador G_a(J) e o C_prox(J).
def _archetype_alignment(
    game: SteamGameRecord,
    profile: UserProfileVector,
    config: MatchingWeightsConfig,
) -> ArchetypeAlignment:
    user_alignment_by_arch: Dict[ArchetypeId, float] = {}
    active_user_ctgs = {t.upper() for t in profile.activated_ctg_tags}

    # Amortecimento de "Jogos Esponja de Tags" (jogos que marcam dezenas de tags simultâneas)
    n_game_sem_tags = len(game.mapped_tags.semantic_tags)
    if (
        config.tag_sponge_damping_exponent > 0.0
        and n_game_sem_tags > config.tag_sponge_pivot_count
    ):
        sponge_damping = (
            config.tag_sponge_pivot_count / float(n_game_sem_tags)
        ) ** config.tag_sponge_damping_exponent
    else:
        sponge_damping = 1.0

    # Pontuação arquetípica constante e imutável do jogo (pré-computada no catálogo)
    immutable_game_scores = dict(game.intrinsic_archetype_scores)

    proximity_constant = _proximity_constant(
        profile=profile,
        game_base_scores=immutable_game_scores,
        exponent=config.archetype_proximity_exponent,
    )

    for arch_id, arch_eval in profile.archetype_evaluations.items():
        # Soma binária das SEMANTIC-TAGS daquele arquétipo presentes no jogo
        matched_weighted_sem = 0.0
        for sem_tag in game.mapped_tags.semantic_tags:
            if sem_tag in arch_eval.weighted_semantic_scores:
                matched_weighted_sem += arch_eval.weighted_semantic_scores[sem_tag]

        arch_score = (
            matched_weighted_sem
            * config.archetype_semantic_weight
            * sponge_damping
        )

        if config.apply_archetype_ctg_multiplier and arch_score > 0:
            # CTG-TAGS do arquétipo (Quadro 1 do TCC)
            ref_ctgs = ARCHETYPE_MATRIX[arch_id].ctg_tags
            matched_arch_ctgs = [
                ctg
                for ctg in ref_ctgs
                if game.mapped_tags.has_ctg(ctg) and ctg in active_user_ctgs
            ]
            if (
                config.use_positional_weight_in_multipliers
                and profile.ctg_max_positional_weights
            ):
                ctg_weighted_n = sum(
                    profile.ctg_max_positional_weights.get(ctg, 1.0)
                    for ctg in matched_arch_ctgs
                )
            else:
                ctg_weighted_n = float(len(matched_arch_ctgs))

            ctg_multiplier = (
                config.ctg_multiplier_base
                + config.ctg_multiplier_step_per_tag * ctg_weighted_n
            )
            arch_score *= ctg_multiplier

        arch_score *= proximity_constant
        user_alignment_by_arch[arch_id] = arch_score

    return ArchetypeAlignment(
        score=sum(user_alignment_by_arch.values()),
        proximity_constant=proximity_constant,
        game_archetype_scores=immutable_game_scores,
    )


# CTG-TAGs em comum entre jogador e jogo, para o relatório e o desempate. Só somam pontos se
# `ctg_base_points > 0`: o efeito delas no score já está em G_a(J) (Equação 8).
def _ctg_contributions(
    game: SteamGameRecord,
    profile: UserProfileVector,
    config: MatchingWeightsConfig,
) -> Tuple[float, Dict[str, float]]:
    contributions: Dict[str, float] = {}
    matched_ctgs = game.mapped_tags.ctg_tags.intersection(
        {t.upper() for t in profile.activated_ctg_tags}
    )

    for ctg in sorted(matched_ctgs):
        if config.ctg_base_points > 0.0:
            weight = (
                profile.ctg_tag_weights.get(ctg, 1.0)
                if config.use_positional_ctg_weights
                else 1.0
            )
            contributions[ctg] = config.ctg_base_points * weight
        else:
            # Registra a presença binária (1.0 por CTG distinta) para rastreabilidade no relatório
            contributions[ctg] = config.ctg_multiplier_step_per_tag

    additive_score = (
        sum(contributions.values()) if config.ctg_base_points > 0.0 else 0.0
    )
    return additive_score, contributions


# MOD-TAGs em comum entre jogador e jogo, para auditoria. Só somam pontos se `mod_base_points > 0`:
# o efeito delas já está no multiplicador M_a (Equação 2).
def _mod_contributions(
    game: SteamGameRecord,
    profile: UserProfileVector,
    config: MatchingWeightsConfig,
) -> Tuple[float, Dict[str, float]]:
    contributions: Dict[str, float] = {}
    matched_mods = game.mapped_tags.mod_tags.intersection(
        {t.upper() for t in profile.activated_mod_tags}
    )

    for mod in sorted(matched_mods):
        if config.mod_base_points > 0.0:
            weight = (
                profile.mod_tag_weights.get(mod, 1.0)
                if config.use_positional_mod_weights
                else 1.0
            )
            contributions[mod] = config.mod_base_points * weight
        else:
            contributions[mod] = 1.0

    additive_score = (
        sum(contributions.values()) if config.mod_base_points > 0.0 else 0.0
    )
    return additive_score, contributions


@dataclass(frozen=True)
class ScoredGameRecommendation:
    """
    Resultado completo, determinístico e auditável da avaliação de um jogo candidato.
    """

    rank: int
    game: SteamGameRecord
    total_score: float
    base_semantic_score: float
    archetype_alignment_score: float
    ctg_match_score: float
    mod_match_score: float
    positive_filter_bonus_score: float
    dominant_game_archetype: Optional[ArchetypeId]
    matched_ctg_contributions: Dict[str, float]
    matched_mod_contributions: Dict[str, float]
    matched_semantic_contributions: Dict[str, float]
    matched_positive_filters: Tuple[str, ...]
    archetype_proximity_constant: float = 1.0
    game_base_archetype_breakdown: Dict[ArchetypeId, float] = field(
        default_factory=dict
    )


class MatchingEngine:
    """
    Motor de compatibilidade entre `UserProfileVector` e os jogos candidatos filtrados.
    """

    def __init__(self, config: MatchingWeightsConfig | None = None) -> None:
        self.config = config or MatchingWeightsConfig()

    def rank_candidates(
        self,
        candidate_games: Iterable[SteamGameRecord],
        profile: UserProfileVector,
        filter_evaluations: Optional[Dict[int, GameFilterEvaluation]] = None,
        top_k: int = 3,
    ) -> List[ScoredGameRecommendation]:
        """
        Pontua todos os jogos candidatos elegíveis e retorna o Top-K (padrão: Top 3)
        ordenado de forma estritamente determinística.
        """
        effective_sem_scores = _adjust_semantic_vector(profile, self.config)

        unranked_results: List[ScoredGameRecommendation] = []

        for game in candidate_games:
            sem_score, sem_contrib = _semantic_contributions(game, effective_sem_scores)
            alignment = _archetype_alignment(game, profile, self.config)
            arch_score = alignment.score
            ctg_score, ctg_contrib = _ctg_contributions(game, profile, self.config)
            mod_score, mod_contrib = _mod_contributions(game, profile, self.config)

            matched_pos_filters: Tuple[str, ...] = ()
            if filter_evaluations and game.app_id in filter_evaluations:
                matched_pos_filters = filter_evaluations[
                    game.app_id
                ].matched_positive_filters

            filter_bonus = (
                len(matched_pos_filters)
                * self.config.positive_filter_bonus_points
            )

            # sem_score (semântico base) fica só para auditoria: contaria as SEMANTIC-TAGs
            # duas vezes, pois o alinhamento já soma os mesmos pontos.
            total_score = arch_score + ctg_score + mod_score + filter_bonus

            unranked_results.append(
                ScoredGameRecommendation(
                    rank=0,
                    game=game,
                    total_score=round(total_score, 6),
                    base_semantic_score=round(sem_score, 6),
                    archetype_alignment_score=round(arch_score, 6),
                    ctg_match_score=round(ctg_score, 6),
                    mod_match_score=round(mod_score, 6),
                    positive_filter_bonus_score=round(filter_bonus, 6),
                    dominant_game_archetype=game.arquetipo_dominante,
                    matched_ctg_contributions=ctg_contrib,
                    matched_mod_contributions=mod_contrib,
                    matched_semantic_contributions=sem_contrib,
                    matched_positive_filters=matched_pos_filters,
                    archetype_proximity_constant=round(alignment.proximity_constant, 6),
                    game_base_archetype_breakdown=alignment.game_archetype_scores,
                )
            )

        # Critério de ordenação 100% determinístico:
        # 1º Maior compatibilidade total (`total_score`)
        # 2º Maior quantidade de categorias correspondentes (`len(matched_ctg_contributions)`)
        # 3º Maior taxa de aprovação na Steam (`pos_ratio_normalized`)
        # 4º Maior volume de avaliações (`total`)
        # 5º Menor `app_id` (desempate canônico final)
        unranked_results.sort(
            key=lambda item: (
                item.total_score,
                len(item.matched_ctg_contributions),
                item.game.pos_ratio_normalized,
                item.game.total,
                -item.game.app_id,
            ),
            reverse=True,
        )

        return [replace(item, rank=idx) for idx, item in enumerate(unranked_results[:top_k], start=1)]