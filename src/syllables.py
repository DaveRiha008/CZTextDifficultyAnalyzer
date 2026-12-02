from __future__ import annotations
import re

VOWELS = set("aáeéěiíoóuúůyý")
SYLLABIC_CONSONANTS = set("rlm")
# Předpony, po kterých 'u' netvoří dvojhlásku au/eu/ou, ale novou slabiku
HIATUS_PREFIXES = ("nau", "neu", "pou", "dou", "rou", "sou", "vou", "zou")


def count_syllables_in_word(word: str) -> int:
    """Spočítá počet slabik v českém slově."""
    cleaned = re.sub(r"[^a-záčďéěíňóřšťúůýž]", "", word.lower())
    if not cleaned:
        return 0

    # Jednopísmenné neslabičné předložky (k, s, v, z) mají 0 slabik
    if len(cleaned) == 1 and cleaned not in VOWELS:
        return 0

    syllables = 0
    i = 0
    n = len(cleaned)

    while i < n:
        ch = cleaned[i]

        # 1. Samohláskové jádro (včetně dvojhlásek)
        if ch in VOWELS:
            syllables += 1
            if i + 1 < n:
                pair = cleaned[i : i + 2]
                if pair in {"ou", "au", "eu"}:
                    # Kontrola, zda nejde o šev předpony (např. na-u-čit, ne-u-věřitelný)
                    is_prefix_hiatus = any(
                        cleaned.startswith(pref) and i == len(pref) - 2
                        for pref in HIATUS_PREFIXES
                    )
                    if not is_prefix_hiatus:
                        i += 1  # Přeskočíme druhou část dvojhlásky
            i += 1
            continue

        # 2. Slabikotvorné r, l, m (mezi souhláskami nebo po souhlásce na konci slova)
        if ch in SYLLABIC_CONSONANTS:
            prev_is_consonant = i > 0 and cleaned[i - 1] not in VOWELS
            next_is_consonant_or_end = (i == n - 1) or (cleaned[i + 1] not in VOWELS)

            # Zabráníme zdvojení u skupin jako 'rl' nebo 'lm'
            prev_was_syllabic = i > 0 and cleaned[i - 1] in SYLLABIC_CONSONANTS
            if prev_is_consonant and next_is_consonant_or_end and not prev_was_syllabic:
                syllables += 1

        i += 1

    # Každé plnovýznamové slovo má alespoň 1 slabiku (pokud obsahuje písmena)
    return max(1, syllables)


def count_syllables_in_words(words: list[str]) -> int:
    """Vrátí celkový počet slabik v seznamu slov."""
    return sum(count_syllables_in_word(w) for w in words)