"""Contradição entre questões de escolha única."""
from __future__ import annotations

import io
import os
import select
import sys
import time
import unittest
from contextlib import redirect_stdout
from dataclasses import replace
from itertools import combinations
from unittest import mock

from interface.cli import (
    _collect_text_mode_with_back_navigation,
    parse_replay_submission,
    submission_to_compact_string,
)
from caso3.pipeline import Case3RecommendationPipeline, format_tcc_audit_report
from caso3.profile_builder import UserProfileBuilder, contradiction_annulments
from caso3.questionnaire_data import OPTIONS_BY_ID, get_questionnaire
from tests.test_caso3_caracterizacao import CATALOG_PATH, HAS_DATA, MAPPING_PATH
from tests.test_cli import ROOT
SINGLE_CHOICE_QUESTION_IDS = get_questionnaire(1).single_choice_question_ids


def _replay(**escolhas: int) -> str:
    """Respostas neutras (ordem 1,2,3,4), trocando a escolha única das questões dadas: _replay(q6=4).
    A Q3 fica 1,4,2,3: sem review positiva em 1º/2º, para não anular a Q6_A4."""
    esc = {3: "1,4,2,3", **{int(k[1:]): v for k, v in escolhas.items()}}
    return ";".join(f"{q}:{esc[q]}" if q in esc else f"{q}:1,2,3,4" for q in range(1, 13))


class DeteccaoTest(unittest.TestCase):
    def test_pares_contraditorios_sao_exatamente_os_quatro_medidos(self) -> None:
        opcoes = [o for o in OPTIONS_BY_ID.values() if o.question_id in SINGLE_CHOICE_QUESTION_IDS]
        pares = {
            (a.option_id, b.option_id)
            for a, b in combinations(sorted(opcoes, key=lambda o: o.question_id), 2)
            if a.question_id != b.question_id
            and contradiction_annulments({a.question_id: a.option_id, b.question_id: b.option_id})
        }
        self.assertEqual(pares, {("Q6_A4", "Q10_A1"), ("Q6_A4", "Q10_A2"),
                                 ("Q6_A4", "Q10_A3"), ("Q6_A4", "Q11_A1")})

    def test_questao_anterior_prevalece(self) -> None:
        self.assertEqual(contradiction_annulments({6: "Q6_A4", 10: "Q10_A2", 11: "Q11_A1"}),
                         {"Q10_A2": 6, "Q11_A1": 6})

    def test_escolha_anulada_nao_anula_outras(self) -> None:
        # Q11_A3 com tag negativa (catálogo de teste): contradiz Q10_A1, que já foi anulada pela Q6.
        opcoes = dict(OPTIONS_BY_ID)
        opcoes["Q11_A3"] = replace(opcoes["Q11_A3"], filter_tags=("NEGATIVE-REVIEWS",))
        self.assertEqual(contradiction_annulments({6: "Q6_A4", 10: "Q10_A1", 11: "Q11_A3"}, opcoes),
                         {"Q10_A1": 6})

    def test_positiva_antes_de_negativa_tambem_contradiz(self) -> None:
        # Nos dados reais a negativa (Q6_A4) vem sempre antes; o sentido inverso só com catálogo de teste.
        opcoes = dict(OPTIONS_BY_ID)
        opcoes["Q10_A4"] = replace(opcoes["Q10_A4"], filter_tags=("NEGATIVE-REVIEWS",))
        self.assertEqual(contradiction_annulments({6: "Q6_A3", 10: "Q10_A4"}, opcoes), {"Q10_A4": 6})


class PerfilTest(unittest.TestCase):
    def test_alternativa_anulada_inteira_como_se_nao_tivesse_tags(self) -> None:
        sub = parse_replay_submission(_replay(q6=4, q10=2, q11=1))
        perfil = UserProfileBuilder().build_profile(sub)
        vazias = dict(OPTIONS_BY_ID)
        for oid in ("Q10_A2", "Q11_A1"):
            vazias[oid] = replace(vazias[oid], ctg_tags=(), mod_tags=(), semantic_tags=(),
                                  filter_tags=(), exclude_tags=(), operational_flags=())
        esperado = UserProfileBuilder(options_catalog=vazias).build_profile(sub)
        self.assertEqual(perfil.contradiction_annulments, {"Q10_A2": 6, "Q11_A1": 6})
        self.assertEqual(replace(perfil, contradiction_annulments={}), esperado)
        self.assertIn("NEGATIVE-REVIEWS", perfil.positive_filter_tags)

    def test_questao_fica_sem_efeito_mesmo_sem_as_outras_anuladas(self) -> None:
        # Escolha única com as 4 alternativas não anuladas: vale a 1ª. Se ela for anulada pela regra,
        # a 2ª (Q10_A4, NO-REVIEW-PREFERENCE) não pode assumir o lugar.
        from caso3.models import QuestionResponse, QuestionnaireSubmission, RankedOptionInput
        q10 = QuestionResponse(question_id=10, ranked_options=tuple(
            RankedOptionInput(option_id=f"Q10_A{n}", position=p, is_annulled=False)
            for p, n in enumerate([2, 4, 1, 3], start=1)))
        respostas = tuple(q10 if r.question_id == 10 else r
                          for r in parse_replay_submission(_replay(q6=4, q11=3)).responses)
        perfil = UserProfileBuilder().build_profile(QuestionnaireSubmission(responses=respostas))
        self.assertEqual(perfil.contradiction_annulments, {"Q10_A2": 6})
        self.assertNotIn("NO-REVIEW-PREFERENCE", perfil.operational_flags)

    def test_replay_guarda_o_que_o_usuario_escolheu(self) -> None:
        s = submission_to_compact_string(parse_replay_submission(_replay(q6=4, q10=2)))
        self.assertIn("10:2,1,3,4!1,3,4", s)


