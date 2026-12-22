from __future__ import annotations

import argparse
import ctypes
import curses
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

from caso3.pipeline import Case3RecommendationPipeline, format_tcc_audit_report
from caso3.models import QuestionnaireSubmission
from caso3.profile_builder import resolve_answers
from caso3.questionnaire_data import DEFAULT_QUESTIONNAIRE_ID, QUESTIONNAIRES, get_questionnaire
from caso3.scoring_rules import ScoringRuleBook
from caso3.weights_config import MAX_ANNULMENTS_PER_QUESTION
from caso3.submission import (
    blocked_by_answers,
    make_question_response,
    normalize_single_choice,
    option_numbers,
    parse_replay_submission,
    submission_to_compact_string,
    submission_to_json_string,
)


def _auto_annul_text(cause_q: int) -> str:
    return f"anulada automaticamente por causa da sua escolha na questão {cause_q}"


def format_submission_log(submission: QuestionnaireSubmission) -> str:
    """
    Gera o log legível com a ordem das alternativas de cada questão (1º ao 4º lugar),
    indicando quais foram anuladas, mais as strings de replay (compacta e JSON).
    """
    lines: List[str] = []
    lines.append("=" * 88)
    lines.append("LOG DE RESPOSTAS DO QUESTIONÁRIO (ORDEM E ANULAÇÕES POR QUESTÃO)")
    lines.append("=" * 88)

    questionnaire = get_questionnaire(submission.questionnaire_id)
    questions_by_id = questionnaire.questions_by_id
    lines.append(f"Questionário {questionnaire.questionnaire_id}")

    resolved = resolve_answers(submission)
    for resp in sorted(submission.responses, key=lambda r: r.question_id):
        q = questions_by_id.get(resp.question_id)
        order_nums, annulled_nums = option_numbers(resp)
        pos_details = [
            f"{r.position}º=Opção {n}" if r.position is not None
            else f"Opção {n} [ANULADA: contradiz Q{r.contradiction_cause}]" if r.contradiction_cause is not None
            else f"Opção {n} [ANULADA]"
            for n, r in zip(order_nums, resolved[resp.question_id])
        ]

        annul_str = (
            ", ".join(f"Opção {n}" for n in annulled_nums)
            if annulled_nums
            else "Nenhuma"
        )
        prompt_short = (q.prompt[:58] + "...") if q and len(q.prompt) > 58 else (q.prompt if q else "")
        mode_tag = " [ESCOLHA ÚNICA - FILTRO/EXCLUSÃO]" if q and q.is_single_choice else ""
        lines.append(
            f"  Q{resp.question_id:02d}{mode_tag} ({prompt_short}):"
        )
        lines.append(
            f"      Ordem={order_nums} | Anuladas=[{annul_str}] -> ({' | '.join(pos_details)})"
        )

    compact_str = submission_to_compact_string(submission)
    json_str = submission_to_json_string(submission)

    lines.append("-" * 88)
    lines.append("REPLAY RÁPIDO (COPIE E COLE PARA REPETIR EXATAMENTE ESTAS RESPOSTAS):")
    lines.append(f"  - String Compacta : {compact_str}")
    lines.append(f"  - JSON Compacto   : {json_str}")
    lines.append("  - Comando:")
    q_arg = f" --questionario {questionnaire.questionnaire_id}"
    lines.append(f'      python3 -m interface.cli --replay "{compact_str}"{q_arg}')
    lines.append("=" * 88)
    return "\n".join(lines)


