from __future__ import annotations

import argparse
import csv
import json
import os
from pathlib import Path
from typing import Any, Dict, List

from experimentos.personas_experiment import DEFAULT_PERSONAS_DIR, case3_results_path

def latex_escape(text: str) -> str:
    """Escapa caracteres especiais do LaTeX em nomes de jogos e textos."""
    replacements = {
        "\\": r"\textbackslash{}",
        "&": r"\&",
        "%": r"\%",
        "$": r"\$",
        "#": r"\#",
        "_": r"\_",
        "{": r"\{",
        "}": r"\}",
        "~": r"\textasciitilde{}",
        "^": r"\textasciicircum{}",
    }
    out = []
    for ch in str(text):
        out.append(replacements.get(ch, ch))
    return "".join(out)


def _export_csv(
    persona_runs: List[Dict[str, Any]],
    csv_path: Path,
) -> None:
    fieldnames = [
        "persona_id",
        "name",
        "group",
        "target_archetypes",
        "calc_dominant_top1",
        "calc_dominant_top2",
        "archetype_match_exact",
        "archetype_match_top2",
        "score_heroi",
        "score_bobo",
        "score_explorador",
        "score_sabio",
        "normal_questions_annulled_count",
        "survived_hard_exclusions",
        "survived_positive_filters",
        "top1_app_id",
        "top1_name",
        "top1_dominant_arch",
        "top1_c_prox",
        "top1_total_score",
        "top2_name",
        "top3_name",
        "replay_string",
    ]
    with csv_path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for r in persona_runs:
            c3 = r["case3_execution"]
            prof = c3["calculated_profile"]
            arch_s = prof["archetype_scores"]
            funnel = c3["filter_funnel"]
            top3 = c3["top_3_recommendations"]
            t1 = top3[0] if len(top3) > 0 else {}
            t2 = top3[1] if len(top3) > 1 else {}
            t3 = top3[2] if len(top3) > 2 else {}
            writer.writerow(
                {
                    "persona_id": r["persona_id"],
                    "name": r["name"],
                    "group": r["group"],
                    "target_archetypes": "+".join(r["target_archetypes"]),
                    "calc_dominant_top1": prof["dominant_archetype_top1"],
                    "calc_dominant_top2": "+".join(prof["dominant_archetypes_top2"]),
                    "archetype_match_exact": prof["archetype_match_exact"],
                    "archetype_match_top2": prof["archetype_match_top2"],
                    "score_heroi": arch_s.get("HERÓI", 0.0),
                    "score_bobo": arch_s.get("BOBO", 0.0),
                    "score_explorador": arch_s.get("EXPLORADOR", 0.0),
                    "score_sabio": arch_s.get("SÁBIO", 0.0),
                    "normal_questions_annulled_count": r.get(
                        "normal_questions_annulled_count", 0
                    ),
                    "survived_hard_exclusions": funnel["survived_hard_exclusions"],
                    "survived_positive_filters": funnel["survived_positive_filters"],
                    "top1_app_id": t1.get("app_id", ""),
                    "top1_name": t1.get("name", ""),
                    "top1_dominant_arch": t1.get("dominant_game_archetype", ""),
                    "top1_c_prox": t1.get("c_prox", ""),
                    "top1_total_score": t1.get("total_score", ""),
                    "top2_name": t2.get("name", ""),
                    "top3_name": t3.get("name", ""),
                    "replay_string": r["replay_string"],
                }
            )


