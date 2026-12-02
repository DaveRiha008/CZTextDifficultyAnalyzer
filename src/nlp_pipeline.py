from __future__ import annotations
from pathlib import Path

import ufal.nametag
import ufal.udpipe

from models import (
    NamedEntitySpan,
    ProcessedDocument,
    ProcessedSentence,
    Token,
)

import syntax_metrics


import re

# Běžné české zkratky, které neukončují větu
NON_BREAKING_ABBREVS = {
    "např", "tj", "tzv", "tzn", "resp", "aj", "apod", "atd", "popř",
    "př", "n", "l", "stol", "č", "str", "obr", "tab", "sv", "kr",
    "r", "roč", "odd", "odst", "písm", "par", "čl", "dr", "ing",
    "mgr", "prof", "mudr", "judr", "phdr", "cca", "viz", "srov",
}

# Slova, kterými v češtině typicky začíná skutečná nová věta po jméně panovníka
# (např. "Na trůn nastoupil Karel IV. V roce 1355..." -> zde se věty NEspojí)
SENTENCE_STARTERS_AFTER_ROMAN = {
    "v", "ve", "na", "po", "za", "z", "ze", "k", "ke", "o", "u", "do", "od",
    "pro", "před", "při", "byl", "byla", "bylo", "byli", "stal", "stala",
    "měl", "měla", "ten", "ta", "to", "jeho", "její", "jejich", "když",
    "proto", "však", "ale", "také", "roku", "let",
}

ROMAN_NUMERAL_RE = re.compile(
    r"^(?=[MDCLXVI]+$)M{0,4}(CM|CD|D?C{0,3})(XC|XL|L?X{0,3})(IX|IV|V?I{0,3})$"
)


