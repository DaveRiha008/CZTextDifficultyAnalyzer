from __future__ import annotations
from dataclasses import asdict, dataclass
import json

from concept_classifier import ConceptCategory, ExtractedConcept
from models import ProcessedDocument
from syntax_metrics import SyntacticAndMistrikResult, compute_syntactic_and_mistrik


@dataclass
class SemanticResult:
    """Výsledek sémantické vrstvy Průchova vzorce (Tp)."""
    p1_common_count: int
    p2_technical_count: int
    p3_factual_count: int
    p4_numerical_count: int
    p5_repeated_count: int
    total_concepts: int             # P = P1 + P2 + P3 + P4 + P5
    concept_density_h: float        # h = P / N
    avg_concept_weight_t: float     # t = (P1 + 3*P2 + 2*P3 + 2*P4 + P5) / P
    prucha_tp: float                # Tp = 100 * h * t


@dataclass
class FullAnalysisResult:
    """Kompletní auditovatelný výstup analýzy pro výzkum i učitele."""
    syntactic_and_mistrik: SyntacticAndMistrikResult
    semantic: SemanticResult
    prucha_total_t: float           # T = Ts + Tp
    concepts: list[ExtractedConcept]

    def to_dict(self) -> dict:
        return asdict(self)

    def to_json(self, indent: int = 2) -> str:
        return json.dumps(self.to_dict(), ensure_ascii=False, indent=indent)


def compute_full_metrics(
    doc: ProcessedDocument,
    concepts: list[ExtractedConcept],
) -> FullAnalysisResult:
    """Spočítá všechny metriky obtížnosti (Průcha Ts, Tp, T i Mistrík R)."""
    syn = compute_syntactic_and_mistrik(doc)

    p1 = sum(1 for c in concepts if c.category == ConceptCategory.P1_COMMON)
    p2 = sum(1 for c in concepts if c.category == ConceptCategory.P2_TECHNICAL)
    p3 = sum(1 for c in concepts if c.category == ConceptCategory.P3_FACTUAL)
    p4 = sum(1 for c in concepts if c.category == ConceptCategory.P4_NUMERICAL)
    p5 = sum(1 for c in concepts if c.category == ConceptCategory.P5_REPEATED)

    total_p = p1 + p2 + p3 + p4 + p5
    n_words = syn.word_count

    if total_p == 0 or n_words == 0:
        sem = SemanticResult(
            p1_common_count=p1,
            p2_technical_count=p2,
            p3_factual_count=p3,
            p4_numerical_count=p4,
            p5_repeated_count=p5,
            total_concepts=total_p,
            concept_density_h=0.0,
            avg_concept_weight_t=0.0,
            prucha_tp=0.0,
        )
    else:
        h = total_p / n_words
        weighted_sum = (1 * p1) + (3 * p2) + (2 * p3) + (2 * p4) + (1 * p5)
        t = weighted_sum / total_p
        tp = 100.0 * h * t

        sem = SemanticResult(
            p1_common_count=p1,
            p2_technical_count=p2,
            p3_factual_count=p3,
            p4_numerical_count=p4,
            p5_repeated_count=p5,
            total_concepts=total_p,
            concept_density_h=round(h, 4),
            avg_concept_weight_t=round(t, 4),
            prucha_tp=round(tp, 3),
        )

    total_t = round(syn.prucha_ts + sem.prucha_tp, 3)

    return FullAnalysisResult(
        syntactic_and_mistrik=syn,
        semantic=sem,
        prucha_total_t=total_t,
        concepts=concepts,
    )