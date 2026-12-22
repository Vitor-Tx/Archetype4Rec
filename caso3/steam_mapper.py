from __future__ import annotations

import csv
import re
import xml.etree.ElementTree as ET
import zipfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, FrozenSet, Iterable, List, Optional, Set, Tuple


def _read_mapping_rows(file_path: Path) -> List[Dict[str, str]]:
    """Lê linhas de mapeamento tanto de arquivos .csv quanto de planilhas .xlsx nativas."""
    if file_path.suffix.lower() == ".xlsx":
        ns = {"s": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
        with zipfile.ZipFile(file_path) as z:
            shared_strings: List[str] = []
            if "xl/sharedStrings.xml" in z.namelist():
                ss_root = ET.fromstring(z.read("xl/sharedStrings.xml"))
                shared_strings = [
                    "".join(si.itertext()) for si in ss_root.findall("s:si", ns)
                ]
            sh_root = ET.fromstring(z.read("xl/worksheets/sheet1.xml"))
            raw_rows: List[Dict[str, str]] = []
            for row in sh_root.findall(".//s:row", ns):
                row_dict: Dict[str, str] = {}
                for c in row.findall("s:c", ns):
                    col = re.sub(r"\d+", "", c.attrib.get("r", ""))
                    t = c.attrib.get("t", "")
                    v = c.find("s:v", ns)
                    val = (v.text or "") if v is not None else ""
                    if t == "s" and val:
                        val = shared_strings[int(val)]
                    elif t == "inlineStr":
                        val = "".join(c.itertext())
                    row_dict[col] = val
                raw_rows.append(row_dict)
            if not raw_rows:
                return []
            headers = {col: name.strip() for col, name in raw_rows[0].items() if name}
            return [
                {headers[col]: val for col, val in r.items() if col in headers}
                for r in raw_rows[1:]
            ]

    with file_path.open(mode="r", encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def _normalize_steam_tag_key(raw_tag: str) -> str:
    """Normaliza o nome da tag original da Steam apenas para lookup case-insensitive."""
    return raw_tag.strip().lower()


def _parse_internal_tag_cell(cell_value: Optional[str]) -> FrozenSet[str]:
    """
    Converte uma célula separada por vírgulas (ex: 'COMBAT, MASTERY')
    em um frozenset de tags internas padronizadas em UPPERCASE.
    """
    if not cell_value:
        return frozenset()
    tags = {
        token.strip().upper()
        for token in cell_value.split(",")
        if token and token.strip()
    }
    return frozenset(tags)


@dataclass(frozen=True)
class SteamTagMappingEntry:
    """Representa uma linha válida da planilha steam_tags_mapeadas."""

    steam_tag: str
    game_count: int
    ctg_tags: FrozenSet[str] = field(default_factory=frozenset)
    mod_tags: FrozenSet[str] = field(default_factory=frozenset)
    semantic_tags: FrozenSet[str] = field(default_factory=frozenset)
    mod_filtros: FrozenSet[str] = field(default_factory=frozenset)

    @property
    def positive_filter_tags(self) -> FrozenSet[str]:
        """Filtros positivos/condicionais associados à tag (ex: LOW-DIFFICULTY, SHORT-PLAYTIME)."""
        return frozenset(t for t in self.mod_filtros if not t.startswith("EXCLUDE-"))

    @property
    def exclude_filter_tags(self) -> FrozenSet[str]:
        """Gatilhos de exclusão associados à tag (ex: EXCLUDE-PVP, EXCLUDE-HARDCORE)."""
        return frozenset(t for t in self.mod_filtros if t.startswith("EXCLUDE-"))


@dataclass(frozen=True)
class MappedGameTags:
    """
    Tags internas de um jogo da Steam. São conjuntos: uma tag interna conta uma única vez,
    mesmo que venha de várias tags da Steam. `tag_provenance` guarda essa origem só para auditoria.
    """

    raw_steam_tags: Tuple[str, ...]
    recognized_steam_tags: Tuple[str, ...]
    ignored_steam_tags: Tuple[str, ...]
    ctg_tags: FrozenSet[str]
    mod_tags: FrozenSet[str]
    semantic_tags: FrozenSet[str]
    positive_filter_tags: FrozenSet[str]
    exclude_markers: FrozenSet[str]
    tag_provenance: Dict[str, Tuple[str, ...]] = field(default_factory=dict)

    def has_ctg(self, tag: str) -> bool:
        return tag.upper() in self.ctg_tags

    def has_mod(self, tag: str) -> bool:
        return tag.upper() in self.mod_tags

    def has_positive_filter(self, tag: str) -> bool:
        tag_up = tag.upper()
        return tag_up in self.positive_filter_tags or tag_up in self.mod_tags

    def has_exclude_marker(self, tag: str) -> bool:
        return tag.upper() in self.exclude_markers


class SteamTagMapper:
    """
    Carrega `steam_tags_mapeadas` e traduz listas de tags brutas da Steam
    aplicando descarte de tags não mapeadas e deduplicação binária por jogo.
    """

    def __init__(self, entries: Iterable[SteamTagMappingEntry]) -> None:
        self._entries_by_key: Dict[str, SteamTagMappingEntry] = {}
        for entry in entries:
            key = _normalize_steam_tag_key(entry.steam_tag)
            if key:
                self._entries_by_key[key] = entry

    def get_entry(self, raw_steam_tag: str) -> Optional[SteamTagMappingEntry]:
        return self._entries_by_key.get(_normalize_steam_tag_key(raw_steam_tag))

    @classmethod
    def from_csv(cls, csv_path: str | Path) -> "SteamTagMapper":
        """
        Lê o arquivo CSV de mapeamento (`steam_tags_mapeadas`).
        Ignora automaticamente qualquer coluna extra (como `CONFIANCA`) e considera
        apenas: `steam_tag`, `game_count`, `CTG_TAGS`, `MOD_TAGS`, `SEMANTIC_TAGS`, `MOD_FILTROS`.
        """
        path = Path(csv_path)
        if not path.exists():
            raise FileNotFoundError(
                f"Arquivo de mapeamento de tags da Steam não encontrado: {path}"
            )

        entries: List[SteamTagMappingEntry] = []
        for row in _read_mapping_rows(path):
            if not row:
                continue
            raw_name = (row.get("steam_tag") or "").strip()
            if not raw_name:
                continue

            raw_count = (row.get("game_count") or "0").strip()
            try:
                game_count = int(float(raw_count))
            except ValueError:
                game_count = 0

            ctg_tags = _parse_internal_tag_cell(row.get("CTG_TAGS"))
            mod_tags = _parse_internal_tag_cell(row.get("MOD_TAGS"))
            semantic_tags = _parse_internal_tag_cell(row.get("SEMANTIC_TAGS"))
            mod_filtros = _parse_internal_tag_cell(row.get("MOD_FILTROS"))

            entries.append(
                SteamTagMappingEntry(
                    steam_tag=raw_name,
                    game_count=game_count,
                    ctg_tags=ctg_tags,
                    mod_tags=mod_tags,
                    semantic_tags=semantic_tags,
                    mod_filtros=mod_filtros,
                )
            )

        return cls(entries)

    def map_game_tags(self, raw_steam_tags: Iterable[str]) -> MappedGameTags:
        """
        Traduz as tags originais de um jogo da Steam para o contrato binário `MappedGameTags`.
        - Tags ausentes da planilha são registradas em `ignored_steam_tags` e descartadas.
        - Múltiplas tags originais que apontam para a mesma tag interna são unificadas em conjunto.
        """
        cleaned_raw: List[str] = [
            t.strip() for t in raw_steam_tags if t and t.strip()
        ]
        recognized: List[str] = []
        ignored: List[str] = []

        ctg_set: Set[str] = set()
        mod_set: Set[str] = set()
        semantic_set: Set[str] = set()
        pos_filter_set: Set[str] = set()
        exclude_set: Set[str] = set()
        provenance_acc: Dict[str, List[str]] = {}

        def _register_provenance(internal_tag: str, source_steam_tag: str) -> None:
            bucket = provenance_acc.setdefault(internal_tag, [])
            if source_steam_tag not in bucket:
                bucket.append(source_steam_tag)

        for raw_tag in cleaned_raw:
            entry = self.get_entry(raw_tag)
            if entry is None:
                ignored.append(raw_tag)
                continue

            recognized.append(entry.steam_tag)

            for tag in entry.ctg_tags:
                ctg_set.add(tag)
                _register_provenance(f"CTG:{tag}", entry.steam_tag)

            for tag in entry.mod_tags:
                mod_set.add(tag)
                _register_provenance(f"MOD:{tag}", entry.steam_tag)

            for tag in entry.semantic_tags:
                semantic_set.add(tag)
                _register_provenance(f"SEM:{tag}", entry.steam_tag)

            for tag in entry.positive_filter_tags:
                pos_filter_set.add(tag)
                _register_provenance(f"FLT:{tag}", entry.steam_tag)

            for tag in entry.exclude_filter_tags:
                exclude_set.add(tag)
                _register_provenance(f"EXC:{tag}", entry.steam_tag)

        frozen_provenance: Dict[str, Tuple[str, ...]] = {
            k: tuple(v) for k, v in provenance_acc.items()
        }

        return MappedGameTags(
            raw_steam_tags=tuple(cleaned_raw),
            recognized_steam_tags=tuple(recognized),
            ignored_steam_tags=tuple(ignored),
            ctg_tags=frozenset(ctg_set),
            mod_tags=frozenset(mod_set),
            semantic_tags=frozenset(semantic_set),
            positive_filter_tags=frozenset(pos_filter_set),
            exclude_markers=frozenset(exclude_set),
            tag_provenance=frozen_provenance,
        )