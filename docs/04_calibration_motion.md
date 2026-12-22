# 04 — Calibration and motion mathematics

## Encoder evidence

12-bit circular encoder position counts are represented as 0…4095. The encoder-equivalent increment is

$$
k=\frac{360^\circ}{4096}=0.087890625^\circ/\mathrm{count}.
$$

For two subsequent raw readings, the signed shortest incremental change is

$$
\Delta c_i=((c_i-c_{i-1}+2048)\bmod4096)-2048,\qquad u_i=u_{i-1}+\Delta c_i.
$$

This reconstruction presumes less than half a turn between readings. It is not proof of actual travel through a hard stop, nor a physical calibration. The raw sweep initially yielded 5/12 candidate ranges; six joints crossed the encoder seam (IDs 4, 6, 7, 9, 11, 12). ID 5 exceeded 180° even without seam crossings. Manual reference return showed significant between-capture variation despite stationary within-capture samples. The successful teach-pose report also marked standing return REVIEW. A repeatable signed mapping to actual robot geometry is not established.

![Raw and reconstructed sweep results](../evidence/plots/encoder_wrap.png)

Review envelopes were reduced away from wrap seams and reserved by another 40 counts for pose targets. These are **candidate software intervals**, not certified collision or mechanical limits. For each joint, the offline interval is further restricted by the user-reported firmware limits in the [joint summary](../evidence/derived/calibration_joint_summary.csv).

| ID | Stand count | Crouch count | Teach interval |
|---:|---:|---:|---|
|1|2086|2087|1205…2601|
|2|1147|872|372…1874|
|3|1890|2473|1288…2717|
|4|3636|3636|3000…4015|
|5|3276|3491|2484…3864|
|6|3109|2608|2263…4003|
|7|3214|3211|2661…4015|
|8|1400|1107|695…1972|
|9|325|866|80…1222|
|10|1211|1210|360…1889|
|11|342|626|80…1170|
|12|3183|2599|2404…4015|

A physical model would require individually established signs $s_i\in\{-1,1\}$, mechanical reference counts $c_{0,i}$ and model offsets $q_{0,i}$:

$$
q_i=q_{0,i}+s_i k(c_i-c_{0,i}).
$$

Those parameters are not established by this prototype. Accordingly no foot-height, step length, Cartesian trajectory or platform translation is inferred from the encoder counts.

## Motion profiles and evaluation

The earlier controller streamed interpolated endpoints between taught count vectors. The retained offline pose planner uses quintic smoothstep $c_i(t)=c_{i,a}+(c_{i,b}-c_{i,a})(10r^3-15r^4+6r^5)$, $r=t/T$, rounded to integer counts. The exact historical implementations should be inspected in code; not all earlier logs preserve exact source revisions. V4 instead requests a final goal with nonzero raw speed and raw acceleration setting (5); local servo firmware handles the profile. Approximate speed scaling by distance aims for similar arrival times, not precise synchronized physical trajectories.

Endpoint error $e_i=|c_{i,\mathrm{meas}}-c_{i,\mathrm{target}}|$; provisional pass requires $\max_i e_i\le16$ counts (1.40625° encoder-equivalent). This is a joint-position criterion, not foot-position accuracy, load-bearing repeatability, or metrological uncertainty.

The standing/crouching move leaves the four HAA target counts approximately unchanged and changes the eight sagittal joints. The supported leg patterns combine HFE/KFE flexion and count-space hip offsets; physical motion direction and contact are not validated. Both sit captures violated review intervals (IDs 3, 9, 12 in first; also ID 6 in second). Sitting is not a released posture.
