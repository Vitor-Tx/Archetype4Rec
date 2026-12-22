"""Contradição de reviews vinda da Q3 (questão de ordenação)."""
from __future__ import annotations

import io
import sys
import unittest
from contextlib import redirect_stdout
from dataclasses import replace
from unittest import mock

from interface.cli import (
    _collect_text_mode_with_back_navigation,
    parse_replay_submission,
    submission_to_compact_string,
)
from caso3.profile_builder import UserProfileBuilder, contradiction_annulments
from tests.test_contradicao_escolha_unica import _rodar_tui
from caso3.questionnaire_data import OPTIONS_BY_ID, get_questionnaire
from caso3.weights_config import (
    NEGATIVE_REVIEW_FILTER_TAGS,
    POSITIVE_REVIEW_FILTER_TAGS,
)

SINGLE_CHOICE_QUESTION_IDS = get_questionnaire(1).single_choice_question_ids


class ParametrizacaoTest(unittest.TestCase):
    def test_nicho_pede_pouca_popularidade_e_nao_reviews_ruins(self) -> None:
        self.assertEqual(set(OPTIONS_BY_ID["Q3_A4"].filter_tags), {"LOW-POPULARITY", "LOW-REVIEW-VOLUME"})

    def test_so_q3_a2_e_q3_a3_tem_tag_de_review_entre_as_ordenacoes_e_sao_positivas(self) -> None:
        # No questionário 1, nenhuma alternativa de ordenação chega a ser anulada por contradição:
        # só Q3_A2/Q3_A3 têm tag de review, ambas positivas, e nenhuma questão anterior pede reviews.
        com_review = {
            o.option_id: set(o.filter_tags) & (NEGATIVE_REVIEW_FILTER_TAGS | POSITIVE_REVIEW_FILTER_TAGS)
            for o in OPTIONS_BY_ID.values()
            if o.question_id not in SINGLE_CHOICE_QUESTION_IDS
        }
        com_review = {k: v for k, v in com_review.items() if v}
        self.assertEqual(set(com_review), {"Q3_A2", "Q3_A3"})
        self.assertTrue(all(v <= POSITIVE_REVIEW_FILTER_TAGS for v in com_review.values()))


class DeteccaoTest(unittest.TestCase):
    def test_ordenacao_anterior_anula_escolha_unica_e_a_anulada_nao_anula_outras(self) -> None:
        # Q3_A3 (+) anula Q6_A4 (−); com a Q6_A4 fora, Q10_A2 e Q11_A1 (+) voltam a valer.
        self.assertEqual(
            contradiction_annulments(
                {6: "Q6_A4", 10: "Q10_A2", 11: "Q11_A1"},
                ranked_choices={3: (["Q3_A3", "Q3_A1", "Q3_A4", "Q3_A2"], set())},
            ),
            {"Q6_A4": 3},
        )

    def test_ordenacao_posterior_nao_anula_escolha_anterior(self) -> None:
        opcoes = dict(OPTIONS_BY_ID)
        opcoes["Q12_A1"] = replace(opcoes["Q12_A1"], filter_tags=("POSITIVE-REVIEWS",))
        # A Q6_A4 continua valendo; quem sai é a alternativa da ordenação posterior.
        ordem = (["Q12_A1", "Q12_A2", "Q12_A3", "Q12_A4"], set())
        self.assertEqual(contradiction_annulments({6: "Q6_A4"}, opcoes, ranked_choices={12: ordem}), {"Q12_A1": 6})



def _perfil(q3: str, **escolhas: int):
    """Respostas neutras (ordem 1,2,3,4), com a Q3 dada e a escolha única das questões dadas: _perfil("4,3,1,2", q6=4)."""
    esc = {int(k[1:]): v for k, v in escolhas.items()}
    rep = ";".join(f"{q}:{q3}" if q == 3 else f"{q}:{esc[q]}" if q in esc else f"{q}:1,2,3,4" for q in range(1, 13))
    return UserProfileBuilder().build_profile(parse_replay_submission(rep))


class PerfilTest(unittest.TestCase):
    def test_q3_positiva_em_2o_anula_q6_a4_e_a_q6_fica_sem_efeito(self) -> None:
        perfil = _perfil("4,3,1,2", q6=4)
        self.assertEqual(perfil.contradiction_annulments, {"Q6_A4": 3})
        self.assertNotIn("LOW-CRITICAL-ACCLAIM", perfil.positive_filter_tags)

    def test_q3_positiva_em_3o_nao_ativa_filtro_e_nao_anula(self) -> None:
        # A Q6_A4 continua valendo (e, pela regra do D, anula Q10_A1 e Q11_A1 da ordem neutra).
        self.assertEqual(_perfil("4,1,3,2", q6=4).contradiction_annulments, {"Q10_A1": 6, "Q11_A1": 6})

    def test_anulada_nao_ocupa_posicao_e_a_positiva_sobe_para_2o(self) -> None:
        self.assertEqual(_perfil("4,1,3,2!1", q6=4).contradiction_annulments, {"Q6_A4": 3})

    def test_replay_manual_q3_anula_q6_a4_e_q10_q11_voltam_a_valer(self) -> None:
        rep = "1:3,2,4,1;2:2,4,3,1!3,1;3:4,3,2,1!1;4:3,1,2,4!2,4;5:4,2,1,3;6:4,1,2,3!1,2,3;7:2,3,1,4!4;8:2,1,3,4!1,3,4;9:3,1,2,4!4;10:2,1,3,4!1,3,4;11:1,2,3,4!2,3,4;12:2,1,3,4!3,4"
        perfil = UserProfileBuilder().build_profile(parse_replay_submission(rep))
        self.assertEqual(perfil.contradiction_annulments, {"Q6_A4": 3})
        self.assertIn("VERY-POSITIVE-REVIEWS", perfil.positive_filter_tags)



AVISO_Q3 = "anulada automaticamente por causa da sua escolha na questão 3"


class ModoTextoTest(unittest.TestCase):
    def test_q3_na_ordem_padrao_bloqueia_q6_a4(self) -> None:
        # Q3 = 1,2,3,4: Q3_A2 (+) em 2º. Na Q6, "4" é recusado e Enter mantém a 1.
        entradas = ["", ""] * 5 + ["4", ""] + ["", ""] + [""] + ["", ""] + [""] + [""] + ["", ""]
        saida = io.StringIO()
        with mock.patch("builtins.input", side_effect=entradas), redirect_stdout(saida):
            s = submission_to_compact_string(_collect_text_mode_with_back_navigation())
        self.assertIn("6:1,2,3,4!2,3,4", s)
        self.assertIn(f"[{AVISO_Q3}]", saida.getvalue())


@unittest.skipUnless(sys.platform.startswith("linux"), "precisa de pty do Linux")
class TuiTest(unittest.TestCase):
    def test_q3_na_ordem_padrao_bloqueia_q6_a4_no_tui(self) -> None:
        teclas = [b"\r"] * 5 + [b"j", b"j", b"j", b"\r", b"k", b"\r"]  # Q1-Q5; Q6: 4 recusada, sobe p/ 3
        teclas += [b"\r"] * 6                                            # Q7-Q12
        self.assertIn("6:3,1,2,4!1,2,4;", _rodar_tui(teclas))


if __name__ == "__main__":
    unittest.main()