def _collect_text_mode_with_back_navigation(
    max_annulments_per_question: int = MAX_ANNULMENTS_PER_QUESTION,
    questionnaire_id: int = DEFAULT_QUESTIONNAIRE_ID,
) -> QuestionnaireSubmission:
    """Modo texto com possibilidade de retornar à questão anterior digitando 'v' ou 'voltar'."""
    questionnaire = get_questionnaire(questionnaire_id)
    questions = questionnaire.questions
    total_q = len(questions)
    saved_states: Dict[int, Tuple[List[int], Set[int]]] = {}
    q_idx = 0

    while q_idx < total_q:
        q = questions[q_idx]
        is_single = q.is_single_choice
        prev_order, prev_annul = saved_states.get(
            q.question_id,
            ([1, 2, 3, 4], {2, 3, 4} if is_single else set()),
        )
        print("\n" + "=" * 88)
        mode_banner = " [ESCOLHA ÚNICA: 1 OPÇÃO ESCOLHIDA, 3 ANULADAS]" if is_single else ""
        print(f"QUESTÃO {q.question_id}/{total_q}{mode_banner}: {q.prompt}")
        print("-" * 88)
        blocked = blocked_by_answers(q.question_id, saved_states, questionnaire_id)
        for opt in q.options:
            aviso = f"  [{_auto_annul_text(blocked[opt.option_number])}]" if opt.option_number in blocked else ""
            print(f"  [{opt.option_number}] {opt.text}{aviso}")
        print("-" * 88)
        if q_idx > 0:
            print("  (Dica: digite 'v' ou 'voltar' para retornar à questão anterior)")

        went_back = False
        if is_single:
            prev_chosen = prev_order[0]
            if prev_chosen in blocked:
                # shortcut: supõe ao menos 1 opção sem tag de review (vale nos 4 questionários), rever se mudarem as tags
                novo = next(n for n in (1, 2, 3, 4) if n not in blocked)
                print(f"  [!] A opção {prev_chosen} foi {_auto_annul_text(blocked[prev_chosen])}; "
                      f"escolha atual movida para a opção {novo}.")
                prev_chosen = novo
            while True:
                raw_choice = input(
                    f"Escolha UMA única opção (1, 2, 3 ou 4 — as outras 3 serão anuladas) [atual: {prev_chosen}]: "
                ).strip()
                if raw_choice.lower() in {"v", "voltar", "b", "back"}:
                    if q_idx > 0:
                        q_idx -= 1
                        went_back = True
                        break
                    print("  [!] Você já está na primeira questão.")
                    continue
                if not raw_choice:
                    chosen_num = prev_chosen
                    break
                if raw_choice in {"1", "2", "3", "4"}:
                    chosen_num = int(raw_choice)
                    if chosen_num in blocked:
                        print(f"  [!] A opção {chosen_num} foi {_auto_annul_text(blocked[chosen_num])}.")
                        continue
                    break
                print("  [!] Informe apenas 1 número entre 1, 2, 3 ou 4 (ou 'v' para voltar).")

            if went_back:
                continue

            ordered_nums, annulled_nums = normalize_single_choice(
                q.question_id, [chosen_num], set(), questionnaire_id
            )
            saved_states[q.question_id] = (ordered_nums, annulled_nums)
            q_idx += 1
            continue

        ordered_nums = list(prev_order)
        while True:
            default_hint = " ".join(str(x) for x in prev_order)
            raw_order = input(
                f"Digite a ordem de preferência das 4 opções [atual: {default_hint}]: "
            ).strip()
            if raw_order.lower() in {"v", "voltar", "b", "back"}:
                if q_idx > 0:
                    q_idx -= 1
                    went_back = True
                    break
                print("  [!] Você já está na primeira questão.")
                continue
            if not raw_order:
                ordered_nums = list(prev_order)
                break
            tokens = [t for t in raw_order.replace(",", " ").split() if t]
            if len(tokens) == 4 and all(t in {"1", "2", "3", "4"} for t in tokens):
                candidate_order = [int(t) for t in tokens]
                if len(set(candidate_order)) == 4:
                    ordered_nums = candidate_order
                    break
            print("  [!] Informe os números 1, 2, 3 e 4 sem repetição (ou 'v' para voltar).")

        if went_back:
            continue

        # As bloqueadas por contradição já estão anuladas e não contam no limite.
        annulled_nums: Set[int] = set(prev_annul) - set(blocked)
        while True:
            atuais = " ".join(str(n) for n in sorted(annulled_nums)) or "nenhuma"
            raw_annul = input(
                f"Anular até {max_annulments_per_question} opções desta questão? "
                f"(Números; Enter mantém [atual: {atuais}]; 0 = nenhuma; 'v' p/ voltar): "
            ).strip()
            if raw_annul.lower() in {"v", "voltar", "b", "back"}:
                if q_idx > 0:
                    saved_states[q.question_id] = (ordered_nums, annulled_nums)
                    q_idx -= 1
                    went_back = True
                    break
                print("  [!] Você já está na primeira questão.")
                continue
            if not raw_annul:
                candidate_set = annulled_nums
            elif raw_annul == "0":
                candidate_set = set()
            else:
                tokens = [t for t in raw_annul.replace(",", " ").split() if t]
                if not all(t in {"1", "2", "3", "4"} for t in tokens) or len(set(tokens)) > max_annulments_per_question:
                    print(f"  [!] Escolha no máximo {max_annulments_per_question} opções entre 1 e 4.")
                    continue
                candidate_set = {int(t) for t in tokens}
            if candidate_set & set(blocked):
                print(f"  [!] A opção {min(candidate_set & set(blocked))} já foi anulada automaticamente.")
                continue
            if not {1, 2, 3, 4} - candidate_set - set(blocked):
                print("  [!] Deixe ao menos 1 opção valendo nesta questão.")
                continue
            annulled_nums = candidate_set
            break

        if went_back:
            continue

        saved_states[q.question_id] = (ordered_nums, annulled_nums)
        q_idx += 1

    return QuestionnaireSubmission(responses=tuple(
        make_question_response(q.question_id, *saved_states[q.question_id])
        for q in questions
    ), questionnaire_id=questionnaire_id)


