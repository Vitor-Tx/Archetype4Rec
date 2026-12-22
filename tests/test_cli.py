"""interface/cli.py: modo texto, --replay e TUI."""
from __future__ import annotations

import io
import os
import select
import sys
import time
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

from interface.cli import _collect_text_mode_with_back_navigation, parse_replay_submission
from caso3.questionnaire_data import get_questionnaire

SINGLE_CHOICE_QUESTION_IDS = get_questionnaire(1).single_choice_question_ids

ROOT = Path(__file__).resolve().parent.parent
REPLAY_OK = ";".join(f"{q}:1,2,3,4" for q in range(1, 13))


def _resto(a_partir_de: int) -> list:
    """Enter em tudo da questão `a_partir_de` até a 12 (ordenação: ordem + anulação; escolha única: 1)."""
    return [x for q in range(a_partir_de, 13) for x in ([""] if q in SINGLE_CHOICE_QUESTION_IDS else ["", ""])]


def _texto(entradas: list):
    with mock.patch("builtins.input", side_effect=entradas), redirect_stdout(io.StringIO()):
        sub = _collect_text_mode_with_back_navigation()
    out = {}
    for r in sub.responses:
        ro = sorted(r.ranked_options, key=lambda o: o.position)
        out[r.question_id] = ([int(o.option_id.split("_A")[1]) for o in ro],
                              {int(o.option_id.split("_A")[1]) for o in ro if o.is_annulled})
    return out


class ModoTextoTest(unittest.TestCase):
    def test_enter_na_anulacao_mantem_as_anuladas_ao_voltar(self) -> None:
        r = _texto(["2 1 3 4", "1", "v", "", ""] + _resto(2))
        self.assertEqual(r[1], ([2, 1, 3, 4], {1}))

    def test_zero_limpa_as_anuladas(self) -> None:
        r = _texto(["", "1", "v", "", "0"] + _resto(2))
        self.assertEqual(r[1][1], set())

    def test_voltar_da_anulacao_guarda_a_ordem_digitada(self) -> None:
        r = _texto(["", "", "4 3 2 1", "v", "", "", "", ""] + _resto(3))
        self.assertEqual(r[2][0], [4, 3, 2, 1])


class ReplayInvalidoTest(unittest.TestCase):
    def test_anulada_fora_da_ordem(self) -> None:
        with self.assertRaises(ValueError):
            parse_replay_submission(REPLAY_OK.replace("1:1,2,3,4", "1:1,2,3,4!5", 1))

    def test_questao_fora_de_1_a_12(self) -> None:
        with self.assertRaises(ValueError):
            parse_replay_submission(REPLAY_OK + ";13:1,2,3,4")

    def test_json_com_questao_extra(self) -> None:
        import json
        d = {str(q): {"order": [1, 2, 3, 4], "annulled": []} for q in range(1, 14)}
        with self.assertRaises(ValueError):
            parse_replay_submission(json.dumps(d))

    def test_json_com_anulada_fora_da_ordem(self) -> None:
        import json
        d = {str(q): {"order": [1, 2, 3, 4], "annulled": []} for q in range(1, 13)}
        d["1"]["annulled"] = [5]
        with self.assertRaises(ValueError):
            parse_replay_submission(json.dumps(d))

    def test_strings_validas_continuam_aceitas(self) -> None:
        parse_replay_submission(REPLAY_OK.replace("1:1,2,3,4", "1:2,3,1,4!2,3", 1).replace("6:1,2,3,4", "6:2", 1))


@unittest.skipUnless(sys.platform.startswith("linux"), "precisa de pty do Linux")
class TuiTerminalPequenoTest(unittest.TestCase):
    """Encolher o terminal no meio do questionário não pode descartar as respostas."""

    def test_respostas_sobrevivem_a_terminal_pequeno(self) -> None:
        import fcntl
        import pty
        import struct
        import termios

        def tamanho(fd: int, linhas: int) -> None:
            fcntl.ioctl(fd, termios.TIOCSWINSZ, struct.pack("HHHH", linhas, 100, 0, 0))

        pid, fd = pty.fork()
        if pid == 0:  # filho: roda só o TUI e imprime a string de replay
            os.chdir(ROOT)
            os.environ["TERM"] = "xterm-256color"
            os.execvp(sys.executable, [sys.executable, "-c",
                      "from interface.cli import _run_curses_tui, submission_to_compact_string as s;"
                      "print('RESULT', s(_run_curses_tui()))"])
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
            tamanho(fd, 30)
            drenar(1.0)
            for teclas in (b"x", b"\r", b"\r"):  # Q1: anula a opção 1; confirma Q1 e Q2
                os.write(fd, teclas)
                drenar(0.2)
            tamanho(fd, 3)  # Q3 com terminal de 3 linhas
            drenar(0.3)
            os.write(fd, b"j")
            drenar(0.3)
            tamanho(fd, 30)
            drenar(0.3)
            for _ in range(10):  # Q3 a Q12
                os.write(fd, b"\r")
                drenar(0.2)
            drenar(1.5)
        finally:
            try:
                os.kill(pid, 9)
            except ProcessLookupError:
                pass
            os.waitpid(pid, 0)
            os.close(fd)
        texto = saida.decode("utf-8", "replace")
        self.assertIn("RESULT 1:2,3,4,1!1;2:1,2,3,4;3:1,2,3,4;", texto)
