# Attribution and publication review

## Mechanical design

- Upstream project: [garciamathias/OpenRoboticDog](https://github.com/garciamathias/OpenRoboticDog).
- Upstream GitHub account: garciamathias.
- The upstream README describes an MIT-licensed project. No standalone LICENSE file was visible in the repository listing when checked; the exact file-specific license and revision have not been independently established.
- The builder reports using the upstream design without modification, 3D-printing the parts and assembling the quadruped. The builder does not claim CAD or mechanical-design authorship.
- Confirm that the link above is the exact source used; add the original revision or download date if available. The upstream CAD/STL files and illustrations are not redistributed here.

## Contributions and other dependencies

- This repository documents the builder's hardware integration, actuator commissioning, supported Python motion-control experiments, feedback logs, data analysis and V-model-based verification.
- Hardware: ST3215 servo motors and Bus Servo Adapter (A) V1.1. Vendor resources are linked in the commissioning documentation; vendor materials are not redistributed.
- Python dependencies: pyserial, ftservo-python-sdk and Matplotlib for optional plotting. These dependencies are installed separately; their code is not vendored here.
- The upstream design's stated license does not automatically license the independently developed software in this repository. No repository license has been assigned by this package. Review code provenance and choose a license yourself, if desired.
- No simulation assets, stock photographs, upstream illustrations or videos are included.

## Before publishing

- [ ] Confirm the upstream URL matches the exact source of the printed parts (record a revision/date if known).
- [ ] Review rights to publish your software and evidence, and decide whether to add a code license.
- [ ] Review telemetry and filenames for personal information; no video is required.
- [ ] Keep the supported-prototype title and scope/limitations.
- [ ] Run the offline analysis and tests; inspect the reports and plots.
- [ ] Initialize Git and review the exact tracked file list before committing.
- [ ] Do not merge a separate simulation project as physical locomotion evidence.
