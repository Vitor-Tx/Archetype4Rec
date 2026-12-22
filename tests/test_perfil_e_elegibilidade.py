"""Anulação, posição efetiva e filtros: regras do perfil do jogador."""
from __future__ import annotations

import unittest
from dataclasses import replace

from caso3.catalog_loader import compute_intrinsic_game_archetypes
from caso3.filter_engine import FilterEngine
from caso3.models import ArchetypeId
from caso3.questionnaire_data import ARCHETYPE_MATRIX
from caso3.pipeline import Case3RecommendationPipeline, _build_demo_submission, format_tcc_audit_report
from tests.test_caso3_caracterizacao import CATALOG_PATH, HAS_DATA, MAPPING_PATH
from tests.test_pontuacao_e_score_final import _game_tags


class MatrizDeArquetiposTest(unittest.TestCase):
    def test_accessibility_pontua_so_para_o_bobo(self) -> None:
        # Quadro 1 do TCC: ACCESSIBILITY é SEMANTIC e MOD só do Bobo.
        scores, dom = compute_intrinsic_game_archetypes(_game_tags(["ACCESSIBILITY"]))
        self.assertEqual(scores[ArchetypeId.SAGE], 0)
        self.assertEqual(scores[ArchetypeId.JESTER], 3)
        self.assertEqual(dom, ArchetypeId.JESTER)

    def test_cada_semantic_tag_pertence_a_um_so_arquetipo(self) -> None:
        donos: dict = {}
        for arq, d in ARCHETYPE_MATRIX.items():
            for tag in d.semantic_tags:
                donos.setdefault(tag, []).append(arq.value)
        self.assertEqual({t: a for t, a in donos.items() if len(a) > 1}, {})


@unittest.skipUnless(HAS_DATA, "catálogo/planilha em dados/ ausentes")
class FunilDeElegibilidadeTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.pipeline = Case3RecommendationPipeline.from_csv_files(MAPPING_PATH, CATALOG_PATH)
        cls.report = cls.pipeline.recommend_from_submission(_build_demo_submission(), top_k=10)

    def test_relatorio_nomeia_as_tres_restricoes_inviolaveis(self) -> None:
        # O número já desconta o piso de reviews e o "só grátis", não só os EXCLUDE-*.
        texto = format_tcc_audit_report(self.report)
        self.assertNotIn("Sobreviventes após EXCLUDE-*", texto)
        self.assertIn("Após restrições invioláveis (EXCLUDE-*, piso de reviews, só grátis)", texto)
        self.assertIn("cortados por EXCLUDE-*", texto)
        self.assertIn("pelo piso de reviews", texto)

    def test_titulo_do_top_usa_o_top_k_pedido(self) -> None:
        self.assertIn("[3] TOP 10 RECOMENDAÇÕES", format_tcc_audit_report(self.report))

    def test_decomposicao_nao_mostra_parcelas_sempre_zero(self) -> None:
        # CTG, MOD e bônus de filtro são parcelas aditivas desligadas (0 em weights_config): só aparecem se != 0.
        texto = format_tcc_audit_report(self.report)
        linhas = [l for l in texto.splitlines() if "Decomposição" in l]
        self.assertTrue(linhas)
        for l in linhas:
            for parcela in ("CTG=", "MOD=", "Bônus Filtros="):
                self.assertNotIn(parcela, l)

    def test_jogo_sem_data_nao_conta_como_lancamento_recente(self) -> None:
        # 633 jogos têm release_date vazio; data desconhecida não prova atualização ativa.
        base = next(g for g in self.pipeline.catalog if g.app_id == 12180)
        sem_sinal = replace(base, raw_tags_list=(), mapped_tags=_game_tags(()), total=60, positive=30, negative=30)
        profile = replace(self.report.user_profile, positive_filter_tags={"ACTIVE-UPDATE"}, operational_flags=set())
        engine = FilterEngine()
        recente = engine.evaluate_game(replace(sem_sinal, release_date="2023-05-01"), profile)
        sem_data = engine.evaluate_game(replace(sem_sinal, release_date=""), profile)
        self.assertIn("ACTIVE-UPDATE", recente.matched_positive_filters)
        self.assertIn("ACTIVE-UPDATE", sem_data.unmatched_positive_filters)


