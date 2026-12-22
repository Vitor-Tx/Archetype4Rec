from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Iterable, List, Set, Tuple

from caso3.catalog_loader import SteamGameRecord
from caso3.models import UserProfileVector
from caso3.weights_config import (
    ACTIVE_UPDATE_MIN_RELEASE_YEAR,
    ACTIVE_UPDATE_MIN_TOTAL,
    CREDIBLE_REVIEW_MIN_TOTAL,
    HIGH_POPULARITY_MIN_TOTAL,
    LOW_POPULARITY_MAX_TOTAL,
    MIN_CANDIDATES_TARGET,
    MIN_REVIEWS_BYPASS_TAGS,
    MIN_TOTAL_REVIEWS_DEFAULT,
    NEGATIVE_MAX_RATIO,
    NEUTRAL_MAX_RATIO,
    POSITIVE_MIN_RATIO,
    VERY_POSITIVE_MIN_RATIO,
    VERY_POSITIVE_MIN_TOTAL,
)


@dataclass(frozen=True)
class FilterConfig:
    """Parâmetros desacoplados para calibragem da camada de filtragem no TCC (importados de weights_config.py)."""

    min_candidates_target: int = MIN_CANDIDATES_TARGET
    min_total_reviews: int = MIN_TOTAL_REVIEWS_DEFAULT

    # Limiares de avaliação (pos_ratio normalizado em [0.0, 1.0] e volume de reviews)
    very_positive_min_ratio: float = VERY_POSITIVE_MIN_RATIO
    very_positive_min_total: int = VERY_POSITIVE_MIN_TOTAL
    positive_min_ratio: float = POSITIVE_MIN_RATIO
    neutral_max_ratio: float = NEUTRAL_MAX_RATIO
    negative_max_ratio: float = NEGATIVE_MAX_RATIO

    # Limiares de popularidade (baseados no total de avaliações na Steam)
    high_popularity_min_total: int = HIGH_POPULARITY_MIN_TOTAL
    low_popularity_max_total: int = LOW_POPULARITY_MAX_TOTAL

    # Limiares de proxies de metadados (Questões 3, 6, 10 e 11)
    credible_review_min_total: int = CREDIBLE_REVIEW_MIN_TOTAL
    active_update_min_release_year: int = ACTIVE_UPDATE_MIN_RELEASE_YEAR
    active_update_min_total: int = ACTIVE_UPDATE_MIN_TOTAL


@dataclass(frozen=True)
class GameFilterEvaluation:
    """Resultado auditável da avaliação de filtros para um único jogo."""

    app_id: int
    passed_hard_exclusions: bool
    triggered_exclusions: Tuple[str, ...]
    matched_positive_filters: Tuple[str, ...]
    unmatched_positive_filters: Tuple[str, ...]

    @property
    def positive_filter_match_count(self) -> int:
        return len(self.matched_positive_filters)


@dataclass(frozen=True)
class FilterPipelineResult:
    """Contrato de saída do motor de filtragem com estatísticas de funil."""

    eligible_games: List[SteamGameRecord]
    evaluations_by_app_id: Dict[int, GameFilterEvaluation]
    total_catalog_games: int
    survived_hard_exclusions_count: int
    survived_positive_filters_count: int
    relaxation_applied: bool
    relaxation_note: str


