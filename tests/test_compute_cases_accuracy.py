"""Abas por questionário, por posição e de repetição de títulos de compute_cases_accuracy (dados sintéticos)."""
from __future__ import annotations

import tempfile
import unittest
import zipfile
from pathlib import Path

from experimentos.compute_cases_accuracy import ARCH_ORDER, _tex, build_accuracy_workbook

FIELDS = ["caso", "teste_id", "persona_id", "persona_nome", "arquetipo_alvo_persona", "questionario",
          "posicao_ou_tipo", "is_bonus", "jogo_recomendado_pdf", "app_id", "nome_catalogo_steam",
          "arquetipo_dominante"]


def _rows() -> list:
    rows = []
    for i, arch in enumerate(ARCH_ORDER, start=1):
        for q in (1, 2):
            for pos in (1, 2, 3):
                # P01: Top 1 erra nos dois questionários e o jogo "10" se repete; demais personas acertam tudo
                hit = not (i == 1 and pos == 1)
                app = "10" if (i == 1 and pos == 1) else f"{i}{q}{pos}"
                rows.append(dict(zip(FIELDS, [
                    "Caso X", f"T{i}{q}", f"P0{i}", f"Nome {i}", arch, str(q), f"Top {pos}", "Não",
                    f"Jogo {app}", app, f"Jogo {app}", arch if hit else "N/A"])))
    rows.append({**rows[0], "posicao_ou_tipo": "Bônus", "is_bonus": "Sim"})  # bônus não entra
    return rows


class AbasNovasTest(unittest.TestCase):
    def test_questionario_posicao_e_repeticao(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            xlsx = Path(tmp) / "p.xlsx"
            build_accuracy_workbook(FIELDS, _rows(), xlsx, ("Caso X",), "Total", latex_path=xlsx.with_suffix(".tex"))
            with zipfile.ZipFile(xlsx) as zf:
                self.assertEqual(len([n for n in zf.namelist() if n.startswith("xl/worksheets/")]), 7)
            tex = xlsx.with_suffix(".tex").read_text(encoding="utf-8")
        # 2 questionários x 4 personas x 3 = 12 jogos por questionário, 1 erro (Top 1 da P01) em cada
        self.assertIn(r"Caso X & 91,7\% (11/12) & 91,7\% (11/12) \\", tex)
        # Top 1: 8 jogos, 2 erros; Top 2 e Top 3 sem erro
        self.assertIn(r"Caso X & 75,0\% (6/8) & 100,0\% (8/8) & 100,0\% (8/8) \\", tex)
        # P01: 6 recomendações, o jogo "10" duas vezes -> 5 títulos distintos; total 24 -> 23
        self.assertIn(r"Caso X & P01 & 6 & 5 \\", tex)
        self.assertIn(r"Caso X & Todas & 24 & 23 \\", tex)

    def test_escape_latex(self) -> None:
        self.assertEqual(_tex("A&B_1 50% #2 {x} ~^\\"),
                         r"A\&B\_1 50\% \#2 \{x\} \textasciitilde{}\textasciicircum{}\textbackslash{}")


if __name__ == "__main__":
    unittest.main()
