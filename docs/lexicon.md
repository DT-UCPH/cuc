# The CUC lexicon

`lexicon/` holds the corpus's own lexicon: one JSON file per lexeme. Analyses
of the corpus link to these lexemes ([agent/annotations/README.md](../agent/annotations/README.md#lexemes)). The dictionaries link to
them too: DULAT, GlOS, Richter, LUPT, Huehnergard, KWU (Tropper's short
dictionary), Halayqa and the CUC tagging lexicon.
Wiktionary and the short Ukrainian glossary are not linked: they may suggest an
annotation, but they are not authorities. One dictionary entry can name several
lexemes, and one lexeme can have entries in several dictionaries. No single
dictionary is the hub.

The lexicon started as the Ugaritic Lexeme Registry (ULR), which was kept as
TSV files in the UgaritLab lexicon repository. It was imported once, and from
then on it is edited here.

## A lexeme

```json
{
  "id": "ULR-01163",
  "language": "ugaritic",
  "lemma": "bʕl",
  "homonym": "II",
  "pos": "noun",
  "senses": [
    {"id": "ULR-01163-1", "pos": "noun", "gender": ["m"], "decided": "auto",
     "gloss": {"en": "lord, owner, master", "ru": "господин, владелец", "de": "Herr, Besitzer"}}
  ],
  "sources": [
    {"source": "dulat", "key": "1126", "label": "bʕl (II)", "page": "203–206", "decided": "auto", "confidence": 1.0,
     "evidence": "anchor source"},
    {"source": "lupt", "key": "bˁl-II", "decided": "reviewed", "by": "…", "note": "…"}
  ],
  "checked": [
    {"source": "glos", "result": "absent", "decided": "reviewed", "by": "…"}
  ]
}
```

`agent/lexicon/schema-v1.json` describes every field.

The rules:

- **What makes a lexeme.**
  - A lexeme belongs to one language.
  - Homonyms are separate lexemes, told apart by `homonym`.
  - A word of another category is another lexeme. The categories are noun, adjective, numeral, verb, pronoun, proper name, gentilic, functor and morpheme.
  - A god or a place is therefore not the same lexeme as the common noun with the same spelling. The DULAT entry `bʕl (II)` links to both *bʕl* "lord" and *Baʕlu*.
  - The stems of a verb are one lexeme, and each sense can name its stem.
- **Senses.**
  - Every lexeme has at least one sense. A word that the dictionaries gloss once has one sense, its default sense.
  - A sense has a gloss in English, Russian, Ukrainian, Hebrew and German. These glosses are the project's own wording, not a dictionary's.
  - A sense may have no gloss yet. Until a person writes one, the reviewer app shows what the linked dictionaries say, and the links stay as the record of where to look.
  - `decided` says who decided the sense: `auto` for a program or a preliminary pass, `reviewed` for a person. `by` names who, and `evidence` says why the part of speech and the gloss were chosen.
  - A sense can give its part of speech, which must belong to the lexeme's category. Examples: a divine name within a proper name, a preposition within a functor.
  - A sense id is the lexeme id and a number, and that number is never given to another sense.
  - A sense that is removed while something still points to it is marked `retired` and is not deleted.
- **Dictionary links.**
  - A link names the whole lexeme, or one sense with `sense`.
  - `decided` says who decided the link. `auto` means a program; `confidence` and `evidence` then say why. `reviewed` means a person; `by` and `note` then say who and why. `review` means a link was decided once, but a later change, such as a split or a merge, put it in doubt: a person has to look at it again.
  - Only keys, labels and pages are stored here. The text of a dictionary article stays in the source library.
  - A link names a particular entry (`key`) and, for a printed dictionary, its page or pages (`page`). DULAT links take the page from the DULAT cache.
- **Uncertainty.** A field can be a guess. Its value is still the best answer, and `uncertain` names the field:
  - a lexeme's `uncertain` can name `pos`;
  - a sense's `uncertain` can name `pos`, `gender`, `stem` and `gloss`.

  A dictionary's question mark becomes an entry in `uncertain`. The field it names must be present.
- **Was the lexeme looked up in a dictionary?**

  | state | record |
  |---|---|
  | not checked | no link and no check for that dictionary |
  | checked by a program, not found | `checked` with `decided: auto` |
  | checked by a person, not there | `checked` with `decided: reviewed` |

  A question mark is never a value. The check refuses one in any field.
- **Spelling variants.** Each spelling of a word is its own lexeme, and the two lexemes name each other in `variants`.
- **Merging.** When two lexemes turn out to be one, the file of the one that goes becomes a redirect: `{"id": "ULR-01065", "mergedInto": "ULR-01009"}`. A `note` can say why. Anything that still names it is led to the lexeme it was merged into. A redirect never leads to another redirect.
- **Entries that name no lexeme** are in `lexicon/unlinked-entries.json`, so that a program does not link them again. An entry is there for one of these reasons:
  - it is not a word: a letter, the word divider, a grammatical term;
  - the sources do not say which lexeme it is;
  - a program found no lexeme for it. The lexicon may lack the word, or the scan of the dictionary may be misread.

  `by` says who decided. `link-books` decides its own entries anew on every run and leaves those of a person alone.

## Ids

A lexeme imported from the registry keeps its id, e.g. `ULR-01163`. A lexeme made since gets six random letters and digits, e.g. `ULR-k7f3q9`. Reviewers who work apart and merge through git therefore never give out the same id. `agent.lexicon.model.new_lexeme_id` makes one.

## Commands

```sh
python -m agent.lexicon check            # every problem with lexicon/
python -m agent.lexicon format           # rewrite the files in canonical form
```

The import from the registry needs a directory that does not exist yet. It also writes a list of what needs a person's decision:

```sh
python -m agent.lexicon import-ulr "$ULR/data/lexeme_registry" \
  --out-dir /tmp/lexicon --report /tmp/ulr-import.md \
  --dulat-cache "$DULAT/app/data/dulat_cache.sqlite" \
  --lupt-glossary Ugaritisches-Glossar.xml \
  --eupt-philology "$EUPT/api/eupt/html" \
  --decisions agent/lexicon/ulr-preliminary.json
```

`--lupt-glossary` and `--eupt-philology` go together. Every source flag is optional; without them the import uses the registry alone.

The registry has senses for about a fifth of its lexemes. The import gives each of the others one default sense and finds its category in this order:

1. the registry's own coarse part of speech;
2. a lemma that is a verbal root, such as `/q-l-l/`;
3. the part of speech of the linked DULAT article;
4. a DULAT cross-reference (*see*, *cf.*, *allog. of*) to a lexeme whose category is known. *See* and *allog. of* also make the two lexemes variants of each other;
5. the variants of a lexeme whose category is known;
6. EUPT, through the LUPT entry: the parts of speech of the word's analyses in the EUPT philological commentaries. When they disagree, the majority wins and the category is marked uncertain;
7. the preliminary decisions file.

The import splits a lexeme whose senses, or whose DULAT article, give two categories:

- the part of the category the registry names first keeps the id;
- each further category becomes a lexeme with an id derived from the old one.

A program's link to the whole old lexeme, and the dictionary entry the lexeme was built from, go to every part. A person's link stays with the first part, is marked `review`, and is listed in the report.

### Linking KWU and Halayqa

After an import, or when the lexicon has changed, link it to the two scanned dictionaries:

```sh
pdftotext -enc UTF-8 "$BOOKS/kwu/kwu.pdf" /tmp/kwu.txt
pdftotext -enc UTF-8 "$BOOKS/halayqa/halayqa.pdf" /tmp/halayqa.txt
python -m agent.lexicon link-books \
  --dulat-cache "$DULAT/app/data/dulat_cache.sqlite" \
  --kwu "$BOOKS/kwu/kwu.index.json" /tmp/kwu.txt \
  --halayqa "$BOOKS/halayqa/halayqa.index.json" /tmp/halayqa.txt \
  --report /tmp/books.md
```

`$BOOKS` is the reviewer app's `sources/books`. The index gives each article its key, headword and page.

Both texts are OCR, and every dictionary numbers homonyms in its own way. So an article is compared with the DULAT article of each lexeme that has its spelling, by what both say independently. When no lemma has that spelling, the headwords of the linked LUPT and Huehnergard entries are tried, such as LUPT `rwẓ` for `/r-ẓ/`. What is compared:

1. the page of DULAT that Halayqa cites, such as "DUL 890". It cites an earlier edition, so the program first learns how its pages map to ours from the articles that are sure;
2. the KTU lines that the article and DULAT both cite;
3. words in common between the gloss and the lexeme's gloss;
4. the part of speech.

| result | when |
|---|---|
| link, `auto` | the evidence points to one lexeme, or it is a word of four letters or more that only one lexeme spells so |
| link, `review` | only the spelling, or only the page, supports it; the part of speech differs; the spelling had to be corrected; or another homonym of the same dictionary fits the lexeme better |
| `undecidable` | several lexemes fit equally well |
| `no-lexeme` | none fits |

Running it again replaces its own links. It keeps every link and every check that a person made. The report lists what needs a person, and the merge candidates: lexemes without a DULAT article that an article shows to be the same word as one that has it. Numbered homonyms, variants and lexemes of another category are not candidates. A merge is decided by `mergeInto` in the preliminary decisions file, after which both commands are run again.

### The preliminary decisions file

`agent/lexicon/ulr-preliminary.json` holds a first parse of the lexemes that no source gives a category to, and a first gloss for the senses that no source glosses. It was made by Claude from the dictionaries, and every decision in it is `auto`: linguists confirm or correct it in the reviewer app. The import uses a category or a gloss only while the sources still leave the field empty; a merge or a removal it always applies. It reports any decision it does not use.

```json
{
  "by": "claude-preliminary",
  "lexemes": {
    "ULR-01896": [{"pos": "noun", "evidence": "…",
                   "sense": {"pos": "noun", "gloss": {"en": "…", "ru": "…", "uk": "…", "he": "…", "de": "…"}}}],
    "ULR-05441": [{"pos": "verb", "sense": {…}}, {"pos": "noun", "sense": {…}}],
    "ULR-05001": {"mergeInto": "ULR-00349", "note": "LUPT lists aštn as a Š form of the root ytn"},
    "ULR-05700": {"notALexeme": "a letter of the alphabet, not a word"}
  },
  "senses": {
    "ULR-03070-1": {"gender": ["m"], "uncertain": ["gloss"], "evidence": "DULAT, KWU",
                    "gloss": {"en": "…", "ru": "…", "uk": "…", "he": "…", "de": "…"}}
  }
}
```

- A list of parts gives one lexeme per part; two parts split the lexeme. `uncertain` on a part and on its sense works as in the lexicon.
- `mergeInto` merges an inflected form or a duplicate into the lexeme it belongs to. Its links move there and are marked `review`.
- `notALexeme` removes the entry and lists its links in `unlinked-entries.json`.
- `senses` gives a gloss in five languages to a sense that has none. It may also give the sense a finer part of speech, if that belongs to the lexeme's category, and a gender, if the sense has none. `evidence` names the dictionaries the gloss was checked against, DULAT first. The gloss is Claude's own wording, not a quotation; `uncertain: ["gloss"]` marks a meaning the dictionaries leave unclear, and the gloss "unexplained word" marks a form no dictionary explains.
