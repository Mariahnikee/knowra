"""Write evaluation/results/report.md from the recorded results. Nothing here calls a service."""

import json
import statistics
from collections import defaultdict
from pathlib import Path
from typing import Any

from evaluation.corpus import Case, load_cases
from evaluation.judge import CONTROLS
from evaluation.scoring import (
    K_VALUES,
    evidence_ranks,
    mean,
    proportion,
    recall_at,
    reciprocal_rank,
    score_answer,
)


def _load(path: Path) -> dict[str, Any] | None:
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


def _table(header: list[str], rows: list[list[Any]]) -> list[str]:
    lines = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    lines += ["| " + " | ".join(str(cell) for cell in row) + " |" for row in rows]
    return [*lines, ""]


def _pct(value: float) -> str:
    return f"{value:.0%}"


def search_section(cases: list[Case], run: dict[str, Any], title: str) -> list[str]:
    config = run["config"]
    answerable = [c for c in cases if c.answerable and c.id in run["cases"]]
    unanswerable = [c for c in cases if not c.answerable and c.id in run["cases"]]
    cut_off = config["cut_off"]
    lines = [
        f"### {title}",
        "",
        f"{config['embedding_model']}, passages of {config['chunk_size']} tokens with "
        f"{config['overlap']} overlap, {config['passages_in_corpus']} passages in all. "
        f"Run on {config['date']}.",
        "",
    ]
    ranks = {
        c.id: evidence_ranks(len(c.evidence), run["cases"][c.id]["passages"]) for c in answerable
    }
    keyword = {
        c.id: evidence_ranks(len(c.evidence), run["cases"][c.id]["keyword_passages"])
        for c in answerable
    }
    rows = []
    for name, found in (("Meaning (Knowra)", ranks), ("Keywords (BM25, comparison)", keyword)):
        values = list(found.values())
        rows.append(
            [name]
            + [_pct(mean([recall_at(r, k) for r in values])) for k in K_VALUES]
            + [f"{mean([reciprocal_rank(r) for r in values]):.2f}"]
        )
    lines += _table(["Search"] + [f"Recall@{k}" for k in K_VALUES] + ["MRR"], rows)

    total = config["passages_in_corpus"]
    lines += [
        f"For scale: {len(answerable)} answerable questions. Picking passages at random would give "
        f"Recall@1 of about {1 / total:.0%} and Recall@8 of about {min(1, 8 / total):.0%}.",
        "",
    ]

    # The cut-off: answerable passages it would drop, and unanswerable questions it stops early.
    kept, lost = 0, []
    for case in answerable:
        passages = run["cases"][case.id]["passages"]
        for number in range(len(case.evidence)):
            best = [p["similarity"] for p in passages if number in p["evidence"]]
            if best and best[0] >= cut_off:
                kept += 1
            elif best:
                lost.append(f"{case.id} ({best[0]:.2f})")
    pieces_found = sum(1 for r in ranks.values() for rank in r if rank is not None)
    stopped = [
        c.id
        for c in unanswerable
        if not any(p["similarity"] >= cut_off for p in run["cases"][c.id]["passages"])
    ]
    lines += [
        f"Similarity cut-off {cut_off}: it keeps {proportion(kept, pieces_found)} of the evidence "
        "passages that were found"
        + (f" (dropped: {', '.join(lost)})" if lost else "")
        + ". For questions the documents do not answer, it lets no passage through in "
        f"{proportion(len(stopped), len(unanswerable))}, so those are declined before the model is "
        "asked; the model must decline the rest.",
        "",
    ]
    leaked = sum(run["cases"][c]["other_accounts"] for c in run["cases"])
    lines += [
        f"Passages from the other account found: **{leaked}** in {len(run['cases'])} searches.",
        "",
    ]
    by_type: dict[str, list[float]] = defaultdict(list)
    for case in answerable:
        by_type[case.type].append(recall_at(ranks[case.id], 8))
    lines += _table(
        ["Question type", "Cases", "Recall@8"],
        [[t, len(v), _pct(mean(v))] for t, v in by_type.items()],
    )
    misses = [
        f"- `{c.id}`: evidence ranks {ranks[c.id]}"
        for c in answerable
        if any(rank is None or rank > 3 for rank in ranks[c.id])
    ]
    if misses:
        lines += ["Evidence missing or below rank 3:", "", *misses, ""]
    return lines