@unittest.skipUnless(HAS_DATA, "catálogo/planilha em dados/ ausentes")
class RelatorioTest(unittest.TestCase):
    def test_relatorio_registra_alternativa_e_questao_que_causou(self) -> None:
        pipeline = Case3RecommendationPipeline.from_csv_files(MAPPING_PATH, CATALOG_PATH)
        report = pipeline.recommend_from_submission(parse_replay_submission(_replay(q6=4, q11=1)), top_k=3)
        texto = format_tcc_audit_report(report)
        self.assertIn("Q11_A1 anulada automaticamente (contradiz a escolha da questão 6)", texto)


AVISO = "anulada automaticamente por causa da sua escolha na questão 6"


class ModoTextoTest(unittest.TestCase):
    def test_opcao_contraditoria_nao_pode_ser_escolhida_e_padrao_vai_para_a_disponivel(self) -> None:
        ida = ["", "", "", "", "1 4 2 3", "", "", "", "", "", ""]        # Q1-Q5 (Q3 sem review + em 1º/2º), Q6 = 1
        ida += ["", "", "", "", "", ""]                                   # Q7, Q8, Q9, Q10 = 1
        volta = ["v", "v", "v", "v", "v", "4"]                            # Q11→Q10→Q9→Q8→Q7→Q6, Q6 = 4
        de_novo = ["", "", "", "", "", "1", ""]                           # Q7-Q9; Q10: "1" recusado, Enter
        fim = ["", "", ""]                                                # Q11 (Enter), Q12
        saida = io.StringIO()
        with mock.patch("builtins.input", side_effect=ida + volta + de_novo + fim), redirect_stdout(saida):
            s = submission_to_compact_string(_collect_text_mode_with_back_navigation())
        self.assertIn("6:4,1,2,3!1,2,3", s)
        self.assertIn("10:4,1,2,3!1,2,3", s)
        self.assertIn("11:2,1,3,4!1,3,4", s)
        self.assertIn(f"[{AVISO}]", saida.getvalue())  # na lista de opções
        self.assertIn("[!] A opção 1", saida.getvalue())


def _rodar_tui(teclas: list, questionario: int = 1) -> str:
    """Roda o TUI num pty de 30x160, envia as teclas e devolve a saída (inclui a linha RESULT com o replay)."""
    import fcntl
    import pty
    import struct
    import termios

    pid, fd = pty.fork()
    if pid == 0:
        os.chdir(ROOT)
        os.environ["TERM"] = "xterm-256color"
        os.execvp(sys.executable, [sys.executable, "-c",
                  "from interface.cli import _run_curses_tui, submission_to_compact_string as s;"
                  f"print('RESULT', s(_run_curses_tui(questionnaire_id={questionario})))"])
    saida = b""

    def drenar(segundos: float) -> None:
        nonlocal saida
        fim = time.time() + segundos
        while time.time() < fim:
            if select.select([fd], [], [], 0.05)[0]:
                try:
                    saida += os.read(fd, 65536)
                except OSError:
                    return

    try:
        fcntl.ioctl(fd, termios.TIOCSWINSZ, struct.pack("HHHH", 30, 160, 0, 0))
        drenar(1.0)
        for t in teclas:
            os.write(fd, t)
            drenar(0.2)
        drenar(1.5)
    finally:
        try:
            os.kill(pid, 9)
        except ProcessLookupError:
            pass
        os.waitpid(pid, 0)
        os.close(fd)
    return saida.decode("utf-8", "replace")


@unittest.skipUnless(sys.platform.startswith("linux"), "precisa de pty do Linux")
class TuiTest(unittest.TestCase):
    def test_opcao_contraditoria_nao_pode_ser_escolhida_no_tui(self) -> None:
        teclas = [b"\r"] * 2                               # Q1-Q2
        teclas += [b"j", b"x", b"k", b"k", b"x", b"\r"]     # Q3: anula A2 e A3 (sem review positiva em 1º/2º)
        teclas += [b"\r"] * 2 + [b"j", b"j", b"j", b"\r"]   # Q4-Q5; Q6 = opção 4
        teclas += [b"\r"] * 3                              # Q7-Q9
        teclas += [b"k", b"\r", b"j", b"\r"]               # Q10: cursor já na 4; sobe p/ 3 (bloqueada), Enter recusado
        teclas += [b"\r", b"\r"]                           # Q11 (cursor na 2), Q12
        texto = _rodar_tui(teclas)
        self.assertIn("6:4,1,2,3!1,2,3;7:1,2,3,4;8:1,2,3,4!2,3,4;9:1,2,3,4;10:4,1,2,3!1,2,3;11:2,1,3,4!1,3,4;", texto)
        self.assertIn("movido", texto)  # aviso de cursor movido (o curses pode pular os espaços do texto)


if __name__ == "__main__":
    unittest.main()
