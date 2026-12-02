from __future__ import annotations
from dataclasses import dataclass
from enum import Enum
from pathlib import Path
import re

from models import ProcessedDocument, ProcessedSentence, Token


class ConceptCategory(str, Enum):
    P1_COMMON = "P1_common"         # Běžné pojmy (váha 1)
    P2_TECHNICAL = "P2_technical"   # Odborné termíny (váha 3)
    P3_FACTUAL = "P3_factual"       # Faktografické pojmy / vlastní jména (váha 2)
    P4_NUMERICAL = "P4_numerical"   # Číselné údaje (váha 2)
    P5_REPEATED = "P5_repeated"     # Opakované pojmy (váha 1)


@dataclass
class ExtractedConcept:
    """Auditovatelný záznam o jednom nalezeném a zařazeném pojmu."""
    text: str
    canonical_key: str
    category: ConceptCategory
    original_category: ConceptCategory
    sentence_index: int
    reason: str


class FrequencyLexicon:
    """Frekvenční slovník českých lemmat z ČNK pro rozlišení P1 (běžné) vs. P2 (odborné)."""

    def __init__(
        self,
        tsv_path: str | Path | None = None,
        common_rank_threshold: int = 10_000,
    ) -> None:
        self.common_rank_threshold = common_rank_threshold
        self.lemma_ranks: dict[str, int] = {}

        if tsv_path is not None:
            path = Path(tsv_path)
            if path.exists():
                self._load_tsv(path)
            else:
                print(
                    f"[Upozornění] Frekvenční slovník '{path}' nebyl nalezen. "
                    "Všechna ne-vlastní podstatná jména mimo vlastní slovník budou zatím brána jako P2."
                )

    def _load_tsv(self, path: Path) -> None:
        """Načte frekvenční seznam z ČNK (podporuje 1, 2 i 3 sloupce oddělené tabulátorem)."""
        rank = 0
        with path.open("r", encoding="utf-8") as f:
            for line in f:
                raw = line.strip()
                if not raw or raw.startswith("#"):
                    continue

                parts = raw.split("\t")
                # Přeskočení případné hlavičky
                if rank == 0 and parts[0].lower() in {"rank", "poradi", "lemma", "slovo"}:
                    continue

                if len(parts) >= 3 and parts[0].isdigit():
                    lemma = parts[1].strip().lower()
                else:
                    lemma = parts[0].strip().lower()

                # Odstranění případných indexů významů z ČNK (např. "stát-1" -> "stát")
                lemma = re.sub(r"-\d+$", "", lemma)
                if not lemma:
                    continue

                rank += 1
                if lemma not in self.lemma_ranks:
                    self.lemma_ranks[lemma] = rank

    def is_common(self, lemma: str) -> tuple[bool, int | None]:
        """Vrací (je_běžný_pojem, pořadí_v_ČNK)."""
        rank = self.lemma_ranks.get(lemma.lower())
        if rank is None:
            return False, None
        return rank <= self.common_rank_threshold, rank


