"""Aligned text tables (spec §11)."""

from collections.abc import Collection, Sequence


def render(
    headers: Sequence[str], rows: Sequence[Sequence[str]], right_aligned: Collection[str] = ()
) -> str:
    """Header, rule and rows, two spaces apart; columns named in right_aligned align right."""
    widths = [max([len(h)] + [len(r[i]) for r in rows]) for i, h in enumerate(headers)]

    def line(cells) -> str:
        parts = [
            cell.rjust(w) if h in right_aligned else cell.ljust(w)
            for cell, w, h in zip(cells, widths, headers)
        ]
        return "  ".join(parts).rstrip() + "\n"

    return "".join([line(headers), line("-" * w for w in widths), *(line(r) for r in rows)])
