## 2026-12-02 - Consolidated Google collector and browser QC

Existing first-party collector integrated from the earlier feature branch. Two ordinary US query/device reads replace the former 24 reads; 15 exact phrases, unchanged historical schema, bounded pagination. Live collection PASS and private dated history/dashboard updated. 83 Python and 78 Node tests PASS, catalog and preview checks PASS, Chrome 320/390/768/1440 PASS. December 2 existing five-novel Amazon report recovered, one organic match; remaining provider quota unknown. No duplicate API run. Website production publication and authenticated KDP/Goodreads verification pending. Rollback: revert this isolated feature change, retain historical private reports. See dated handoff.

---
Base main: 8473364f6deed711d0d58abc010d711ad3a6477e. Prior source checkpoint: 54292d96add8fdc3f506222584f44278d5e0eecb. Next: publish verified site, use existing weekly task to run collector in authorized GE78 user context, inspect KDP and Goodreads, preserve quota. No credentials or private analytics committed.
