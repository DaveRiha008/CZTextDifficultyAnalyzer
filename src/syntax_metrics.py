from __future__ import annotations
from dataclasses import dataclass

from models import ProcessedDocument, ProcessedSentence, Token
from syllables import count_syllables_in_words


@dataclass
class SyntacticAndMistrikResult:
    """Auditovatelný výsledek syntaktické vrstvy Průchy a Mistríkova vzorce."""
    word_count: int                 # N: celkový počet slov
    sentence_count: int             # S: celkový počet vět
    finite_verb_count: int          # V_fin: počet určitých slovesných tvarů
    syllable_count: int             # Celkový počet slabik
    unique_lemma_count: int         # L: počet unikátních lemmat

    # Dílčí proměnné vzorců
    avg_sentence_length: float      # V (lambda_v) = N / S
    avg_clause_length: float        # U = N / V_fin
    avg_word_syllables: float       # lambda_s = slabiky / N
    repetition_index: float         # I_o = N / L

    # Výsledné metriky
    prucha_ts: float                # Syntaktická obtížnost Ts = 0.1 * V * U
    mistrik_r: float                # Mistríkův index čtivosti R = 50 - (lambda_s * lambda_v) / I_o

    # Pro kontrolu a ladění
    detected_finite_verbs: list[str]


def _extract_finite_verbs_in_sentence(sentence: ProcessedSentence) -> list[str]:
    """
    Najde určité slovesné tvary ve větě podle české metodiky Průchy:
    - vylučuje samostatné infinitivy a přechodníky,
    - složené tvary (minulý čas, kondicionál, opisné pasivum, složené futurum)
      počítá jako jeden slovesný tvar.
    """
    aux_heads = {
        tok.head
        for tok in sentence.tokens
        if tok.deprel in {"aux", "aux:pass"} and tok.feats.get("VerbForm") == "Fin"
    }

    finite_verbs: list[str] = []
    for tok in sentence.tokens:
        if not tok.is_word:
            continue

        # Pomocná slovesa (jsem, by, bude...) nepočítáme zvlášť, započítají se přes svůj řídící člen
        if tok.deprel in {"aux", "aux:pass"}:
            continue

        verb_form = tok.feats.get("VerbForm")

        # 1. Určitá slovesa v přítomném / jednoduchém budoucím čase a spona 'být' (deprel=cop)
        if tok.upos in {"VERB", "AUX"} and verb_form == "Fin":
            finite_verbs.append(tok.form)
            continue

        # 2. Příčestí činné v minulém čase / kondicionálu (psal, psali jsme, psal by)
        if tok.upos == "VERB" and verb_form == "Part":
            finite_verbs.append(tok.form)
            continue

        # 3. Složené futurum (bude psát -> 'psát' je Inf, ale má určité aux 'bude')
        #    nebo opisné pasivum (je/byl napsán -> 'napsán' má určité aux:pass)
        if tok.index in aux_heads:
            finite_verbs.append(tok.form)

    return finite_verbs


def compute_syntactic_and_mistrik(doc: ProcessedDocument) -> SyntacticAndMistrikResult:
    """Spočítá Průchovu syntaktickou složku (Ts) a Mistríkův vzorec čtivosti (R)."""
    words: list[Token] = [
        tok for sent in doc.sentences for tok in sent.tokens if tok.is_word
    ]
    n_words = len(words)
    n_sentences = max(1, doc.total_sentences)

    if n_words == 0:
        return SyntacticAndMistrikResult(
            word_count=0,
            sentence_count=0,
            finite_verb_count=0,
            syllable_count=0,
            unique_lemma_count=0,
            avg_sentence_length=0.0,
            avg_clause_length=0.0,
            avg_word_syllables=0.0,
            repetition_index=0.0,
            prucha_ts=0.0,
            mistrik_r=50.0,
            detected_finite_verbs=[],
        )

    all_finite_verbs: list[str] = []
    for sent in doc.sentences:
        all_finite_verbs.extend(_extract_finite_verbs_in_sentence(sent))

    # Ochrana proti dělení nulou u fragmentů bez určitého slovesa (např. nadpisy)
    v_fin = max(1, len(all_finite_verbs))

    syllables = count_syllables_in_words([w.form for w in words])
    unique_lemmas = {w.lemma.lower() for w in words}
    n_unique = max(1, len(unique_lemmas))

    # Průchovy proměnné
    v_avg_sent = n_words / n_sentences
    u_avg_clause = n_words / v_fin
    prucha_ts = 0.1 * v_avg_sent * u_avg_clause

    # Mistríkovy proměnné
    lambda_s = syllables / n_words
    lambda_v = v_avg_sent
    i_o = n_words / n_unique
    mistrik_r = 50.0 - ((lambda_s * lambda_v) / i_o)

    return SyntacticAndMistrikResult(
        word_count=n_words,
        sentence_count=doc.total_sentences,
        finite_verb_count=len(all_finite_verbs),
        syllable_count=syllables,
        unique_lemma_count=len(unique_lemmas),
        avg_sentence_length=round(v_avg_sent, 3),
        avg_clause_length=round(u_avg_clause, 3),
        avg_word_syllables=round(lambda_s, 3),
        repetition_index=round(i_o, 3),
        prucha_ts=round(prucha_ts, 3),
        mistrik_r=round(mistrik_r, 3),
        detected_finite_verbs=all_finite_verbs,
    )