class CzechNlpPipeline:
    """Wrapper pro lokální modely UDPipe (morfologie + syntax) a NameTag (NER)."""

    def __init__(self, udpipe_model_path: str | Path, nametag_model_path: str | Path) -> None:
        udpipe_path = str(udpipe_model_path)
        nametag_path = str(nametag_model_path)

        self.udpipe_model = ufal.udpipe.Model.load(udpipe_path)
        if not self.udpipe_model:
            raise FileNotFoundError(f"Nepodařilo se načíst UDPipe model z: {udpipe_path}")

        self.nametag_ner = ufal.nametag.Ner.load(nametag_path)
        if not self.nametag_ner:
            raise FileNotFoundError(f"Nepodařilo se načíst NameTag model z: {nametag_path}")

    @staticmethod
    def _parse_feats(feats_str: str) -> dict[str, str]:
        """Převede řetězec morfologických rysů z UDPipe na slovník."""
        if not feats_str or feats_str == "_":
            return {}
        result: dict[str, str] = {}
        for item in feats_str.split("|"):
            if "=" in item:
                key, value = item.split("=", 1)
                result[key] = value
        return result

    @staticmethod
    def _should_merge_sentences(
        current_forms: list[str], next_forms: list[str]
    ) -> bool:
        """Rozhodne, zda UDPipe rozdělil větu chybně (za zkratkou či římskou číslicí)."""
        if not current_forms or not next_forms:
            return False

        # Věta musí končit tečkou (buď jako samostatný token ".", nebo na konci tokenu "IV.")
        last_tok = current_forms[-1]
        if last_tok == ".":
            if len(current_forms) < 2:
                return False
            stem = current_forms[-2]
        elif last_tok.endswith(".") and len(last_tok) > 1:
            stem = last_tok[:-1]
        else:
            return False

        next_first = next_forms[0]

        # 1. Pokud další věta začíná malým písmenem, jde vždy o chybný zlom
        if next_first[0].islower():
            return True

        # 2. Běžné české zkratky (např., stol., tj., sv. ...)
        if stem.lower() in NON_BREAKING_ABBREVS:
            return True

        # 3. Římské číslice (Václav IV. Dekret kutnohorský)
        if ROMAN_NUMERAL_RE.match(stem):
            return next_first.lower() not in SENTENCE_STARTERS_AFTER_ROMAN

        return False

    def _tokenize_and_merge(self, text: str) -> list[ufal.udpipe.Sentence]:
        """Tokenizuje text a spojí chybně rozdělené věty před tagováním."""
        tokenizer = self.udpipe_model.newTokenizer(self.udpipe_model.DEFAULT)
        if not tokenizer:
            raise RuntimeError("Nepodařilo se inicializovat UDPipe tokenizer.")

        tokenizer.setText(text)
        raw_sentences: list[ufal.udpipe.Sentence] = []
        error = ufal.udpipe.ProcessingError()

        while True:
            sent = ufal.udpipe.Sentence()
            if not tokenizer.nextSentence(sent, error):
                break
            if error.occurred():
                raise RuntimeError(f"Chyba při tokenizaci UDPipe: {error.message}")
            if len(sent.words) > 1:  # words[0] je <root>
                raw_sentences.append(sent)

        if not raw_sentences:
            return []

        merged: list[ufal.udpipe.Sentence] = [raw_sentences[0]]
        for next_sent in raw_sentences[1:]:
            curr_sent = merged[-1]
            curr_forms = [w.form for w in list(curr_sent.words)[1:]]
            next_forms = [w.form for w in list(next_sent.words)[1:]]

            if self._should_merge_sentences(curr_forms, next_forms):
                for w in list(next_sent.words)[1:]:
                    curr_sent.addWord(w.form)
            else:
                merged.append(next_sent)

        return merged

    @staticmethod
    def _resolve_outermost_entities(
        raw_entities: list[tuple[int, int, str]]
    ) -> list[tuple[int, int, str]]:
        """
        Odfiltruje vnořené entity a ponechá jen nejširší vnější rozpětí.
        Např. z ['Univerzita Karlova' (0..1), 'Karlova' (1..1)] ponechá jen celý název.
        """
        # Seřadíme podle začátku vzestupně a délky sestupně
        sorted_entities = sorted(raw_entities, key=lambda e: (e[0], -(e[1] - e[0])))
        outermost: list[tuple[int, int, str]] = []
        last_end = -1

        for start, end, etype in sorted_entities:
            if start > last_end:
                outermost.append((start, end, etype))
                last_end = end

        return outermost

    def process(self, text: str) -> ProcessedDocument:
        """Zpracuje vstupní text a vrátí rozdělené věty, tokeny a pojmenované entity."""
        if not text or not text.strip():
            return ProcessedDocument(raw_text=text)

        tokenizer = self.udpipe_model.newTokenizer(self.udpipe_model.DEFAULT)
        if not tokenizer:
            raise RuntimeError("Nepodařilo se inicializovat UDPipe tokenizer.")

        tokenizer.setText(text)
        ud_sentence = ufal.udpipe.Sentence()
        error = ufal.udpipe.ProcessingError()

        # Alokace bufferů pro NameTag (znovupoužívají se napříč větami)
        nt_forms = ufal.nametag.Forms()
        nt_entities = ufal.nametag.NamedEntities()

        processed_sentences: list[ProcessedSentence] = []

        for ud_sentence in self._tokenize_and_merge(text):
            # 1. Morfologické značkování a syntaktická analýza (UDPipe)
            self.udpipe_model.tag(ud_sentence, self.udpipe_model.DEFAULT, error)
            if error.occurred():
                raise RuntimeError(f"Chyba při tagování UDPipe: {error.message}")

            self.udpipe_model.parse(ud_sentence, self.udpipe_model.DEFAULT, error)
            if error.occurred():
                raise RuntimeError(f"Chyba při parsování UDPipe: {error.message}")

            # Přeskočíme ud_sentence.words[0], což je virtuální kořen (<root>)
            ud_words = list(ud_sentence.words)[1:]
            if not ud_words:
                continue

            tokens: list[Token] = []
            nt_forms.clear()
            nt_entities.clear()

            for w in ud_words:
                tokens.append(
                    Token(
                        index=w.id,
                        form=w.form,
                        lemma=w.lemma,
                        upos=w.upostag,
                        xpos=w.xpostag,
                        feats=self._parse_feats(w.feats),
                        head=w.head,
                        deprel=w.deprel,
                    )
                )
                nt_forms.push_back(w.form)

            # 2. Rozpoznání pojmenovaných entit nad stejnými tokeny (NameTag)
            self.nametag_ner.recognize(nt_forms, nt_entities)

            raw_spans = [
                (ent.start, ent.start + ent.length - 1, ent.type)
                for ent in nt_entities
            ]
            outer_spans = self._resolve_outermost_entities(raw_spans)

            sentence_entities: list[NamedEntitySpan] = []
            for start_idx, end_idx, etype in outer_spans:
                span_tokens = tokens[start_idx : end_idx + 1]
                for i, tok in enumerate(span_tokens):
                    prefix = "B" if i == 0 else "I"
                    tok.ner_tag = f"{prefix}-{etype}"
                    tok.ner_type = etype

                sentence_entities.append(
                    NamedEntitySpan(
                        start_idx=start_idx,
                        end_idx=end_idx,
                        entity_type=etype,
                        text=" ".join(t.form for t in span_tokens),
                        lemmas=[t.lemma for t in span_tokens],
                    )
                )

            processed_sentences.append(
                ProcessedSentence(tokens=tokens, entities=sentence_entities)
            )

        return ProcessedDocument(raw_text=text, sentences=processed_sentences)


if __name__ == "__main__":
    # Rychlý test funkčnosti (cesty uprav podle názvů svých stažených souborů)
    pipeline = CzechNlpPipeline(
        udpipe_model_path="data/models/czech-pdt-ud-2.5-191206.udpipe",
        nametag_model_path="data/models/czech-cnec2.0-140304.ner",
    )

    sample = (
        "V roce 1409 vydal král Václav IV. Dekret kutnohorský, "
        "který změnil poměry na Karlově univerzitě v Praze."
    )
    doc = pipeline.process(sample)

    print(f"Vět: {doc.total_sentences}, Slov: {doc.total_words}\n")
    for sent_idx, sent in enumerate(doc.sentences, start=1):
        print(f"--- Věta {sent_idx} ---")
        for t in sent.tokens:
            print(
                f"{t.index:2d} | {t.form:<15} | lemma: {t.lemma:<15} | "
                f"UPOS: {t.upos:<6} | deprel: {t.deprel:<10} | NER: {t.ner_tag}"
            )
        print("Entity:", [(e.text, e.entity_type) for e in sent.entities])

    result = syntax_metrics.compute_syntactic_and_mistrik(doc)
    print(f"AVG Word Syllables: {result.avg_word_syllables} | Syllable Count {result.syllable_count} \n"
          f"AVG Sentence Length: {result.avg_sentence_length} | Sentence Count {result.sentence_count} \n"
          f"Mistrik: {result.mistrik_r} | Prucha Ts: {result.prucha_ts}")

    