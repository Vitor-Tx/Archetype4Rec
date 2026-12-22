from __future__ import annotations
from typing import Dict, List, Mapping, NamedTuple, Optional, Sequence, Set, Tuple
from caso3.models import (
    ArchetypeDefinition,
    ArchetypeEvaluation,
    ArchetypeId,
    OptionData,
    QuestionData,
    QuestionnaireSubmission,
    UserProfileVector,
)
from caso3.questionnaire_data import (
    ARCHETYPE_MATRIX,
    OPTIONS_BY_ID,
    get_questionnaire,
)
from caso3.scoring_rules import ScoringRuleBook, default_tag_activation_rule
from caso3.weights_config import (
    APPLY_ARCHETYPE_CTG_MULTIPLIER,
    CTG_MULTIPLIER_BASE,
    CTG_MULTIPLIER_STEP_PER_TAG,
    NEGATIVE_REVIEW_FILTER_TAGS,
    POSITIVE_REVIEW_FILTER_TAGS,
)


class QuestionnaireValidationError(ValueError):
    """Exceção levantada quando a submissão do questionário viola regras estruturais."""


def filter_active_options(
    ordered_ids: Sequence[str],
    annulled_ids: Set[str],
    options_catalog: Dict[str, OptionData] = OPTIONS_BY_ID,
    activation_fn=default_tag_activation_rule,
) -> List[str]:
    """Alternativas de uma questão de ordenação que ativam filtro; a anulada não ocupa posição."""
    kept = [o for o in ordered_ids if o not in annulled_ids]
    return [o for pos, o in enumerate(kept, start=1) if activation_fn(options_catalog[o], pos, False)]


def contradiction_annulments(
    single_choices: Dict[int, str],
    options_catalog: Dict[str, OptionData] = OPTIONS_BY_ID,
    ranked_choices: Mapping[int, Tuple[Sequence[str], Set[str]]] = {},
    activation_fn=default_tag_activation_rule,
) -> Dict[str, int]:
    """
    Recebe a escolha de cada questão de escolha única ({questão: alternativa}) e as questões de
    ordenação ({questão: (alternativas do 1º ao 4º lugar, anuladas pelo jogador)}) e devolve as
    alternativas anuladas por contradição ({alternativa: questão que causou}).
    As questões são lidas em ordem e a anterior prevalece: uma alternativa que pede reviews no sentido
    oposto ao de uma alternativa valendo de questão anterior (escolha única, ou ordenação com filtro
    ativo) é anulada. Na escolha única a questão fica sem efeito; na ordenação só aquela alternativa
    sai, e as outras sobem de posição. Só uma alternativa que está valendo anula outras.
    """
    def opposite(a: Set[str], b: Set[str]) -> bool:
        return bool((a & NEGATIVE_REVIEW_FILTER_TAGS and b & POSITIVE_REVIEW_FILTER_TAGS)
                    or (a & POSITIVE_REVIEW_FILTER_TAGS and b & NEGATIVE_REVIEW_FILTER_TAGS))

    valid: List[Tuple[int, Set[str]]] = []  # (questão, filtros) das alternativas valendo, só de questões já lidas

    def cause_of(opt_id: str) -> Optional[int]:
        tags = set(options_catalog[opt_id].filter_tags)
        return next((prev_q for prev_q, prev_tags in valid if opposite(prev_tags, tags)), None)

    annulled: Dict[str, int] = {}
    for q_id in sorted(set(single_choices) | set(ranked_choices)):
        if q_id in single_choices:
            opt_id = single_choices[q_id]
            cause = cause_of(opt_id)
            if cause is None:
                valid.append((q_id, set(options_catalog[opt_id].filter_tags)))
            else:
                annulled[opt_id] = cause
            continue
        order, user_annulled = ranked_choices[q_id]
        auto = {o: c for o in order if o not in user_annulled and (c := cause_of(o)) is not None}
        annulled.update(auto)
        for o in filter_active_options(order, set(user_annulled) | set(auto), options_catalog, activation_fn):
            valid.append((q_id, set(options_catalog[o].filter_tags)))
    return annulled


def single_choice(order: Sequence, annulled: Set):
    """Escolha de uma questão de escolha única: a 1ª alternativa não anulada (None se todas foram anuladas)."""
    return next((o for o in order if o not in annulled), None)


class ResolvedOption(NamedTuple):
    """Resposta resolvida: alternativa com a posição efetiva (None = não vale)."""

    option_id: str
    position: Optional[int]
    contradiction_cause: Optional[int]  # questão que a anulou por contradição


