"""Compatibility entry point for source checkouts."""

from stellar_fee_window import URL, analyze, compare, fetch, main, natural

__all__ = ["URL", "analyze", "compare", "fetch", "main", "natural"]
if __name__ == "__main__":
    raise SystemExit(main())
