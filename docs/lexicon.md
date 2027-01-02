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

## How a lemma is written

A Ugaritic lemma is written the same way whichever dictionary the word comes
from.

- The lemma of a verb is its root, with the consonants between slashes and
  hyphens: `/y-t-n/`. A root with a middle *w* or *y* that the tablets never
  write has two consonants, as in DULAT: `/q-m/`.
- A consonant that can be missing stands in brackets, `/m-r(-r)/`. Consonants
  that vary are set apart by a slash or a colon, `/l-ʔ-y/w/`.
- An asterisk marks a root known only from words made from it: `*/n-ḏ-r/`.
- Where the root of a verb is unknown, the lemma is the form on the tablet, and
  `uncertain` names `lemma`.
- Every other word is written in the signs of the tablets, without vowels. Alef
  is `ả`, `ỉ` or `ủ` in a word and `ʔ` in a root.
- A lemma that covers two spellings, such as `ks/śm(n)`, is one lexeme. The
  spellings it covers need no lexeme of their own.
- The spelling of the dictionary itself, such as `√ytn` or a form with vowels,
  is the `label` of the link.

Hurrian and other foreign words keep the spelling of their dictionary.

## Meanings and dictionary links

- Every lexeme has at least one sense. The glosses are the project's own
  wording, not quotations from a dictionary.
- `sources` names the dictionary entries for the lexeme, with the page where it
  is known. An entry can lead to several lexemes.
- Each language has its own dictionaries. Ugaritic lexemes cite DULAT, GlOS,
  LUPT, Huehnergard's glossary, KWU, Halayqa, DNWSI and CARTU. Names of gods, people and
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

## Semantic categories

`categories` says in which categories of a semantic glossary a lexeme stands. The
only such glossary so far is that of J. C. de Moor and K. Spronk, *A Cuneiform
Anthology of Religious Texts from Ugarit* (CARTU, 1987), pp. 178–192. It arranges
the words of the religious texts in 77 numbered categories, such as 15
"Hydrology" or 52 "Social relations – family";
`agent/lexicon/semantic-categories.json` names them all.

- A word can stand in several categories. `entry` is the entry of CARTU's
  alphabetical glossary that the category belongs to, one of the `sources`.
- The categories follow the meaning that CARTU gives the word. Where that is not
  the meaning in this lexicon, or where it is not sure which homonym a category
  means, `decided` is `review` and `note` gives the reason.
- A lexeme without categories is not in CARTU, which covers 34 texts, or could
  not be found there.

`python -m agent.lexicon link-cartu GLOSSARY.json --dulat-cache CACHE.sqlite`
makes the links and the categories again. The glossary is copyrighted, so the
index that the command reads is not in this repository.
`agent/lexicon/cartu-decisions.json` settles the entries that the program cannot.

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
