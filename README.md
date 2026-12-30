<img src="images/caccht-logo.png" alt="CACCHT logo" height="200">

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.10695308.svg)](https://doi.org/10.5281/zenodo.10695308)
[![License: CC BY-NC 4.0](https://img.shields.io/badge/License-CC_BY--NC_4.0-lightgrey.svg)](https://creativecommons.org/licenses/by-nc/4.0/)

# Copenhagen Ugaritic Corpus

The Copenhagen Ugaritic Corpus (CUC) brings together 1,284 texts from Ugarit and Ras Ibn Hani. You can read the tablets in transliteration or cuneiform and search 35,016 words across 511 tablets by lexeme, meaning or grammatical form.

### Getting started

Install [Text-Fabric](https://pypi.org/project/text-fabric/) with `python -m pip install text-fabric`. To read a line in KTU notation and see the English glosses alongside it, run

```python
from tf.app import use

A = use("DT-UCPH/cuc", version="0.5.0")
T = A.api.T
line = T.nodeFromSection(("KTU 1.1", "III", "19"))
print(T.text(line, fmt="text-trans-ktu"))
print(T.text(line, fmt="lex-gloss"))
```

[CUC 0.5.0](docs/release-0.5.0.md) adds 828 texts and brings the analyses into Text-Fabric. If you saved node numbers from 0.4.0, look up the words again by tablet, line and reading.

### The CACCHT project: Creating Annotated Corpora of Classical Hebrew Texts
This dataset is developed as part of the [CACCHT project](https://github.com/CACCHT), which is a collaboration of Christian Canu Højgaard, Martijn Naaijer, Martin Ehrensvärd, Robert Rezetko, Oliver Glanz, and Willem van Peursen. The goal of CACCHT is to prepare and publish ancient Semitic texts digitally, that can be used for research.

For this dataset, we cooperate with Tania Notarius (University of the Free State), Alex Sosnovshchenko and Kseniia Yerofeieva.
Other contributors are Maria Simion, Lynn Strietzel, Ben Shields and Elijah Labowe-Stoll, volunteer assistants (Polis - the Jerusalem Institute of Language and Humanities).

### Data
The dataset contains 1,284 texts. `source_edition` says where a text comes from.

1,179 tablets of *Die keilalphabetischen Texte aus Ugarit, Ras Ibn Hani und anderen Orten* (KTU, 3rd edition, 2013):

- KTU 1 (163): 1.1-1.7, 1.9-1.33, 1.36-1.43, 1.45-1.51, 1.53-1.58, 1.61-1.63, 1.65-1.69, 1.71-1.98, 1.100-1.119, 1.121-1.122, 1.124-1.127, 1.129-1.130, 1.132-1.144, 1.146-1.156, 1.158-1.177, 1.179-1.180
- KTU 2 (112): 2.1-2.18, 2.20-2.113
- KTU 3 (35): 3.1-3.35
- KTU 4 (837): 4.1-4.25, 4.27-4.122, 4.124-4.160, 4.162-4.209, 4.211-4.247, 4.249-4.257, 4.259-4.282, 4.284-4.309, 4.311-4.313, 4.315-4.317, 4.319-4.346, 4.348-4.385, 4.387-4.429, 4.431-4.439, 4.441-4.446, 4.448-4.492, 4.494-4.547, 4.549-4.601, 4.603-4.631, 4.633-4.636, 4.638-4.643, 4.645-4.658, 4.661-4.662, 4.664-4.698, 4.700-4.701, 4.703-4.718, 4.720-4.777, 4.779-4.780, 4.783-4.790, 4.793-4.812, 4.815-4.835, 4.837-4.872
- KTU 5 (2): 5.24, 5.27
- KTU 6 (29): 6.3-6.4, 6.11-6.12, 6.16, 6.18-6.22, 6.24-6.29, 6.61, 6.64, 6.73, 6.76, 6.96-6.103, 6.105
- KTU 7 (1): 7.191

803 of these tablets (`ORACC aemw/ugarit`: 769 of KTU 4, 29 of KTU 6 and 5 of KTU 2) were converted from the [Ugarit project of ORACC](https://oracc.museum.upenn.edu/aemw/ugarit/) (CC0). They follow ORACC's text, corrected in 30 lines after KTU³, and were not proofread one by one. The other 376 were transcribed for this corpus.

Some old numbers are not separate tablets in KTU³. KTU 1.8, for example, is now KTU 1.3 VI 1-17, and KTU 2.19 is KTU 3.12. The corpus keeps 38 such numbers as references to the texts they now belong to.

105 texts of *Ras Ibn Hani II. Les textes en écritures cunéiformes de l'âge du Bronze récent* (P. Bordreuil, D. Pardee and C. Roche-Hawley, BAH 214, 2019), by their number in that edition:

- RIH II 3-9, 12-24, 26, 28, 30-34, 36-41, 43-50, 52, 56, 59, 64-68, 70-71, 73-81, 103-105, 107-113, 116-126, 128-132, 134-138, 140-153

Most Ras Ibn Hani texts also have a KTU number (KTU 8.31, 8.32 and 9.439-9.528). They can be found by either number.

The texts are annotated with the following features:

- tablet: tablet title (KTU number, or RIH number for a Ras Ibn Hani text without one)
- rih, ktu: the Ras Ibn Hani and KTU numbers of a Ras Ibn Hani text
- source_edition: the edition a text comes from, where it is not KTU³
- tablet@rih: the same tablet titles, with Ras Ibn Hani texts named by their RIH number, for looking them up by it
- column: column number or fragment
- line_label: line number as printed
- line: line number as an integer
- prime: number of primes after the line number
- erratum, erratum_text, erratum_note: a later correction of the line, with its source, the corrected line and a remark. The text itself stays as KTU³ prints it
- surface: tablet surface of the inscription (obverse, reverse, edges)
- surface_cert: the editor's certainty about the surface attribution
- g_cons: a consonantal representation of each word in Latin script
- trailer: a representation of word spacing or word dividers
- language: language of the word (Ugaritic, Hurrian or Akkadian)
- tablet_language: language of the tablet as a whole
- sign: letter in Latin script
- sign_source: the original spelling where a letter is normalised (the short alphabet of KTU 4.31)
- usign: letter in Ugaritic script
- emen: emendations of various sorts in relation to a sign (including reconstructed, missing, excised, or redundant signs/letters)
- cert: the editor's confidence in the reading, including restored or supplied readings
- cont: marking of line continuation in between lines
- alt: alternative reading
- boundary: breaks and scribal rulings between lines
- stroke: lines drawn inside a line of text

511 tablets have analyses, with these features among others:

- lex, lex_id, gloss: the lexeme of a word and its meaning
- sp: word class
- vs, vt, mood: stem, form and kind of prefix conjugation of a verb
- ps, gn, nu, st, case: person, gender, number, state and case
- prs_ps, prs_gn, prs_nu: person, gender and number of a suffix
- analysis, pos: the analysis as its author wrote it
- reviewer: who made or checked it

A word has the values of its first analysis. Other analyses, notes and lexemes are nodes of the types `analysis`, `comment` and `lex`; the [guide to the analyses](docs/release-0.5.0.md#the-analyses) explains how to use them. The analyses are based on the scholarly literature. Most of them were compiled with AI from DULAT, Tropper's grammar (2012), KTU³, EUPT, and studies and translations of the single texts. Where a word is discussed or a reading is not obvious, a note names the work, usually with the page. Most of them still await review by a specialist.

The text can be printed in the notation of KTU, UDB, EUPT, DULAT or D. Pardee with the text formats `text-trans-ktu`, `text-trans-udb`, `text-trans-eupt`, `text-trans-dulat` and `text-trans-pardee`. Only the notation changes, not the readings.

### Release notes

[0.5.0](docs/release-0.5.0.md) · [0.4.0](docs/release-0.4.0.md) · [0.3.0](docs/release-0.3.0.md)
