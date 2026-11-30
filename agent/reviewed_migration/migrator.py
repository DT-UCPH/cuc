"""Migrate reviewed tablet files to current TF-aligned token ids and conventions."""

from __future__ import annotations

import re
from dataclasses import dataclass, replace
from difflib import SequenceMatcher
from pathlib import Path

from reviewed_normalization import normalize_reviewed_analysis


@dataclass(frozen=True)
class TokenRow:
    token_id: str
    surface: str
    ref: str
    analysis: str
    dulat: str
    pos: str
    gloss: str
    comment: str
    sign_span: str = ""
    glos: str = ""
    parallels: str = ""


@dataclass(frozen=True)
class TokenGroup:
    token_id: str
    surface: str
    ref: str
    rows: tuple[TokenRow, ...]
    sign_span: str = ""


class ReviewedTabletMigrator:
    """Rewrite reviewed tablets against the current TF raw token stream."""

    _EDITORIAL_CHANGE_COMMENT = "Token changed from previous version."
    _LEGACY_TOKENIZATION_COMMENT = "Migrated from legacy reviewed tokenization."

    def migrate(self, reviewed_path: Path, raw_path: Path, auto_path: Path) -> str:
        include_sign_span = self._has_sign_span_column(reviewed_path)
        include_references = any(
            line.startswith("id\t")
            and [cell.strip().lower() for cell in line.split("\t")[-2:]] == ["glos", "parallels"]
            for line in reviewed_path.read_text(encoding="utf-8").splitlines()
        )
        reviewed_groups = self._parse_reviewed_groups(reviewed_path)
        raw_groups = self._parse_raw_groups(raw_path)
        raw_groups = self._limit_raw_groups_to_reviewed_refs(reviewed_groups, raw_groups)
        auto_groups = self._parse_reviewed_groups(auto_path)
        auto_by_id = {group.token_id: group for group in auto_groups}

        header_columns = ["id", "surface form"]
        if include_sign_span:
            header_columns.append("sign span")
        header_columns.extend(["morphological parsing", "DULAT", "POS", "gloss", "comments"])
        if include_references:
            header_columns.extend(["GlOS", "parallels"])
        output_lines = ["\t".join(header_columns)]
        current_ref: str | None = None

        reviewed_seq = [self._normalize_surface(group.surface) for group in reviewed_groups]
        raw_seq = [self._normalize_surface(group.surface) for group in raw_groups]
        matcher = SequenceMatcher(a=reviewed_seq, b=raw_seq, autojunk=False)

        # Notes of old tokens that have no target token wait for the next one.
        pending: tuple[str, ...] = ()

        for tag, i1, i2, j1, j2 in matcher.get_opcodes():
            if tag == "equal" or (tag == "replace" and i2 - i1 == j2 - j1):
                for offset in range(i2 - i1):
                    reviewed_group = reviewed_groups[i1 + offset]
                    raw_group = raw_groups[j1 + offset]
                    emitted = self._migrate_pair(
                        reviewed_group, raw_group, auto_by_id.get(raw_group.token_id)
                    )
                    emitted, pending = self._with_notes(emitted, pending), ()
                    current_ref = self._append_group(
                        output_lines,
                        current_ref,
                        raw_group.ref,
                        emitted,
                        include_sign_span=include_sign_span, include_references=include_references,
                    )
                continue

            if self._is_simple_concatenation(reviewed_groups[i1:i2], raw_groups[j1:j2]):
                raw_group = raw_groups[j1]
                joined = self._joined_merge_group(reviewed_groups[i1:i2], raw_group)
                if joined is not None:
                    emitted = self._with_notes(joined, pending)
                else:
                    reviewed_comments = tuple(
                        stripped for stripped in (
                            _MERGE_MARKER_RE.sub("", comment).strip(" |")
                            for comment in self._group_comments(reviewed_groups[i1:i2])
                        ) if stripped
                    )
                    emitted = self._fallback_group(
                        raw_group,
                        auto_by_id.get(raw_group.token_id),
                        extra_comments=pending + reviewed_comments,
                    )
                pending = ()
                current_ref = self._append_group(
                    output_lines,
                    current_ref,
                    raw_group.ref,
                    emitted,
                    include_sign_span=include_sign_span, include_references=include_references,
                )
                continue

            if self._is_simple_split(reviewed_groups[i1:i2], raw_groups[j1:j2]):
                split_groups = self._migrate_split_group(
                    reviewed_groups[i1],
                    raw_groups[j1:j2],
                    auto_by_id,
                )
                split_groups[0], pending = self._with_notes(split_groups[0], pending), ()
                for raw_group, emitted in zip(raw_groups[j1:j2], split_groups, strict=True):
                    current_ref = self._append_group(
                        output_lines,
                        current_ref,
                        raw_group.ref,
                        emitted,
                        include_sign_span=include_sign_span, include_references=include_references,
                    )
                continue

            # Old and new tokens do not correspond one to one. Keep each old
            # token's comments on the new token of the same line, else on the
            # first new token of the block, else on the next token emitted.
            raw_block = raw_groups[j1:j2]
            # Within the block, a token on the same line with the same surface
            # is still the same word: migrate it as aligned.
            matched: dict[int, TokenGroup] = {}
            unmatched: list[TokenGroup] = []
            for reviewed_group in reviewed_groups[i1:i2]:
                target = next(
                    (k for k, group in enumerate(raw_block) if k not in matched
                     and group.ref == reviewed_group.ref
                     and self._normalize_surface(group.surface)
                     == self._normalize_surface(reviewed_group.surface)),
                    None,
                )
                if target is None:
                    unmatched.append(reviewed_group)
                else:
                    matched[target] = reviewed_group
            notes: dict[int, tuple[str, ...]] = {}
            for reviewed_group in unmatched:
                comments = self._group_comments([reviewed_group])
                if not raw_block:
                    pending += comments
                    continue
                target = next(
                    (k for k, group in enumerate(raw_block) if group.ref == reviewed_group.ref), 0
                )
                notes[target] = notes.get(target, ()) + comments
            for k, raw_group in enumerate(raw_block):
                auto_group = auto_by_id.get(raw_group.token_id)
                extra = notes.get(k, ())
                if k == 0:
                    extra, pending = pending + extra, ()
                if k in matched:
                    emitted = self._with_notes(
                        self._migrate_pair(matched[k], raw_group, auto_group), extra
                    )
                else:
                    emitted = self._fallback_group(raw_group, auto_group, extra_comments=extra)
                current_ref = self._append_group(
                    output_lines,
                    current_ref,
                    raw_group.ref,
                    emitted,
                    include_sign_span=include_sign_span, include_references=include_references,
                )

        return "\n".join(output_lines) + "\n"

    def _migrate_pair(
        self, reviewed_group: TokenGroup, raw_group: TokenGroup, auto_group: TokenGroup | None
    ) -> TokenGroup:
        if reviewed_group.surface == raw_group.surface:
            return self._migrate_aligned_group(reviewed_group, raw_group)
        if self._is_editorial_surface_change_only(reviewed_group.surface, raw_group.surface):
            return self._preserve_reviewed_group(
                reviewed_group, raw_group, extra_comment=self._EDITORIAL_CHANGE_COMMENT
            )
        respelled = self._respelled_group(reviewed_group, raw_group, auto_group)
        if respelled is not None:
            return respelled
        # The old analysis no longer fits the new surface. Its comments and
        # references stay as notes for the reviewer.
        return self._fallback_group(
            raw_group, auto_group, extra_comments=self._group_comments([reviewed_group])
        )

    def _respelled_group(
        self, reviewed_group: TokenGroup, raw_group: TokenGroup, auto_group: TokenGroup | None
    ) -> TokenGroup | None:
        """Keep reviewed rows when the new reading only resolves a marked letter.

        The old analysis marked a substitution (``l(ṭ&ṯpn/``) or a restored letter
        (``!y!ˤn(y(I)[``); the new TF reading writes that letter. When the analysis
        without those marks equals an automatic analysis of the same DULAT entry,
        the reviewed interpretation still holds: take the automatic analysis and
        keep the reviewed DULAT, POS, gloss and comment.
        """
        if auto_group is None:
            return None
        rows = []
        for row in reviewed_group.rows:
            candidates = {
                auto.analysis for auto in auto_group.rows
                if auto.dulat == row.dulat and auto.analysis in self._resolved_spellings(row.analysis)
            }
            if len(candidates) != 1:
                return None
            rows.append(replace(
                row, token_id=raw_group.token_id, surface=raw_group.surface, ref=raw_group.ref,
                analysis=candidates.pop(), sign_span=raw_group.sign_span,
                comment=self._append_comment(row.comment, self._EDITORIAL_CHANGE_COMMENT)
                if row.comment else self._EDITORIAL_CHANGE_COMMENT,
            ))
        return replace(raw_group, rows=tuple(rows))

    @staticmethod
    def _resolved_spellings(analysis: str) -> set[str]:
        """The analysis with its substitution and restoration marks resolved."""
        collapsed = re.sub(r"\((\w)&\w", r"\1", analysis)
        variants = {collapsed}
        restored = [match.start() for match in re.finditer(r"\((?=\w)", collapsed)]
        for position in restored:
            variants.add(collapsed[:position] + collapsed[position + 1:])
        if restored:
            variants.add(re.sub(r"\((?=\w)", "", collapsed))
        return variants

    def _joined_merge_group(
        self, reviewed_groups: list[TokenGroup], raw_group: TokenGroup
    ) -> TokenGroup | None:
        """One word that was split across tokens (a MERGE pair) and is now one token."""
        def fields(group: TokenGroup) -> list[tuple[str, ...]]:
            return [(row.analysis, row.dulat, row.pos, row.gloss) for row in group.rows]
        first = fields(reviewed_groups[0])
        if any(fields(group) != first for group in reviewed_groups[1:]):
            return None
        rows = []
        for index, row in enumerate(reviewed_groups[0].rows):
            comments = [
                _MERGE_MARKER_RE.sub("", group.rows[index].comment).strip(" |")
                for group in reviewed_groups
            ]
            rows.append(replace(
                row, token_id=raw_group.token_id, surface=raw_group.surface, ref=raw_group.ref,
                sign_span=raw_group.sign_span,
                comment=self._merge_comments(*dict.fromkeys(comments), self._EDITORIAL_CHANGE_COMMENT),
            ))
        return replace(raw_group, rows=tuple(rows))

    def _merge_identical_rows(self, rows: list[TokenRow]) -> list[TokenRow]:
        """Alternatives of a split token can agree on one part; keep that part once."""
        merged: dict[tuple[str, ...], TokenRow] = {}
        for row in rows:
            key = (row.analysis, row.dulat, row.pos, row.gloss, row.glos, row.parallels)
            if key in merged:
                merged[key] = replace(
                    merged[key], comment=self._merge_comments(merged[key].comment, row.comment)
                )
            else:
                merged[key] = row
        return list(merged.values())

    def _with_notes(self, group: TokenGroup, notes: tuple[str, ...]) -> TokenGroup:
        if not notes:
            return group
        return replace(group, rows=tuple(
            replace(row, comment=self._merge_comments(*notes, row.comment)) for row in group.rows
        ))

    def _migrate_split_group(
        self,
        reviewed_group: TokenGroup,
        raw_groups: list[TokenGroup],
        auto_by_id: dict[str, TokenGroup],
    ) -> list[TokenGroup]:
        override = self._split_override(reviewed_group, raw_groups)
        if override is not None:
            return override

        reviewed_comments = self._group_comments([reviewed_group])
        migrated_by_index: dict[int, list[TokenRow]] = {}
        meaningful_indices = [
            index for index, raw_group in enumerate(raw_groups) if raw_group.surface
        ]

        for reviewed_row in reviewed_group.rows:
            analysis_parts = self._split_analysis_field(
                reviewed_row.analysis, len(meaningful_indices)
            )
            if analysis_parts is None or not all(
                self._analysis_matches_surface(analysis, raw_groups[raw_index].surface)
                for analysis, raw_index in zip(
                    analysis_parts, meaningful_indices, strict=True
                )
            ):
                continue
            dulat_parts = self._split_semicolon_field(
                reviewed_row.dulat, len(meaningful_indices)
            )
            pos_parts = self._split_semicolon_field(
                reviewed_row.pos, len(meaningful_indices)
            )
            gloss_parts = self._split_semicolon_field(
                reviewed_row.gloss, len(meaningful_indices)
            )

            part_dulats = [
                dulat_parts[part_index]
                if dulat_parts is not None
                else self._first_source_row(
                    raw_groups[raw_index], auto_by_id.get(raw_groups[raw_index].token_id)
                ).dulat
                for part_index, raw_index in enumerate(meaningful_indices)
            ]
            # GlOS names one lexeme: keep it on the part with that DULAT entry,
            # or as a note on the first part when no part has it.
            glos_parts = [part == reviewed_row.dulat for part in part_dulats]
            for part_index, raw_index in enumerate(meaningful_indices):
                raw_group = raw_groups[raw_index]
                auto_row = self._first_source_row(
                    raw_group, auto_by_id.get(raw_group.token_id)
                )
                glos_note = (
                    f"Legacy GlOS: {reviewed_row.glos}"
                    if reviewed_row.glos and part_index == 0 and not any(glos_parts)
                    else ""
                )
                migrated_by_index.setdefault(raw_index, []).append(
                    TokenRow(
                        token_id=raw_group.token_id,
                        surface=raw_group.surface,
                        ref=raw_group.ref,
                        analysis=analysis_parts[part_index],
                        dulat=part_dulats[part_index],
                        pos=pos_parts[part_index]
                        if pos_parts is not None
                        else auto_row.pos,
                        gloss=gloss_parts[part_index]
                        if gloss_parts is not None
                        else auto_row.gloss,
                        comment=self._merge_comments(
                            reviewed_row.comment,
                            glos_note,
                            self._LEGACY_TOKENIZATION_COMMENT,
                        ),
                        glos=reviewed_row.glos if glos_parts[part_index] else "",
                        parallels=reviewed_row.parallels,
                        sign_span=raw_group.sign_span,
                    )
                )

        migrated_groups: list[TokenGroup] = []
        for raw_index, raw_group in enumerate(raw_groups):
            migrated_rows = self._merge_identical_rows(migrated_by_index.get(raw_index, []))
            if migrated_rows:
                migrated_groups.append(
                    TokenGroup(
                        token_id=raw_group.token_id,
                        surface=raw_group.surface,
                        ref=raw_group.ref,
                        rows=tuple(migrated_rows),
                        sign_span=raw_group.sign_span,
                    )
                )
                continue
            migrated_groups.append(
                self._fallback_group(
                    raw_group,
                    auto_by_id.get(raw_group.token_id),
                    extra_comments=reviewed_comments,
                )
            )
        return migrated_groups

    def _split_override(
        self, reviewed_group: TokenGroup, raw_groups: list[TokenGroup]
    ) -> list[TokenGroup] | None:
        """Apply reviewed reconstructions that cannot be inferred from token surfaces alone."""
        if reviewed_group.surface != "ḫršnr" or tuple(
            group.surface for group in raw_groups
        ) != ("ḫršn", "r"):
            return None

        source = reviewed_group.rows[0]
        fields = (
            ("ḫršn(I)/", source.dulat, source.pos, source.gloss),
            ("&gr(I)/", "ġr (I)", source.pos, "mountain"),
        )
        migrated_groups: list[TokenGroup] = []
        for raw_group, (analysis, dulat, pos, gloss) in zip(
            raw_groups, fields, strict=True
        ):
            row = TokenRow(
                token_id=raw_group.token_id,
                surface=raw_group.surface,
                ref=raw_group.ref,
                analysis=analysis,
                dulat=dulat,
                pos=pos,
                gloss=gloss,
                comment=self._merge_comments(
                    source.comment,
                    self._LEGACY_TOKENIZATION_COMMENT,
                ),
                glos=source.glos if dulat == source.dulat else "", parallels=source.parallels,
                sign_span=raw_group.sign_span,
            )
            migrated_groups.append(
                TokenGroup(
                    token_id=raw_group.token_id,
                    surface=raw_group.surface,
                    ref=raw_group.ref,
                    rows=(row,),
                    sign_span=raw_group.sign_span,
                )
            )
        return migrated_groups

    @staticmethod
    def _split_analysis_field(value: str, count: int) -> list[str] | None:
        if count <= 0:
            return []
        parts = [part.rstrip(";") for part in value.split()]
        return parts if len(parts) == count else None

    @staticmethod
    def _split_semicolon_field(value: str, count: int) -> list[str] | None:
        if count <= 0:
            return []
        # Components are separated with '|' (current convention) or ';' (older files).
        separator = "|" if "|" in value else ";"
        parts = [part.strip() for part in value.split(separator)]
        return parts if len(parts) == count else None

    @staticmethod
    def _analysis_matches_surface(analysis: str, surface: str) -> bool:
        normalized = re.sub(r"\([IV]+\)", "", analysis)
        analysis_letters = "".join(character for character in normalized if character.isalpha())
        surface_letters = "".join(character for character in surface if character.isalpha())
        if not analysis_letters or not surface_letters:
            return False
        return SequenceMatcher(
            a=analysis_letters,
            b=surface_letters,
            autojunk=False,
        ).ratio() >= 0.6

    @staticmethod
    def _first_source_row(raw_group: TokenGroup, auto_group: TokenGroup | None) -> TokenRow:
        return (auto_group.rows if auto_group is not None else raw_group.rows)[0]

    @staticmethod
    def _reference_notes(groups: list[TokenGroup]) -> tuple[str, ...]:
        # A fallback to automatic rows cannot assign GlOS or parallels to a new
        # analysis, so it keeps them as notes for the reviewer.
        return tuple(dict.fromkeys(
            text
            for group in groups
            for row in group.rows
            for text in (f"Legacy GlOS: {row.glos}" if row.glos else "",
                         f"Legacy parallels: {row.parallels}" if row.parallels else "")
            if text
        ))

    @classmethod
    def _group_comments(cls, groups: list[TokenGroup]) -> tuple[str, ...]:
        # An ambiguous tokenization fallback retains the source comments and
        # references as notes even when it cannot assign them to an analysis.
        comments = tuple(row.comment for group in groups for row in group.rows if row.comment)
        return tuple(dict.fromkeys(comments + cls._reference_notes(groups)))

    def _migrate_aligned_group(
        self,
        reviewed_group: TokenGroup,
        raw_group: TokenGroup,
    ) -> TokenGroup:
        refreshed_rows: list[TokenRow] = []
        seen: set[tuple[str, ...]] = set()

        for row in reviewed_group.rows:
            refreshed = TokenRow(
                token_id=raw_group.token_id,
                surface=raw_group.surface,
                ref=raw_group.ref,
                analysis=row.analysis,
                dulat=row.dulat,
                pos=row.pos,
                gloss=row.gloss,
                comment=row.comment,
                glos=row.glos, parallels=row.parallels,
                sign_span=raw_group.sign_span,
            )
            marker = (
                refreshed.analysis,
                refreshed.dulat,
                refreshed.pos,
                refreshed.gloss,
                refreshed.comment, refreshed.glos, refreshed.parallels,
            )
            if marker in seen:
                continue
            seen.add(marker)
            refreshed_rows.append(refreshed)

        return TokenGroup(
            token_id=raw_group.token_id,
            surface=raw_group.surface,
            ref=raw_group.ref,
            rows=tuple(refreshed_rows),
            sign_span=raw_group.sign_span,
        )

    @staticmethod
    def _limit_raw_groups_to_reviewed_refs(
        reviewed_groups: list[TokenGroup], raw_groups: list[TokenGroup]
    ) -> list[TokenGroup]:
        """Keep partial reviewed files bounded by their first and last reviewed refs."""
        if not reviewed_groups or not raw_groups:
            return raw_groups
        first_ref = reviewed_groups[0].ref
        last_ref = reviewed_groups[-1].ref
        first_indices = [index for index, group in enumerate(raw_groups) if group.ref == first_ref]
        last_indices = [index for index, group in enumerate(raw_groups) if group.ref == last_ref]
        if not first_indices or not last_indices:
            return raw_groups
        start = first_indices[0]
        stop = last_indices[-1] + 1
        return raw_groups[start:stop] if start < stop else raw_groups

    def _preserve_reviewed_group(
        self,
        reviewed_group: TokenGroup,
        raw_group: TokenGroup,
        extra_comment: str | None = None,
    ) -> TokenGroup:
        return TokenGroup(
            token_id=raw_group.token_id,
            surface=raw_group.surface,
            ref=raw_group.ref,
            rows=tuple(
                TokenRow(
                    token_id=raw_group.token_id,
                    surface=raw_group.surface,
                    ref=raw_group.ref,
                    analysis=row.analysis,
                    dulat=row.dulat,
                    pos=row.pos,
                    gloss=row.gloss,
                    comment=self._append_comment(row.comment, extra_comment)
                    if extra_comment
                    else row.comment,
                    glos=row.glos, parallels=row.parallels,
                    sign_span=raw_group.sign_span,
                )
                for row in reviewed_group.rows
            ),
            sign_span=raw_group.sign_span,
        )

    def _fallback_group(
        self,
        raw_group: TokenGroup,
        auto_group: TokenGroup | None,
        *,
        extra_comments: tuple[str, ...] = (),
    ) -> TokenGroup:
        source_rows = list(auto_group.rows) if auto_group is not None else list(raw_group.rows)
        migrated_rows: list[TokenRow] = []
        for row in source_rows:
            comment = self._merge_comments(
                *extra_comments,
                row.comment,
                self._LEGACY_TOKENIZATION_COMMENT,
            )
            migrated_rows.append(
                TokenRow(
                    token_id=raw_group.token_id,
                    surface=raw_group.surface,
                    ref=raw_group.ref,
                    analysis=row.analysis,
                    dulat=row.dulat,
                    pos=row.pos,
                    gloss=row.gloss,
                    comment=comment,
                    glos=row.glos, parallels=row.parallels,
                    sign_span=raw_group.sign_span,
                )
            )
        return TokenGroup(
            token_id=raw_group.token_id,
            surface=raw_group.surface,
            ref=raw_group.ref,
            rows=tuple(migrated_rows),
            sign_span=raw_group.sign_span,
        )

    @staticmethod
    def _append_group(
        output_lines: list[str],
        current_ref: str | None,
        ref: str,
        group: TokenGroup,
        *,
        include_sign_span: bool,
        include_references: bool = False,
    ) -> str:
        if ref != current_ref:
            output_lines.append(f"# {ref}" + "\t" * ((7 if include_sign_span else 6) + (2 if include_references else 0)))
        for row in group.rows:
            fields = [row.token_id, row.surface]
            if include_sign_span:
                fields.append(row.sign_span)
            fields.extend([row.analysis, row.dulat, row.pos, row.gloss, row.comment])
            if include_references:
                fields.extend([row.glos, row.parallels])
            output_lines.append("\t".join(fields))
        return ref

    @staticmethod
    def _append_comment(existing: str, extra: str) -> str:
        if not existing:
            return extra
        if extra in existing:
            return existing
        return f"{existing} | {extra}"

    @classmethod
    def _merge_comments(cls, *comments: str) -> str:
        merged = ""
        for comment in comments:
            if comment:
                merged = cls._append_comment(merged, comment)
        return merged

    def _is_simple_concatenation(
        self, reviewed_groups: list[TokenGroup], raw_groups: list[TokenGroup]
    ) -> bool:
        if len(reviewed_groups) < 2 or len(raw_groups) != 1:
            return False
        concatenated_reviewed = "".join(
            self._normalize_surface(group.surface) for group in reviewed_groups
        )
        raw_surface = self._normalize_surface(raw_groups[0].surface)
        return concatenated_reviewed == raw_surface

    def _is_simple_split(
        self, reviewed_groups: list[TokenGroup], raw_groups: list[TokenGroup]
    ) -> bool:
        if len(reviewed_groups) != 1 or len(raw_groups) < 2:
            return False
        reviewed_surface = self._normalize_surface(reviewed_groups[0].surface)
        concatenated_raw = "".join(self._normalize_surface(group.surface) for group in raw_groups)
        return reviewed_surface == concatenated_raw

    def _is_editorial_surface_change_only(self, reviewed_surface: str, raw_surface: str) -> bool:
        if reviewed_surface == raw_surface:
            return False
        return self._strip_editorial_marks(reviewed_surface) == self._strip_editorial_marks(
            raw_surface
        )

    @staticmethod
    def _strip_editorial_marks(surface: str) -> str:
        normalized = surface.replace("ˤ", "ʿ").replace("bˤl", "bʿl")
        return (
            normalized.replace("<", "")
            .replace(">", "")
            .replace("[", "")
            .replace("]", "")
            .replace("x", "")
            .replace(" ", "")
        )

    @staticmethod
    def _normalize_surface(surface: str) -> str:
        normalized = surface.replace("ˤ", "ʿ").replace("bˤl", "bʿl")
        replacements = {
            "pdr<y>": "pdry",
            "xxht": "xht",
            "w  tʿn": "wtʿn",
            "kṯ<r>": "kṯr",
            "hkm": "ḥkm",
            "ṯlḥ<t>": "ṯlḥnt",
        }
        normalized = replacements.get(normalized, normalized)
        return normalized.replace("[", "").replace("]", "")

    @staticmethod
    def _parse_reviewed_groups(path: Path) -> list[TokenGroup]:
        has_sign_span = ReviewedTabletMigrator._has_sign_span_column(path)
        groups: list[TokenGroup] = []
        ref = ""
        rows_by_key: list[TokenRow] = []
        current_key: tuple[str, str, str] | None = None

        for line in path.read_text(encoding="utf-8").splitlines():
            if line.startswith("# KTU "):
                if current_key is not None:
                    token_id, surface, token_ref = current_key
                    groups.append(
                        TokenGroup(
                            token_id=token_id,
                            surface=surface,
                            ref=token_ref,
                            rows=tuple(rows_by_key),
                            sign_span=rows_by_key[0].sign_span,
                        )
                    )
                    rows_by_key = []
                    current_key = None
                ref = line[2:].split("\t")[0]
                continue
            if not line.strip() or line.startswith("id\t"):
                continue
            parts = line.split("\t")
            glos, parallels = parts[8:10] if has_sign_span and len(parts) == 10 else ("", "")
            if has_sign_span and len(parts) == 10:
                parts = parts[:8]
            expected_columns = 8 if has_sign_span else 7
            if len(parts) < expected_columns:
                parts += [""] * (expected_columns - len(parts))
            elif len(parts) > expected_columns:
                parts = parts[: expected_columns - 1] + [
                    "\t".join(parts[expected_columns - 1 :])
                ]
            token_id, surface = parts[0], parts[1]
            if has_sign_span:
                sign_span, analysis, dulat, pos, gloss, comment = parts[2:8]
            else:
                sign_span = ""
                analysis, dulat, pos, gloss, comment = parts[2:7]
            analysis, comment = ReviewedTabletMigrator._split_inline_analysis_comment(
                analysis, comment
            )
            key = (token_id, surface, ref)
            if current_key is not None and key != current_key:
                prev_id, prev_surface, prev_ref = current_key
                groups.append(
                    TokenGroup(
                        token_id=prev_id,
                        surface=prev_surface,
                        ref=prev_ref,
                        rows=tuple(rows_by_key),
                        sign_span=rows_by_key[0].sign_span,
                    )
                )
                rows_by_key = []
            current_key = key
            rows_by_key.append(
                TokenRow(
                    token_id=token_id,
                    surface=surface,
                    ref=ref,
                    analysis=normalize_reviewed_analysis(analysis),
                    dulat=dulat,
                    pos=pos,
                    gloss=gloss,
                    comment=comment, glos=glos, parallels=parallels,
                    sign_span=sign_span,
                )
            )

        if current_key is not None:
            token_id, surface, token_ref = current_key
            groups.append(
                TokenGroup(
                    token_id=token_id,
                    surface=surface,
                    ref=token_ref,
                    rows=tuple(rows_by_key),
                    sign_span=rows_by_key[0].sign_span,
                )
            )

        return groups

    @staticmethod
    def _split_inline_analysis_comment(analysis: str, comment: str) -> tuple[str, str]:
        match = _INLINE_ANALYSIS_COMMENT_RE.match(analysis)
        if match is None:
            return analysis, comment
        stripped_analysis = match.group("analysis").rstrip()
        inline_comment = match.group("comment").strip()
        if not inline_comment:
            return stripped_analysis, comment
        merged_comment = inline_comment if not comment else f"{inline_comment} | {comment}"
        return stripped_analysis, merged_comment

    @staticmethod
    def _has_sign_span_column(path: Path) -> bool:
        for line in path.read_text(encoding="utf-8").splitlines():
            if not line.strip() or line.startswith("#"):
                continue
            parts = line.split("\t")
            lowered = [part.strip().lower() for part in parts]
            if lowered[:3] == ["id", "surface form", "sign span"]:
                return True
            if parts[0].strip().isdigit():
                return len(parts) >= 8
        return False

    @staticmethod
    def _parse_raw_groups(path: Path) -> list[TokenGroup]:
        groups: list[TokenGroup] = []
        ref = ""
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.startswith("#---------------------------- "):
                ref = line.split("#---------------------------- ", 1)[1]
                continue
            if not line.strip():
                continue
            parts = line.split("\t")
            if len(parts) < 2:
                continue
            token_id, surface = parts[:2]
            sign_span = parts[3] if len(parts) >= 4 else surface
            groups.append(
                TokenGroup(
                    token_id=token_id,
                    surface=surface.replace("ʿ", "ˤ").replace("bʿl", "bˤl"),
                    ref=ref,
                    rows=(
                        TokenRow(
                            token_id=token_id,
                            surface=surface.replace("ʿ", "ˤ").replace("bʿl", "bˤl"),
                            ref=ref,
                            analysis="?",
                            dulat="?",
                            pos="?",
                            gloss="?",
                            comment="DULAT: NOT FOUND",
                            sign_span=sign_span,
                        ),
                    ),
                    sign_span=sign_span,
                )
            )
        return groups


# The pairing markers lose their meaning once the word is a single token.
_MERGE_MARKER_RE = re.compile(r"MERGE WITH THE (?:PREVIOUS|NEXT)[:.]?\s*")
_INLINE_ANALYSIS_COMMENT_RE = re.compile(r"^(?P<analysis>.+?)\s+#\s*(?P<comment>.+)$")
