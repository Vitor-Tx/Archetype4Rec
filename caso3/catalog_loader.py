from __future__ import annotations

import csv
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Tuple

from caso3.models import ArchetypeId
from caso3.questionnaire_data import ARCHETYPE_MATRIX
from caso3.steam_mapper import MappedGameTags, SteamTagMapper
from caso3.weights_config import (
    APPLY_ARCHETYPE_CTG_MULTIPLIER,
    CTG_MULTIPLIER_BASE,
    CTG_MULTIPLIER_STEP_PER_TAG,
    MOD_MULTIPLIER_BASE,
    MOD_MULTIPLIER_STEP_PER_TAG,
    SEMANTIC_BASE_POINTS,
)


def _parse_int(value: Optional[str], default: int = 0) -> int:
    if value is None or not str(value).strip():
        return default
    try:
        return int(float(str(value).strip()))
    except ValueError:
        return default


def _parse_float(value: Optional[str], default: float = 0.0) -> float:
    if value is None or not str(value).strip():
        return default
    try:
        return float(str(value).strip().replace(",", "."))
    except ValueError:
        return default


def _parse_bool_flag(value: Optional[str]) -> bool:
    if value is None:
        return False
    normalized = str(value).strip().lower()
    return normalized in {"1", "true", "t", "yes", "y", "sim"}


def _split_pipe_tags(tags_list_str: Optional[str]) -> Tuple[str, ...]:
    if not tags_list_str:
        return ()
    return tuple(t.strip() for t in tags_list_str.split("|") if t and t.strip())


_ARCHETYPE_BY_STR: Dict[str, ArchetypeId] = {
    "HERÓI": ArchetypeId.HERO,
    "HEROI": ArchetypeId.HERO,
    "HERO": ArchetypeId.HERO,
    "BOBO": ArchetypeId.JESTER,
    "JESTER": ArchetypeId.JESTER,
    "EXPLORADOR": ArchetypeId.EXPLORER,
    "EXPLORER": ArchetypeId.EXPLORER,
    "SÁBIO": ArchetypeId.SAGE,
    "SABIO": ArchetypeId.SAGE,
    "SAGE": ArchetypeId.SAGE,
}


def _parse_archetype_id(value: Optional[str]) -> Optional[ArchetypeId]:
    if not value:
        return None
    return _ARCHETYPE_BY_STR.get(value.strip().upper())


def compute_intrinsic_game_archetypes(
    mapped_tags: MappedGameTags,
) -> Tuple[Dict[ArchetypeId, float], Optional[ArchetypeId]]:
    """
    Calcula a pontuação arquetípica constante e imutável de um jogo nos 4 arquétipos
    (HERÓI, BOBO, EXPLORADOR, SÁBIO) e seu arquétipo dominante intrínseco,
    usando exclusivamente as tags mapeadas do próprio jogo:
      B_jogo(J, a) = 3 * N_sem(J, a) * (1 + N_mod(J, a)) * (1 + N_ctg(J, a))
    Sem amortecimento de esponja: o fator seria igual nos 4 arquétipos e o C_prox (cosseno)
    ignora escala, então não mudaria nada.
    Empate no maior score: vence quem tem mais N_sem, depois mais N_mod, depois mais N_ctg.
    """

    scores: Dict[ArchetypeId, float] = {}
    counts: Dict[ArchetypeId, Tuple[int, int, int]] = {}
    for arch_id in (
        ArchetypeId.HERO,
        ArchetypeId.JESTER,
        ArchetypeId.EXPLORER,
        ArchetypeId.SAGE,
    ):
        arch_def = ARCHETYPE_MATRIX[arch_id]
        n_sem = len(mapped_tags.semantic_tags.intersection(arch_def.semantic_tags))
        n_mod = len(mapped_tags.mod_tags.intersection(arch_def.mod_tags))
        n_ctg = len(mapped_tags.ctg_tags.intersection(arch_def.ctg_tags))
        counts[arch_id] = (n_sem, n_mod, n_ctg)
        if n_sem == 0:
            scores[arch_id] = 0.0
            continue

        sem_base = SEMANTIC_BASE_POINTS * float(n_sem)
        mod_mult = (
            MOD_MULTIPLIER_BASE + MOD_MULTIPLIER_STEP_PER_TAG * float(n_mod)
        )
        ctg_mult = (
            CTG_MULTIPLIER_BASE + CTG_MULTIPLIER_STEP_PER_TAG * float(n_ctg)
            if APPLY_ARCHETYPE_CTG_MULTIPLIER
            else 1.0
        )
        scores[arch_id] = round(
            sem_base * mod_mult * ctg_mult, 2
        )

    tied = top_tied_archetypes(scores)
    if not tied:
        max_score = max(scores.values(), default=0.0)
        dominant_arch = (
            max(scores, key=scores.__getitem__) if max_score > 0.0 else None
        )
    else:
        # Desempate em cascata: N_sem, depois N_mod, depois N_ctg.
        # Empate residual nos 3 critérios fica com o primeiro na ordem HERÓI, BOBO, EXPLORADOR, SÁBIO.
        dominant_arch = max(tied, key=counts.__getitem__)

    return scores, dominant_arch


def top_tied_archetypes(scores: Dict[ArchetypeId, float]) -> List[ArchetypeId]:
    """Arquétipos empatados no maior score (> 0), na ordem do dicionário; vazio se não há empate."""
    max_score = max(scores.values(), default=0.0)
    tied = [a for a, s in scores.items() if s == max_score]
    return tied if max_score > 0.0 and len(tied) > 1 else []