class FilterEngine:
    """
    Aplica a camada de filtros e exclusões (seção 3.2.2.5 do TCC), sem depender do
    cálculo semântico e arquetípico.
    """

    def __init__(self, config: FilterConfig | None = None) -> None:
        self.config = config or FilterConfig()

    def evaluate_game(
        self,
        game: SteamGameRecord,
        profile: UserProfileVector,
    ) -> GameFilterEvaluation:
        """Avalia um jogo contra os `exclude_tags` e `positive_filter_tags` do perfil."""
        triggered_exclusions: List[str] = []

        # 1. Verificação estrita de EXCLUDE-*
        for exc_tag in sorted(profile.exclude_tags):
            exc_up = exc_tag.upper()
            if self._game_triggers_exclusion(game, exc_up):
                triggered_exclusions.append(exc_up)

        passed_hard = len(triggered_exclusions) == 0

        # Aplica o piso de reviews (padrão = 200), a menos que o usuário tenha escolhido
        # opções de indiferença a reviews/popularidade ou busca por jogos underground/nicho.
        user_bypassed_min_reviews = bool(
            MIN_REVIEWS_BYPASS_TAGS.intersection(
                {f.upper() for f in profile.operational_flags}
                | {t.upper() for t in profile.positive_filter_tags}
            )
        )

        if (
            self.config.min_total_reviews > 0
            and not user_bypassed_min_reviews
            and game.total < self.config.min_total_reviews
        ):
            passed_hard = False
            triggered_exclusions.append(
                f"MIN-TOTAL-REVIEWS(<{self.config.min_total_reviews})"
            )

        # 2. Verificação de filtros positivos e metadados acionados no perfil
        active_pos_filters = self._extract_effective_positive_filters(profile)

        # "Só grátis" é restrição inviolável: o relaxamento conta tags e deixaria passar jogo pago.
        if "FREE-TO-PLAY-ONLY" in active_pos_filters and not game.is_free:
            passed_hard = False
            triggered_exclusions.append("FREE-TO-PLAY-ONLY")
        matched_pos: List[str] = []
        unmatched_pos: List[str] = []

        for pos_tag in sorted(active_pos_filters):
            if self._game_satisfies_positive_filter(game, pos_tag):
                matched_pos.append(pos_tag)
            else:
                unmatched_pos.append(pos_tag)

        return GameFilterEvaluation(
            app_id=game.app_id,
            passed_hard_exclusions=passed_hard,
            triggered_exclusions=tuple(triggered_exclusions),
            matched_positive_filters=tuple(matched_pos),
            unmatched_positive_filters=tuple(unmatched_pos),
        )

    def filter_catalog(
        self,
        catalog: Iterable[SteamGameRecord],
        profile: UserProfileVector,
    ) -> FilterPipelineResult:
        """
        Executa o funil de elegibilidade:
        Etapa A (Inviolável): Remove todos os jogos que acionam qualquer `EXCLUDE-*`.
        Etapa B: aplica os filtros positivos, com relaxamento progressivo até a meta de candidatos.
        """
        catalog_list = list(catalog)
        evaluations: Dict[int, GameFilterEvaluation] = {}
        hard_survivors: List[SteamGameRecord] = []

        for game in catalog_list:
            eval_res = self.evaluate_game(game, profile)
            evaluations[game.app_id] = eval_res
            if eval_res.passed_hard_exclusions:
                hard_survivors.append(game)

        active_pos_filters = self._extract_effective_positive_filters(profile)
        if not active_pos_filters:
            return FilterPipelineResult(
                eligible_games=hard_survivors,
                evaluations_by_app_id=evaluations,
                total_catalog_games=len(catalog_list),
                survived_hard_exclusions_count=len(hard_survivors),
                survived_positive_filters_count=len(hard_survivors),
                relaxation_applied=False,
                relaxation_note="Filtros positivos avaliados sem restrição eliminatória estrita.",
            )

        effective_target = min(self.config.min_candidates_target, len(hard_survivors))

        # Jogos que atendem 100% dos filtros positivos ativos
        strict_pos_survivors = [
            g
            for g in hard_survivors
            if len(evaluations[g.app_id].unmatched_positive_filters) == 0
        ]

        if len(strict_pos_survivors) >= effective_target:
            return FilterPipelineResult(
                eligible_games=strict_pos_survivors,
                evaluations_by_app_id=evaluations,
                total_catalog_games=len(catalog_list),
                survived_hard_exclusions_count=len(hard_survivors),
                survived_positive_filters_count=len(strict_pos_survivors),
                relaxation_applied=False,
                relaxation_note="Todos os candidatos eleitos cumpriram 100% dos filtros positivos e exclusões.",
            )

        # Relaxamento progressivo controlado (seção 3.2.2.5 do TCC):
        # Mantém EXCLUDE-* inviolável, mas reduz gradualmente a quantidade mínima exigida
        # de filtros positivos simultâneos até atingir ao menos `effective_target` (MIN_CANDIDATES_TARGET).
        max_matched = max(
            (evaluations[g.app_id].positive_filter_match_count for g in hard_survivors),
            default=0,
        )
        for required_matches in range(max_matched, 0, -1):
            partial_survivors = [
                g
                for g in hard_survivors
                if evaluations[g.app_id].positive_filter_match_count >= required_matches
            ]
            if len(partial_survivors) >= effective_target:
                return FilterPipelineResult(
                    eligible_games=partial_survivors,
                    evaluations_by_app_id=evaluations,
                    total_catalog_games=len(catalog_list),
                    survived_hard_exclusions_count=len(hard_survivors),
                    survived_positive_filters_count=len(partial_survivors),
                    relaxation_applied=True,
                    relaxation_note=(
                        f"Relaxamento controlado aplicado: exigidos >= {required_matches} de "
                        f"{len(active_pos_filters)} filtros positivos (EXCLUDE-* preservados integralmente)."
                    ),
                )

        return FilterPipelineResult(
            eligible_games=hard_survivors,
            evaluations_by_app_id=evaluations,
            total_catalog_games=len(catalog_list),
            survived_hard_exclusions_count=len(hard_survivors),
            survived_positive_filters_count=len(hard_survivors),
            relaxation_applied=True,
            relaxation_note=(
                "Nenhum candidato cumpriu filtros positivos simultâneos; "
                "mantidos todos os sobreviventes de EXCLUDE-*."
            ),
        )

    def _game_triggers_exclusion(
        self, game: SteamGameRecord, exclude_tag: str
    ) -> bool:
        """Verifica se o jogo possui a marcação EXCLUDE-* em MOD_FILTROS."""
        return game.mapped_tags.has_exclude_marker(exclude_tag)

    def _extract_effective_positive_filters(
        self, profile: UserProfileVector
    ) -> Set[str]:
        """
        Consolida filtros positivos de `profile.positive_filter_tags` e resolve conflitos
        mútuos (ex: NO-PRICE-PREFERENCE ou ativação simultânea de FREE-TO-PLAY e PAY-TO-PLAY).
        """
        filters = {t.upper() for t in profile.positive_filter_tags if t}
        flags = {f.upper() for f in profile.operational_flags if f}

        # Ausência explícita de preferência neutraliza filtros da mesma dimensão
        if (
            "NO-PRICE-PREFERENCE" in flags
            or "NO-PRICE-RESTRICTION" in flags
            or "NO-PRICE-PREFERENCE" in filters
            or "NO-PRICE-RESTRICTION" in filters
        ):
            filters.discard("FREE-TO-PLAY")
            filters.discard("FREE-TO-PLAY-ONLY")
            filters.discard("PAY-TO-PLAY")
            filters.discard("NO-PRICE-PREFERENCE")
            filters.discard("NO-PRICE-RESTRICTION")

        if (
            "FREE-TO-PLAY" in filters or "FREE-TO-PLAY-ONLY" in filters
        ) and "PAY-TO-PLAY" in filters:
            # Se ambos foram acionados em posições distintas do questionário, não restringe preço
            filters.discard("FREE-TO-PLAY")
            filters.discard("FREE-TO-PLAY-ONLY")
            filters.discard("PAY-TO-PLAY")

        if "NO-POPULARITY-PREFERENCE" in flags or "NO-POPULARITY-PREFERENCE" in filters:
            filters.discard("HIGH-PLAYER-COUNT")
            filters.discard("LOW-POPULARITY")
            filters.discard("LOW-REVIEW-VOLUME")
            filters.discard("NO-POPULARITY-PREFERENCE")

        if "NO-REVIEW-PREFERENCE" in flags or "NO-REVIEW-PREFERENCE" in filters:
            for rev_tag in (
                "VERY-POSITIVE-REVIEWS",
                "POSITIVE-REVIEWS",
                "NEUTRAL-REVIEWS",
                "NEGATIVE-REVIEWS",
                "VERY-NEGATIVE-REVIEWS",
                "HIGH-REVIEW-SCORE",
                "REVIEW-CREDIBILITY",
                "REVIEW-QUALITY",
                "CURATOR-APPROVED",
                "TRUSTED-RECOMMENDATIONS",
                "ALL-TIME-REVIEWS",
                "RECENT-REVIEWS",
                "NO-REVIEW-PREFERENCE",
            ):
                filters.discard(rev_tag)

        filters.discard("NO-ADDITIONAL-PREFERENCE")
        return filters

    def _game_satisfies_positive_filter(
        self, game: SteamGameRecord, filter_tag: str
    ) -> bool:
        """Verifica se um jogo atende a uma tag de filtro positivo ou de metadados da Steam."""
        tag = filter_tag.upper()

        # 1. Filtros de Preço (coluna `is_free` do catálogo)
        # Só `is_free`: a tag "Free to Play" da Steam é da comunidade e aparece em jogos pagos.
        if tag in {"FREE-TO-PLAY", "FREE-TO-PLAY-ONLY"}:
            return game.is_free
        if tag == "PAY-TO-PLAY":
            return not game.is_free

        # 2. Filtros de Recepção / Reviews (`review_score_description`, `pos_ratio`, `total`)
        desc_lower = game.review_score_description.lower()
        ratio = game.pos_ratio_normalized

        if tag in {
            "VERY-POSITIVE-REVIEWS",
            "HIGH-CRITICAL-ACCLAIM",
            "HIGH-REVIEW-SCORE",
            "HIGH-VALUE",
            "CURATOR-APPROVED",
            "TRUSTED-RECOMMENDATIONS",
        }:
            return (
                "overwhelmingly positive" in desc_lower
                or "very positive" in desc_lower
                or (
                    ratio >= self.config.very_positive_min_ratio
                    and game.total >= self.config.very_positive_min_total
                )
            )

        if tag in {"REVIEW-CREDIBILITY", "REVIEW-QUALITY"}:
            return (
                ratio >= self.config.positive_min_ratio
                and game.total >= self.config.credible_review_min_total
            )

        if tag in {"POSITIVE-REVIEWS", "ALL-TIME-REVIEWS", "RECENT-REVIEWS"}:
            return (
                "positive" in desc_lower
                or ratio >= self.config.positive_min_ratio
            )

        if tag == "ACTIVE-UPDATE":
            # release_date vazio (633 jogos) vira ano 0: data desconhecida não prova lançamento recente.
            release_year = int(game.release_date[:4]) if len(game.release_date) >= 4 and game.release_date[:4].isdigit() else 0
            return (
                game.mapped_tags.has_positive_filter("ACTIVE-UPDATE")
                or any(
                    r.lower() in {"early access", "games as a service"}
                    for r in game.raw_tags_list
                )
                or (
                    release_year >= self.config.active_update_min_release_year
                    and game.total >= self.config.active_update_min_total
                )
                or (
                    ratio >= self.config.positive_min_ratio
                    and game.total >= self.config.high_popularity_min_total
                )
            )

        if tag in {"NEUTRAL-REVIEWS", "LOW-CRITICAL-ACCLAIM"}:
            return (
                "mixed" in desc_lower
                or "negative" in desc_lower
                or ratio <= self.config.neutral_max_ratio
            )

        if tag in {"NEGATIVE-REVIEWS", "VERY-NEGATIVE-REVIEWS"}:
            return (
                "negative" in desc_lower
                or ratio <= self.config.negative_max_ratio
            )

        # 3. Filtros de Popularidade / Volume (`total` de reviews + tags mapeadas)
        if tag == "HIGH-PLAYER-COUNT":
            return (
                game.mapped_tags.has_positive_filter("HIGH-PLAYER-COUNT")
                or game.mapped_tags.has_mod("POPULARITY")
                or game.total >= self.config.high_popularity_min_total
            )

        if tag in {"LOW-POPULARITY", "LOW-REVIEW-VOLUME"}:
            return (
                game.mapped_tags.has_positive_filter("LOW-POPULARITY")
                or game.total <= self.config.low_popularity_max_total
            )

        # 4. Filtros de Modo de Jogo
        if tag == "SINGLEPLAYER":
            return game.mapped_tags.has_positive_filter("SINGLEPLAYER") or any(
                r.lower() == "singleplayer" for r in game.raw_tags_list
            )
        if tag == "MULTIPLAYER":
            return (
                game.mapped_tags.has_mod("MULTIPLAYER")
                or game.mapped_tags.has_positive_filter("MULTIPLAYER")
                or any("multiplayer" in r.lower() or "co-op" in r.lower() for r in game.raw_tags_list)
            )

        # 5. Filtros Positivos Mapeados em `MOD_FILTROS` / `MOD_TAGS`
        # (LOW-DIFFICULTY, LONG-PLAYTIME, SHORT-PLAYTIME, LOW-COMMITMENT, OPEN-WORLD, etc.)
        return game.mapped_tags.has_positive_filter(tag)