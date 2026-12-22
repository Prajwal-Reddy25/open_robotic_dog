# Attribution and licensing

## Mechanical design

- Upstream project: [garciamathias/OpenRoboticDog](https://github.com/garciamathias/OpenRoboticDog).
- Upstream GitHub account: garciamathias.
- The upstream README describes an MIT-licensed project. No standalone LICENSE file was visible in the repository listing when checked; the exact file-specific license and revision have not been independently established.
- The builder confirmed that the linked upstream repository is the exact mechanical design source. The parts were 3D-printed and assembled without modifications. The original source revision or download date is not recorded. The upstream CAD/STL files and illustrations are not redistributed here, and original CAD or mechanical-design authorship is not claimed.

## Contributions and other dependencies

- This repository documents the builder's hardware integration, actuator commissioning, supported Python motion-control experiments, feedback logs, data analysis and V-model-based verification.
- Hardware: ST3215 servo motors and Bus Servo Adapter (A) V1.1. Vendor resources are linked in the commissioning documentation; vendor materials are not redistributed.
- Python dependencies: pyserial, ftservo-python-sdk and Matplotlib for optional plotting. These dependencies are installed separately; their code is not vendored here.
- The upstream design's stated license does not automatically license the independently developed software in this repository. No explicit license has been assigned to this repository.
- The two builder-supplied videos and frame captures depict the physical supported prototype. No simulation assets, stock photographs or upstream illustrations are included.

## Publication scope

The published prototype is documented in [v1.0.0](https://github.com/Prajwal-Reddy25/open_robotic_dog/releases/tag/v1.0.0). See the [publication review](docs/PUBLICATION_REVIEW.md) for verification and remaining limitations. Separate simulation projects are not evidence of physical locomotion in this prototype.