@dataclass(frozen=True)
class SteamGameRecord:
    """
    Representa um jogo do catálogo `catalogo_processado_tcc.csv` enriquecido
    com o perfil binário `MappedGameTags` e sua pontuação arquetípica constante/imutável.
    """

    app_id: int
    name: str
    release_date: str
    is_free: bool
    review_score: int
    review_score_description: str
    positive: int
    negative: int
    total: int
    pos_ratio: float
    raw_tags_list: Tuple[str, ...]
    mapped_tags: MappedGameTags
    score_heroi: float = 0.0
    score_bobo: float = 0.0
    score_explorador: float = 0.0
    score_sabio: float = 0.0
    arquetipo_dominante: Optional[ArchetypeId] = None

    @property
    def intrinsic_archetype_scores(self) -> Dict[ArchetypeId, float]:
        """Retorna o dicionário imutável de pontuações arquetípicas intrínsecas do jogo."""
        return {
            ArchetypeId.HERO: self.score_heroi,
            ArchetypeId.JESTER: self.score_bobo,
            ArchetypeId.EXPLORER: self.score_explorador,
            ArchetypeId.SAGE: self.score_sabio,
        }

    @property
    def pos_ratio_normalized(self) -> float:
        """
        Retorna a taxa de aprovação sempre na escala [0.0, 1.0],
        independentemente de o CSV armazenar 0.85 ou 85.0.
        """
        if self.pos_ratio > 1.0:
            return min(1.0, max(0.0, self.pos_ratio / 100.0))
        return min(1.0, max(0.0, self.pos_ratio))


class CatalogLoader:
    """
    Carrega o catálogo processado da Steam e injeta o mapeamento determinístico de tags.
    """

    def __init__(
        self,
        mapper: SteamTagMapper,
        require_at_least_one_mapped_tag: bool = True,
    ) -> None:
        self.mapper = mapper
        self.require_at_least_one_mapped_tag = require_at_least_one_mapped_tag

    def load_from_csv(self, catalog_csv_path: str | Path) -> List[SteamGameRecord]:
        """
        Lê `catalogo_processado_tcc.csv` com as colunas originais e as colunas
        pré-computadas de arquétipos imutáveis (`score_heroi`, `score_bobo`,
        `score_explorador`, `score_sabio`, `arquetipo_dominante`).
        """
        path = Path(catalog_csv_path)
        if not path.exists():
            raise FileNotFoundError(
                f"Arquivo de catálogo da Steam não encontrado: {path}"
            )

        with path.open(mode="r", encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f)
            return self.load_from_rows(reader)

    def load_from_rows(
        self, rows: Iterable[dict]
    ) -> List[SteamGameRecord]:
        records: List[SteamGameRecord] = []

        for row in rows:
            if not row:
                continue
            app_id = _parse_int(row.get("app_id"), default=-1)
            name = (row.get("name") or "").strip()
            if app_id < 0 or not name:
                continue

            raw_tags = _split_pipe_tags(row.get("tags_list"))
            mapped_tags = self.mapper.map_game_tags(raw_tags)

            if (
                self.require_at_least_one_mapped_tag
                and not mapped_tags.recognized_steam_tags
            ):
                continue

            has_precomputed_cols = (
                row.get("score_heroi") is not None
                and str(row.get("score_heroi")).strip() != ""
                and row.get("score_bobo") is not None
                and row.get("score_explorador") is not None
                and row.get("score_sabio") is not None
            )
            if has_precomputed_cols:
                s_heroi = _parse_float(row.get("score_heroi"), default=0.0)
                s_bobo = _parse_float(row.get("score_bobo"), default=0.0)
                s_explorador = _parse_float(
                    row.get("score_explorador"), default=0.0
                )
                s_sabio = _parse_float(row.get("score_sabio"), default=0.0)
                dom_arch = _parse_archetype_id(row.get("arquetipo_dominante"))
                if dom_arch is None:
                    # Recalcula para aplicar o mesmo desempate (N_sem, N_mod, N_ctg) do pré-cálculo
                    dom_arch = compute_intrinsic_game_archetypes(mapped_tags)[1]
            else:
                # Catálogo ainda sem as colunas pré-calculadas
                scores_map, dom_arch = compute_intrinsic_game_archetypes(
                    mapped_tags
                )
                s_heroi = scores_map[ArchetypeId.HERO]
                s_bobo = scores_map[ArchetypeId.JESTER]
                s_explorador = scores_map[ArchetypeId.EXPLORER]
                s_sabio = scores_map[ArchetypeId.SAGE]

            record = SteamGameRecord(
                app_id=app_id,
                name=name,
                release_date=(row.get("release_date") or "").strip(),
                is_free=_parse_bool_flag(row.get("is_free")),
                review_score=_parse_int(row.get("review_score"), default=0),
                review_score_description=(
                    row.get("review_score_description") or ""
                ).strip(),
                positive=_parse_int(row.get("positive"), default=0),
                negative=_parse_int(row.get("negative"), default=0),
                total=_parse_int(row.get("total"), default=0),
                pos_ratio=_parse_float(row.get("pos_ratio"), default=0.0),
                raw_tags_list=raw_tags,
                mapped_tags=mapped_tags,
                score_heroi=s_heroi,
                score_bobo=s_bobo,
                score_explorador=s_explorador,
                score_sabio=s_sabio,
                arquetipo_dominante=dom_arch,
            )
            records.append(record)

        return records