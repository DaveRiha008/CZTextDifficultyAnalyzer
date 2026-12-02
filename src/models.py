from __future__ import annotations
from dataclasses import dataclass, field


@dataclass
class Token:
    """Reprezentace jednoho slova/tokenu obohacená o morfologii, syntax a NER."""
    index: int                      # 1-based index ve větě (odpovídá UDPipe head)
    form: str                       # Původní tvar slova v textu (např. "byli")
    lemma: str                      # Základní tvar slova (např. "být")
    upos: str                       # Slovní druh Universal POS (NOUN, VERB, AUX, NUM, PUNCT...)
    xpos: str                       # Česká poziční morfologická značka (např. NNFS1-----A----)
    feats: dict[str, str]           # Morfologické rysy (např. {"VerbForm": "Fin"})
    head: int                       # Index syntaktického rodiče (0 = kořen věty)
    deprel: str                     # Syntaktický vztah (např. "aux", "aux:pass", "nsubj")
    ner_tag: str = "O"              # BIO značka entity ("O", "B-ic", "I-ic"...)
    ner_type: str | None = None     # Typ entity podle CNEC (např. "ic", "P", "gu", "T")

    @property
    def is_word(self) -> bool:
        """Vrací True, pokud jde o skutečné slovo (nikoliv interpunkci či symbol)."""
        return self.upos not in {"PUNCT", "SYM", "X"}


@dataclass
class NamedEntitySpan:
    """Víceslovná nebo jednoslovná pojmenovaná entita ve větě."""
    start_idx: int                  # 0-based index prvního tokenu v seznamu tokens
    end_idx: int                    # 0-based index posledního tokenu (včetně)
    entity_type: str                # Typ entity z NameTagu (např. "P", "gu", "ic", "T")
    text: str                       # Spojený text entity (např. "Karel IV.")
    lemmas: list[str]               # Lemmata jednotlivých slov entity


@dataclass
class ProcessedSentence:
    """Zpracovaná věta se všemi tokeny a rozpoznanými entitami."""
    tokens: list[Token] = field(default_factory=list)
    entities: list[NamedEntitySpan] = field(default_factory=list)

    @property
    def word_count(self) -> int:
        return sum(1 for t in self.tokens if t.is_word)


@dataclass
class ProcessedDocument:
    """Kompletní výstup NLP pipeline pro vstupní text."""
    raw_text: str
    sentences: list[ProcessedSentence] = field(default_factory=list)

    @property
    def total_words(self) -> int:
        return sum(s.word_count for s in self.sentences)

    @property
    def total_sentences(self) -> int:
        return len(self.sentences)