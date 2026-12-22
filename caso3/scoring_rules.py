from __future__ import annotations
from dataclasses import dataclass
from typing import Callable, Dict, Optional, Set, Tuple
from caso3.models import ArchetypeDefinition, OptionData
from caso3.weights_config import (
    MAX_ANNULMENTS_PER_QUESTION,
    MAX_ELIGIBLE_FILTER_POSITION,
    MOD_MULTIPLIER_BASE,
    MOD_MULTIPLIER_STEP_PER_TAG,
    OPTION_PRIORITY_MULTIPLIERS,
    POSITIONAL_SEMANTIC_MODIFIERS,
    SEMANTIC_BASE_POINTS,
    SEMANTIC_REPETITION_DECAY_BASE,
    STAGE1_DIVERSIFY_ATTENUATION_FACTOR,
    USE_POSITIONAL_WEIGHT_IN_MULTIPLIERS,
)

DEFAULT_BASE_SEMANTIC_POINTS: float = SEMANTIC_BASE_POINTS
DEFAULT_POSITIONAL_MODIFIERS: Dict[int, float] = POSITIONAL_SEMANTIC_MODIFIERS
DEFAULT_PRIORITY_MULTIPLIERS: Dict[int, float] = OPTION_PRIORITY_MULTIPLIERS

# Assinaturas das regras aceitas pelo ScoringRuleBook

# (position, prior_occurrences) -> (positive_increment, fourth_position_discount)
SemanticOccurrenceStrategy = Callable[[int, int], Tuple[float, float]]

# (option, position, is_annulled) -> float (peso individual da alternativa para CTG/MOD/Ambiguidade)
OptionPriorityWeightStrategy = Callable[[OptionData, int, bool], float]

# (option, position, is_annulled) -> bool (define se uma MOD-TAG, CTG-TAG ou EXCLUDE-* é acionada)
TagActivationEligibilityStrategy = Callable[[OptionData, int, bool], bool]

# (archetype_def, triggered_mod_tags_set, mod_max_positional_weights) -> float
ArchetypeMultiplierStrategy = Callable[[ArchetypeDefinition, Set[str], Dict[str, float]], float]

# (raw_net_scores, operational_flags) -> Dict[str, float]
OperationalPreferenceAdjustmentStrategy = Callable[[Dict[str, float], Set[str]], Dict[str, float]]


def semantic_occurrence_rule(
    position: int,
    prior_occurrences: int,
    base_points: float = DEFAULT_BASE_SEMANTIC_POINTS,
    positional_modifiers: Dict[int, float] = DEFAULT_POSITIONAL_MODIFIERS,
) -> Tuple[float, float]:
    """
    Uma parcela da Equação 1 do TCC: (3 + modificador da posição) / 2^n, com n = prior_occurrences.
    Na 4ª posição o modificador é negativo (-1): a base e o desconto são devolvidos separados, para o
    perfil mostrar quanto cada tag perdeu. O líquido é o mesmo: (3 - 1) / 2^n.
    """
    if position not in positional_modifiers:
        raise ValueError(f"Posição inválida: {position}. Esperado 1, 2, 3 ou 4.")

    decay_factor = 1.0 / (SEMANTIC_REPETITION_DECAY_BASE ** prior_occurrences)
    mod = positional_modifiers[position]

    if position == 4 and mod < 0:
        positive_part = base_points * decay_factor
        discount_part = abs(mod) * decay_factor
        return positive_part, discount_part

    positive_part = (base_points + mod) * decay_factor
    return positive_part, 0.0


def individual_option_priority_weight_rule(
    option: OptionData,
    position: int,
    is_annulled: bool,
    priority_multipliers: Dict[int, float] = DEFAULT_PRIORITY_MULTIPLIERS,
) -> float:
    """Peso posicional w(p) da alternativa; 0.0 se anulada."""
    if is_annulled:
        return 0.0
    if position not in priority_multipliers:
        raise ValueError(f"Posição inválida: {position}. Esperado 1, 2, 3 ou 4.")
    return priority_multipliers[position]


