# Evidence index

| Folder / file | Purpose |
|---|---|
| [telemetry/](telemetry/) | Every supplied hardware-run JSONL log, gzip-compressed losslessly |
| [telemetry_manifest.csv](telemetry_manifest.csv) | Original relative path, release path, uncompressed size and SHA-256 |
| [derived/run_summary.csv](derived/run_summary.csv) | Program-recorded outcomes; completed, aborted, other |
| [derived/representative_trials.csv](derived/representative_trials.csv) | Named representative trials with durations, outcomes and errors |
| [derived/calibration_joint_summary.csv](derived/calibration_joint_summary.csv) | Joint ranges, seam counts, taught targets, reported firmware bounds |
| [derived/temperature_faults.csv](derived/temperature_faults.csv) | Last ordinary feedback samples and original fault reason |
| [derived/analysis_report.txt](derived/analysis_report.txt) | Deterministic printed summary |
| [plots/](plots/) | Generated from the archived data, not simulated hardware |
| [test_reports/](test_reports/) | Original software test output/metadata and packaging-host results |
| [observations.md](observations.md) | User-reported observations not tied to unique raw files |
| [historical/](historical/) | Historical V3 test, retained outside active tests |
| [../commissioning/logs/](../commissioning/logs/) | Original sweep/pose reports, CSV plans and pending review records at paths needed by source |

The archive includes all 100 supplied run logs; no failed runs were removed. A completed outcome requires an explicit within-tolerance result, or the earlier gait schema's final max error ≤16 and all-torque-off flag. A logged abort takes precedence. An out-of-tolerance result is classified separately as other; completed logs may include no-op/near-target trials. Counts are not an estimate of success probability. Duration is from prearm (or first logged event if absent) to recorded outcome, not command-only travel time. Command-event counts combine different types of recorded events across controller versions; zero does not prove a lack of motion in earlier versions. Operator-confirmation flags do not independently establish safe setup or fixture use.

Use `python tools/analyze_evidence.py` from the root to recalculate tables and PNG plots (Matplotlib). Use `--no-plots` for standard-library-only verification. Raw logs are not modified; hashes are verified before analysis. The original source archive supplied for review did not include Git history or independently measured current logs. The published Git repository now preserves the release baseline; earlier hardware trials are not individually matched to source revisions. The two compressed videos are also available as [v1.0.0 release assets](https://github.com/Prajwal-Reddy25/open_robotic_dog/releases/tag/v1.0.0). Four additional logs from the final submitted directory were added to the original 96; all are retained regardless of outcome.

Excluded from the active release: obsolete V1 controller copies, backup/pre-arm-fix source duplicates, and V3 tests from the active suite (historical test included). The supplied original calibration evidence and historical draft documents are retained. The source archive itself remains unchanged.
