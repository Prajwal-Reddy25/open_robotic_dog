# Published release review

Scope: the reviewed working directory and public GitHub baseline at [release v1.0.0](https://github.com/Prajwal-Reddy25/open_robotic_dog/releases/tag/v1.0.0). The baseline contained 208 tracked files matching the reviewed release byte-for-byte before this documentation-only follow-up. The offline checks were rerun against the matching source and data; no new powered hardware tests were performed.

| Item | Result |
|---|---|
| Offline source tests | PASS: 78 commissioning, 13 native, 6 diagonal (97 total) |
| Raw evidence | PASS: 100 verified lossless log hashes; 56 completed, 43 aborted, 1 other |
| Repository paths | PASS: all checked local Markdown links and media paths resolved |
| Diagonal hardware | PARTIAL: four native goals recorded followed by temperature guard abort; qualitative supported footage only |
| Videos | Both MP4 files present as release assets; asset SHA-256 digests match the reviewed video files; no ground-locomotion claim |
| Mechanical design | Confirmed upstream design source; unmodified mechanical design credited |
| Power and thermal | OPEN: peak current and temperature anomalies unresolved |
| Unsupported motion/sitting | Not validated |
| Code license | No explicit repository license selected |
| Git publication | Public default branch and v1.0.0 release confirmed; all four initial commits use GitHub noreply email addresses |

The controller implementation and recorded evidence are preserved exactly as supplied. This documentation follow-up does not alter the published v1.0.0 tag, controller code, raw evidence, or validation claims. The code is not safety-rated.