# Mouse no protocolo SGR do xterm (1006) com movimento enquanto o botão está pressionado (1002).
# Não usamos curses.mousemask/getmouse: com vários eventos na mesma leitura (arrasto rápido) o ncurses
# entrega o evento atrasado e perde os seguintes, e os cliques "param de funcionar".
_XTERM_MOUSE_ON = "\033[?1002h\033[?1006h"
_XTERM_MOUSE_OFF = "\033[?1006l\033[?1002l"
# No Windows o curses é o PDCurses (pacote windows-curses), que lê o mouse pela API do console, não por SGR.
_WINDOWS = sys.platform == "win32"


def _read_mouse(stdscr: Any) -> Optional[Tuple[int, int, bool]]:
    """Lê o evento de mouse depois do KEY_MOUSE; devolve (botão no padrão SGR: 0 = esquerdo, +32 = movimento,
    linha 0-based, soltou?). No Linux lê o resto de `ESC [ < botão ; x ; y (M|m)`."""
    if _WINDOWS:
        try:
            _, _, y, _, bstate = curses.getmouse()
        except curses.error:
            return None
        if bstate & curses.BUTTON1_PRESSED:
            return 0, y, False
        if bstate & curses.BUTTON1_RELEASED:
            return 0, y, True
        return None
    chars = ""
    while len(chars) < 16:
        ch = stdscr.getch()
        if ch in (ord("M"), ord("m")):
            try:
                button, _, y = (int(p) for p in chars.split(";"))
            except ValueError:
                return None
            return button, y - 1, ch == ord("m")
        if not (ord("0") <= ch <= ord("9") or ch == ord(";")):
            return None
        chars += chr(ch)
    return None


class _ConsoleMouseRecord(ctypes.Structure):
    """INPUT_RECORD do Win32 lido como MOUSE_EVENT_RECORD (a união começa no byte 4)."""

    _fields_ = [("event_type", ctypes.c_uint16), ("_pad", ctypes.c_uint16), ("x", ctypes.c_int16),
                ("y", ctypes.c_int16), ("buttons", ctypes.c_uint32), ("ctrl", ctypes.c_uint32),
                ("flags", ctypes.c_uint32)]


assert ctypes.sizeof(_ConsoleMouseRecord) == 20  # tamanho do INPUT_RECORD do Win32


