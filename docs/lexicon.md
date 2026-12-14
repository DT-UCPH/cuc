# The CUC lexicon

`lexicon/` holds the corpus's own lexicon: one JSON file per lexeme. Analyses
of the corpus will link to these lexemes (issue #58). The dictionaries link to
them too: DULAT, GlOS, Richter, LUPT, Huehnergard, Wiktionary, the Ukrainian
lexicon and the CUC tagging lexicon. One dictionary entry can name several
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
    {"id": "ULR-01163-1", "pos": "noun", "gender": ["m"],
     "gloss": {"en": "lord, owner, master", "ru": "господин, владелец", "de": "Herr, Besitzer"}}
  ],
  "sources": [
    {"source": "dulat", "key": "1126", "label": "bʕl (II)", "decided": "auto", "confidence": 1.0,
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
  - A sense has a gloss in English, Russian, Ukrainian, Hebrew and German. These glosses are the project's own wording, not a dictionary's.
  - A sense can give its part of speech, which must belong to the lexeme's category. Examples: a divine name within a proper name, a preposition within a functor.
  - A sense id is the lexeme id and a number, and that number is never given to another sense.
  - A sense that is removed while something still points to it is marked `retired` and is not deleted.
- **Dictionary links.**
  - A link names the whole lexeme, or one sense with `sense`.
  - `decided` says who decided the link. `auto` means a program; `confidence` and `evidence` then say why. `reviewed` means a person; `by` and `note` then say who and why.
  - Only keys and labels are stored here. The text of a dictionary article stays in the source library.
- **Was the lexeme looked up in a dictionary?**

  | state | record |
  |---|---|
  | not checked | no link and no check for that dictionary |
  | checked by a program, not found | `checked` with `decided: auto` |
  | checked by a person, not there | `checked` with `decided: reviewed` |

  A question mark is never a value. The check refuses one in any field.
- **Spelling variants.** Each spelling of a word is its own lexeme, and the two lexemes name each other in `variants`.
- **Merging.** When two lexemes turn out to be one, the file of the one that goes becomes a redirect: `{"id": "ULR-01065", "mergedInto": "ULR-01009"}`. Anything that still names it is led to the lexeme it was merged into. A redirect never leads to another redirect.
- **Entries that name no lexeme** are in `lexicon/unlinked-entries.json`, so that a program does not link them again. An entry is there for one of two reasons:
  - it describes a letter, not a word;
  - the sources do not say which lexeme it is.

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
  --out-dir /tmp/lexicon --report /tmp/ulr-import.md
```

The import splits a lexeme whose senses belong to different categories:

- the part of the category the registry names first keeps the id;
- each further category becomes a lexeme with an id derived from the old one.

A program's link to the whole old lexeme, and the dictionary entry the lexeme was built from, go to every part. A person's link stays with the first part and is listed in the report for review.