def _export_markdown(
    personas_by_id: Dict[str, Dict[str, Any]],
    persona_runs: List[Dict[str, Any]],
    md_path: Path,
    questionnaire_id: int = 1,
) -> None:
    lines: List[str] = []
    lines.append(
        "# Relatório Consolidado — 4 Personas Puras Sintéticas no Caso 3 (Algoritmo Base)"
    )
    lines.append("")
    lines.append(
        "- **Modelo e Nível de Esforço:** `Gemini 4 Argon (High)` — chamadas *stateless* isoladas."
    )
    lines.append(
        "- **Catálogo Processado:** `53.357` jogos válidos da Steam (`dados/catalogo_processado_tcc.csv`)."
    )
    lines.append("")
    lines.append(
        "## 1. Tabela Resumo de Alinhamento Arquetípico e Recomendações (Top 3)"
    )
    lines.append("")
    lines.append(
        "| ID | Arquétipo Alvo | Arquétipo Calculado (Top 1 / Top 2) | Top 1 Recomendado ($C_{\\text{prox}}$ / Score) | Top 2 | Top 3 |"
    )
    lines.append(
        "| :--- | :--- | :--- | :--- | :--- | :--- |"
    )

    for r in persona_runs:
        c3 = r["case3_execution"]
        prof = c3["calculated_profile"]
        top3 = c3["top_3_recommendations"]
        t1 = top3[0] if len(top3) > 0 else {}
        t2 = top3[1] if len(top3) > 1 else {}
        t3 = top3[2] if len(top3) > 2 else {}

        target_str = " + ".join(r["target_archetypes"])
        calc_str = f"{prof['dominant_archetype_top1']} ({' + '.join(prof['dominant_archetypes_top2'])})"
        t1_str = (
            f"**{t1.get('name', 'N/A')}** ({t1.get('c_prox', 0):.3f} / {t1.get('total_score', 0):.1f})"
            if t1
            else "N/A"
        )
        lines.append(
            f"| `{r['persona_id']}` | {target_str} | {calc_str} | "
            f"{t1_str} | {t2.get('name', 'N/A')} | {t3.get('name', 'N/A')} |"
        )

    lines.append("")
    lines.append("---")
    lines.append("")
    lines.append(
        "## 2. Detalhamento Individual por Persona"
    )
    lines.append("")

    for r in persona_runs:
        pid = r["persona_id"]
        p_full = personas_by_id.get(pid, {})
        ficha = p_full.get("ficha", {})
        c3 = r["case3_execution"]
        prof = c3["calculated_profile"]
        funnel = c3["filter_funnel"]
        top3 = c3["top_3_recommendations"]

        lines.append(f"### {pid} — {r['name']} ({r['group_label']})")
        lines.append(
            f"- **Arquétipo Esperado:** `{' + '.join(r['target_archetypes'])}`"
        )
        lines.append(
            "- **Scores Arquetípicos Calculados:** "
            + ", ".join(f"`{k}: {v:.2f}`" for k, v in prof["archetype_scores"].items())
        )
        lines.append(f"- **Biografia:** {ficha.get('biography', '')}")
        lines.append(f"- **Hábitos:** {ficha.get('gaming_habits', '')}")
        lines.append(f"- **Restrições Estritas:** {ficha.get('hard_constraints', '')}")
        lines.append(
            f"- **Preço e Avaliações:** {ficha.get('price_and_review_pref', '')}"
        )
        lines.append(
            f"- **Replay Determinístico (`python3 -m interface.cli --questionario {questionnaire_id} --replay \"{r['replay_string']}\"`):** `{r['replay_string']}`"
        )
        lines.append(
            f"- **Funil de Filtragem:** `{funnel['total_catalog_games']}` total $\\rightarrow$ "
            f"`{funnel['survived_hard_exclusions']}` após restrições invioláveis (`EXCLUDE-*`, piso de reviews, só grátis) $\\rightarrow$ "
            f"`{funnel['survived_positive_filters']}` candidatos ({funnel['relaxation_note']})"
        )
        lines.append("- **Top 3 Jogos Recomendados (Caso 3):**")
        for rec in top3:
            lines.append(
                f"  1. **#{rec['rank']} {rec['name']}** (AppID `{rec['app_id']}`) — "
                f"Score (Alinhamento): `{rec['total_score']:.2f}` | Arq. Dominante: `{rec['dominant_game_archetype']}` | "
                f"$C_{{\\text{{prox}}}} = {rec['c_prox']:.4f}$ | "
                f"Grátis: `{'Sim' if rec['is_free'] else 'Não'}` | "
                f"Reviews: `{rec['review_score_description']}` ({rec['pos_ratio_pct']}%, {rec['total_reviews']} aval.)"
            )
        lines.append("")

    md_path.write_text("\n".join(lines), encoding="utf-8")


