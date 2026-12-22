"""Submissão do questionário: montar respostas, ler e escrever o replay (string compacta ou JSON)
e saber quais opções de escolha única já estão anuladas por contradição.

Usado pelo CLI, pelos experimentos e pela demonstração do pipeline.
"""
from __future__ import annotations

import json
from typing import Dict, Iterable, List, Set, Tuple

from caso3.models import QuestionResponse, QuestionnaireSubmission, RankedOptionInput
from caso3.profile_builder import contradiction_annulments, single_choice
from caso3.questionnaire_data import DEFAULT_QUESTIONNAIRE_ID, get_questionnaire


def make_question_response(
    question_id: int, order_nums: Iterable[int], annulled_nums: Iterable[int] = ()
) -> QuestionResponse:
    """Resposta com as opções na ordem dada (1º ao 4º lugar), marcando as anuladas. Não valida nada."""
    annulled = set(annulled_nums)
    return QuestionResponse(
        question_id=question_id,
        ranked_options=tuple(
            RankedOptionInput(
                option_id=f"Q{question_id}_A{opt_num}",
                position=pos,
                is_annulled=(opt_num in annulled),
            )
            for pos, opt_num in enumerate(order_nums, start=1)
        ),
    )


def option_numbers(response: QuestionResponse) -> Tuple[List[int], List[int]]:
    """(ordem, anuladas) da resposta em números de opção, na ordem das posições."""
    ordered = sorted(response.ranked_options, key=lambda o: o.position)
    num = lambda o: int(o.option_id.split("_A")[1])
    return [num(o) for o in ordered], [num(o) for o in ordered if o.is_annulled]


def normalize_single_choice(
    question_id: int,
    order_nums: List[int],
    annulled_nums: Set[int],
    questionnaire_id: int = DEFAULT_QUESTIONNAIRE_ID,
) -> Tuple[List[int], Set[int]]:
    """
    Para questões de escolha única do questionário, garante que apenas 1 opção
    (a primeira não-anulada informada) permaneça ativa na 1ª posição e as outras 3
    sejam automaticamente anuladas. As outras questões passam sem mudança.
    """
    if question_id not in get_questionnaire(questionnaire_id).single_choice_question_ids:
        return order_nums, annulled_nums

    chosen = next(
        (n for n in order_nums if n not in annulled_nums and n in {1, 2, 3, 4}),
        order_nums[0] if order_nums else 1,
    )
    remaining = [n for n in (1, 2, 3, 4) if n != chosen]
    return [chosen] + remaining, set(remaining)


def blocked_options(
    q_id: int,
    chosen: Dict[int, int],
    ranked: Dict[int, Tuple[List[int], Set[int]]],
    questionnaire_id: int = DEFAULT_QUESTIONNAIRE_ID,
) -> Dict[int, int]:
    """Opções da questão `q_id` anuladas por contradição com as questões anteriores: escolhas únicas
    (`chosen` = {questão: nº da opção}) e ordenações (`ranked` = {questão: (ordem, anuladas)});
    devolve {nº da opção: questão que causou}. Vale para escolha única e para ordenação."""
    questionnaire = get_questionnaire(questionnaire_id)
    options = questionnaire.options_by_id
    prev = {q: f"Q{q}_A{n}" for q, n in chosen.items() if q < q_id}
    prev_ranked = {
        q: ([f"Q{q}_A{n}" for n in order], {f"Q{q}_A{n}" for n in annulled})
        for q, (order, annulled) in ranked.items() if q < q_id
    }
    ids = {n: f"Q{q_id}_A{n}" for n in (1, 2, 3, 4)}
    if q_id in questionnaire.single_choice_question_ids:
        causes = {n: contradiction_annulments({**prev, q_id: o}, options, prev_ranked).get(o) for n, o in ids.items()}
    else:
        found = contradiction_annulments(prev, options, {**prev_ranked, q_id: (list(ids.values()), set())})
        causes = {n: found.get(o) for n, o in ids.items()}
    return {n: c for n, c in causes.items() if c is not None}


def blocked_by_answers(
    q_id: int,
    answers: Dict[int, Tuple[List[int], Set[int]]],
    questionnaire_id: int = DEFAULT_QUESTIONNAIRE_ID,
) -> Dict[int, int]:
    """Como `blocked_options`, mas recebe as respostas como estão ({questão: (ordem, anuladas)}) e separa
    as de escolha única (escolha = 1ª não anulada, como no perfil; sem nenhuma não anulada, a questão é ignorada)."""
    single_ids = get_questionnaire(questionnaire_id).single_choice_question_ids
    chosen = {q: c for q, a in answers.items() if q in single_ids and (c := single_choice(*a)) is not None}
    ranked = {q: a for q, a in answers.items() if q not in single_ids}
    return blocked_options(q_id, chosen, ranked, questionnaire_id)


