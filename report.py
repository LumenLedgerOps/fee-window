"""Compatibility entry point for source checkouts."""

from stellar_fee_window import (
    URL,
    analyze,
    analyze_history,
    compare,
    fetch,
    history_csv,
    main,
    natural,
)

__all__ = [
    "URL",
    "analyze",
    "analyze_history",
    "compare",
    "fetch",
    "history_csv",
    "main",
    "natural",
]
if __name__ == "__main__":
    raise SystemExit(main())
