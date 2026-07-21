"""CLI orchestration: discover all incidents, scrape each detail concurrently,
upsert with change detection. Live browser wiring is injectable (portal_ops) so
the orchestration is unit-testable offline."""
from __future__ import annotations
import argparse
import asyncio
import logging
from datetime import date
from pathlib import Path

from .creds import load_credentials
from .models import build_incident
from .state import IncidentStore

log = logging.getLogger("incident_scraper")


def _is_viable(rec: dict) -> bool:
    """A detail parse is usable only if at least one DETAIL-ONLY field came
    through. Guards against a slow/partial SPA render silently overwriting a good
    record with a near-null one. Fields sourced from the list row (portal_id,
    created_date, client, severity, category, created_by) and the always-present
    generic page <title> are NOT reliable signals that the detail body rendered —
    only fields that exist solely on the detail page are."""
    return any(rec.get(k) for k in ("status", "discovered_by", "updated_by",
                                    "initial_review_results",
                                    "resolution_immediate_actions"))


class _LiveOps:
    """Real browser-backed discovery + detail extraction."""
    def __init__(self, base, user, pw, workers):
        self.base, self.user, self.pw, self.workers = base, user, pw, workers
        self._br = None

    async def _ensure(self):
        if self._br is None:
            from .portal.async_browser import AsyncBrowser
            from .portal.tradedesk_login import tradedesk_login_once
            self._br = await AsyncBrowser(headless=True, base=self.base).open()
            if not await tradedesk_login_once(self._br, self.user, self.pw):
                raise RuntimeError("login failed")

    async def discover(self):
        from .discovery import discover_all
        await self._ensure()
        pg = await self._br.new_page()
        try:
            return await discover_all(pg, self.base)
        finally:
            await pg.close()

    async def detail(self, iid):
        from .parser import extract_incident_fields
        await self._ensure()
        pg = await self._br.new_page()
        try:
            await pg.goto(f"{self.base}/timeledger/incidents/{iid}",
                          wait_until="domcontentloaded")
            await pg.wait_for_timeout(3000)
            return await extract_incident_fields(pg)
        finally:
            await pg.close()

    async def close(self):
        if self._br:
            await self._br.close()


async def scrape(output_dir, run_date, *, workers=4,
                 portal_ops=None, creds_loader=None, on_progress=None) -> dict:
    creds_loader = creds_loader or load_credentials
    ops = portal_ops
    own = False
    if ops is None:
        base, user, pw = creds_loader()
        ops = _LiveOps(base, user, pw, workers)
        own = True

    store = IncidentStore(Path(output_dir)); store.load()
    summary = {"discovered": 0, "new": 0, "updated": 0,
               "unchanged": 0, "failed": 0, "failed_ids": []}
    try:
        rows = await ops.discover()
        summary["discovered"] = len(rows)
        row_by_id = {r["incident_id"]: r for r in rows}
        sem = asyncio.Semaphore(max(1, workers))
        done = 0

        async def work(iid):
            async with sem:
                try:
                    raw = await ops.detail(iid)
                    rec = build_incident(raw, row_by_id.get(iid))
                    if not _is_viable(rec):
                        log.warning("incident %s: empty/partial parse — "
                                    "skipped (not stored)", iid)
                        return iid, None
                    return iid, rec
                except Exception as exc:
                    log.warning("incident %s failed: %s", iid, type(exc).__name__)
                    return iid, None

        for coro in asyncio.as_completed([work(r["incident_id"]) for r in rows]):
            iid, rec = await coro
            if rec is None:
                summary["failed"] += 1
                summary["failed_ids"].append(iid)
                done += 1
                if on_progress:
                    on_progress(done, summary["discovered"])
                continue
            summary[store.upsert(rec, run_date)] += 1
            done += 1
            if on_progress:
                on_progress(done, summary["discovered"])
    finally:
        store.flush()
        if own:
            await ops.close()
    return summary


def main(argv=None) -> int:
    logging.basicConfig(level=logging.INFO,
                        format="%(asctime)s %(levelname)s %(message)s")
    ap = argparse.ArgumentParser(description="Contoso Incident Report Scraper (core)")
    ap.add_argument("--output", default="output", help="output directory")
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--run-date", default=date.today().isoformat())
    ap.add_argument("--settings", default=None,
                    help="path to incident_settings.json "
                         "(else bootstraps from the KB scraper)")
    ap.add_argument("--max-failure-rate", type=float, default=0.5,
                    help="return non-zero if failed/discovered exceeds this")
    args = ap.parse_args(argv)
    try:
        summary = asyncio.run(scrape(
            args.output, args.run_date, workers=args.workers,
            creds_loader=lambda: load_credentials(args.settings)))
    except RuntimeError as exc:
        print(f"Error: {exc}")
        return 2
    print(f"Discovered {summary['discovered']} | new {summary['new']} | "
          f"updated {summary['updated']} | unchanged {summary['unchanged']} | "
          f"failed {summary['failed']}")
    disc = summary["discovered"]
    if disc and summary["failed"] / disc > args.max_failure_rate:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