def submission_to_compact_string(submission: QuestionnaireSubmission) -> str:
    """
    Converte a submissão das 12 questões em uma string compacta de 1 linha:
    Formato: `1:3,2,1,4;2:2,1,4,3;4:2,3,4,1!1;...`
    Onde antes de `!` está a ordem das 4 opções (1º ao 4º lugar) e depois de `!`
    estão as opções anuladas (se houver).
    """
    parts: List[str] = []
    for resp in sorted(submission.responses, key=lambda r: r.question_id):
        order_nums, annulled_nums = option_numbers(resp)
        order_str = ",".join(str(n) for n in order_nums)
        if annulled_nums:
            annul_str = ",".join(str(n) for n in annulled_nums)
            parts.append(f"{resp.question_id}:{order_str}!{annul_str}")
        else:
            parts.append(f"{resp.question_id}:{order_str}")
    return ";".join(parts)


def submission_to_json_string(submission: QuestionnaireSubmission) -> str:
    """Converte a submissão das 12 questões em JSON compacto de 1 linha."""
    payload: Dict[str, Dict[str, List[int]]] = {}
    for resp in sorted(submission.responses, key=lambda r: r.question_id):
        order_nums, annulled_nums = option_numbers(resp)
        payload[str(resp.question_id)] = {
            "order": order_nums,
            "annulled": annulled_nums,
        }
    return json.dumps(payload, ensure_ascii=False, separators=(",", ":"))


def _check_replay_question(q_id: int, order_nums: List[int], annulled_nums: Set[int]) -> None:
    if not 1 <= q_id <= 12:
        raise ValueError(f"Questão {q_id} inválida no replay (esperado 1 a 12).")
    if not annulled_nums <= set(order_nums):
        raise ValueError(
            f"Questão {q_id}: anuladas {sorted(annulled_nums - set(order_nums))} não estão na ordem {order_nums}."
        )


def parse_replay_submission(
    replay_arg: str, questionnaire_id: int = DEFAULT_QUESTIONNAIRE_ID
) -> QuestionnaireSubmission:
    """
    Reconstrói um `QuestionnaireSubmission` do questionário `questionnaire_id` a partir de:
      1. String JSON (`{"1":{"order":[3,2,1,4],"annulled":[4]},...}`)
      2. String compacta (`1:3,2,1,4!4;2:2,1,4,3;...` ou `6:2` para escolha única)
    Só lê texto; quem aceita caminho de arquivo (o `--replay` do CLI) lê o arquivo antes.
    """
    raw = replay_arg.strip()

    responses: List[QuestionResponse] = []

    if raw.startswith("{"):
        data = json.loads(raw)
        extras = set(map(str, data)) - {str(q) for q in range(1, 13)}
        if extras:
            raise ValueError(f"Questões inválidas no JSON de replay: {sorted(extras)}.")
        for q_id in range(1, 13):
            q_data = data.get(str(q_id)) or data.get(q_id)
            if not q_data:
                raise ValueError(f"Questão {q_id} ausente no JSON de replay.")
            order_nums = [int(x) for x in q_data["order"]]
            annulled_nums = {int(x) for x in q_data.get("annulled", [])}
            _check_replay_question(q_id, order_nums, annulled_nums)
            responses.append(
                make_question_response(
                    q_id, *normalize_single_choice(q_id, order_nums, annulled_nums, questionnaire_id)
                )
            )
        return QuestionnaireSubmission(responses=tuple(responses), questionnaire_id=questionnaire_id)

    # Formato compacto: `1:3,2,1,4!4;2:2,1,4,3;...`
    chunks = [c.strip() for c in raw.split(";") if c.strip()]
    parsed_by_q: Dict[int, QuestionResponse] = {}
    for chunk in chunks:
        q_part, rest = chunk.split(":", 1)
        q_id = int(q_part.strip())
        if q_id in parsed_by_q:
            raise ValueError(f"Questão {q_id} repetida na string de replay.")
        if "!" in rest:
            order_part, annul_part = rest.split("!", 1)
            annulled_nums = {
                int(x.strip()) for x in annul_part.split(",") if x.strip()
            }
        else:
            order_part = rest
            annulled_nums = set()
        order_nums = [
            int(x.strip()) for x in order_part.split(",") if x.strip()
        ]
        _check_replay_question(q_id, order_nums, annulled_nums)
        parsed_by_q[q_id] = make_question_response(
            q_id, *normalize_single_choice(q_id, order_nums, annulled_nums, questionnaire_id)
        )

    for q_id in range(1, 13):
        if q_id not in parsed_by_q:
            raise ValueError(
                f"Questão {q_id} ausente na string de replay '{replay_arg}'."
            )
        responses.append(parsed_by_q[q_id])

    return QuestionnaireSubmission(responses=tuple(responses), questionnaire_id=questionnaire_id)