def _export_latex_tables(
    persona_runs: List[Dict[str, Any]],
    tex_path: Path,
) -> None:
    lines: List[str] = []
    lines.append(
        "% Tabelas geradas automaticamente por export_results.py (Padrão abnTeX2 / bsi.cls)"
    )
    lines.append("")

    # Tabela 1: Perfil Arquetípico Esperado vs Calculado e Top 1 do Caso 3
    lines.append(r"\begin{table}[htb]")
    lines.append(r"\footnotesize")
    lines.append(
        r"\caption[Alinhamento arquetípico e recomendações do Caso 3 para as 4 personas puras]{Alinhamento entre o arquétipo esperado e o perfil calculado pelo Algoritmo Base (Caso 3) para as 4 personas puras, acompanhado da recomendação principal (Top 1) e da Constante de Proximidade ($C_{\text{prox}}$).}"
    )
    lines.append(r"\label{tab-caso3-alinhamento-personas}")
    lines.append(r"\begin{tabular}{llp{2.4cm}p{2.8cm}p{4.2cm}rr}")
    lines.append(r"   \hline")
    lines.append(
        r"   \textbf{ID} & \textbf{Grupo} & \textbf{Arq. Esperado} & \textbf{Arq. Calculado (Top 2)} & \textbf{Jogo Recomendado (Top 1)} & \textbf{$C_{\text{prox}}$} & \textbf{Score} \\"
    )
    lines.append(r"   \hline")

    for r in persona_runs:
        c3 = r["case3_execution"]
        prof = c3["calculated_profile"]
        top3 = c3["top_3_recommendations"]
        t1 = top3[0] if top3 else {}

        pid = latex_escape(r["persona_id"])
        grp_short = "Pura"
        target_str = latex_escape(" + ".join(r["target_archetypes"]))
        calc_str = latex_escape(" + ".join(prof["dominant_archetypes_top2"]))
        game_name = latex_escape(t1.get("name", "N/A")[:38])
        c_prox = f"{t1.get('c_prox', 0.0):.3f}".replace(".", ",")
        score = f"{t1.get('total_score', 0.0):.1f}".replace(".", ",")

        lines.append(
            f"   {pid} & {grp_short} & {target_str} & {calc_str} & {game_name} & {c_prox} & {score} \\\\"
        )

    lines.append(r"   \hline")
    lines.append(r"\end{tabular}")
    lines.append(r"\legend{Fonte: Elaborada pelo autor (2026).}")
    lines.append(r"\end{table}")
    lines.append("")

    tex_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


_CORES_ARQUETIPOS = [
    ("HERÓI", "#dc2626"),
    ("BOBO", "#f59e0b"),
    ("EXPLORADOR", "#2563eb"),
    ("SÁBIO", "#10b981"),
]


def _barras_composicao(ax: Any, persona_runs: List[Dict[str, Any]]) -> None:
    """Barras empilhadas: participação (%) de cada arquétipo no vetor calculado pelo Caso 3, por persona."""
    pids = [f"{r['persona_id']} ({r['target_archetypes'][0]})" for r in persona_runs]
    bottoms = [0.0] * len(persona_runs)
    for arch_name, color in _CORES_ARQUETIPOS:
        pcts = []
        for r in persona_runs:
            scores = r["case3_execution"]["calculated_profile"]["archetype_scores"]
            total_s = sum(scores.values()) or 1.0
            pcts.append((scores.get(arch_name, 0.0) / total_s) * 100.0)
        ax.bar(pids, pcts, bottom=bottoms, label=arch_name, color=color, width=0.50)
        bottoms = [b + p for b, p in zip(bottoms, pcts)]


def _export_grade_composicao(out_path: Path) -> None:
    """Figura do TCC: a composição do vetor nos 4 questionários, em grade 2x2.

    Sem título interno (vai na legenda ABNT) e com a legenda das cores abaixo da grade, fora das barras.
    """
    os.environ.setdefault("MPLCONFIGDIR", "/tmp/matplotlib_tcc")
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, axes = plt.subplots(2, 2, figsize=(9, 7), dpi=300, sharey=True)
    for n, (ax, letra) in enumerate(zip(axes.flat, "abcd"), start=1):
        runs = json.loads(case3_results_path(n).read_text(encoding="utf-8"))["persona_runs"]
        _barras_composicao(ax, runs)
        ax.set_title(f"({letra}) Questionário {n}", fontsize=10)
        ax.set_ylim(0, 100)
        ax.grid(axis="y", linestyle="--", alpha=0.3)
        ax.tick_params(axis="x", labelsize=8)
    for ax in axes[:, 0]:
        ax.set_ylabel("Participação no vetor (%)", fontsize=9)
    handles, labels = axes[0, 0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="lower center", ncol=4, fontsize=9, frameon=False)
    fig.tight_layout(rect=(0, 0.05, 1, 1))
    fig.savefig(out_path)
    plt.close(fig)


