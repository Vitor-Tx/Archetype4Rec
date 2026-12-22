"""Os 4 questionários do Caso 3 (1 = original; 2 a 4 = casos/caso3/Novos Questionários.pdf)."""
from __future__ import annotations

import io
import sys
import unittest
from collections import Counter
from contextlib import redirect_stdout
from unittest import mock

from caso3.profile_builder import QuestionnaireValidationError, UserProfileBuilder
from caso3.questionnaire_data import QUESTIONNAIRES, get_questionnaire
from caso3.submission import blocked_options, parse_replay_submission
from interface.cli import _collect_text_mode_with_back_navigation, format_submission_log

# Perguntas com o número em vermelho no PDF (escolha única).
ESCOLHA_UNICA = {1: {6, 8, 10, 11}, 2: {6, 8, 10, 11}, 3: {4, 6, 9, 10}, 4: {4, 9, 10, 11}}
TODAS_EM_ORDEM = ";".join(f"{q}:1,2,3,4" for q in range(1, 13))


def _replay(**respostas: str) -> str:
    """Respostas neutras (1,2,3,4), trocando as dadas: _replay(q4="4", q7="2,1,3,4!3")."""
    return ";".join(f"{q}:{respostas.get(f'q{q}', '1,2,3,4')}" for q in range(1, 13))


def _total_de_tags(questionnaire_id: int) -> Counter:
    campos = ("ctg_tags", "mod_tags", "semantic_tags", "filter_tags", "exclude_tags", "operational_flags")
    return Counter(
        (campo, tag)
        for q in get_questionnaire(questionnaire_id).questions
        for o in q.options
        for campo in campos
        for tag in getattr(o, campo)
    )


class QuestionariosTest(unittest.TestCase):
    def test_estrutura_e_escolha_unica(self) -> None:
        self.assertEqual(sorted(QUESTIONNAIRES), [1, 2, 3, 4])
        for qid, questionnaire in QUESTIONNAIRES.items():
            with self.subTest(questionario=qid):
                self.assertEqual([q.question_id for q in questionnaire.questions], list(range(1, 13)))
                self.assertEqual(len(questionnaire.options_by_id), 48)
                self.assertEqual(questionnaire.single_choice_question_ids, ESCOLHA_UNICA[qid])

    def test_questionario_inexistente(self) -> None:
        with self.assertRaises(ValueError):
            get_questionnaire(5)

    def test_nicho_sem_reviews_negativas(self) -> None:
        # O PDF traz NEUTRAL/NEGATIVE/VERY-NEGATIVE-REVIEWS nessas alternativas.
        for qid, questao in ((1, 3), (2, 9), (3, 7), (4, 7)):
            with self.subTest(questionario=qid):
                nicho = get_questionnaire(qid).options_by_id[f"Q{questao}_A4"]
                self.assertEqual(nicho.filter_tags, ("LOW-POPULARITY", "LOW-REVIEW-VOLUME"))

    def test_mesmas_tags_que_o_original(self) -> None:
        # O questionário 2 fica de fora: na pergunta 4, as alternativas A e D
        # têm as mesmas tags (mistério) e não há a alternativa do Herói.
        for qid in (3, 4):
            with self.subTest(questionario=qid):
                self.assertEqual(_total_de_tags(qid), _total_de_tags(1))

    def test_submissao_usa_o_questionario_escolhido(self) -> None:
        for qid in QUESTIONNAIRES:
            with self.subTest(questionario=qid):
                sub = parse_replay_submission(TODAS_EM_ORDEM, qid)
                self.assertEqual(sub.questionnaire_id, qid)
                tres_anuladas = {
                    r.question_id for r in sub.responses
                    if sum(o.is_annulled for o in r.ranked_options) == 3
                }
                self.assertEqual(tres_anuladas, ESCOLHA_UNICA[qid])
                perfil = UserProfileBuilder().build_profile(sub)
                # Q1_A1 tem MOD-TAG diferente em cada questionário: o perfil vem das alternativas certas.
                self.assertLessEqual(
                    set(get_questionnaire(qid).options_by_id["Q1_A1"].mod_tags), perfil.activated_mod_tags
                )
                self.assertIn(f"--questionario {qid}", format_submission_log(sub))


