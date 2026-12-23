# Tagging conventions

Altogether, if a sign is part of a lexeme, but it does not appear in a word, it is added to the word by "(". If a sign occurs in a word but it does not occur in the lexeme in DULAT, it is preceded by "&". E.g., in case of a scribal error corrected by editors, the ‘(’ precedes the ‘&’, as in wsp - `(k&wsp` “silver”. Otherwise, at this stage we don't reconstruct missing signs. Letters that an edition restores or adds are written in the [reading](#reading), not in the analysis.

Important: when several consecutive letters are reconstructed, each letter must be marked separately with `(`.

The signs `(` and `&` can also be used for aleph letters (u, i, a).

Comments about variants can be added after  #

## Reading

The corpus text is not changed. When an analysis reads a word differently from the corpus text, write the word in the field `reading`, as an edition prints it. Leave the field empty when the analysis reads the word as it stands, also when the corpus text itself has restored letters in `[ ]`.

| What the reading shows | Corpus text | Reading | Analysis |
|---|---|---|---|
| a restored letter, in `[ ]` | `at .` (KTU 2.42:26) | `at[n]` | `!(ʔ&a!(ytn[` |
| a letter that the scribe left out, in `< >` | `tn` (KTU 1.4 V:8) | `<y>tn` | `!y!(ytn[` |
| an erased or superfluous letter, in `[[ ]]` or `{ }` | `kr{k} t` (KTU 1.14 VI:33-34) | `kr{k}t` | `krt/` |
| a sign that the edition reads differently | `udk` (KTU 2.36:8) | `udh` | `ud/+h` |
| one word that the corpus text divides | `in . bb` (KTU 1.1 II:14) | `inbb` | `inbb/` |
| several words that the corpus text joins | `wld` (KTU 1.14 III:48) | `w ld` | `w` and `!!(yld[/` |

* The analysis parses the word of the reading. The letters in `[ ]` and `< >` belong to the word and get no `(` or `&`. The letters in `[[ ]]` and `{ }` do not appear in the analysis.
* `(` and `&` keep their use for the grammar. In `at[n]` the *n* is restored in the reading, but `(y` is still needed, because the first letter of the root *y-t-n* is not written in this form.
* A wrong sign on the tablet is not a different reading. Leave the reading empty and correct the sign in the analysis: `wsp` is `(k&wsp`. Use the reading only when the edition sees another sign on the tablet.
* When a reading has several words, each word gets its own analysis, part of speech and gloss.
* If scholars read the place differently, give each reading its own alternative and name the source in a comment.

## Lexical tagging

Always check a word in DULAT for the lexeme. Are there homographs? DULAT adds roman numerals in parentheses to a lexeme for disambiguation. For now, we use this convention as well. Also check the part of speech. This rule applies also to the homographic particles, e.g. `-h(I)` pron "his/her" `-h(II)` adverb.

## Suffixes and enclitics

* Pronominal suffixes are prefixed with `+`: `mlk/+h` "his king".
* `~` appears before the postclitic consonants: `!y!rgm[~n` "he says".

For pluralia tantum, keep plural ending explicit in analysis and mark POS with `pl. tant.` (e.g. `hml(t/t=`; `nš(m/m`). 

But adjectives and participles tag feminine ending `-t`, e.g. `mru` "fattened: the feminine singular form is `mr(u&a/t` and the feminine plural is `mr(u&a/t=`.
In III-ˀ nouns aleph letters show case endings, e.g. `ksu` "seat: `ks(u/&u` nominative, `ks(u/&i` genitive, `ks(u/&a` accusative; or plural of `rpu` "Rafa": `rp(u&/m`, `rp(u&i/m`.

## Prefixes and infixes

* Verbal preformatives of the prefix conjugation are between `!!`, e.g. `tqtl` -> `!t!qtl[`.
* Augment that indicates the verbal stem are between `]]`. E.g. a verb with a prefixed `š` (Š-stem), looks like this: `šqtl` -> `]š]qtl[`.
* An infinitive is encoded as `!!qtl[/`.
* An active participle is encoded as `qtl[/`.


## Parts of speech and their categories

The endings in the analysis mark the class of the word:

* nouns, adjectives, and numerals end on `/`.
* lexemes of verbs end on `[`.
* for deverbal noun (infinitive or participle), the order is `[/`.
* prepositions, particles, pronouns are without a special sign at the end.

The field `POS` names the categories. Write them with the short names of this section, always in the same order, and leave none out.

| Word | Categories, in this order | Example |
|---|---|---|
| noun `n.`, adjective `adj.`, names `DN` `PN` `TN` `GN` `MN` | gender, number, state, case | `n. m. sg. cstr. gen.` |
| numeral `num.` | type, gender, number, state, case | `num. card. m. sg. abs. acc.` |
| verb `vb`, suffix conjugation | stem, form, person, gender, number | `vb G suffc. 3 m. sg.` |
| verb `vb`, prefix conjugation | stem, form, kind of prefix form, person, gender, number | `vb G prefc. juss. 3 m. sg.` |
| verb `vb`, imperative | stem, form, gender, number | `vb G impv. m. sg.` |
| verb `vb`, infinitive | stem, form, state, case | `vb G inf. cstr. gen.` |
| verb `vb`, participle | stem, form, gender, number, state, case | `vb Š act. ptcpl. m. sg. abs. nom.` |
| personal pronoun `pers. pn.` | person, gender, number, case (`nom.` or `obl.`) | `pers. pn. 1 c. sg. nom.` |
| demonstrative `dem. pn.` and determinative or relative pronoun `rel. pn.` | gender, number, case | `dem. pn. f. sg. acc.` |
| other pronouns and function words | none | `prep.` |

| Category | Values |
|---|---|
| person | `1` `2` `3` |
| gender | `m.` `f.` `c.` |
| number | `sg.` `du.` `pl.`; a plurale tantum is `pl. tant.` |
| state | `abs.` `cstr.` (a noun with a suffix is `cstr.`) |
| case | `nom.` `gen.` `acc.` `loc.` |
| numeral | `card.` cardinal, `ord.` ordinal, `coll.` collective, `frac.` fraction |
| stem | `G` `Gpass` `Gt` `D` `Dpass` `tD` `L` `Lpass` `tL` `R` `N` `Š` `Špass` `Št` |
| form | `suffc.` `prefc.` `impv.` `inf.` `act. ptcpl.` `pass. ptcpl.`; a lengthened imperative is `impv. leng.` |
| prefix form | `pret.` preterite *yaqtul*, `juss.` jussive *yaqtul*, `long` *yaqtulu*, `vol.` volitive *yaqtula* |
| other pronouns | `interr. pn.` `indef. pn.` |
| function words | `prep.` `conj.` `compl.` (subordinating or completive) `adv.` `narr.` (narrative adverb) `deict.` `interr.` `neg.` `exist.` `neg. exist.` `emph.` (emphatic or asseverative) `voc.` `interj.` |

* **Several are possible.** Write them with a slash in the order of the table: `gen./acc.`, `pret./juss.`, `conj./interr.`
* **It cannot be determined.** Write the name of the category with a question mark: `case?`, `gender?`, `number?`, `state?`, `person?`, `stem?`, `form?`, `prefix?`, `type?`. A category that is missing has simply not been filled in yet.
* **Prefix forms.** The short form is either a preterite or a jussive. If the context does not decide, write `pret./juss.`; if the length of the form is open as well, `pret./juss./long`.
* **Vocative.** Ugaritic has no separate vocative case, and it is not settled which case was used when somebody is addressed (Bordreuil and Pardee 2009, p. 29). Add `voc.` after the case. After the particle *l* write `nom./gen. voc.`, because the particle may be the preposition *l*: `n. m. sg. cstr. nom./gen. voc.` Elsewhere, also after *y*, write `case? voc.`: `PN m. sg. abs. case? voc.`, `n. f. sg. cstr. case? voc. + 1 c. sg. suff.` If the text shows the case, write that case.
* **Imperative.** The person is always the second and is not written.

What is attached to the word follows after ` + `, in this order: energic *-n*, suffix, directive *-h*, enclitics.

| Attached | POS | Example |
|---|---|---|
| energic *-n* | `energic -n`; for `energic -nn` see [below](#the-ending--n-on-verbs) | `vb G prefc. long 3 m. sg. + energic -n` |
| suffix | person, gender, number and `suff.` | `n. m. sg. cstr. nom. + 3 f. sg. suff.` |
| directive *-h* | `dir. -h` | `n. f. sg. abs. acc. + dir. -h` |
| enclitic | `encl. -m`, `encl. -n`, `encl. -y`, `encl. -t` | `prep. + 1 c. sg. suff. + encl. -n` |

The analysis and POS have to agree. A suffix after `+` in the analysis is named in POS with the same person, gender and number, and so is everything after `~`.

## Homonym Disambiguation

Suppose in a text you find the word `il`, meaning "God". DULAT adds "(I)" to it. This means that we encode the word as: `il(I)/`.

## Surface vs. Paradygmatic Form

- An opening parenthesis `(` marks a letter not present in the realized form
- and an ampersand `&` marks a letter not present in the paradigmatic (lexical) form.
- In case of a scribal error corrected by editors, the `(` precedes the `&`, as in `wsp` - `(k&wsp` “silver”.

Pronominal suffixes are prefixed with `+`.
The post-clitic particles are prefixed with `~`.

## NOUNS

### Feminine nouns ending on -t.

* In feminine nouns of which the lexeme ends on `-t`, the `t` is a nominal ending, and therefore needs to appear after the `/`. However, it is also part of the lexeme, so before the `/` it appears as `(t`, like this: `am(t(I)/t` for the lexeme `amt (I)` "female slave". This is similar to `>WL(T/T` אִוֶּלֶת "foolishness" in Proverbs 12:23 in the ETCBC dataset of the MT. 
* The plural of feminine words ending on `-t` is `am(t/t=`. `-t=` is the feminine plural marker.
* A noun that appears without the feminine `-t` in singular, but has it in plural: `gg`, `gg/t=` "roof". 

In pluralia tantum, keep this split ending explicit and mark POS as `pl. tant.`

Adjectives and participles, e.g. `dl` "poor". The feminine singular form is `dl/t` and the feminine plural is `dl/t=`.

Ugaritic corpus is different from the Biblical Hebrew or Syriac corpora, as it has no traditional vocalization, the alphabetic script is basically consonantal. Needless to say, the lack of vowels creates an additional difficulty for the grammatical tagging and disambiguation. However, Ugaritic has three aleph letters that partly report about the vocalization of the forms.  If aleph letters do not show different variants of vocalization of nominal forms, they are not further parsed. Some cases, involving three aleph letters, require special attention:


### III-ˀ nouns

Case endings of nouns with aleph as final consonant, without feminine ending `-t`:
`ksu` "seat" and other final-aleph nouns `ṣbu` "army", `iqnu` "lapiz lazuli", `llu` "baby" etc.


have 3 forms in singualar, processed as follows:

```
nominative	ks(u/&u
genitive	ks(u/&i
accusative	ks(u/&a
```

u, i and a are inflectional ending, and are placed after the "/". However, we put an ampersand in front of it, because a word only has this ending if it ends with aleph.

Plural forms without feminine ending will have two vocalizations: pl. `rpủm`, `rpỉm`
Final aleph nouns with feminine ending t do not have these variations, as the case ending was added after the t ending.

### (2) II-ˀ nominal forms

Some nouns, with or without feminine ending, can have different vocalic patterns in singular and plural and the aleph-sign will show it. E.g. `pit` "boundary"

```
pit singular /piˀtu/
pat plural /piˀātu/
```

`pit` is our paradigmatic lexical form in singular, but if it occurs in the plural, its vocalization changes, and we encode it with:
```
p(i&a(t/t=
```

### (3) Prosthetic aleph

A very special case of aleph that is added in the plural of a noun, namely a prostetic aleph: `dmʿ` "tear". In the plural, it has a prefixed “u”. The same aleph occurs as well in imperative forms (see below), and its function is to break the initial cluster of consonants. In the encoding, we treat it as a prefix, e.g.:


`udmʿth` `!(ʔ&u!dmʿ(t/t+h` ”his tears” (TODO: maybe think about other marker than !! for the prefix, because this is used for verbal prefixes.:


## Pronominal suffixes

We use the following conventions to parse and disambiguate pronominal suffixes:

| Singular | Dual | Plural |
|---|---|---|
| 1cs	`+y`, `+n=`, `+ny` | 1cd	`+ny=` | 1cp	`+n` |
| 2ms	`+k` | 2cd	`+km=` | 2mp	`+km` |
| 2fs	`+k=` | | 2fp	`+kn` |
| 3ms	`+h` | 3cd	`+hm=` | 3mp	`+hm` |
| 3fs	`+h=` | | 3fp	`+hn` |

An *-n-* before the suffix is written separately, `~n+h`; see [The ending -n on verbs](#the-ending--n-on-verbs).

## VERBS

Verbs with a double middle radical have ":d" at the end of the word. Stems with reduplications are notified :l (pālil) and :r (pilpil).
Verbs of internal passive stems are not fully vocalized but have :pass at the end of the word.

Consonants that indicate the verbal stem are between `]]`. E.g. a verb with a prefixed š (š-stem), looks like this: `šqtl` -> `]š]qtl[`.
Verbal preformatives of the prefixkonjugation are between `!!`, e.g. `tqtl` -> `!t!qtl[`.

The assimilated letter n, either of the root or the N-stem, is added by means of `(`.

Some difficult cases, especially those that involve aleph letters:

In verbs with aleph in the root, the ʔ should be visible, because we follow the lexicon DULAT, which uses "ʔ" in verbs. E.g., the G participle feminine plural of `/š-ʔ-b/` has the surface text `šibt`. We encode it as `š(ʔ&ib[/t=` "those (f, pl) who draw water". It consists of the following parts:

* `š` the first radical
* `(ʔ` the second radical, not realized in the realized text.
* `&i` the vowel after the `ʔ`, which is realized in the give text but is not found in the lexeme.  
* `b` the third radical
* `[` the end of the verbal root. After "[" follows the verbal ending, which is empty here.
* `/` the marker of the nominal ending
* `t=` the nominal ending `t=` marks the feminine plural form.

If the verb is of I or II-aleph root, firstly aleph is added by `(`, and then the vocalization is added by `&`:

```
!yrš[ "he desires"; !t!(]n](ʔ&adm[ "she blushed" (in the N-stem)
š(ʔ&ib[/t= "(they, fem) water-drawers" (active participle).
```

But if the verb is III-aleph root, the aleph is added by `(`, `[` marks the end of the root, and then the vocalization is added by `&`, because the verb has a verbal inflectional ending:

```
!!(nš(ʔ[&a "raise!" (lengthened imperative)
!y!(nš(ʔ[&u
```

If the i after the aleph in III-aleph verbs is silent, it is not a verbal ending and it comes before the `[`:

```
!!(yṣ(ʔ&i[
```

For aleph as a prefix, the vocalization is marked as follows:
```
!(ʔ&a!šlw[ "I will be in peace"
```

Forms with * need further disambiguation.

## SUFFIX CONJUGATION

Various plural verb forms ended on a vowel “u”. In Biblical Hebrew, this happens as well, and there the vowel is indicated with the final vowel letter ו. In Ugaritic, this final vowel letter is never written. To indicate that a verb is in the plural we add `:w` in these cases where there is no other visible indication that a verb is in the plural.

| Singular | Plural | Dual |
|---|---|---|
| 3m `qtl[` | 3m `qtl[:w`	* | 3m `qtl[`* |
| 3f `qtl[t===` | 3f `qtl[`* | 3f `qtl[t`* |
| 2m `qtl[t=` | 2m `qtl[tm` | 2m `qtl[tm=` |
| 2f `qtl[t==` | 2f `qtl[tn` | 2f `qtl[tm==` |
| 1c `qtl[t` | 1c `qtl[n` or `qtl[`* | 1c `qtl[n=` or `qtl[y` |

## PREFIX CONJUGATION

| Singular | Plural | Dual |
|---|---|---|
| 3m `!y!qtl[` | 3m `!t!qtl[:w` | 3m `!y=!qtl[` or `!t!qtl[` |
| 3f `!t!qtl[` | 3f `!t!qtl[n` | 3f `!t!qtl[*` |
| 2m `!t=!qtl[` | 2m `!t===!qtl[` | 2m `!t!qtl[`* |
| 2f `!t==!qtl[` | 2f `!t!qtl[n=` | 2f `!t!qtl[`* |
| 1c `!(ʔ$a!qtl[` | 1c `!n!qtl[` |  |


## Infinitive

`!!qtl[/`

## Active participle 

`qtl[/`

## Imperative

`!!qtl[`


## ENCLITIC PARTICLES

The enclitic particles are prefixed with `~` in the encoding.

The *-t* of the pronouns *dt*, *hndt* and *hnkt* is written as the enclitic: `d~t`, `hnd~t`, `hnk~t`, with `+ encl. -t` in POS. It is more likely the particle than the feminine ending (Bordreuil and Pardee 2009, p. 42, on *hndt* and *hnkt*).

### The ending -n on verbs

An *-n* at the end of a verb can be four different things. Each has its own spelling, so that the forms can be counted later.

| The *-n* is | Analysis | POS |
|---|---|---|
| the ending of the long form in the dual, the masculine plural and 2 f. sg. (*yaqtulūna*) | `!y!qtl[n` | `long` |
| energic *-n* without a suffix | `!y!qtl[~n` | `+ energic -n` |
| the suffix "me" | `!y!qtl[+n=` | `+ 1 c. sg. suff.` |
| the suffix "us" | `!y!qtl[+n` | `+ 1 c. pl. suff.` |

The suffix of the third person can follow the energic *-n* or merge with it. The *h* of the suffix is always in the analysis, with `(` when it is not written. In this way *-h*, *-nh*, *-nn* and *-n* "him" are all found as `+h` or `+(h`.

| Written | "him" | "her" |
|---|---|---|
| *-h* | `!y!qtl[+h` | `!y!qtl[+h=` |
| *-nh* | `!y!qtl[~n+h` | `!y!qtl[~n+h=` |
| *-nn* | `!y!qtl[~n+(h&n` | `!y!qtl[~n+(h=&n` |
| *-n* | `!y!qtl[~n+(h` | `!y!qtl[~n+(h=` |

`tluan` "she became weary of him" (KTU 1.14 I:33), where *-an* stands for *-ann*, is `!t!l(ʔ&u(y(I)[~(n&a+(h&n`.

* The feminine plural has the *-n* in the short form too, so `!t!qtl[n` 3 f. pl. does not show whether the form is long.
* A written *-nn* normally has a suffix. Write `~nn` without one, `+ energic -nn`, only as an alternative or where the text does not show whether there is a suffix.
* On a noun, a preposition or a particle `~n` is the enclitic *-n*: `ˤm(I)~n+y` "with me" is `prep. + 1 c. sg. suff. + encl. -n`.
* On a verb `~n` is the energic *-n*; on an infinitive or a participle only before a suffix. If you take it as the enclitic *-n*, say so in POS.

### Directive h

Directive h is encoded as `~h`.

## VARIANTS

Sometimes we could not disambiguate the consonantal spelling even on the level of lexemes or to give preference to one of the interpretations. In such cases both readings are preserved, 9878-9880:

```
ḥšk	!!ḥš(I)[/+k # with Smith Pitard, or !!ḥšk[ with DULAT
ˤṣk	!!ˤṣ[/+k # with Smith Pitard, or ˤṣ/+k with DULAT
ˤbṣk	!!ˤbṣ[/+k # with Smith Pitard, or ˤbṣ/+k with DULAT
```

## Q/A

Q: How do we parse pluralia tantum in the construct state? `pn(m/​` or `pn/(m​`?

A: We decided to do `pn(m/m​`, as well as `nš(m/m​`, `šm(m/m​` etc. The construct state will be `pn(m/`​ as the surface form is `pn`.


Q: `mid/`​ and `mud/`​ "strength" are free variants without clear distribution. Do we need to keep both variants, or just one, which is in the context?

A: DULAT has `mỉ/ủd​`, so please write either `mid/`​ or `mud/`​ depending on what you have in your text and put `mỉ/ủd`​ into the DULAT reference column so we can link it through DULAT’s article to the same lemma automatically later.