@unittest.skipUnless(HAS_DATA, "catálogo/planilha em dados/ ausentes")
class PlanilhaSimetricaTest(unittest.TestCase):
    def test_tag_com_dois_papeis_no_arquetipo_aparece_nas_duas_colunas(self) -> None:
        # SEMANTIC ⇄ MOD (6 pares) e SEMANTIC ⇄ CTG (SURVIVAL).
        from caso3.steam_mapper import SteamTagMapper

        pares = {t for d in ARCHETYPE_MATRIX.values() for t in d.semantic_tags & (d.mod_tags | d.ctg_tags)}
        faltando = []
        for e in SteamTagMapper.from_csv(MAPPING_PATH)._entries_by_key.values():
            for t in pares:
                outra = e.mod_tags if t in ARCHETYPE_MATRIX_MOD else e.ctg_tags
                if (t in e.semantic_tags) != (t in outra):
                    faltando.append((e.steam_tag, t))
        self.assertEqual(faltando, [])


ARCHETYPE_MATRIX_MOD = {t for d in ARCHETYPE_MATRIX.values() for t in d.mod_tags}


class AnulacaoSobePosicaoTest(unittest.TestCase):
    """Alternativa anulada não ocupa posição; as restantes sobem."""

    @staticmethod
    def _perfil(q1_order, q1_annulled):
        from caso3.pipeline import _make_question_response
        from caso3.models import QuestionnaireSubmission
        from caso3.profile_builder import UserProfileBuilder
        responses = tuple(
            _make_question_response(1, q1_order, q1_annulled) if r.question_id == 1 else r
            for r in _build_demo_submission().responses
        )
        return UserProfileBuilder().build_profile(QuestionnaireSubmission(responses=responses))

    def test_anular_1o_e_2o_equivale_a_anular_os_ultimos(self) -> None:
        topo = self._perfil([2, 3, 1, 4], {2, 3})
        fim = self._perfil([1, 4, 2, 3], {2, 3})
        for campo in ("semantic_final_scores", "mod_max_positional_weights",
                      "ctg_max_positional_weights", "positive_filter_tags", "exclude_tags"):
            with self.subTest(campo=campo):
                self.assertEqual(getattr(topo, campo), getattr(fim, campo))

    def test_alternativa_que_sobe_para_o_1o_lugar_ativa_filtro(self) -> None:
        # Q1_A1 tem o filtro MULTIPLAYER; em 3º com 1º e 2º anulados, vira 1º lugar.
        self.assertIn("MULTIPLAYER", self._perfil([2, 3, 1, 4], {2, 3}).positive_filter_tags)


class ValidacaoDaSubmissaoTest(unittest.TestCase):
    """Respostas estruturalmente inválidas são recusadas."""

    @staticmethod
    def _validar(responses):
        from caso3.models import QuestionnaireSubmission
        from caso3.profile_builder import UserProfileBuilder
        UserProfileBuilder().validate_submission(QuestionnaireSubmission(responses=tuple(responses)))

    def test_mesma_alternativa_em_mais_de_uma_posicao(self) -> None:
        from caso3.pipeline import _make_question_response
        from caso3.profile_builder import QuestionnaireValidationError
        demo = _build_demo_submission().responses
        with self.assertRaises(QuestionnaireValidationError):
            self._validar([_make_question_response(1, [1, 1, 1, 1])] + list(demo[1:]))

    def test_questao_repetida(self) -> None:
        from caso3.profile_builder import QuestionnaireValidationError
        demo = _build_demo_submission().responses
        with self.assertRaises(QuestionnaireValidationError):
            self._validar(list(demo) + [demo[0]])

    def test_questao_faltando(self) -> None:
        from caso3.profile_builder import QuestionnaireValidationError
        with self.assertRaises(QuestionnaireValidationError):
            self._validar(_build_demo_submission().responses[:-1])

    def test_replay_com_questao_repetida(self) -> None:
        from interface.cli import parse_replay_submission
        replay = ";".join(f"{q}:1,2,3,4" for q in range(1, 13)) + ";1:4,3,2,1"
        with self.assertRaises(ValueError):
            parse_replay_submission(replay)


class MultiplicadorSemFallbackTest(unittest.TestCase):
    def test_erro_dentro_da_regra_do_multiplicador_aparece(self) -> None:
        # Um TypeError dentro da regra não pode cair em silêncio no multiplicador sem peso posicional.
        from caso3.profile_builder import UserProfileBuilder
        from caso3.scoring_rules import ScoringRuleBook

        def regra_quebrada(arch_def, mods, pesos=None):
            if pesos is not None:
                raise TypeError("bug na regra")  # sem pesos "funcionaria", e o fallback escondia o erro
            return 1.0

        builder = UserProfileBuilder(rule_book=ScoringRuleBook(archetype_multiplier_fn=regra_quebrada))
        with self.assertRaises(TypeError):
            builder.build_profile(_build_demo_submission())


if __name__ == "__main__":
    unittest.main()