class ContradicaoNaOrdenacaoTest(unittest.TestCase):
    """Alternativa de ordenação que contradiz (reviews) uma alternativa valendo de questão
    anterior é anulada automaticamente, não ocupa posição e não conta no limite de 2 anulações."""

    def test_escolha_unica_anterior_bloqueia_alternativas_da_ordenacao(self) -> None:
        # Questionário 4: Q4_A4 (reviews negativas) bloqueia Q7_A2 e Q7_A3 (positivas).
        self.assertEqual(blocked_options(7, {4: 4}, {}, 4), {2: 4, 3: 4})
        self.assertEqual(blocked_options(7, {4: 1}, {}, 4), {})

    def test_bloqueada_nao_ocupa_posicao(self) -> None:
        builder = UserProfileBuilder()
        neutras = {"q10": "4", "q11": "3"}  # escolhas únicas sem tag de review
        perfil = builder.build_profile(parse_replay_submission(_replay(q4="4", q7="2,1,3,4", **neutras), 4))
        self.assertEqual(perfil.contradiction_annulments, {"Q7_A2": 4, "Q7_A3": 4})
        # Q7_A1 e Q7_A4 sobem para 1º e 2º: os filtros de nicho da Q7_A4 valem; os de review positiva não.
        self.assertIn("LOW-REVIEW-VOLUME", perfil.positive_filter_tags)
        self.assertNotIn("POSITIVE-REVIEWS", perfil.positive_filter_tags)
        sem_bloqueio = builder.build_profile(parse_replay_submission(_replay(q4="1", q7="2,1,3,4", **neutras), 4))
        self.assertIn("POSITIVE-REVIEWS", sem_bloqueio.positive_filter_tags)

    def test_ordenacao_anterior_so_bloqueia_se_estiver_valendo(self) -> None:
        # Questionário 2: Q7_A4 (negativas) em 1º/2º lugar bloqueia Q9_A2 e Q9_A3; em 3º lugar, não.
        self.assertEqual(blocked_options(9, {}, {7: ([4, 1, 2, 3], set())}, 2), {2: 7, 3: 7})
        self.assertEqual(blocked_options(9, {}, {7: ([1, 2, 4, 3], set())}, 2), {})
        # Anulando a Q7_A1, a Q7_A4 sobe para o 2º lugar e passa a valer.
        self.assertEqual(blocked_options(9, {}, {7: ([1, 2, 4, 3], {1})}, 2), {2: 7, 3: 7})

    def test_log_mostra_a_anulada_por_contradicao(self) -> None:
        # Questionário 2: Q7_A4 em 1º anula Q9_A2 e Q9_A3; no log elas não ocupam posição, como no perfil.
        log = format_submission_log(parse_replay_submission(_replay(q7="4,1,2,3", q9="2,3,1,4"), 2))
        linha_q9 = log.splitlines()[log.splitlines().index(next(l for l in log.splitlines() if "Q09" in l)) + 1]
        self.assertIn("(Opção 2 [ANULADA: contradiz Q7] | Opção 3 [ANULADA: contradiz Q7] | 1º=Opção 1 | 2º=Opção 4)", linha_q9)

    def test_precisa_sobrar_uma_alternativa(self) -> None:
        sub = parse_replay_submission(_replay(q4="4", q7="1,2,3,4!1,4"), 4)
        with self.assertRaises(QuestionnaireValidationError):
            UserProfileBuilder().build_profile(sub)

    def test_modo_texto_nao_deixa_anular_bloqueada_nem_todas(self) -> None:
        q4 = get_questionnaire(4)
        entradas = []
        for q in range(1, 13):
            if q == 4:
                entradas.append("4")
            elif q == 7:
                entradas += ["", "2", "1 4", "1"]  # bloqueada; não sobra nenhuma; ok
            else:
                entradas += [""] if q in q4.single_choice_question_ids else ["", ""]
        saida = io.StringIO()
        with mock.patch("builtins.input", side_effect=entradas), redirect_stdout(saida):
            sub = _collect_text_mode_with_back_navigation(questionnaire_id=4)
        texto = saida.getvalue()
        self.assertIn("A opção 2 já foi anulada automaticamente", texto)
        self.assertIn("Deixe ao menos 1 opção valendo", texto)
        q7 = next(r for r in sub.responses if r.question_id == 7)
        self.assertEqual({o.option_id for o in q7.ranked_options if o.is_annulled}, {"Q7_A1"})
        self.assertEqual(UserProfileBuilder().build_profile(sub).contradiction_annulments, {"Q7_A2": 4, "Q7_A3": 4})

    @unittest.skipUnless(sys.platform.startswith("linux"), "precisa de pty do Linux")
    def test_tui_mostra_bloqueada_e_nao_deixa_anular_todas(self) -> None:
        from tests.test_contradicao_escolha_unica import _rodar_tui
        teclas = [b"\r"] * 3                     # Q1-Q3
        teclas += [b"j", b"j", b"j", b"\r"]      # Q4 = opção 4 (reviews negativas)
        teclas += [b"\r"] * 2                    # Q5-Q6
        # Q7: lista [1, 4, 2, 3] (bloqueadas no fim). Anula a 1; tenta anular a 4 (sobraria nenhuma)
        # e a 2 (bloqueada); avança.
        teclas += [b"x", b"k", b"x", b"j", b"j", b"x", b"\r"]
        teclas += [b"\r"] * 5                    # Q8-Q12
        saida = _rodar_tui(teclas, questionario=4)
        self.assertIn("BLOQUEADA", saida)
        self.assertIn("Deixe ao menos 1 op", saida)
        self.assertIn("anulada automaticamente", saida)
        self.assertIn("7:4,1,2,3!1;", saida.split("RESULT", 1)[1])


if __name__ == "__main__":
    unittest.main()