def _read_windows_drag_event() -> Tuple[int, int, bool]:
    """Enquanto o botão está pressionado no Windows, lê o console direto: o mousemask do PDCurses remove
    BUTTON1_MOVED e o getmouse nunca reporta o movimento. Devolve no formato de _read_mouse."""
    kernel32 = ctypes.windll.kernel32
    handle = kernel32.GetStdHandle(-10)  # STD_INPUT_HANDLE, o mesmo console que o PDCurses lê
    rec, count = _ConsoleMouseRecord(), ctypes.c_uint32()
    while kernel32.ReadConsoleInputW(handle, ctypes.byref(rec), 1, ctypes.byref(count)):
        if rec.event_type != 2:  # só MOUSE_EVENT; teclas durante o arrasto são ignoradas
            continue
        if not rec.buttons & 1:  # botão esquerdo solto
            # Devolve a soltura à fila para o PDCurses também vê-la e não achar que o botão continua pressionado.
            kernel32.WriteConsoleInputW(handle, ctypes.byref(rec), 1, ctypes.byref(count))
            return 0, rec.y, True
        if rec.flags & 1:  # MOUSE_MOVED
            return 32, rec.y, False
    return 0, -1, True  # leitura falhou: encerra o arrasto sem mover nada


def _run_curses_tui(
    max_annulments_per_question: int = MAX_ANNULMENTS_PER_QUESTION,
    questionnaire_id: int = DEFAULT_QUESTIONNAIRE_ID,
) -> QuestionnaireSubmission:
    """
    Mini-TUI interativa com 'arrastar e soltar' via teclado (curses padrão do Python):
      - [↑ / ↓]    : Navega entre as posições (ou move o item quando segurado)
      - [ESPAÇO]   : Segura / Solta a alternativa para arrastá-la para cima ou para baixo
      - [X / DEL]  : Anula / Restaura a alternativa selecionada (máx. 2 por questão)
      - [B / ←]    : Retorna para a questão anterior (mantendo a ordem já escolhida)
      - [ENTER]    : Confirma a questão atual e avança para a próxima
      - Mouse      : arrastar e soltar reordena; clique anula/restaura (ordenação) ou escolhe (escolha única)
    """
    questionnaire = get_questionnaire(questionnaire_id)
    questions = questionnaire.questions
    single_ids = questionnaire.single_choice_question_ids

    def _toggle_annul(annulled: Set[int], opt_num: int, blocked: Dict[int, int]) -> str:
        if opt_num in blocked:
            return f"[!] A opção {opt_num} já foi {_auto_annul_text(blocked[opt_num])}."
        if opt_num in annulled:
            annulled.remove(opt_num)
        elif not {1, 2, 3, 4} - annulled - set(blocked) - {opt_num}:
            return "[!] Deixe ao menos 1 opção valendo nesta questão."
        elif len(annulled) >= max_annulments_per_question:
            return f"[!] Limite de {max_annulments_per_question} opções anuladas por questão atingido!"
        else:
            annulled.add(opt_num)
        return ""

    def _curses_loop(stdscr: Any) -> QuestionnaireSubmission:
        curses.curs_set(0)
        stdscr.keypad(True)
        if _WINDOWS:
            curses.mousemask(curses.ALL_MOUSE_EVENTS)  # o movimento vem de _read_windows_drag_event
            curses.mouseinterval(0)  # pressionar e soltar separados, senão o PDCurses junta em "clique"
        else:
            print(_XTERM_MOUSE_ON, end="", flush=True)
        if curses.has_colors():
            curses.start_color()
            curses.use_default_colors()
            curses.init_pair(1, curses.COLOR_CYAN, -1)     # Título / cabeçalho
            curses.init_pair(2, curses.COLOR_GREEN, -1)    # Item segurado (arrastando)
            curses.init_pair(3, curses.COLOR_RED, -1)      # Item anulado
            curses.init_pair(4, curses.COLOR_YELLOW, -1)   # Avisos / instruções

        total_q = len(questions)
        # Estado persistido por questão para permitir voltar e editar questões anteriores
        items_by_q: List[List[Tuple[int, str]]] = [
            [(opt.option_number, opt.text) for opt in q.options]
            for q in questions
        ]
        annulled_by_q: List[Set[int]] = [
            {2, 3, 4} if (q.is_single_choice) else set()
            for q in questions
        ]
        single_choice_cursor_by_q: Dict[int, int] = {}

        q_idx = 0
        while q_idx < total_q:
            q = questions[q_idx]
            is_single = q.is_single_choice
            items = items_by_q[q_idx]
            annulled_opt_nums = annulled_by_q[q_idx]
            cursor_idx = single_choice_cursor_by_q.get(q.question_id, 0) if is_single else 0
            grabbed = False
            drag_from: Optional[int] = None
            dragged = False
            status_msg = ""
            # Na TUI a escolha única é a opção sob o cursor: vai como ordem de 1 alternativa.
            blocked = blocked_by_answers(q.question_id, {
                qq.question_id: (
                    ([items_by_q[i][single_choice_cursor_by_q.get(qq.question_id, 0)][0]], set())
                    if qq.question_id in single_ids
                    else ([n for n, _ in items_by_q[i]], annulled_by_q[i])
                )
                for i, qq in enumerate(questions[:q_idx])
            }, questionnaire_id)
            if not is_single:
                # Bloqueadas por contradição já estão anuladas e não contam no limite.
                annulled_opt_nums -= set(blocked)
                if not {1, 2, 3, 4} - annulled_opt_nums - set(blocked):
                    annulled_opt_nums.clear()
            elif items[cursor_idx][0] in blocked:
                # shortcut: supõe ao menos 1 opção sem tag de review (vale nos 4 questionários), rever se mudarem as tags
                old = items[cursor_idx][0]
                cursor_idx = next(i for i, (n, _) in enumerate(items) if n not in blocked)
                status_msg = (f"[!] Opção {old} {_auto_annul_text(blocked[old])}; "
                              f"cursor movido para a opção {items[cursor_idx][0]}.")

            while True:
                if not is_single:
                    # Anuladas descem ao fim e as restantes sobem; o cursor segue a alternativa.
                    cur_item = items[cursor_idx]
                    items.sort(key=lambda it: it[0] in annulled_opt_nums or it[0] in blocked)
                    cursor_idx = items.index(cur_item)
                stdscr.erase()
                max_y, max_x = stdscr.getmaxyx()
                needed_rows = 6 + 2 * len(items) + 3  # cabeçalho + opções + rodapé (footer_y = 15)
                if max_y < needed_rows:
                    # Antes: opções sumiam ou o curses.error recomeçava tudo em modo texto, perdendo as respostas.
                    stdscr.addstr(0, 0, f"Aumente o terminal para pelo menos {needed_rows} linhas."[: max_x - 1])
                    stdscr.refresh()
                    stdscr.getch()
                    continue

                if is_single:
                    header = (
                        f" QUESTÃO {q.question_id}/{total_q} — ESCOLHA ÚNICA DE FILTRO/EXCLUSÃO (CASO 3 - TCC) "
                    )
                    controls_text = (
                        "Controles: [↑/↓ ou Clique] Escolher 1 Opção (as outras 3 são anuladas) | [B/←] Voltar Questão | [ENTER] Confirmar"
                    )
                else:
                    header = (
                        f" QUESTÃO {q.question_id}/{total_q} — ORDENAÇÃO INTERATIVA (CASO 3 - TCC) "
                    )
                    controls_text = (
                        "Controles: [↑/↓] Mover | [ESPAÇO/Arrastar] Segurar/Soltar | [X/Clique] Anular | [B/←] Voltar | [ENTER] Avançar"
                    )

                stdscr.addstr(
                    0, 0, header[: max_x - 1], curses.A_BOLD | curses.color_pair(1)
                )
                stdscr.addstr(1, 0, ("=" * min(88, max_x - 1)))
                stdscr.addstr(2, 0, q.prompt[: max_x - 1], curses.A_BOLD)
                stdscr.addstr(
                    4,
                    0,
                    controls_text[: max_x - 1],
                    curses.color_pair(4),
                )

                for idx, (opt_num, text) in enumerate(items):
                    row_y = 6 + idx * 2
                    is_selected = idx == cursor_idx

                    if is_single and opt_num in blocked:
                        prefix = "   > " if is_selected else "     "
                        pos_label = "[BLOQUEADA  ]"
                        status_tag = f"[{_auto_annul_text(blocked[opt_num])}] "
                        attr = curses.color_pair(3) | (curses.A_REVERSE if is_selected else curses.A_DIM)
                    elif is_single:
                        if is_selected:
                            prefix = "   > "
                            pos_label = "[ESCOLHIDA ✓]"
                            status_tag = ""
                            attr = curses.A_REVERSE | curses.A_BOLD | curses.color_pair(2)
                        else:
                            prefix = "     "
                            pos_label = "[ANULADA    ]"
                            status_tag = ""
                            attr = curses.color_pair(3) | curses.A_DIM
                    else:
                        is_annulled = opt_num in annulled_opt_nums or opt_num in blocked
                        pos_label = "BLOQUEADA" if opt_num in blocked else "ANULADA " if is_annulled else f"{idx + 1}º lugar"

                        if is_selected and grabbed:
                            prefix = " [ARRASTANDO ↕] "
                            attr = curses.A_REVERSE | curses.A_BOLD | curses.color_pair(2)
                        elif is_selected:
                            prefix = "   > "
                            attr = curses.A_REVERSE | curses.A_BOLD
                        else:
                            prefix = "     "
                            attr = curses.A_NORMAL

                        status_tag = f"[{_auto_annul_text(blocked[opt_num])}] " if opt_num in blocked else ""
                        if is_annulled and not is_selected:
                            attr |= curses.color_pair(3) | curses.A_DIM

                    line = f"{prefix}{pos_label}: {status_tag}(Opção {opt_num}) {text}"
                    stdscr.addstr(row_y, 0, line[: max_x - 1], attr)

                footer_y = min(max_y - 2, 15)
                back_hint = (
                    f" | Pressione [B] ou [←] para voltar à Questão {q.question_id - 1}"
                    if q_idx > 0
                    else ""
                )
                if is_single:
                    chosen_opt_num = items[cursor_idx][0]
                    annul_info = (
                        f"Modo Escolha Única (sem pesos): Opção {chosen_opt_num} ativa | Outras 3 opções anuladas automaticamente{back_hint}"
                    )
                else:
                    annul_info = (
                        f"Anuladas nesta questão: {len(annulled_opt_nums)}/{max_annulments_per_question}"
                        + (f" (+{len(blocked)} bloqueada(s) por contradição)" if blocked else "")
                        + back_hint
                    )
                stdscr.addstr(footer_y, 0, annul_info[: max_x - 1])
                if status_msg and footer_y + 1 < max_y:
                    stdscr.addstr(
                        footer_y + 1,
                        0,
                        status_msg[: max_x - 1],
                        curses.color_pair(3) | curses.A_BOLD,
                    )

                stdscr.refresh()
                if _WINDOWS and drag_from is not None:
                    key, windows_mouse = curses.KEY_MOUSE, _read_windows_drag_event()
                else:
                    key, windows_mouse = stdscr.getch(), None
                status_msg = ""

                if key in (curses.KEY_UP, ord("k"), ord("K")):
                    if cursor_idx > 0:
                        if grabbed and not is_single:
                            items[cursor_idx], items[cursor_idx - 1] = (
                                items[cursor_idx - 1],
                                items[cursor_idx],
                            )
                        cursor_idx -= 1
                elif key in (curses.KEY_DOWN, ord("j"), ord("J")):
                    if cursor_idx < len(items) - 1:
                        if grabbed and not is_single:
                            items[cursor_idx], items[cursor_idx + 1] = (
                                items[cursor_idx + 1],
                                items[cursor_idx],
                            )
                        cursor_idx += 1
                elif key == ord(" ") and not is_single:
                    grabbed = not grabbed
                elif key in (ord("x"), ord("X"), curses.KEY_DC) and not is_single:
                    status_msg = _toggle_annul(annulled_opt_nums, items[cursor_idx][0], blocked)
                elif key == curses.KEY_MOUSE:
                    mouse = windows_mouse or _read_mouse(stdscr)
                    if mouse is None or mouse[0] & ~32:  # só o botão esquerdo (com ou sem movimento)
                        continue
                    button, mouse_y, released = mouse
                    # Cada alternativa ocupa a linha 6 + 2*idx e a linha em branco abaixo dela.
                    hit = (mouse_y - 6) // 2 if 6 <= mouse_y < 6 + 2 * len(items) else None
                    if button & 32:
                        # Arrasto ao vivo: o item segurado (sempre em cursor_idx) acompanha o ponteiro.
                        if grabbed and drag_from is not None and hit is not None and hit != cursor_idx:
                            items.insert(hit, items.pop(cursor_idx))
                            cursor_idx, dragged = hit, True
                    elif not released:
                        drag_from, dragged = hit, False
                        if hit is not None and not is_single:
                            cursor_idx, grabbed = hit, True
                    else:
                        src = drag_from
                        was_dragged = dragged
                        drag_from, grabbed, dragged = None, False, False
                        if src is None or hit is None or was_dragged:
                            pass
                        elif src != hit:  # terminal sem eventos de movimento: move só ao soltar
                            if not is_single:  # escolha única não tem ordem: arrastar não faz nada
                                items.insert(hit, items.pop(src))
                                cursor_idx = hit
                        elif not is_single:
                            cursor_idx = hit
                            status_msg = _toggle_annul(annulled_opt_nums, items[hit][0], blocked)
                        elif items[hit][0] in blocked:
                            n = items[hit][0]
                            status_msg = f"[!] A opção {n} foi {_auto_annul_text(blocked[n])}."
                        else:
                            cursor_idx = hit
                elif key in (ord("b"), ord("B"), curses.KEY_LEFT):
                    if grabbed:
                        grabbed = False
                    if is_single:
                        single_choice_cursor_by_q[q.question_id] = cursor_idx
                    if q_idx > 0:
                        q_idx -= 1
                        break
                    else:
                        status_msg = "[!] Você já está na Questão 1."
                elif key in (curses.KEY_ENTER, 10, 13, curses.KEY_RIGHT) or (
                    is_single and key == ord(" ")
                ):
                    if grabbed and not is_single:
                        grabbed = False
                    elif is_single and items[cursor_idx][0] in blocked:
                        n = items[cursor_idx][0]
                        status_msg = f"[!] A opção {n} foi {_auto_annul_text(blocked[n])}."
                    else:
                        if is_single:
                            single_choice_cursor_by_q[q.question_id] = cursor_idx
                            chosen_opt_num = items[cursor_idx][0]
                            annulled_by_q[q_idx] = {
                                opt_num for opt_num, _ in items if opt_num != chosen_opt_num
                            }
                        q_idx += 1
                        break

        responses = []
        for idx, q in enumerate(questions):
            is_single = q.is_single_choice
            items = items_by_q[idx]
            annulled_opt_nums = annulled_by_q[idx]
            if is_single:
                chosen_idx = single_choice_cursor_by_q.get(q.question_id, 0)
                chosen_item = items[chosen_idx]
                ordered_items = [chosen_item] + [
                    it for i, it in enumerate(items) if i != chosen_idx
                ]
                annulled_opt_nums = {
                    opt_num for opt_num, _ in ordered_items[1:]
                }
            else:
                ordered_items = items
            responses.append(make_question_response(
                q.question_id, [opt_num for opt_num, _ in ordered_items], annulled_opt_nums
            ))

        return QuestionnaireSubmission(responses=tuple(responses), questionnaire_id=questionnaire_id)

    try:
        return curses.wrapper(_curses_loop)
    finally:
        if not _WINDOWS:
            print(_XTERM_MOUSE_OFF, end="", flush=True)  # senão o shell recebe lixo ao mover o mouse


