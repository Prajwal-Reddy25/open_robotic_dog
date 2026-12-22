# 11 — Project closure and portfolio wording

**Proposed release:** hardware integration and supported joint-space motion prototype, December 2026. **Status:** scope-limited closure with open risks, not full quadruped locomotion validation.

## Delivered

- 12-DOF assembled quadruped with two feedback-capable buses.
- Torque-off sweep acquisition, wrap analysis, taught-pose evidence.
- Sequential, paired, whole-mode and native-profile controllers as supplied.
- 100 archived hardware-run records, full outcome inventory, representative plots and software test evidence.
- Requirements, architecture, verification and traceability documentation organized around the V-model.
- Failure and limitations recorded; two supported demonstration recordings included. No separate simulation assets included.

## CV-ready entry

**12-DOF Quadruped Hardware Integration & Motion Control | Python, serial-bus servos**

- Integrated and commissioned a 12-actuator quadruped using two serial buses, including encoder sweep acquisition, wrap-aware calibration review and feedback telemetry.
- Implemented sequential and coordinated joint-space control with native profiled position commands and bounded communication-fault recovery; achieved a representative supported standing transition in 4.53 s with maximum endpoint error of 6 encoder counts.
- Documented 100 hardware-run records, 97 passing offline software tests, requirements traceability and experimental limitations using a V-model-based verification record.

Short version: “Integrated a 12-DOF quadruped actuator system; implemented wrap-aware commissioning and coordinated native-profile joint control with telemetry-driven verification.”

Do not write “autonomous quadruped”, “stable walking”, “successful sitting”, “safe under load” or “V4 full gait verified.” The assembly uses an existing mechanical design; credit the upstream project.

## Publishing

Review [attribution and publication checklist](../ATTRIBUTION.md). Do not publish unverified third-party license claims. Preserve the existing local Git history, commit the diagonal-motion feature and final evidence, merge into the release branch, and push to the intended GitHub repository after review. No remote creation or push has been performed by the packager.