def resolve_answers(
    submission: QuestionnaireSubmission,
    questions: Optional[Dict[int, QuestionData]] = None,
    options: Optional[Dict[str, OptionData]] = None,
    activation_fn=default_tag_activation_rule,
) -> Dict[int, List[ResolvedOption]]:
    """
    Aplica a escolha única, a anulação pelo jogador e a anulação por contradição
    e devolve, por questão em ordem, as alternativas do 1º ao 4º lugar com a posição efetiva: a anulada
    não ocupa posição. Na escolha única só a escolhida vale; se ela contradiz uma questão anterior, a
    questão fica sem efeito. Sem catálogos explícitos, usa os do questionário da submissão.
    """
    questionnaire = get_questionnaire(submission.questionnaire_id)
    questions = questionnaire.questions_by_id if questions is None else questions
    options = questionnaire.options_by_id if options is None else options
    answers = {
        r.question_id: (
            [ro.option_id for ro in sorted(r.ranked_options, key=lambda ro: ro.position)],
            {ro.option_id for ro in r.ranked_options if ro.is_annulled},
        )
        for r in submission.responses
    }
    single = {q: single_choice(*a) for q, a in answers.items() if questions[q].is_single_choice}
    auto = contradiction_annulments(
        single,
        options,
        ranked_choices={q: a for q, a in answers.items() if q not in single},
        activation_fn=activation_fn,
    )
    resolved: Dict[int, List[ResolvedOption]] = {}
    for q_id, (order, annulled) in sorted(answers.items()):
        pos = 0
        resolved[q_id] = []
        for o in order:
            # Na ordenação, `single.get` devolve a própria alternativa: só as anulações contam.
            valid = o not in annulled and o not in auto and single.get(q_id, o) == o
            if valid:
                pos += 1
            resolved[q_id].append(ResolvedOption(o, pos if valid else None, auto.get(o)))
    return resolved