def collect_interactive_submission(
    max_annulments_per_question: int = MAX_ANNULMENTS_PER_QUESTION,
    use_text_fallback: bool = False,
    questionnaire_id: int = DEFAULT_QUESTIONNAIRE_ID,
) -> QuestionnaireSubmission:
    """
    Executa a TUI de arrastar-e-soltar (curses) por padrão, ou cai automaticamente
    para o modo texto caso `--text-mode` seja passado ou o terminal não seja interativo.
    """
    if not use_text_fallback:
        try:
            return _run_curses_tui(
                max_annulments_per_question=max_annulments_per_question,
                questionnaire_id=questionnaire_id,
            )
        except curses.error as exc:
            print(f"[!] A interface interativa falhou ({exc}); usando o modo texto.")

    return _collect_text_mode_with_back_navigation(
        max_annulments_per_question=max_annulments_per_question,
        questionnaire_id=questionnaire_id,
    )


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Executa o questionário interativo (TUI drag-and-drop) ou replay para o Caso 3 do TCC."
    )
    parser.add_argument(
        "--mapping-csv",
        type=str,
        default="dados/steam_tags_mapeadas.xlsx",
        help="Caminho para a planilha/CSV steam_tags_mapeadas",
    )
    parser.add_argument(
        "--catalog-csv",
        type=str,
        default="dados/catalogo_processado_tcc.csv",
        help="Caminho para catalogo_processado_tcc.csv",
    )
    parser.add_argument(
        "--top-k",
        type=int,
        default=5,
        help="Quantidade de recomendações finais (padrão = 5)",
    )
    parser.add_argument(
        "--text-mode",
        action="store_true",
        help="Usa modo texto simples (input) em vez da TUI interativa de arrastar e soltar.",
    )
    parser.add_argument(
        "--replay",
        type=str,
        default=None,
        help="Reexecuta uma submissão anterior sem abrir o questionário (aceita string compacta, JSON ou caminho .json).",
    )
    parser.add_argument(
        "--questionario",
        type=int,
        choices=sorted(QUESTIONNAIRES),
        default=DEFAULT_QUESTIONNAIRE_ID,
        help=f"Questionário respondido (padrão = {DEFAULT_QUESTIONNAIRE_ID}, o original).",
    )
    parser.add_argument(
        "--log-file",
        type=str,
        default=None,
        help="Salva o log de respostas + relatório completo de auditoria no arquivo indicado.",
    )
    args = parser.parse_args()

    rule_book = ScoringRuleBook()
    if args.replay:
        replay_path = Path(args.replay.strip())
        replay = replay_path.read_text(encoding="utf-8") if replay_path.is_file() else args.replay
        submission = parse_replay_submission(replay, args.questionario)
    else:
        submission = collect_interactive_submission(
            max_annulments_per_question=rule_book.max_allowed_annulments,
            use_text_fallback=args.text_mode,
            questionnaire_id=args.questionario,
        )

    print("\nCarregando catálogo da Steam e processando recomendações...")
    pipeline = Case3RecommendationPipeline.from_csv_files(
        mapping_csv_path=Path(args.mapping_csv),
        catalog_csv_path=Path(args.catalog_csv),
        rule_book=rule_book,
    )
    report = pipeline.recommend_from_submission(submission, top_k=args.top_k)

    submission_log_str = format_submission_log(submission)
    audit_report_str = format_tcc_audit_report(report)
    full_output = f"\n{submission_log_str}\n\n{audit_report_str}"

    print(full_output)

    if args.log_file:
        out_path = Path(args.log_file)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(full_output.lstrip() + "\n", encoding="utf-8")
        print(f"\n[OK] Log e relatório salvos em: {out_path}")


if __name__ == "__main__":
    main()
