"""Testes de caracterização do Caso 3: congelam o comportamento usado no TCC.

Todos usam a submissão de demonstração de `caso3/pipeline.py`. Se um teste quebrar, a
mudança alterou o perfil, o funil ou o ranking.

Rodar a partir da raiz do repositório: python3 -m unittest
"""
from __future__ import annotations

import csv
import unittest
from dataclasses import replace
from pathlib import Path

from caso3.catalog_loader import _split_pipe_tags, compute_intrinsic_game_archetypes
from caso3.filter_engine import FilterEngine
from caso3.pipeline import Case3RecommendationPipeline, _build_demo_submission
from caso3.models import ArchetypeId
from caso3.profile_builder import UserProfileBuilder
from caso3.steam_mapper import SteamTagMapper

ROOT = Path(__file__).resolve().parent.parent
MAPPING_PATH = ROOT / "dados" / "steam_tags_mapeadas.xlsx"
CATALOG_PATH = ROOT / "dados" / "catalogo_processado_tcc.csv"
HAS_DATA = MAPPING_PATH.exists() and CATALOG_PATH.exists()


class PerfilDoUsuarioTest(unittest.TestCase):
    """Etapa 1: perfil construído a partir das respostas (não precisa do catálogo)."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.profile = UserProfileBuilder().build_profile(_build_demo_submission())

    def test_pontuacao_semantica_final_do_perfil_demo(self) -> None:
        # Já inclui decaimento 1/2^n, desconto da 4ª posição e a atenuação 0,5 do DIVERSIFY.
        self.assertEqual(
            self.profile.semantic_final_scores,
            {
                "ACCESSIBILITY": 1.875, "ADRENALINE": 2.0, "ATMOSPHERE": 4.375,
                "CHALLENGE": 4.28125, "CHAOS": 3.0, "COMPETITION": 2.0,
                "CONTEMPLATION": 2.25, "COOPERATION": 3.125, "COZY": 2.0,
                "CREATIVITY": 3.25, "DISCOVERY": 4.6953125, "EMOTION": 3.5,
                "EXISTENTIALISM": 3.5, "EXPERIMENTATION": 4.59375,
                "EXPLORATION": 4.59375, "HUMOR": 3.0, "IMMERSION": 4.71875,
                "INVESTIGATION": 2.5, "LORE": 2.75, "MANAGEMENT": 2.5,
                "MASTERY": 4.0625, "MYSTERY": 2.5, "NARRATIVE": 4.375,
                "PLANNING": 3.25, "PLAYFULNESS": 3.5, "POWER": 2.0,
                "PRECISION": 1.5, "SOCIAL": 3.125, "TRANQUILITY": 2.25,
            },
        )

    def test_filtros_exclusoes_e_flags_do_perfil_demo(self) -> None:
        self.assertEqual(
            sorted(self.profile.positive_filter_tags),
            [
                "ACTIVE-UPDATE", "CURATOR-APPROVED", "HIGH-CRITICAL-ACCLAIM",
                "HIGH-REVIEW-SCORE", "HIGH-VALUE", "LONG-PLAYTIME", "LOW-POPULARITY",
                "MULTIPLAYER", "POSITIVE-REVIEWS", "RECENT-REVIEWS",
                "TRUSTED-RECOMMENDATIONS", "VERY-POSITIVE-REVIEWS",
            ],
        )
        self.assertEqual(sorted(self.profile.exclude_tags), ["EXCLUDE-HIGH-TENSION", "EXCLUDE-HORROR"])
        self.assertEqual(
            sorted(self.profile.operational_flags),
            ["DIVERSIFY-RECOMMENDATIONS", "NO-ADDITIONAL-PREFERENCE", "REDUCE-PREVIOUS-PREFERENCES"],
        )

    def test_vetor_arquetipico_do_jogador_demo(self) -> None:
        totals = {
            arch: ev.total_archetype_score
            for arch, ev in self.profile.archetype_evaluations.items()
        }
        self.assertEqual(
            totals,
            {
                ArchetypeId.HERO: 138.6328125,
                ArchetypeId.JESTER: 101.765625,
                ArchetypeId.EXPLORER: 396.015625,
                ArchetypeId.SAGE: 103.25,
            },
        )


@unittest.skipUnless(HAS_DATA, "catálogo/planilha em dados/ ausentes")
class RankingDemoTest(unittest.TestCase):
    """Etapa 2: filtro + matching sobre o catálogo completo."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.pipeline = Case3RecommendationPipeline.from_csv_files(MAPPING_PATH, CATALOG_PATH)
        cls.report = cls.pipeline.recommend_from_submission(_build_demo_submission(), top_k=10)
        cls.by_app_id = {r.game.app_id: r for r in cls.report.top_recommendations}

    def test_jogo_gratis_e_so_quem_tem_is_free(self) -> None:
        # A tag "Free to Play" da Steam é da comunidade: 367 jogos a têm com is_free = FALSE.
        games = {g.app_id: g for g in self.pipeline.catalog}
        profile = replace(self.report.user_profile, positive_filter_tags={"FREE-TO-PLAY-ONLY"},
                          operational_flags=set())
        engine = FilterEngine()
        gta2 = engine.evaluate_game(games[12180], profile)  # tag F2P, is_free = FALSE
        self.assertEqual(gta2.matched_positive_filters, ())
        free_game = next(g for g in self.pipeline.catalog if g.is_free)
        self.assertEqual(engine.evaluate_game(free_game, profile).matched_positive_filters,
                         ("FREE-TO-PLAY-ONLY",))

    def test_quantidade_de_candidatos_apos_filtro(self) -> None:
        self.assertEqual(len(self.report.filter_result.eligible_games), 160)

    def test_top10_da_submissao_demo(self) -> None:
        top10 = [
            (r.game.app_id, r.game.name, round(r.total_score, 4))
            for r in self.report.top_recommendations
        ]
        self.assertEqual(
            top10,
            [
                (1541020, "Kakele Online - MMORPG", 291.6554),
                (1305310, "Drox Operative 2", 287.7147),
                (981430, "Gordian Quest", 280.8324),
                (994220, "NEOVERSE", 275.0232),
                (720620, "TaleSpire", 269.9231),
                (230230, "Divinity: Original Sin (Classic)", 268.7635),
                (333300, "ADOM (Ancient Domains Of Mystery)", 265.5214),
                (462770, "Pyre", 263.1852),
                (527230, "For The King", 258.8349),
                (1681840, "Abalon: Roguelike Tactics CCG", 256.4265),
            ],
        )

    def test_decomposicao_do_score_de_jogos_fixos(self) -> None:
        # (semântico base, alinhamento arquetípico, bônus de filtros, C_prox)
        # Semântico base e bônus ficam fora do score; o score é o alinhamento.
        expected = {
            1305310: (41.1297, 287.7147, 0.0, 0.9591),  # #2 Drox Operative 2
            994220: (49.9969, 275.0232, 0.0, 0.8759),   # #4 NEOVERSE
            527230: (43.5906, 258.8349, 0.0, 0.8629),   # #9 For The King
        }
        for app_id, parts in expected.items():
            with self.subTest(app_id=app_id):
                self.assertIn(app_id, self.by_app_id, "jogo saiu do Top 10")
                r = self.by_app_id[app_id]
                self.assertEqual(
                    (
                        round(r.base_semantic_score, 4),
                        round(r.archetype_alignment_score, 4),
                        round(r.positive_filter_bonus_score, 4),
                        round(r.archetype_proximity_constant, 4),
                    ),
                    parts,
                )


