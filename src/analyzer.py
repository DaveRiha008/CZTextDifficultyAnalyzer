from __future__ import annotations
from pathlib import Path

from concept_classifier import ConceptClassifier, FrequencyLexicon
from metrics import FullAnalysisResult, compute_full_metrics
from nlp_pipeline import CzechNlpPipeline


class TextDifficultyAnalyzer:
    """Hlavní rozhraní pro analýzu obtížnosti českých textů (Průcha + Mistrík)."""

    def __init__(
        self,
        udpipe_model_path: str | Path = "data/models/czech-pdt-ud-2.5-191206.udpipe",
        nametag_model_path: str | Path = "data/models/czech-cnec2.0-140304.ner",
        cnk_freq_path: str | Path | None = "data/cnk_freq_list.tsv",
        common_rank_threshold: int = 10_000,
        domain_terms: set[str] | None = None,
    ) -> None:
        self.nlp = CzechNlpPipeline(
            udpipe_model_path=udpipe_model_path,
            nametag_model_path=nametag_model_path,
        )
        self.lexicon = FrequencyLexicon(
            tsv_path=cnk_freq_path,
            common_rank_threshold=common_rank_threshold,
        )
        self.classifier = ConceptClassifier(
            lexicon=self.lexicon,
            domain_terms=domain_terms,
        )

    def analyze(self, text: str) -> FullAnalysisResult:
        """Provede kompletní syntaktickou i sémantickou analýzu vstupního textu."""
        doc = self.nlp.process(text)
        concepts = self.classifier.classify_document(doc)
        return compute_full_metrics(doc, concepts)


if __name__ == "__main__":
    analyzer = TextDifficultyAnalyzer(
        domain_terms={"dekret kutnohorský", "univerzitní národ"},
    )

    sample_text = (
      "Ke znečištění ovzduší dochází, když se do vzduchu dostanou různé drobné částice, jako prach, kouř, plyny nebo zápach. Snižuje se tím kvalita ovzduší, což škodí všem organismům. Znečištění ovzduší ovlivňuje atmosféru Země. Atmosféra je vzduchová přikrývka kolem Země. Během dne chrání organismy před slunečním žárem. V noci brání úniku teplého vzduchu. Atmosféra chrání Zemi před spálením nebo zmrznutím. "
      "Drobné částice ve vzduchu se nazývají znečišťující látky. Znečišťující látky mohou narušit rovnováhu plynů v atmosféře. A to může být škodlivé pro veškerý život na Zemi. Mezi znečišťující látky patří například oxid uhelnatý, oxid dusnatý či uhlovodíky. Oxid uhelnatý je jedovatý plyn, který se uvolňuje při spalování fosilních paliv, například při spalování benzínu v automobilech. Znečišťující látkou v ovzduší může být i písek nebo prach. Řadíme sem vše, co je dostatečně malé na to, aby se to vypařilo společně s vodou do atmosféry. "
      "Znečištění může být způsobeno člověkem, ale zároveň k němu může dojít i přirozenou cestou. V případě jízdy autem, které vypouští do ovzduší výfukové plyny, je na vině člověk. Mezi přírodní zdroje znečištění se řadí například sopky, přirozené lesní požáry, větrné bouře nebo pyl. "
      "Podle toho, jakým způsobem se znečišťující látky dostávají do vzduchu, je dělíme na primární nebo sekundární. V případě, že se znečišťující látka uvolní přímo do ovzduší,  označíme ji jako primární znečišťující látku. Příkladem je oxid uhelnatý, který je uvolňován z osobních a nákladních automobilů na silnicích, nebo oxid siřičitý, který se uvolňuje při spalování uhlí. Uhlí se spaluje k výrobě elektřiny. Při tom se do ovzduší uvolňují další nebezpečné chemické látky. "
      "Sekundární znečišťující látky vznikají, když látky v ovzduší vzájemně reagují nebo se mísí. Když se takové látky smísí, znečištění ovzduší se stane ještě nebezpečnějším. Příkladem je oxidační smog. Ten vzniká, když slunce zahřeje chemické látky v ovzduší. Oxidační smog vypadá jako obrovský šedý mrak a běžně se vyskytuje nad velkými městy. "
      "Znečištěné ovzduší má mnoho důsledků, například kyselý déšť. K tomu dochází, když se déšť smísí se znečišťujícími látkami v ovzduší. Kyselý déšť může poškodit stromy, zvířata, ryby a další živé organismy. Způsobuje problémy s dýcháním. Dráždí také oči, nosy a hrdla zvířat. "
      "Působením větru se znečištění v ovzduší může šířit z jednoho místa na druhé. Znečištěné ovzduší se může šířit v rozsáhlých oblastech a může ovlivnit rostliny a živočichy žijící daleko od původního místa znečištění. "
      "Rostliny a živočichové se znečištěnému ovzduší nemohou vyhnout, protože všechny organismy absorbují nebo dýchají vzduch. Organismům tedy znečišťující látky v ovzduší škodí. "

    )

    result = analyzer.analyze(sample_text)
    syn = result.syntactic_and_mistrik
    sem = result.semantic

    print(f"Slova (N): {syn.word_count} | Věty (S): {syn.sentence_count} | Určitá slovesa: {syn.finite_verb_count}")
    print(f"Průcha Ts (syntax):    {syn.prucha_ts}")
    print(f"Průcha Tp (sémantika): {sem.prucha_tp}  [P1={sem.p1_common_count}, P2={sem.p2_technical_count}, P3={sem.p3_factual_count}, P4={sem.p4_numerical_count}, P5={sem.p5_repeated_count}]")
    print(f"Průcha T  (celkem):    {result.prucha_total_t}")
    print(f"Mistrík R (čtivost):   {syn.mistrik_r}\n")

    print("--- Rozpad nalezených pojmů ---")
    for c in result.concepts:
        print(f"[{c.category.value:<12}] {c.text:<25} -> key: '{c.canonical_key}' ({c.reason})")