class ConceptClassifier:
    """Klasifikuje pojmy v dokumentu do kategorií P1–P5 podle Průchovy metodiky."""

    # Typy entit CNEC 2.0, které představují čisté letopočty/čísla (patří do P4)
    NUMERIC_NER_TYPES = {"ty", "th"}

    def __init__(
        self,
        lexicon: FrequencyLexicon,
        domain_terms: set[str] | None = None,
    ) -> None:
        self.lexicon = lexicon
        # Volitelný seznam odborných termínů (jednoslovných i víceslovných v základním tvaru,
        # např. {"kyselina sírový", "feudalismus", "stavovský povstání"})
        self.domain_terms: set[str] = {
            t.strip().lower() for t in (domain_terms or set()) if t.strip()
        }

    @staticmethod
    def _is_numeric_token(tok: Token) -> bool:
        """Zjistí, zda jde o číselný údaj (číslovka, letopočet, římská číslice)."""
        if tok.upos == "NUM":
            return True
        if any(ch.isdigit() for ch in tok.form):
            return True
        # Římské číslice (např. IV., XIV) označené jako přídavné jméno s rysem NumType
        if "NumType" in tok.feats and re.fullmatch(r"[MDCLXVI]+\.?", tok.form):
            return True
        return False

    def classify_document(self, doc: ProcessedDocument) -> list[ExtractedConcept]:
        """Projde celý dokument, sloučí víceslovné pojmy a rozřadí je do P1–P5."""
        seen_concepts: set[str] = set()
        extracted: list[ExtractedConcept] = []

        for sent_idx, sentence in enumerate(doc.sentences, start=1):
            sent_concepts = self._classify_sentence(sentence, sent_idx, seen_concepts)
            extracted.extend(sent_concepts)

        return extracted

    def _classify_sentence(
        self,
        sentence: ProcessedSentence,
        sent_idx: int,
        seen_concepts: set[str],
    ) -> list[ExtractedConcept]:
        results: list[ExtractedConcept] = []
        tokens = sentence.tokens
        n_tokens = len(tokens)
        consumed: set[int] = set()

        entities_by_start = {ent.start_idx: ent for ent in sentence.entities}

        i = 0
        while i < n_tokens:
            if i in consumed:
                i += 1
                continue

            # 1. Pojmenovaná entita z NameTagu -> P3 (nebo P4 u časových/číselných)
            if i in entities_by_start:
                ent = entities_by_start[i]
                for idx in range(ent.start_idx, ent.end_idx + 1):
                    consumed.add(idx)

                canonical = " ".join(l.lower() for l in ent.lemmas)
                if ent.entity_type in self.NUMERIC_NER_TYPES or all(
                    self._is_numeric_token(tokens[idx])
                    for idx in range(ent.start_idx, ent.end_idx + 1)
                    if tokens[idx].is_word
                ):
                    orig_cat = ConceptCategory.P4_NUMERICAL
                    reason = f"Číselná/časová entita NameTag ({ent.entity_type})"
                else:
                    orig_cat = ConceptCategory.P3_FACTUAL
                    reason = f"Pojmenovaná entita NameTag ({ent.entity_type})"

                final_cat = self._apply_repetition_rule(canonical, orig_cat, seen_concepts)
                results.append(
                    ExtractedConcept(
                        text=ent.text,
                        canonical_key=canonical,
                        category=final_cat,
                        original_category=orig_cat,
                        sentence_index=sent_idx,
                        reason=reason,
                    )
                )
                i = ent.end_idx + 1
                continue

            tok = tokens[i]
            if not tok.is_word:
                i += 1
                continue

            # 2. Číselné údaje mimo NameTag -> P4
            if self._is_numeric_token(tok):
                consumed.add(i)
                canonical = tok.lemma.lower()
                orig_cat = ConceptCategory.P4_NUMERICAL
                final_cat = self._apply_repetition_rule(canonical, orig_cat, seen_concepts)
                results.append(
                    ExtractedConcept(
                        text=tok.form,
                        canonical_key=canonical,
                        category=final_cat,
                        original_category=orig_cat,
                        sentence_index=sent_idx,
                        reason=f"Číselný údaj (UPOS={tok.upos})",
                    )
                )
                i += 1
                continue

            # 3. Vlastní jména (PROPN nebo podstatné jméno s velkým písmenem uprostřed věty, např. Země) -> P3
            is_true_noun = tok.upos == "NOUN" and tok.xpos.startswith("N")
            is_mid_sentence_capital_noun = is_true_noun and tok.index > 1 and tok.form[0].isupper()

            if tok.upos == "PROPN" or is_mid_sentence_capital_noun:
                span_tokens = [tok]
                consumed.add(i)
                j = i + 1
                while j < n_tokens and j not in consumed and j not in entities_by_start:
                    nxt = tokens[j]
                    nxt_is_cap_noun = (
                        nxt.upos == "NOUN" and nxt.xpos.startswith("N") and nxt.form[0].isupper()
                    )
                    if nxt.upos == "PROPN" or nxt_is_cap_noun:
                        span_tokens.append(nxt)
                        consumed.add(j)
                        j += 1
                    else:
                        break

                text = " ".join(t.form for t in span_tokens)
                canonical = " ".join(t.lemma.lower() for t in span_tokens)
                orig_cat = ConceptCategory.P3_FACTUAL
                final_cat = self._apply_repetition_rule(canonical, orig_cat, seen_concepts)
                results.append(
                    ExtractedConcept(
                        text=text,
                        canonical_key=canonical,
                        category=final_cat,
                        original_category=orig_cat,
                        sentence_index=sent_idx,
                        reason="Vlastní jméno / faktografický pojem",
                    )
                )
                i = j
                continue

            # 4. Víceslovné odborné termíny: (ADJ + NOUN) nebo (NOUN + ADJ, např. "oxid uhelnatý") -> P2
            if i + 1 < n_tokens and (i + 1) not in consumed and (i + 1) not in entities_by_start:
                nxt = tokens[i + 1]
                is_adj_noun = (
                    tok.upos == "ADJ" and tok.xpos.startswith("A")
                    and nxt.upos == "NOUN" and nxt.xpos.startswith("N")
                )
                is_noun_adj = (
                    is_true_noun
                    and nxt.upos == "ADJ" and nxt.xpos.startswith("A")
                )

                are_linked = (tok.head == nxt.index) or (nxt.head == tok.index)

                if (is_adj_noun or is_noun_adj) and are_linked:
                    adj_tok = tok if is_adj_noun else nxt
                    noun_tok = nxt if is_adj_noun else tok
                    bigram_lemma = f"{tok.lemma.lower()} {nxt.lemma.lower()}"

                    adj_common, _ = self.lexicon.is_common(adj_tok.lemma.lower())
                    noun_common, _ = self.lexicon.is_common(noun_tok.lemma.lower())

                    # Sloučíme jako odborný termín P2, pokud je ve slovníku nebo obsahuje řídké slovo z ČNK
                    if bigram_lemma in self.domain_terms or not adj_common or not noun_common:
                        consumed.update({i, i + 1})
                        orig_cat = ConceptCategory.P2_TECHNICAL
                        final_cat = self._apply_repetition_rule(
                            bigram_lemma, orig_cat, seen_concepts
                        )
                        results.append(
                            ExtractedConcept(
                                text=f"{tok.form} {nxt.form}",
                                canonical_key=bigram_lemma,
                                category=final_cat,
                                original_category=orig_cat,
                                sentence_index=sent_idx,
                                reason="Víceslovný odborný termín (P2)",
                            )
                        )
                        i += 2
                        continue

            # 5. Samostatná obecná podstatná jména (pouze ověřené NOUN přes xpos) -> P1 vs. P2
            if is_true_noun:
                consumed.add(i)
                lemma_lower = tok.lemma.lower()

                if lemma_lower in self.domain_terms:
                    orig_cat = ConceptCategory.P2_TECHNICAL
                    reason = "Odborný termín z vlastního slovníku"
                else:
                    is_common, rank = self.lexicon.is_common(lemma_lower)
                    if is_common:
                        orig_cat = ConceptCategory.P1_COMMON
                        reason = f"Běžný pojem (ČNK rank #{rank})"
                    else:
                        orig_cat = ConceptCategory.P2_TECHNICAL
                        rank_info = f"#{rank}" if rank is not None else "mimo top seznam"
                        reason = f"Odborný/řídký pojem (ČNK {rank_info})"

                final_cat = self._apply_repetition_rule(lemma_lower, orig_cat, seen_concepts)
                results.append(
                    ExtractedConcept(
                        text=tok.form,
                        canonical_key=lemma_lower,
                        category=final_cat,
                        original_category=orig_cat,
                        sentence_index=sent_idx,
                        reason=reason,
                    )
                )
                i += 1
                continue

            i += 1

        return results

    @staticmethod
    def _apply_repetition_rule(
        canonical_key: str,
        original_category: ConceptCategory,
        seen_concepts: set[str],
    ) -> ConceptCategory:
        """Pokud se pojem v textu už vyskytl, zařadí ho do kategorie P5 (opakované pojmy)."""
        if canonical_key in seen_concepts:
            return ConceptCategory.P5_REPEATED
        seen_concepts.add(canonical_key)
        return original_category