@unittest.skipUnless(HAS_DATA, "catálogo/planilha em dados/ ausentes")
class CatalogoPrecomputadoTest(unittest.TestCase):
    """As colunas score_* do CSV têm de bater com weights_config.py atual."""

    def test_colunas_de_arquetipo_batem_com_a_formula_atual(self) -> None:
        mapper = SteamTagMapper.from_csv(MAPPING_PATH)
        stale = []
        with CATALOG_PATH.open(encoding="utf-8-sig", newline="") as f:
            for row in csv.DictReader(f):
                scores, dom = compute_intrinsic_game_archetypes(
                    mapper.map_game_tags(_split_pipe_tags(row.get("tags_list")))
                )
                recomputed = (
                    f"{scores[ArchetypeId.HERO]:.2f}",
                    f"{scores[ArchetypeId.JESTER]:.2f}",
                    f"{scores[ArchetypeId.EXPLORER]:.2f}",
                    f"{scores[ArchetypeId.SAGE]:.2f}",
                    dom.value if dom is not None else "N/A",
                )
                stored = (
                    row["score_heroi"], row["score_bobo"], row["score_explorador"],
                    row["score_sabio"], row["arquetipo_dominante"],
                )
                if stored != recomputed:
                    stale.append(row["app_id"])
        self.assertEqual(
            stale, [],
            f"{len(stale)} jogos defasados: rode `python3 -m caso3.precompute_catalog_archetypes`",
        )


if __name__ == "__main__":
    unittest.main()
