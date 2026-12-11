"""Export canonical raw tablet TSV files from Text-Fabric data."""

from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
from typing import Callable

from numeric_tokens import is_numeric_surface
from annotations.source import WORD_LANGUAGES_FILENAME

EMENDATION_MARKERS = {
    "restored": ("[", "]"),
    "remark": ("(", ")"),
    "redundant": ("{", "}"),
    "missing": ("<", ">"),
    "excised": ("[[", "]]"),
}



def tablet_filename(tablet_name: str) -> str:
    """The TSV filename for a tablet. RIH numbers contain '/' (RIH 83/20C),
    which cannot appear in a filename; the line headers keep the real name."""
    return tablet_name.replace("/", "_") + ".tsv"

@dataclass(frozen=True)
class ExportSummary:
    """Summary for a raw tablet source export run."""

    tf_version: str
    output_dir: Path
    file_count: int
    token_count: int


class TextFabricTabletSourceExporter:
    """Generate raw `cuc_tablets_tsv` files from a Text-Fabric corpus."""

    def __init__(
        self,
        repo_root: Path,
        tf_root: Path | None = None,
        generated_root: Path | None = None,
        loader: Callable[[Path, str], object] | None = None,
    ) -> None:
        self.repo_root = repo_root.resolve()
        self.tf_root = (tf_root or (self.repo_root / "tf")).resolve()
        self.generated_root = (
            generated_root or (self.repo_root / "agent" / "generated_sources")
        ).resolve()
        self._loader = loader or self._default_loader

    def available_versions(self) -> list[str]:
        if not self.tf_root.exists():
            return []
        return [
            path.name
            for path in sorted(self.tf_root.iterdir(), key=_version_sort_key)
            if path.is_dir()
        ]

    def latest_version(self) -> str:
        versions = self.available_versions()
        if not versions:
            raise FileNotFoundError(f"No Text-Fabric versions found under {self.tf_root}")
        return versions[-1]

    def output_dir_for_version(self, version: str) -> Path:
        return self.generated_root / "cuc_tablets_tsv" / version

    def export_latest(self, clean: bool = True) -> ExportSummary:
        return self.export(version=self.latest_version(), clean=clean)

    def export(
        self,
        version: str | None = None,
        out_dir: Path | None = None,
        clean: bool = True,
    ) -> ExportSummary:
        tf_version = version or self.latest_version()
        output_dir = (out_dir or self.output_dir_for_version(tf_version)).resolve()
        api = self._loader(self.repo_root, tf_version)
        tablet_rows = self._collect_tablet_rows(api)

        output_dir.mkdir(parents=True, exist_ok=True)
        if clean:
            for existing in output_dir.glob("*.tsv"):
                existing.unlink()

        language = getattr(api.F, "language", None)
        language_manifest = {}
        token_count = 0
        for tablet_name, rows in tablet_rows.items():
            filename = tablet_filename(tablet_name)
            content = "".join(rows).encode("utf-8")
            (output_dir / filename).write_bytes(content)
            tokens = [row.split("\t", 1)[0] for row in rows if not row.startswith("#")]
            token_count += len(tokens)
            if language is not None:
                language_manifest[filename] = {
                    "sha256": sha256(content).hexdigest(),
                    "skipped": {
                        token: value for token in tokens
                        if (value := language.v(int(token))) != "Ugaritic"
                    },
                }
        metadata = output_dir / WORD_LANGUAGES_FILENAME
        if language is not None:
            metadata.write_text(json.dumps(language_manifest, indent=2) + "\n", encoding="utf-8")
        else:
            metadata.unlink(missing_ok=True)

        return ExportSummary(
            tf_version=tf_version,
            output_dir=output_dir,
            file_count=len(tablet_rows),
            token_count=token_count,
        )

    def _default_loader(self, _repo_root: Path, version: str) -> object:
        from tf.fabric import Fabric

        tf_dir = self.tf_root / version
        tf = Fabric(locations=str(tf_dir))
        features = ["g_cons", "tablet", "column", "line", "sign", "emen"]
        features.extend(name for name in ("type", "language") if (tf_dir / f"{name}.tf").is_file())
        return tf.load(" ".join(features))

    @staticmethod
    def _numeric_surface(api: object, word: int) -> str:
        """The figures of a word written in figures, or '' for any other word.

        From CUC 0.3.0 a number is its own word: figure slots (sign type
        ``number``) and no letters, so its ``g_cons`` is empty. The surface
        is those figures as the sign layer has them; the word's ``type`` is
        honoured where the corpus has it.
        """
        F = api.F
        sign = getattr(F, "sign", None)
        L = getattr(api, "L", None)
        if sign is None or L is None:
            return ""
        word_type = getattr(F, "type", None)
        if word_type is not None and word_type.v(word) not in (None, "", "numeric"):
            return ""
        values = [str(sign.v(slot) or "").strip() for slot in L.d(word, "sign")]
        figures = "".join(value for value in values if is_numeric_surface(value))
        return figures

    @staticmethod
    def _sign_span(api: object, word: int, surface: str) -> str:
        """Render safely recoverable KTU markup from CUC sign features."""
        F = api.F
        T = api.T
        L = getattr(api, "L", None)
        emen = getattr(F, "emen", None)
        sign = getattr(F, "sign", None)
        fallback = str(T.text(word, fmt="text-orig-full") or surface)
        if L is None or emen is None or sign is None:
            return fallback

        slot_values = [(slot, str(sign.v(slot) or "")) for slot in L.d(word, "sign")]
        original_slot_count = len(slot_values)
        substantive_positions = [
            index
            for index, (_, value) in enumerate(slot_values)
            if value.strip() and value.strip() != "."
        ]
        if substantive_positions:
            first_substantive = substantive_positions[0]
            last_substantive = substantive_positions[-1]
            slot_values = [
                (slot, value)
                for index, (slot, value) in enumerate(slot_values)
                if value.strip() != "." or first_substantive < index < last_substantive
            ]
        else:
            slot_values = [(slot, value) for slot, value in slot_values if value.strip() != "."]
        removed_boundary_divider = len(slot_values) != original_slot_count
        has_markup = any(emen.v(slot) in EMENDATION_MARKERS for slot, _ in slot_values)
        if not has_markup and not removed_boundary_divider:
            return fallback

        rendered: list[str] = []
        open_emendation = ""
        for slot, value in slot_values:
            slot_emendation = str(emen.v(slot) or "")
            if slot_emendation not in EMENDATION_MARKERS:
                slot_emendation = ""
            if slot_emendation != open_emendation:
                if open_emendation:
                    rendered.append(EMENDATION_MARKERS[open_emendation][1])
                if slot_emendation:
                    rendered.append(EMENDATION_MARKERS[slot_emendation][0])
                open_emendation = slot_emendation
            rendered.append(value)
        if open_emendation:
            rendered.append(EMENDATION_MARKERS[open_emendation][1])
        trailing_whitespace = fallback[len(fallback.rstrip()) :]
        return "".join(rendered) + trailing_whitespace

    def _collect_tablet_rows(self, api: object) -> dict[str, list[str]]:
        F = api.F
        T = api.T
        token_records_by_tablet: dict[str, list[tuple[str, str, str]]] = {}
        tablet_columns: dict[str, set[str]] = {}

        for word in F.otype.s("word"):
            section = T.sectionFromNode(word)
            if not section or len(section) < 3:
                continue
            tablet_name, column, line = section[:3]
            surface = str(F.g_cons.v(word) or "") or self._numeric_surface(api, word)
            sign_span = self._sign_span(api, word, surface)
            column_text = str(column).strip() if column is not None else ""
            line_text = str(line).strip() if line is not None else ""

            token_records_by_tablet.setdefault(tablet_name, []).append(
                (column_text, line_text, f"{word}\t{surface}\t{surface}\t{sign_span}\n")
            )
            if column_text:
                tablet_columns.setdefault(tablet_name, set()).add(column_text)

        rows_by_tablet: dict[str, list[str]] = {}
        for tablet_name, records in token_records_by_tablet.items():
            omit_first_column = tablet_columns.get(tablet_name, set()) == {"I"}
            tablet_rows: list[str] = []
            last_ref = ""
            for column_text, line_text, token_row in records:
                reference = self._format_reference(
                    tablet_name,
                    column_text,
                    line_text,
                    omit_first_column=omit_first_column,
                )
                if last_ref != reference:
                    tablet_rows.append(f"#---------------------------- {reference}\n")
                    last_ref = reference
                tablet_rows.append(token_row)
            rows_by_tablet[tablet_name] = tablet_rows

        return rows_by_tablet

    @staticmethod
    def _format_reference(
        tablet_name: str,
        column: object,
        line: object,
        omit_first_column: bool = False,
    ) -> str:
        column_text = str(column).strip() if column is not None else ""
        line_text = str(line).strip() if line is not None else ""
        if column_text and line_text and not omit_first_column:
            return f"{tablet_name} {column_text}:{line_text}"
        if line_text:
            return f"{tablet_name} {line_text}"
        return str(tablet_name)


def ensure_generated_cuc_tablet_sources(paths: object, source_dir: Path) -> ExportSummary | None:
    """Refresh generated raw tablet TSVs when the requested source dir is TF-backed."""

    requested_dir = source_dir.expanduser().resolve()
    if not paths.is_generated_source_dir(requested_dir):
        return None

    exporter = TextFabricTabletSourceExporter(
        repo_root=paths.repo_root,
        tf_root=paths.tf_root_dir,
        generated_root=paths.generated_sources_dir,
    )
    version = paths.generated_source_version(requested_dir) or exporter.latest_version()
    return exporter.export(version=version, out_dir=requested_dir)


def _version_sort_key(path: Path) -> tuple[int, ...]:
    parts: list[int] = []
    for token in path.name.split("."):
        try:
            parts.append(int(token))
        except ValueError:
            parts.append(-1)
    return tuple(parts)