def _export_charts(
    persona_runs: List[Dict[str, Any]],
    out_dir: Path,
) -> None:
    os.environ.setdefault("MPLCONFIGDIR", "/tmp/matplotlib_tcc")
    try:
        import matplotlib

        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        print("[AVISO] matplotlib não encontrado; pulando geração de gráficos PNG.")
        return

    # Composição do vetor arquetípico calculado por persona (P01 a P04)
    fig2, ax2 = plt.subplots(figsize=(8, 5), dpi=300)
    _barras_composicao(ax2, persona_runs)

    ax2.set_ylabel("Participação no Vetor Arquetípico do Jogador (%)", fontsize=10)
    ax2.set_xlabel("4 Personas Puras Sintéticas (P01–P04)", fontsize=10)
    ax2.set_title(
        "Composição do Vetor Arquetípico Extraído pelo Caso 3 por Persona Pura",
        fontsize=11,
        fontweight="bold",
    )
    ax2.set_ylim(0, 100)
    ax2.legend(loc="upper right", ncol=4, fontsize=9)
    ax2.grid(axis="y", linestyle="--", alpha=0.3)
    fig2.tight_layout()
    fig2.savefig(out_dir / "fig_alinhamento_arquetipos.png")
    plt.close(fig2)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Exporta resultados das 4 personas puras para Markdown, LaTeX (abnTeX2), CSV e PNG."
    )
    parser.add_argument(
        "--personas-dir",
        type=str,
        default=str(DEFAULT_PERSONAS_DIR),
        help="Pasta das fichas das personas (dados/personas).",
    )
    parser.add_argument(
        "--questionario",
        type=int,
        default=1,
        help="Questionário do Caso 3 cujos resultados exportar (padrão: 1).",
    )
    parser.add_argument(
        "--results-file",
        type=str,
        default=None,
        help="JSON de resultados do Caso 3 (padrão: casos/caso3/q<N>/resultados.json).",
    )
    parser.add_argument(
        "--out-dir",
        type=str,
        default=None,
        help="Diretório de saída (padrão: a pasta do JSON de resultados).",
    )
    parser.add_argument(
        "--grade-composicao",
        action="store_true",
        help="Só gera casos/caso3/fig_composicao_vetor_q1-q4.png (os 4 questionários em grade 2x2, figura do TCC).",
    )
    args = parser.parse_args()

    if args.grade_composicao:
        out_path = case3_results_path(1).parent.parent / "fig_composicao_vetor_q1-q4.png"
        _export_grade_composicao(out_path)
        print(f"Figura gerada: {out_path}")
        return

    results_path = Path(args.results_file) if args.results_file else case3_results_path(args.questionario)
    out_dir = Path(args.out_dir) if args.out_dir else results_path.parent
    out_dir.mkdir(parents=True, exist_ok=True)

    if not results_path.is_file():
        raise FileNotFoundError(
            f"Arquivo de resultados não encontrado em '{results_path}'."
        )

    personas_by_id: Dict[str, Dict[str, Any]] = {
        f.stem: json.loads(f.read_text(encoding="utf-8"))
        for f in Path(args.personas_dir).glob("P*.json")
    }

    res_data = json.loads(results_path.read_text(encoding="utf-8"))
    persona_runs = res_data.get("persona_runs", [])

    md_path = out_dir / "relatorio_personas_caso3.md"
    tex_path = out_dir / "tabelas_resultados.tex"
    csv_path = out_dir / "metricas_personas_caso3.csv"

    _export_markdown(
        personas_by_id, persona_runs, md_path, questionnaire_id=args.questionario
    )
    _export_latex_tables(persona_runs, tex_path)
    _export_csv(persona_runs, csv_path)
    _export_charts(persona_runs, out_dir)

    print("Artefatos exportados com sucesso:")
    print(f"  - Markdown Caso 3     : {md_path}")
    print(f"  - LaTeX (abnTeX2)     : {tex_path}")
    print(f"  - CSV Caso 3          : {csv_path}")
    print(f"  - Gráfico PNG         : {out_dir / 'fig_alinhamento_arquetipos.png'}")

if __name__ == "__main__":
    main()
