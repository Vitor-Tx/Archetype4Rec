from __future__ import annotations
from dataclasses import dataclass, field
from enum import Enum
from functools import cached_property
from typing import Dict, FrozenSet, Set, Tuple


class Temperament(str, Enum):
    CHOLERIC = "COLÉRICO"
    SANGUINE = "SANGUÍNEO"
    MELANCHOLIC = "MELANCÓLICO"
    PHLEGMATIC = "FLEUMÁTICO"


class ArchetypeId(str, Enum):
    HERO = "HERÓI"
    JESTER = "BOBO"
    EXPLORER = "EXPLORADOR"
    SAGE = "SÁBIO"


@dataclass(frozen=True)
class ArchetypeDefinition:
    """Matriz tipológica de um arquétipo operacional e seus conjuntos de referência."""
    archetype_id: ArchetypeId
    temperament: Temperament
    ctg_tags: Set[str]
    mod_tags: Set[str]
    semantic_tags: Set[str]


@dataclass(frozen=True)
class OptionData:
    """Representa uma das 4 alternativas de uma questão do questionário."""
    option_id: str  # Ex: "Q1_A1"
    question_id: int
    option_number: int  # 1 a 4
    text: str
    ctg_tags: Tuple[str, ...] = field(default_factory=tuple)
    mod_tags: Tuple[str, ...] = field(default_factory=tuple)
    semantic_tags: Tuple[str, ...] = field(default_factory=tuple)
    filter_tags: Tuple[str, ...] = field(default_factory=tuple)
    exclude_tags: Tuple[str, ...] = field(default_factory=tuple)
    operational_flags: Tuple[str, ...] = field(default_factory=tuple)


@dataclass(frozen=True)
class QuestionData:
    """Representa uma questão estruturada com suas 4 alternativas."""
    question_id: int
    prompt: str
    options: Tuple[OptionData, OptionData, OptionData, OptionData]
    is_single_choice: bool = False


@dataclass(frozen=True)
class Questionnaire:
    """Um questionário completo. Os IDs das alternativas (Q{n}_A{m}) se repetem entre questionários,
    por isso uma submissão sempre diz de qual questionário ela é (`QuestionnaireSubmission.questionnaire_id`)."""
    questionnaire_id: int
    questions: Tuple[QuestionData, ...]

    @cached_property
    def questions_by_id(self) -> Dict[int, QuestionData]:
        return {q.question_id: q for q in self.questions}

    @cached_property
    def options_by_id(self) -> Dict[str, OptionData]:
        return {o.option_id: o for q in self.questions for o in q.options}

    @cached_property
    def single_choice_question_ids(self) -> FrozenSet[int]:
        return frozenset(q.question_id for q in self.questions if q.is_single_choice)


@dataclass(frozen=True)
class RankedOptionInput:
    """
    Representa a escolha posicional do usuário para uma alternativa específica.
    - position: 1 (1ª posição), 2 (2ª posição), 3 (3ª posição), 4 (4ª posição).
    - is_annulled: Se True, a alternativa foi anulada pelo usuário (máx. 2 por questão).
      A anulada não ocupa posição: na pontuação, as alternativas abaixo dela sobem.
    """
    option_id: str
    position: int  # 1, 2, 3 ou 4
    is_annulled: bool = False


@dataclass(frozen=True)
class QuestionResponse:
    """Resposta ordenada do usuário para uma questão (4 alternativas posicionadas)."""
    question_id: int
    ranked_options: Tuple[RankedOptionInput, ...]


@dataclass(frozen=True)
class QuestionnaireSubmission:
    """Submissão completa das 12 questões pelo usuário, no questionário `questionnaire_id`."""
    responses: Tuple[QuestionResponse, ...]
    questionnaire_id: int = 1  # questionário original (DEFAULT_QUESTIONNAIRE_ID em questionnaire_data)


@dataclass
class ArchetypeEvaluation:
    """Resultado da ponderação de um arquétipo específico para o usuário."""
    archetype_id: ArchetypeId
    temperament: Temperament
    triggered_reference_mod_tags: Set[str]
    multiplier: float
    weighted_semantic_scores: Dict[str, float]  # Scores das SEMANTIC-TAGS deste arquétipo * multiplicador
    total_archetype_score: float  # Σ weighted_semantic_scores × ctg_multiplier (vetor do jogador no C_prox)
    ctg_multiplier: float = 1.0  # 1 + Σ maior peso posicional das CTG-TAGs do arquétipo


@dataclass
class UserProfileVector:
    """
    Perfil vetorial consolidado do usuário após processamento determinístico do questionário.
    Contém todas as camadas separadas para auditoria e consumo pelo `MatchingEngine`.
    """
    # Contagem e pesos posicionais de categorias (CTG-TAGS) e modificadores (MOD-TAGS)
    activated_ctg_tags: Set[str]
    ctg_tag_weights: Dict[str, float]
    activated_mod_tags: Set[str]
    mod_tag_weights: Dict[str, float]

    # Camada Semântica detalhada (acumulação positiva, descontos da 4ª posição e score líquido)
    semantic_positive_scores: Dict[str, float]
    semantic_fourth_pos_discounts: Dict[str, float]
    semantic_raw_net_scores: Dict[str, float]
    semantic_final_scores: Dict[str, float]  # Após instruções operacionais (preservação/diversificação)
    semantic_occurrence_counts: Dict[str, int]

    # Camada de Elegibilidade e Restrições (Filtros positivos e EXCLUDE-*)
    positive_filter_tags: Set[str]
    exclude_tags: Set[str]
    operational_flags: Set[str]  # Ex: NO-PRICE-PREFERENCE, PRESERVE-PREVIOUS-PREFERENCES, etc.

    # Avaliação por Arquétipo (Multiplicadores 1 + N mod-tags distintas do arquétipo)
    archetype_evaluations: Dict[ArchetypeId, ArchetypeEvaluation]

    # Maior peso posicional individual (1.0, 0.75, 0.50, 0.25) alcançado por cada CTG-TAG e MOD-TAG
    # distinta ao longo do questionário (preserva a regra binária de não somar repetições no multiplicador
    # 1 + N, mas diferencia tags escolhidas em 1º lugar daquelas deixadas em 3º/4º lugar ou anuladas).
    ctg_max_positional_weights: Dict[str, float] = field(default_factory=dict)
    mod_max_positional_weights: Dict[str, float] = field(default_factory=dict)

    # Alternativas anuladas por contradizer uma questão anterior (escolha única ou ordenação):
    # alternativa anulada -> questão que causou.
    contradiction_annulments: Dict[str, int] = field(default_factory=dict)