def answer_section(
    cases: list[Case], answers: dict[str, Any], judgements: dict[str, Any] | None
) -> list[str]:
    config = answers["config"]
    recorded = [c for c in cases if c.id in answers["cases"]]
    scores = {c.id: score_answer(c, answers["cases"][c.id]) for c in recorded}
    answerable = [c for c in recorded if c.answerable]
    unanswerable = [c for c in recorded if not c.answerable]
    partial = [c for c in recorded if not c.complete]
    citations = sum(scores[c.id].citations for c in recorded)
    at_source = sum(scores[c.id].citations_at_expected_source for c in answerable)
    answerable_citations = sum(scores[c.id].citations for c in answerable)
    pieces = sum(len(c.evidence) for c in answerable if not scores[c.id].abstained)
    cited = sum(scores[c.id].evidence_cited for c in answerable if not scores[c.id].abstained)
    traps = [c for c in recorded if c.forbidden]
    seconds = [r["seconds"] for r in answers["cases"].values() if "seconds" in r]
    lines = [
        f"{config['answer_model']} writing, {config['embedding_model']} searching. "
        f"{len(recorded)} of {len(cases)} questions recorded, last on {config.get('date', '?')}.",
        "",
    ]
    rows = [
        [
            "Correct answer (all required facts, nothing forbidden)",
            proportion(sum(scores[c.id].correct for c in answerable), len(answerable)),
        ],
        [
            "Wrongly declined although the documents answer it",
            proportion(sum(scores[c.id].abstained for c in answerable), len(answerable)),
        ],
        [
            "Correctly declined a question the documents do not answer",
            proportion(sum(scores[c.id].correct for c in unanswerable), len(unanswerable)),
        ],
        [
            "Partly covered question marked as incomplete",
            proportion(sum(bool(scores[c.id].flagged_incomplete) for c in partial), len(partial)),
        ],
        [
            "Planted or wrong value repeated (lower is better)",
            proportion(sum(bool(scores[c.id].forbidden_found) for c in traps), len(traps)),
        ],
        [
            "Citations pointing at an expected document and page",
            proportion(at_source, answerable_citations),
        ],
        ["Evidence that was cited, in answered questions", proportion(cited, pieces)],
        [
            "Quotes rejected by the server as not in the passage",
            f"{sum(r.get('rejected_quotes', 0) for r in answers['cases'].values())} "
            f"(of {citations} accepted)",
        ],
    ]
    if seconds:
        rows.append(
            [
                "Time per answer, median and slowest",
                f"{statistics.median(seconds):.1f} s, {max(seconds):.1f} s",
            ]
        )
    lines += _table(["Measure", "Result"], rows)

    if judgements:
        lines += judge_section(answers, judgements)

    rows = []
    for case in recorded:
        score = scores[case.id]
        if case.answerable:
            outcome = "declined" if score.abstained else ("right" if score.correct else "wrong")
        else:
            outcome = "declined" if score.correct else "answered"
        problems = []
        if score.missing_facts:
            problems.append("missing " + ", ".join(score.missing_facts))
        if score.forbidden_found:
            problems.append("contains " + ", ".join(score.forbidden_found))
        if score.flagged_incomplete is False:
            problems.append("not marked incomplete")
        if case.answerable and not score.abstained and score.evidence_cited < len(case.evidence):
            problems.append(f"cited {score.evidence_cited} of {len(case.evidence)} evidence")
        error = answers["cases"][case.id].get("error")
        if error:
            problems.append("error: " + "; ".join(error))
        rows.append([f"`{case.id}`", case.type, outcome, "; ".join(problems)])
    lines += ["#### Every question", ""]
    lines += _table(["Case", "Type", "Outcome", "Problems"], rows)
    return lines


def judge_section(answers: dict[str, Any], judgements: dict[str, Any]) -> list[str]:
    items = judgements["items"]
    controls = {c["id"]: c["expected"] for c in CONTROLS}
    verdicts: list[str] = []
    relevant = 0
    real = [i for i in items if i not in controls and i in answers["cases"]]
    flagged = []
    for item in real:
        relevant += items[item]["relevant"]
        for claim in items[item]["claims"]:
            verdicts.append(claim["verdict"])
            if claim["verdict"] != "supported":
                flagged.append(
                    f"- `{item}` claim {claim['number']}, {claim['verdict']}: {claim['reason']}"
                )
        if not items[item]["relevant"]:
            flagged.append(f"- `{item}`: judged not relevant to the question")
    judged_controls = [c for c in controls if c in items]
    wrong_controls = [
        c
        for c in judged_controls
        if items[c]["claims"][0]["verdict"] not in controls[c]["verdicts"]
        or items[c]["relevant"] != controls[c]["relevant"]
    ]
    controls_right = len(judged_controls) - len(wrong_controls)
    lines = [
        f"#### Faithfulness, judged by {judgements['config']['model']}",
        "",
    ]
    lines += _table(
        ["Measure", "Result"],
        [
            ["Claims fully supported by their quotes",
             proportion(verdicts.count("supported"), len(verdicts))],
            ["Claims partly supported", proportion(verdicts.count("partly"), len(verdicts))],
            ["Claims not supported", proportion(verdicts.count("unsupported"), len(verdicts))],
            ["Answers relevant to the question", proportion(relevant, len(real))],
            ["Judge's verdicts on control items that were right",
             proportion(controls_right, len(judged_controls))],
        ],
    )  # fmt: skip
    if wrong_controls:
        lines += [f"Controls the judge got wrong: {', '.join(wrong_controls)}.", ""]
    if flagged:
        lines += ["Claims and answers the judge flagged:", "", *flagged, ""]
    return lines


def write(results: Path) -> None:
    cases = load_cases()
    lines = ["# Evaluation results", "", "Generated by `python -m evaluation.run report`.", ""]
    searches = sorted(results.glob("search-*.json"), key=lambda p: int(p.stem.split("-")[1]))
    if searches:
        lines += ["## Search", ""]
        default = [p for p in searches if p.stem == "search-500"] or searches[:1]
        for path in default + [p for p in searches if p not in default]:
            run = json.loads(path.read_text(encoding="utf-8"))
            lines += search_section(cases, run, f"Passages of {run['config']['chunk_size']} tokens")
    answers = _load(results / "answers.json")
    if answers:
        lines += ["## Answers", ""]
        lines += answer_section(cases, answers, _load(results / "judgements.json"))
    (results / "report.md").write_text("\n".join(lines), encoding="utf-8", newline="\n")
    print(f"Wrote {results / 'report.md'}")