def default_tag_activation_rule(
    option: OptionData,
    position: int,
    is_annulled: bool,
    max_eligible_position: int = MAX_ELIGIBLE_FILTER_POSITION,
) -> bool:
    """Ativa as tags só das alternativas nas primeiras posições (1 a max_eligible_position)."""
    if is_annulled:
        return False
    return 1 <= position <= max_eligible_position


def all_non_annulled_activation_rule(
    option: OptionData,
    position: int,
    is_annulled: bool,
) -> bool:
    """
    Estratégia alternativa: ativa CTG/MOD/FILTROS de todas as alternativas válidas
    (posições 1 a 4) não anuladas, diferenciando-as pelo peso individual (1.0, 0.75, 0.5, 0.25).
    """
    return not is_annulled and (1 <= position <= 4)


def archetype_multiplier_rule(
    archetype_def: ArchetypeDefinition,
    triggered_mod_tags: Set[str],
    mod_max_positional_weights: Optional[Dict[str, float]] = None,
    base_multiplier: float = MOD_MULTIPLIER_BASE,
    step_per_tag: float = MOD_MULTIPLIER_STEP_PER_TAG,
    use_positional_weights: bool = USE_POSITIONAL_WEIGHT_IN_MULTIPLIERS,
) -> float:
    """
    Multiplicador M_a (Equação 2 do TCC): 1 + soma do maior peso posicional de cada MOD-TAG
    distinta do arquétipo. Sem `use_positional_weights`, cada tag soma 1.
    """
    matching_distinct_mods = archetype_def.mod_tags.intersection(triggered_mod_tags)
    if use_positional_weights and mod_max_positional_weights:
        weighted_count = sum(
            mod_max_positional_weights.get(tag, 1.0) for tag in matching_distinct_mods
        )
        return float(base_multiplier + step_per_tag * weighted_count)
    return float(base_multiplier + step_per_tag * len(matching_distinct_mods))


def operational_adjustment_rule(
    raw_net_scores: Dict[str, float],
    operational_flags: Set[str],
    diversify_attenuation_factor: float = STAGE1_DIVERSIFY_ATTENUATION_FACTOR,
) -> Dict[str, float]:
    """
    Instrução de diversificação (seção 3.2.2.2 do TCC): atenua todas as pontuações semânticas,
    a menos que o jogador também peça para preservar as preferências.
    """
    adjusted = dict(raw_net_scores)
    wants_diversification = (
        "DIVERSIFY-RECOMMENDATIONS" in operational_flags
        or "REDUCE-PREVIOUS-PREFERENCES" in operational_flags
    )
    wants_preservation = "PRESERVE-PREVIOUS-PREFERENCES" in operational_flags

    if wants_diversification and not wants_preservation:
        for tag in adjusted:
            adjusted[tag] = adjusted[tag] * diversify_attenuation_factor

    return adjusted


@dataclass(frozen=True)
class ScoringRuleBook:
    """
    Agrupa todas as funções de cálculo e ambiguidade.
    Permite trocar qualquer fórmula matemática em 1 linha sem tocar no ProfileBuilder.
    """
    semantic_occurrence_fn: SemanticOccurrenceStrategy = semantic_occurrence_rule
    option_priority_weight_fn: OptionPriorityWeightStrategy = individual_option_priority_weight_rule
    ctg_mod_activation_fn: TagActivationEligibilityStrategy = all_non_annulled_activation_rule
    filter_exclude_activation_fn: TagActivationEligibilityStrategy = default_tag_activation_rule
    archetype_multiplier_fn: ArchetypeMultiplierStrategy = archetype_multiplier_rule
    operational_adjustment_fn: OperationalPreferenceAdjustmentStrategy = operational_adjustment_rule
    max_allowed_annulments: int = MAX_ANNULMENTS_PER_QUESTION