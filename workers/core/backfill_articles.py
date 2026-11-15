"""Link historical news events to shared articles in small, paced batches.

Run once after deploying the news_articles migrations:

    uv run python -m core.backfill_articles            # link only
    uv run python -m core.backfill_articles --release-raw-data

--release-raw-data then clears per-ticker payload copies that are identical to
the article's stored payload. Nothing is deleted; each step is idempotent and
can be interrupted and resumed.
"""
import argparse
import time

from news.repository import supabase


def run_batches(function: str, batch_size: int, pause: float, limit: int) -> int:
    total = 0
    for _ in range(limit):
        changed = supabase.rpc(function, {"batch_size": batch_size}).execute().data or 0
        total += changed
        print(f"{function}: {changed} rows (total {total})", flush=True)
        if not changed:
            break
        time.sleep(pause)
    return total


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--batch-size", type=int, default=200)
    parser.add_argument("--pause", type=float, default=2.0, help="seconds between batches")
    parser.add_argument("--max-batches", type=int, default=10000)
    parser.add_argument("--release-raw-data", action="store_true")
    args = parser.parse_args()
    if not 1 <= args.batch_size <= 2000 or args.pause < 0:
        parser.error("batch size must be 1..2000 and pause non-negative")
    run_batches("backfill_news_articles", args.batch_size, args.pause, args.max_batches)
    if args.release_raw_data:
        run_batches("release_event_raw_data", args.batch_size, args.pause, args.max_batches)


if __name__ == "__main__":
    main()
