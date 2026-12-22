"""Dataset congelado das personas (dados/personas/) e resultados do Caso 3 por questionário.

Pega edição acidental de ficha ou resposta (hash do manifesto), resposta ligada à ficha
errada e resultado que deixou de se reproduzir com as respostas guardadas.
"""
from __future__ import annotations

import json
import unittest
from pathlib import Path

from experimentos.personas_experiment import (
    ANSWER_FIELDS,
    _serialize_report,
    canonical_sha256,
    merge_persona,
)

ROOT = Path(__file__).resolve().parent.parent
PERSONAS_DIR = ROOT / "dados" / "personas"
MANIFEST = json.loads((PERSONAS_DIR / "manifesto.json").read_text(encoding="utf-8"))
MAPPING_PATH = ROOT / "dados" / "steam_tags_mapeadas.xlsx"
CATALOG_PATH = ROOT / "dados" / "catalogo_processado_tcc.csv"
HAS_DATA = MAPPING_PATH.exists() and CATALOG_PATH.exists()


def _load(rel: str) -> dict:
    return json.loads((PERSONAS_DIR / rel).read_text(encoding="utf-8"))


class DatasetCongeladoTest(unittest.TestCase):
    def test_todo_arquivo_bate_com_o_hash_do_manifesto(self):
        on_disk = {
            p.relative_to(PERSONAS_DIR).as_posix()
            for p in PERSONAS_DIR.rglob("*.json")
            if p.name != "manifesto.json"
        }
        self.assertEqual(on_disk, set(MANIFEST["sha256"]))
        for rel, expected in MANIFEST["sha256"].items():
            self.assertEqual(canonical_sha256(_load(rel)), expected, rel)

    def test_respostas_apontam_para_a_ficha_atual(self):
        for rel in MANIFEST["sha256"]:
            if rel.startswith("respostas/"):
                answers = _load(rel)
                ficha = _load(f"{answers['persona_id']}.json")
                self.assertEqual(answers["ficha_sha256"], canonical_sha256(ficha), rel)

    def test_fichas_e_respostas_q1_remontam_o_dataset_2_0(self):
        rebuilt = []
        for pid in ("P01", "P02", "P03", "P04"):
            answers = _load(f"respostas/caso3_q1/{pid}.json")
            rebuilt.append({
                **_load(f"{pid}.json"),
                "answers_call_id": answers["answers_call_id"],
                **{k: answers[k] for k in ANSWER_FIELDS},
            })
        self.assertEqual(canonical_sha256(rebuilt), MANIFEST["origem"]["sha256_canonical"])


class ResultadosCaso3Test(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.results = {
            int(p.parent.name[1:]): json.loads(p.read_text(encoding="utf-8"))
            for p in (ROOT / "casos" / "caso3").glob("q*/resultados.json")
        }

    def _persona(self, qid: int, pid: str) -> dict:
        return merge_persona(_load(f"{pid}.json"), _load(f"respostas/caso3_q{qid}/{pid}.json"))

    def test_cada_execucao_aponta_para_as_respostas_usadas(self):
        self.assertIn(1, self.results)
        for qid, res in self.results.items():
            self.assertEqual(res["questionnaire"], f"caso3_q{qid}")
            for run in res["persona_runs"]:
                persona = self._persona(qid, run["persona_id"])
                self.assertEqual(run["answers_sha256"], persona["answers_sha256"])
                self.assertEqual(run["replay_string"], persona["replay_string"])

    @unittest.skipUnless(HAS_DATA, "catálogo/planilha em dados/ ausentes")
    def test_caso3_reproduz_os_resultados_guardados(self):
        from caso3.pipeline import Case3RecommendationPipeline
        from caso3.submission import parse_replay_submission

        pipeline = Case3RecommendationPipeline.from_csv_files(
            mapping_csv_path=str(MAPPING_PATH), catalog_csv_path=str(CATALOG_PATH)
        )
        for qid, res in self.results.items():
            for run in res["persona_runs"]:
                with self.subTest(questionario=qid, persona=run["persona_id"]):
                    report = pipeline.recommend_from_submission(
                        parse_replay_submission(run["replay_string"], qid), top_k=10
                    )
                    serialized = _serialize_report(
                        report=report, target_archetypes=run["target_archetypes"]
                    )
                    self.assertEqual(serialized, run["case3_execution"])


if __name__ == "__main__":
    unittest.main()
