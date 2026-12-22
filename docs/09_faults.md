# 09 — Faults and observed failure mechanisms

## Thermal telemetry

![ID 5 last 25 feedback samples before a V4 guard stop](../evidence/plots/temperature_event.png)

At 00:50:02.347620 UTC, ID 5 reported temperature 29, position 3277, current 0. At 00:50:02.463022 it reported temperature 55, position 3279, raw current 2 and raw voltage 121. The change is 26 reported temperature units in 0.115402 s. This abrupt step suggests a possible telemetry or sensor anomaly but is not proof; neither a cool housing by touch nor an unloaded trial establishes internal temperature.

The user separately reported a 200-sample torque-off read of ID 5: 199 readings at 29 and one at 30, voltage 121 and status 0 throughout. The original idle log was not in the supplied archive. The motion-dependent cause remains unresolved.

V4 retains normal temperature threshold 45, hard-stop threshold 50 and narrowly bounded rechecks only for eligible, isolated 45–49 readings from a stable cool history. Larger/repeated/sustained anomalies, failed rechecks, and other guard failures abort. The archive includes much higher reported samples; do not disregard them. [Fault event table](../evidence/derived/temperature_faults.csv) contains actual last samples and raw stop text. Some aborted events follow rechecks; the last ordinary feedback may differ from the final probe.

## Communication and position

Earlier runs saw transport errors -6/-7 with servo error zero. V3/V4 read retry is bounded; uncertain writes are not blindly repeated. The controller can recover a live pose only inside a reviewed recovery corridor. V4 also recorded following-error and non-progress stops. There is no proof that every transport or position anomaly is harmless.

## Unsupported folding

The user reported that the legs folded when torque was released after removing the support. A subsequent stand request was rejected because joint positions were outside the working range. The user manually returned the robot to a crouch before proceeding. No uniquely identified video/log demonstrates the physical collapse; this is a qualitative observation, not a measured test. It is evidence that the present controller's torque-off end state is incompatible with a claimed unsupported standing demonstration. This release intentionally does not alter that end state to attempt unsupported locomotion.

| Failure | Disposition |
|---|---|
| Out-of-corridor pose | Reject; do not bypass the envelope |
| Excess or uncertain temperature | Stop; investigate sensor, bus and thermal condition separately |
| Uncertain write/torque state | Abort/recover only via validated policy; physical disconnect if needed |
| Fold on torque release | Keep experiments supported; loaded stance not validated |
| V4 demo interruption | Keep as failed test; no selective removal |
| Power headroom not established | No load-bearing or extended duty-cycle claim |
