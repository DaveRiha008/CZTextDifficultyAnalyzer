from __future__ import annotations
import csv
from dataclasses import dataclass
import json
from pathlib import Path

from analyzer import TextDifficultyAnalyzer


@dataclass
class GameTextItem:
    """Vstupní jednotka jednoho herního textu / kapitoly / úkolu."""
    text_id: str
    title: str
    text: str


def load_texts_from_folder(folder_path: str | Path) -> list[GameTextItem]:
    """Načte všechny .txt soubory ze složky (název souboru bez přípony = text_id)."""
    folder = Path(folder_path)
    items: list[GameTextItem] = []
    for file_path in sorted(folder.glob("*.txt")):
        content = file_path.read_text(encoding="utf-8").strip()
        if content:
            items.append(
                GameTextItem(
                    text_id=file_path.stem,
                    title=file_path.stem,
                    text=content,
                )
            )
    return items


def load_texts_from_csv(
    csv_path: str | Path,
    id_col: str = "text_id",
    title_col: str = "title",
    text_col: str = "text",
) -> list[GameTextItem]:
    """Načte herní texty z CSV tabulky."""
    path = Path(csv_path)
    items: list[GameTextItem] = []
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        for idx, row in enumerate(reader, start=1):
            text = (row.get(text_col) or "").strip()
            if not text:
                continue
            tid = (row.get(id_col) or f"text_{idx:03d}").strip()
            title = (row.get(title_col) or tid).strip()
            items.append(GameTextItem(text_id=tid, title=title, text=text))
    return items


def run_batch_analysis(
    items: list[GameTextItem],
    analyzer: TextDifficultyAnalyzer,
    output_csv_path: str | Path = "output/texts_metrics.csv",
    output_audit_json_path: str | Path = "output/texts_audit.json",
) -> None:
    """
    Analyzuje všechny zadané texty a uloží:
    1) Přehledovou CSV tabulku metrik (s UTF-8 BOM pro přímé otevření v českém Excelu),
    2) Kompletní JSON audit s rozpisem všech pojmů P1–P5 pro každý text.
    """
    csv_path = Path(output_csv_path)
    json_path = Path(output_audit_json_path)
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    json_path.parent.mkdir(parents=True, exist_ok=True)

    fieldnames = [
        "text_id",
        "title",
        "word_count_N",
        "sentence_count_S",
        "finite_verbs_Vfin",
        "syllable_count",
        "unique_lemmas",
        "avg_sentence_len_V",
        "avg_clause_len_U",
        "avg_word_syllables",
        "repetition_index_Io",
        "prucha_Ts_syntax",
        "prucha_Tp_semantics",
        "prucha_T_total",
        "mistrik_R_readability",
        "P1_common",
        "P2_technical",
        "P3_factual",
        "P4_numerical",
        "P5_repeated",
        "P_total_concepts",
        "concept_density_h",
        "avg_concept_weight_t",
        "technical_terms_list",
        "factual_terms_list",
    ]

    audit_records: list[dict] = []

    with csv_path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames, delimiter=";")
        writer.writeheader()

        for item in items:
            res = analyzer.analyze(item.text)
            syn = res.syntactic_and_mistrik
            sem = res.semantic

            p2_terms = [c.text for c in res.concepts if c.category.value == "P2_technical"]
            p3_terms = [c.text for c in res.concepts if c.category.value == "P3_factual"]

            writer.writerow(
                {
                    "text_id": item.text_id,
                    "title": item.title,
                    "word_count_N": syn.word_count,
                    "sentence_count_S": syn.sentence_count,
                    "finite_verbs_Vfin": syn.finite_verb_count,
                    "syllable_count": syn.syllable_count,
                    "unique_lemmas": syn.unique_lemma_count,
                    "avg_sentence_len_V": syn.avg_sentence_length,
                    "avg_clause_len_U": syn.avg_clause_length,
                    "avg_word_syllables": syn.avg_word_syllables,
                    "repetition_index_Io": syn.repetition_index,
                    "prucha_Ts_syntax": syn.prucha_ts,
                    "prucha_Tp_semantics": sem.prucha_tp,
                    "prucha_T_total": res.prucha_total_t,
                    "mistrik_R_readability": syn.mistrik_r,
                    "P1_common": sem.p1_common_count,
                    "P2_technical": sem.p2_technical_count,
                    "P3_factual": sem.p3_factual_count,
                    "P4_numerical": sem.p4_numerical_count,
                    "P5_repeated": sem.p5_repeated_count,
                    "P_total_concepts": sem.total_concepts,
                    "concept_density_h": sem.concept_density_h,
                    "avg_concept_weight_t": sem.avg_concept_weight_t,
                    "technical_terms_list": ", ".join(p2_terms),
                    "factual_terms_list": ", ".join(p3_terms),
                }
            )

            audit_records.append(
                {
                    "text_id": item.text_id,
                    "title": item.title,
                    "analysis": res.to_dict(),
                }
            )

    json_path.write_text(
        json.dumps(audit_records, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(f"Hotovo! Zpracováno {len(items)} textů.")
    print(f" -> CSV tabulka: {csv_path}")
    print(f" -> Audit JSON:  {json_path}")


if __name__ == "__main__":
    analyzer = TextDifficultyAnalyzer(
        udpipe_model_path="data/models/czech-pdt-ud-2.5-191206.udpipe",
        nametag_model_path="data/models/czech-cnec2.0-140304.ner",
    )
 
    batch = load_texts_from_folder("./data/game_texts")
    # batch = load_texts_from_csv("../data/game_texts.csv")

    run_batch_analysis(batch, analyzer)