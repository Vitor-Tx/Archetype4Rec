"""Pontuação arquetípica dos jogos, desempate do dominante e score final.

Rodar a partir da raiz do repositório: python3 -m unittest
"""
from __future__ import annotations

import unittest
from dataclasses import replace

from caso3.catalog_loader import compute_intrinsic_game_archetypes
from caso3.filter_engine import FilterEngine
from caso3.pipeline import Case3RecommendationPipeline, _build_demo_submission
from caso3.models import ArchetypeId
from caso3.questionnaire_data import ARCHETYPE_MATRIX
from caso3.steam_mapper import MappedGameTags
from tests.test_caso3_caracterizacao import CATALOG_PATH, HAS_DATA, MAPPING_PATH


def _game_tags(semantic, mod=(), ctg=()) -> MappedGameTags:
    return MappedGameTags(
        raw_steam_tags=(), recognized_steam_tags=("x",), ignored_steam_tags=(),
        ctg_tags=frozenset(ctg), mod_tags=frozenset(mod), semantic_tags=frozenset(semantic),
        positive_filter_tags=frozenset(), exclude_markers=frozenset(),
    )


class PontuacaoArquetipicaDoJogoTest(unittest.TestCase):
    def test_nao_tem_amortecimento_de_esponja(self) -> None:
        # O fator é igual nos 4 arquétipos e o C_prox (cosseno) ignora escala: no CSV não muda nada.
        exp = ARCHETYPE_MATRIX[ArchetypeId.EXPLORER]
        sem = sorted(exp.semantic_tags)[:10]          # 10 > 8: no score do jogo haveria amortecimento
        mod = sorted(exp.mod_tags)[:2]
        ctg = sorted(exp.ctg_tags)[:1]
        scores, dom = compute_intrinsic_game_archetypes(_game_tags(sem, mod, ctg))
        self.assertEqual(scores[ArchetypeId.EXPLORER], 3 * 10 * (1 + 2) * (1 + 1))
        self.assertEqual(dom, ArchetypeId.EXPLORER)

    def test_desempate_do_dominante_por_n_sem_e_depois_n_mod(self) -> None:
        # Empate no score decide por N_sem, depois N_mod.
        h, s = ARCHETYPE_MATRIX[ArchetypeId.HERO], ARCHETYPE_MATRIX[ArchetypeId.SAGE]
        outros = lambda attr, a: set().union(*(getattr(d, attr) for k, d in ARCHETYPE_MATRIX.items() if k != a))  # noqa: E731
        h_sem = sorted(h.semantic_tags - outros("semantic_tags", ArchetypeId.HERO))
        s_sem = sorted(s.semantic_tags - outros("semantic_tags", ArchetypeId.SAGE))
        h_mod = sorted(h.mod_tags - outros("mod_tags", ArchetypeId.HERO))
        s_mod = sorted(s.mod_tags - outros("mod_tags", ArchetypeId.SAGE))
        h_ctg = sorted(h.ctg_tags - outros("ctg_tags", ArchetypeId.HERO))

        # Herói 3*1*(1+1)=6, Sábio 3*2=6: Sábio vence por N_sem
        scores, dom = compute_intrinsic_game_archetypes(_game_tags(h_sem[:1] + s_sem[:2], h_mod[:1]))
        self.assertEqual(scores[ArchetypeId.HERO], scores[ArchetypeId.SAGE])
        self.assertEqual(dom, ArchetypeId.SAGE)

        # Herói 3*1*(1+1 ctg)=6, Sábio 3*1*(1+1 mod)=6: mesmo N_sem, Sábio vence por N_mod
        scores, dom = compute_intrinsic_game_archetypes(_game_tags(h_sem[:1] + s_sem[:1], s_mod[:1], h_ctg[:1]))
        self.assertEqual(scores[ArchetypeId.HERO], scores[ArchetypeId.SAGE])
        self.assertEqual(dom, ArchetypeId.SAGE)


@unittest.skipUnless(HAS_DATA, "catálogo/planilha em dados/ ausentes")
class ScoreFinalTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.pipeline = Case3RecommendationPipeline.from_csv_files(MAPPING_PATH, CATALOG_PATH)
        cls.report = cls.pipeline.recommend_from_submission(_build_demo_submission(), top_k=10)

    def test_score_final_e_o_alinhamento_arquetipico(self) -> None:
        # Sem semântico base e sem bônus de filtro: filtros só decidem quem é candidato.
        for r in self.report.top_recommendations:
            with self.subTest(jogo=r.game.name):
                self.assertEqual(r.total_score, r.archetype_alignment_score)
                self.assertEqual(r.positive_filter_bonus_score, 0.0)

    def test_so_gratis_e_restricao_inviolavel(self) -> None:
        # Com filtros que nenhum jogo cumpre juntos, o relaxamento roda; mesmo assim jogo pago não entra.
        profile = replace(
            self.report.user_profile,
            positive_filter_tags={"FREE-TO-PLAY", "FREE-TO-PLAY-ONLY", "SHORT-PLAYTIME",
                                  "LONG-PLAYTIME", "VERY-POSITIVE-REVIEWS", "NEGATIVE-REVIEWS"},
            operational_flags=set(),
        )
        engine = FilterEngine()
        games = {g.app_id: g for g in self.pipeline.catalog}
        gta2 = engine.evaluate_game(games[12180], profile)  # pago
        self.assertFalse(gta2.passed_hard_exclusions)
        self.assertIn("FREE-TO-PLAY-ONLY", gta2.triggered_exclusions)
        result = engine.filter_catalog(self.pipeline.catalog, profile)
        self.assertTrue(result.relaxation_applied)
        self.assertTrue(all(g.is_free for g in result.eligible_games))


if __name__ == "__main__":
    unittest.main()
