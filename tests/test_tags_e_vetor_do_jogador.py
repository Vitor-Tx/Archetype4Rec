"""Regras estruturais do questionário (questionnaire_data.py)."""
from __future__ import annotations

import unittest

from caso3.pipeline import _build_demo_submission, _make_question_response
from caso3.models import ArchetypeId, OptionData, QuestionData, QuestionnaireSubmission
from caso3.profile_builder import UserProfileBuilder
from caso3.questionnaire_data import (
    ARCHETYPE_MATRIX,
    EXCLUDE_TAGS_CATALOG,
    OPERATIONAL_FLAGS,
    OPTIONS_BY_ID,
)

ARCHETYPE_MOD_TAGS = frozenset().union(*(a.mod_tags for a in ARCHETYPE_MATRIX.values()))


class SeparacaoModFiltroTest(unittest.TestCase):
    """MOD-TAG é só a que pertence à matriz de arquétipos; filtros, exclusões e flags
    operacionais ficam em campos próprios."""

    def test_mod_tags_das_alternativas_sao_so_mod_tags_de_arquetipo(self) -> None:
        for opt in OPTIONS_BY_ID.values():
            with self.subTest(option=opt.option_id):
                self.assertLessEqual(set(opt.mod_tags), ARCHETYPE_MOD_TAGS)

    def test_flags_operacionais_ficam_em_campo_proprio(self) -> None:
        self.assertEqual(OPTIONS_BY_ID["Q5_A3"].operational_flags,
                         ("DIVERSIFY-RECOMMENDATIONS", "REDUCE-PREVIOUS-PREFERENCES"))
        for opt in OPTIONS_BY_ID.values():
            with self.subTest(option=opt.option_id):
                self.assertLessEqual(set(opt.operational_flags), OPERATIONAL_FLAGS)

    def test_nenhuma_tag_se_perde_na_separacao(self) -> None:
        # Q4_A1 tem MOD-TAG do Herói, filtros e exclusões (Apêndice A do TCC).
        q4a1 = OPTIONS_BY_ID["Q4_A1"]
        self.assertEqual(q4a1.mod_tags, ("FAST-PACE",))
        self.assertEqual(set(q4a1.filter_tags), {"FREE-TO-PLAY", "LOW-COMMITMENT", "LOW-DIFFICULTY", "SHORT-PLAYTIME"})
        self.assertEqual(set(q4a1.exclude_tags), {"EXCLUDE-COMPETITIVE", "EXCLUDE-HARDCORE", "EXCLUDE-MMO"})
        # MULTIPLAYER é ao mesmo tempo MOD-TAG do Bobo e filtro de modo de jogo.
        q1a1 = OPTIONS_BY_ID["Q1_A1"]
        self.assertEqual(q1a1.mod_tags, ("MULTIPLAYER",))
        self.assertIn("MULTIPLAYER", q1a1.filter_tags)
        self.assertTrue(all(t in EXCLUDE_TAGS_CATALOG for t in q4a1.exclude_tags))

    def test_perfil_demo_so_ativa_mod_tags_de_arquetipo(self) -> None:
        profile = UserProfileBuilder().build_profile(_build_demo_submission())
        self.assertLessEqual(profile.activated_mod_tags, ARCHETYPE_MOD_TAGS)


class DecaimentoSemanticoTest(unittest.TestCase):
    """O decaimento 1/2^n aplica-se da melhor para a pior posição de cada tag,
    então o resultado não depende da ordem em que as questões aparecem."""

    @staticmethod
    def _emotion_raw_score(q1_order, q9_order) -> float:
        # EMOTION só aparece em Q1_A3 e Q9_A1.
        responses = tuple(
            _make_question_response(r.question_id, q1_order) if r.question_id == 1
            else _make_question_response(r.question_id, q9_order) if r.question_id == 9
            else r
            for r in _build_demo_submission().responses
        )
        profile = UserProfileBuilder().build_profile(QuestionnaireSubmission(responses=responses))
        return profile.semantic_raw_net_scores["EMOTION"]

    def test_quarto_lugar_antes_do_primeiro_nao_rouba_o_valor_cheio(self) -> None:
        # Q1_A3 em 4º, Q9_A1 em 1º: 1º vale (3+2)/1 = 5; 4º vale (3-1)/2 = 1 -> 6
        self.assertEqual(self._emotion_raw_score([1, 2, 4, 3], [1, 2, 3, 4]), 6.0)

    def test_ordem_das_questoes_nao_importa(self) -> None:
        # Mesmas posições trocadas entre as questões dão o mesmo total.
        self.assertEqual(self._emotion_raw_score([3, 1, 2, 4], [2, 3, 4, 1]), 6.0)


class VetorArquetipicoDoJogadorTest(unittest.TestCase):
    """O vetor do jogador usado no C_prox segue a mesma estrutura do vetor do jogo:
    Σsem × (1 + Σ peso MOD) × (1 + Σ peso CTG)."""

    def test_ctg_multiplica_o_arquetipo_como_no_jogo(self) -> None:
        # Uma questão; só a alternativa 1 tem tags (todas do Herói) e fica em 1º lugar.
        hero_opt = OptionData("Q1_A1", 1, 1, "x", ctg_tags=("COMBAT-FIGHTING",),
                              mod_tags=("DIFFICULTY",), semantic_tags=("COMBAT",))
        options = (hero_opt,) + tuple(OptionData(f"Q1_A{n}", 1, n, "x") for n in (2, 3, 4))
        builder = UserProfileBuilder(
            questions_catalog={1: QuestionData(1, "x", options)},
            options_catalog={o.option_id: o for o in options},
        )
        sub = QuestionnaireSubmission(responses=(_make_question_response(1, [1, 2, 3, 4]),))
        hero = builder.build_profile(sub).archetype_evaluations[ArchetypeId.HERO]
        # sem: 3 + 2 = 5 | MOD: 1 + 1,0 = 2 | CTG: 1 + 1,0 = 2 -> 5 × 2 × 2 = 20
        self.assertEqual(hero.total_archetype_score, 20.0)
        # O alinhamento continua usando só sem × MOD (o CTG dele vem do jogo).
        self.assertEqual(hero.weighted_semantic_scores, {"COMBAT": 10.0})


if __name__ == "__main__":
    unittest.main()
