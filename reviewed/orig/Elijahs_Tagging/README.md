# Elijahs_Tagging source snapshot

These 15 files are byte-for-byte copies of `morphemes_files/` at
[`54c1e89b87164c9135a39d4ad05aa7692bf87cf8`](https://github.com/DT-UCPH/cuc/tree/54c1e89b87164c9135a39d4ad05aa7692bf87cf8/morphemes_files),
the source revision supplied for integration into `review/claude-fable-5`.
They preserve the original columns, notation, comments and token IDs, including
inconsistencies. Use the corresponding files under `reviewed/` for the reconciled
TF 0.2.8 analyses; do not treat this archive as current reviewed data.

The snapshot combines Elijah's uploads with later edits by Tania Notarius.
The table records each file's last modifying commit, not sole authorship.
See the [reconciliation report](../../../docs/Elijahs_Tagging_reconciliation.md)
for decisions, validation and remaining uncertainties.

## Source provenance

| File | Last source commit | Author | Date | Git blob SHA-1 |
| --- | --- | --- | --- | --- |
| KTU 2.10.csv | `54c1e89b` | Tania Notarius | 2026-07-06 | `80c1a5701ff63d1f6bcd95f4072170c03ab4527d` |
| KTU 2.11.csv | `f66fa217` | Tania Notarius | 2026-07-06 | `c8f1f955d694007b4892593b00d3c66aade8e29d` |
| KTU 2.12.csv | `2df1a4e1` | Tania Notarius | 2026-07-06 | `f7ab99147bfba58f39bc453c36e3376250f894df` |
| KTU 2.13.csv | `249773aa` | Tania Notarius | 2026-07-06 | `d13ea1150c906b1eda128cd2c59d54dd943aa2bb` |
| KTU 2.14.csv | `8f3e5c4b` | Tania Notarius | 2026-07-06 | `465ff91a84346a78b122499722cf0209099e28ca` |
| KTU 2.15.csv | `6ac6442d` | Tania Notarius | 2026-07-01 | `509d0017bbab9059f92e758225bff1c6fc9a8a9d` |
| KTU 2.16.csv | `1cdc4c55` | Tania Notarius | 2026-06-30 | `27400e7f0a6fd7b7aba664e3b430746cdb7ff6d5` |
| KTU 2.17.csv | `fab6fb61` | Tania Notarius | 2026-06-21 | `7a74af7399c13506a9ec8752c7ee6842feb0d046` |
| KTU 2.23.csv | `459efc5b` | Tania Notarius | 2026-06-21 | `088204120b9c4e0426e8041d490152574204c434` |
| KTU 2.26.csv | `479608be` | Tania Notarius | 2026-06-21 | `262c41713667382b51153d7f14d08af6bb7c2d08` |
| KTU 2.30.csv | `e22e5d9b` | Tania Notarius | 2026-06-21 | `77719f654d2f514747dcb24c447d84e6085d8b32` |
| KTU 2.33.csv | `2776b105` | eliasshane17 | 2026-06-05 | `78135d2f602238877e8bc0cb37b60392f60b6ff2` |
| KTU 2.36.txt | `6e374e76` | Tania Notarius | 2026-06-21 | `394e64fdf47ce673ecccca925e35f593662622b4` |
| KTU 2.38.csv | `35f02200` | Tania Notarius | 2026-06-21 | `c54d6c9b036f3aa68e85f4a60bbb83bbd598448c` |
| KTU 2.39.csv | `2776b105` | eliasshane17 | 2026-06-05 | `ae49647180ad3875a1a955894e4c7d5473ee6938` |

## Recheck the archive

From the repository root, this verifies all archived source files against the
specified commit without decoding or rewriting their contents:

```python
from pathlib import Path
import subprocess

ref = "54c1e89b87164c9135a39d4ad05aa7692bf87cf8"
for path in Path("reviewed/orig/Elijahs_Tagging").glob("KTU *"):
    original = subprocess.check_output(
        ["git", "show", f"{ref}:morphemes_files/{path.name}"]
    )
    assert path.read_bytes() == original, path
```