class UserProfileBuilder:
    """
    Motor determinístico de extração, organização e ponderação de preferências do usuário.
    Desacoplado das fórmulas matemáticas via injeção de `ScoringRuleBook`.
    """

    def __init__(
        self,
        rule_book: ScoringRuleBook | None = None,
        questions_catalog: Optional[Dict[int, QuestionData]] = None,
        options_catalog: Optional[Dict[str, OptionData]] = None,
        archetype_matrix: Dict[ArchetypeId, ArchetypeDefinition] = ARCHETYPE_MATRIX,
    ) -> None:
        # Sem catálogos explícitos, as questões e alternativas vêm do questionário de cada submissão.
        self.rule_book = rule_book or ScoringRuleBook()
        self.questions_catalog = questions_catalog
        self.options_catalog = options_catalog
        self.archetype_matrix = archetype_matrix

    def _catalogs(
        self, submission: QuestionnaireSubmission
    ) -> Tuple[Dict[int, QuestionData], Dict[str, OptionData]]:
        questionnaire = get_questionnaire(submission.questionnaire_id)
        return (
            questionnaire.questions_by_id if self.questions_catalog is None else self.questions_catalog,
            questionnaire.options_by_id if self.options_catalog is None else self.options_catalog,
        )

    def validate_submission(self, submission: QuestionnaireSubmission) -> None:
        """
        Valida:
        1. Presença das questões e alternativas válidas.
        2. Posições únicas (1, 2, 3, 4) dentro de cada questão.
        3. Limite máximo de alternativas anuladas por questão (padrão = 2 por questão).
        4. Cada questão do catálogo exatamente uma vez, com 4 alternativas distintas.
        """
        questions, options = self._catalogs(submission)
        answered = [r.question_id for r in submission.responses]
        if sorted(answered) != sorted(questions):
            raise QuestionnaireValidationError(
                f"Cada questão deve ser respondida exatamente uma vez. Recebido: {sorted(answered)}."
            )
        for q_resp in submission.responses:
            if q_resp.question_id not in questions:
                raise QuestionnaireValidationError(
                    f"Questão inválida: {q_resp.question_id}."
                )

            if len(q_resp.ranked_options) != 4:
                raise QuestionnaireValidationError(
                    f"A questão {q_resp.question_id} deve conter exatamente 4 alternativas ordenadas."
                )

            positions = {ro.position for ro in q_resp.ranked_options}
            if positions != {1, 2, 3, 4}:
                raise QuestionnaireValidationError(
                    f"As posições da questão {q_resp.question_id} devem ser exatamente {{1, 2, 3, 4}}. "
                    f"Recebido: {positions}."
                )

            if len({ro.option_id for ro in q_resp.ranked_options}) != 4:
                raise QuestionnaireValidationError(
                    f"A questão {q_resp.question_id} repete alternativas: cada uma deve aparecer uma vez."
                )

            question_annulled = 0
            for ro in q_resp.ranked_options:
                if ro.option_id not in options:
                    raise QuestionnaireValidationError(
                        f"Alternativa desconhecida: {ro.option_id}."
                    )
                opt_data = options[ro.option_id]
                if opt_data.question_id != q_resp.question_id:
                    raise QuestionnaireValidationError(
                        f"A alternativa {ro.option_id} não pertence à questão {q_resp.question_id}."
                    )
                if ro.is_annulled:
                    question_annulled += 1

            if question_annulled == 4:
                raise QuestionnaireValidationError(
                    f"Todas as 4 alternativas da questão {q_resp.question_id} foram anuladas. "
                    "Ao menos 1 alternativa deve ser escolhida."
                )

            is_single_choice = questions[q_resp.question_id].is_single_choice
            # Escolha única: todas menos a escolhida.
            max_allowed = len(questions[q_resp.question_id].options) - 1 if is_single_choice else self.rule_book.max_allowed_annulments

            if question_annulled > max_allowed:
                raise QuestionnaireValidationError(
                    f"Limite de anulações excedido na questão {q_resp.question_id}: "
                    f"{question_annulled} alternativas anuladas "
                    f"(máximo permitido nesta questão = {max_allowed})."
                )

    def build_profile(self, submission: QuestionnaireSubmission) -> UserProfileVector:
        """
        Calcula o perfil do jogador (seções 3.2.2.1 a 3.2.2.4 do TCC) e reúne os filtros e
        exclusões que o `FilterEngine` aplica.
        """
        self.validate_submission(submission)
        questions, options = self._catalogs(submission)

        activated_ctg_tags: Set[str] = set()
        ctg_tag_weights: Dict[str, float] = {}
        ctg_max_positional_weights: Dict[str, float] = {}

        activated_mod_tags: Set[str] = set()
        mod_tag_weights: Dict[str, float] = {}
        mod_max_positional_weights: Dict[str, float] = {}

        semantic_positive_scores: Dict[str, float] = {}
        semantic_fourth_pos_discounts: Dict[str, float] = {}
        semantic_occurrence_counts: Dict[str, int] = {}
        semantic_positions: Dict[str, List[int]] = {}

        positive_filter_tags: Set[str] = set()
        exclude_tags: Set[str] = set()
        operational_flags: Set[str] = set()

        resolved = resolve_answers(
            submission, questions, options, self.rule_book.filter_exclude_activation_fn
        )
        for q_id, resolved_opts in resolved.items():
            # A anulação automática não conta no limite do jogador, mas a questão precisa ficar com 1 alternativa.
            if not questions[q_id].is_single_choice and all(r.position is None for r in resolved_opts):
                raise QuestionnaireValidationError(
                    f"Na questão {q_id}, as alternativas não anuladas foram todas anuladas "
                    "automaticamente por contradição. Deixe ao menos 1 alternativa valendo."
                )

        for q_id, resolved_opts in resolved.items():
            is_single_choice = questions[q_id].is_single_choice

            for resolved_opt in resolved_opts:
                # Anulada (pelo jogador, pela escolha única ou por contradição) não conta nem ocupa posição.
                if resolved_opt.position is None:
                    continue

                opt = options[resolved_opt.option_id]
                pos = resolved_opt.position

                # Nas questões de escolha única, a opção escolhida é absoluta
                # (sem pesos posicionais intermediários, valendo integralmente = 1.0).
                if is_single_choice:
                    opt_weight = 1.0
                    is_ctg_mod_active = True
                    is_filter_active = True
                else:
                    # Peso individual de prioridade da alternativa (1.0, 0.75, 0.5, 0.25)
                    opt_weight = self.rule_book.option_priority_weight_fn(
                        opt, pos, False
                    )

                    # Elegibilidade de ativação para CTG/MOD e para Filtros/Exclusões
                    is_ctg_mod_active = self.rule_book.ctg_mod_activation_fn(
                        opt, pos, False
                    )
                    is_filter_active = self.rule_book.filter_exclude_activation_fn(
                        opt, pos, False
                    )

                # 1. Processamento de CTG-TAGS da alternativa
                for ctg in opt.ctg_tags:
                    ctg_tag_weights[ctg] = ctg_tag_weights.get(ctg, 0.0) + opt_weight
                    if opt_weight > ctg_max_positional_weights.get(ctg, 0.0):
                        ctg_max_positional_weights[ctg] = opt_weight
                    if is_ctg_mod_active:
                        activated_ctg_tags.add(ctg)

                # 2. Processamento de MOD-TAGS da alternativa
                for mod in opt.mod_tags:
                    mod_tag_weights[mod] = mod_tag_weights.get(mod, 0.0) + opt_weight
                    if opt_weight > mod_max_positional_weights.get(mod, 0.0):
                        mod_max_positional_weights[mod] = opt_weight
                    if is_ctg_mod_active:
                        activated_mod_tags.add(mod)

                # 3. Processamento de FILTROS positivos, EXCLUDE-* e flags operacionais da alternativa
                if is_filter_active:
                    operational_flags.update(opt.operational_flags)
                    for f_tag in opt.filter_tags:
                        positive_filter_tags.add(f_tag)
                    for ex_tag in opt.exclude_tags:
                        exclude_tags.add(ex_tag)

                # 4. SEMANTIC-TAGS: só registra a posição; a pontuação vem depois do laço
                for sem_tag in opt.semantic_tags:
                    semantic_positions.setdefault(sem_tag, []).append(pos)

        # Pontuação das SEMANTIC-TAGS (Equação 1 do TCC) com decaimento 1/2^n aplicado da melhor
        # para a pior posição de cada tag, para não depender da ordem das questões.
        for sem_tag, positions in semantic_positions.items():
            for prior_n, pos in enumerate(sorted(positions)):
                pos_inc, fourth_disc = self.rule_book.semantic_occurrence_fn(pos, prior_n)
                semantic_positive_scores[sem_tag] = (
                    semantic_positive_scores.get(sem_tag, 0.0) + pos_inc
                )
                if fourth_disc > 0.0:
                    semantic_fourth_pos_discounts[sem_tag] = (
                        semantic_fourth_pos_discounts.get(sem_tag, 0.0) + fourth_disc
                    )
            semantic_occurrence_counts[sem_tag] = len(positions)

        # Consolidação líquida das SEMANTIC-TAGS (aplicação dos descontos da 4ª posição ao final)
        semantic_raw_net_scores: Dict[str, float] = {}
        for sem_tag, pos_score in semantic_positive_scores.items():
            discount = semantic_fourth_pos_discounts.get(sem_tag, 0.0)
            semantic_raw_net_scores[sem_tag] = pos_score - discount

        # Aplicação de instruções operacionais de preservação ou diversificação (seção 3.2.2.2 do TCC)
        semantic_final_scores = self.rule_book.operational_adjustment_fn(
            semantic_raw_net_scores, operational_flags
        )

        # Ponderação pelas MOD-TAGS distintas e cálculo dos 4 arquétipos (Equações 2 a 4 do TCC)
        archetype_evaluations: Dict[ArchetypeId, ArchetypeEvaluation] = {}
        for arch_id, arch_def in self.archetype_matrix.items():
            triggered_ref_mods = arch_def.mod_tags.intersection(activated_mod_tags)
            multiplier = self.rule_book.archetype_multiplier_fn(
                arch_def, activated_mod_tags, mod_max_positional_weights
            )

            weighted_sem_scores: Dict[str, float] = {}
            total_arch_score = 0.0

            for sem_tag in arch_def.semantic_tags:
                if sem_tag in semantic_final_scores:
                    weighted_val = semantic_final_scores[sem_tag] * multiplier
                    weighted_sem_scores[sem_tag] = weighted_val
                    total_arch_score += weighted_val

            # Fator (1 + Σ peso CTG), análogo ao (1 + N_ctg) do vetor do jogo, para que o C_prox
            # compare vetores com a mesma estrutura. Não entra em weighted_sem_scores: o alinhamento
            # já aplica o CTG do jogo e contaria duas vezes.
            ctg_multiplier = 1.0
            if APPLY_ARCHETYPE_CTG_MULTIPLIER:
                ctg_multiplier = CTG_MULTIPLIER_BASE + CTG_MULTIPLIER_STEP_PER_TAG * sum(
                    ctg_max_positional_weights.get(ctg, 0.0)
                    for ctg in arch_def.ctg_tags
                    if ctg in activated_ctg_tags
                )

            archetype_evaluations[arch_id] = ArchetypeEvaluation(
                archetype_id=arch_id,
                temperament=arch_def.temperament,
                triggered_reference_mod_tags=triggered_ref_mods,
                multiplier=multiplier,
                weighted_semantic_scores=weighted_sem_scores,
                total_archetype_score=total_arch_score * ctg_multiplier,
                ctg_multiplier=ctg_multiplier,
            )

        return UserProfileVector(
            activated_ctg_tags=activated_ctg_tags,
            ctg_tag_weights=ctg_tag_weights,
            activated_mod_tags=activated_mod_tags,
            mod_tag_weights=mod_tag_weights,
            semantic_positive_scores=semantic_positive_scores,
            semantic_fourth_pos_discounts=semantic_fourth_pos_discounts,
            semantic_raw_net_scores=semantic_raw_net_scores,
            semantic_final_scores=semantic_final_scores,
            semantic_occurrence_counts=semantic_occurrence_counts,
            positive_filter_tags=positive_filter_tags,
            exclude_tags=exclude_tags,
            operational_flags=operational_flags,
            archetype_evaluations=archetype_evaluations,
            ctg_max_positional_weights=ctg_max_positional_weights,
            mod_max_positional_weights=mod_max_positional_weights,
            contradiction_annulments={
                r.option_id: r.contradiction_cause
                for opts in resolved.values() for r in opts if r.contradiction_cause is not None
            },
        )