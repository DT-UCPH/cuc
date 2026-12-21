# The CUC lexicon

`lexicon/` is the corpus's own lexicon: the Ugaritic words, and the Hurrian
words of the alphabetic texts. Each file describes one lexeme: its language,
its spelling, its part of speech, its meanings, and where the dictionaries
treat it.

```json
{
  "id": "ULR-01163",
  "language": "ugaritic",
  "lemma": "bʕl",
  "homonym": "II",
  "pos": "noun",
  "senses": [
    {"id": "ULR-01163-1", "pos": "noun", "gender": ["m"], "decided": "auto",
     "gloss": {"en": "lord, owner, master", "de": "Herr, Besitzer"}}
  ],
  "sources": [
    {"source": "dulat", "key": "1126", "label": "bʕl (II)", "page": "203–206", "decided": "auto"}
  ]
}
```

## What counts as a lexeme

- Homonyms are separate lexemes, told apart by `homonym`.
- A name is a different lexeme from the common noun it comes from. The DULAT
  entry `bʕl (II)` therefore leads to two lexemes: *bʕl* "lord" and the god
  *Baʕlu*.
- All stems of a verb belong to one lexeme. A sense can name its stem.
- Each spelling is its own lexeme. The spellings of one word name each other in
  `variants`.

## Meanings and dictionary links

- Every lexeme has at least one sense. The glosses are the project's own
  wording, not quotations from a dictionary.
- `sources` names the dictionary entries for the lexeme, with the page where it
  is known. An entry can lead to several lexemes.
- Each language has its own dictionaries. Ugaritic lexemes cite DULAT, GlOS,
  LUPT, Huehnergard's glossary, KWU, Halayqa and DNWSI. Names of gods, people and
  places, and words that are used as divine titles, also cite the *Dictionary of
  Deities and Demons in the Bible* (DDD). Words that Akkadian texts from Ugarit
  spell out in syllables cite J. Huehnergard, *Ugaritic Vocabulary in Syllabic
  Transcription* (2008). Words with an Akkadian relative cite L. Kogan and
  M. Krebernik, *Etymological Dictionary of Akkadian* (EDA, vol. 1). Hurrian lexemes
  cite Th. Richter, *Bibliographisches Glossar des Hurritischen* (2012),
  pp. 512–544.
  A loanword is a lexeme of the language that uses it, and it cites the
  dictionaries of both.
- The `label` of a link is the headword as the dictionary prints it. Where the
  OCR of a scanned dictionary misread it, a reviewer may correct the label; the
  `key` and `page` still point to the same place in the scan.
- `decided` says how far to trust a sense or a link: `auto` was decided by a
  program, `reviewed` by a person, and `review` has to be looked at again.
- `uncertain` names the fields that are a guess, for example `gloss`.
- `checked` records that the lexeme was looked up in a dictionary and is not
  there.

## Changing the lexicon

- An id is never used again. When two lexemes turn out to be one, the file of
  one of them stays and points to the other: `"mergedInto": "ULR-01009"`.
- Dictionary entries that belong to no lexeme are listed in
  `lexicon/unlinked-entries.json`, with the reason.
- `python -m agent.lexicon add-words WORDS.json --by NAME` adds the words of a
  dictionary that the lexicon does not have yet, or links them to lexemes it has.
- `python -m agent.lexicon move-links LIST.json --by NAME` links articles to other lexemes
  and merges lexemes that repeat each other.

`agent/lexicon/schema-v1.json` describes every field. Check the files after a
change:

```sh
python -m agent.lexicon check
```
