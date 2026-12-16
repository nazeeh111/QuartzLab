# All held-out measurements

Read the [interpretation](performance.md) and [protocol](../bench/PROTOCOL.md) first. Each row has 23,040 digital frames, 480 paired trials and 960 epochs. Times are penalized means in ms. Coverage is marginal over individual frames. Widths are full widths in Hz. Bias and RMSE are in Hz. One CPU, mean CPU µs/frame, wall frames/s, summed peak RSS upper bound in MiB. The last two columns are descriptive time to ±0.22 Hz and coverage when calibrated and tested only on stationary first epochs. The label outside flags coverage outside the 93–97% band.

## Independent · synthetic

Method | Bias | RMSE | Width | Cover | Misses | ±0.22 | ±0.10 | CPU | Frames/s | MiB | Static ms | Static cover
:--|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:
**adaptive** | -0.00040 | 0.1244 | 0.3964 | 94.29% | 1316 | 252.0 | 776.4 | 53.8 | 18,573 | 105.2 | 249.2 | 92.60% (outside)
bocpd | -0.00016 | 0.1285 | 0.4337 | 94.60% | 1244 | 250.5 | 775.1 | 50.8 | 19,698 | 105.2 | 248.9 | 93.28%
discount | -0.00045 | 0.1345 | 0.4288 | 94.49% | 1270 | 261.7 | 781.2 | 38.2 | 26,176 | 105.2 | 264.8 | 93.60%
fixed12 | +0.01374 | 1.2625 | 7.7872 | 94.57% | 1250 | 781.2 | 781.2 | 49.4 | 20,252 | 105.2 | 242.6 | 93.25%
fixed24 | +0.02599 | 1.8251 | 11.4438 | 94.23% | 1329 | 781.2 | 781.2 | 57.1 | 17,525 | 105.2 | 243.4 | 92.69% (outside)
fixed4 | +0.00363 | 0.6735 | 1.8959 | 94.78% | 1203 | 781.2 | 781.2 | 42.8 | 23,388 | 105.2 | 581.8 | 94.49%
gnu | -0.00049 | 0.3578 | 1.1879 | 95.17% | 1112 | 777.8 | 781.2 | 38.8 | 23,466 | 105.2 | 775.0 | 94.76%
kalman | +0.00002 | 0.1231 | 0.3972 | 94.57% | 1251 | 213.5 | 781.2 | 37.7 | 26,555 | 105.2 | 215.2 | 93.59%
monas | -0.00133 | 0.1422 | 0.4550 | 95.04% | 1143 | 309.1 | 781.2 | 23.1 | 43,311 | 184.7 | 312.4 | 94.31%
single | -0.00002 | 0.3330 | 1.2267 | 94.75% | 1209 | 781.2 | 781.2 | 37.0 | 27,016 | 105.2 | 781.2 | 94.74%

### Time saved against each control

Positive ms favor **adaptive**. Parentheses give simultaneous 95% paired bootstrap limits. CPU ratio divides candidate cost by control cost. Eligible requires both coverage tests and both compute caps. Close CPU requires a ratio from 0.8 to 1.25 on the original run. The final column gives the range over three shuffled repeat runs.

Control | ±0.22 Hz | ±0.10 Hz | CPU ratio | Eligible | Close CPU | Repeat ratios
:--|--:|--:|--:|--:|--:|--:
bocpd | -1.4 (-9.0 to +7.1) | -1.4 (-3.8 to +1.2) | 1.061 | yes | yes | 1.035–1.055
discount | +9.7 (+2.4 to +17.1) | +4.8 (+2.6 to +7.4) | 1.409 | yes | no | 1.375–1.386
fixed12 | +529.3 (+519.1 to +538.4) | +4.8 (+2.6 to +7.4) | 1.090 | yes | yes | 1.049–1.060
fixed24 | +529.3 (+519.1 to +538.4) | +4.8 (+2.6 to +7.4) | 0.944 | yes | yes | 0.907–0.919
fixed4 | +529.3 (+519.1 to +538.4) | +4.8 (+2.6 to +7.4) | 1.259 | yes | no | 1.189–1.231
gnu | +525.8 (+515.8 to +535.0) | +4.8 (+2.6 to +7.4) | 1.389 | yes | no | 1.252–1.262
kalman | -38.4 (-45.2 to -32.3) | +4.8 (+2.6 to +7.4) | 1.430 | yes | no | 1.414–1.417
monas | +57.2 (+48.2 to +66.7) | +4.8 (+2.6 to +7.4) | 2.332 | yes | no | 2.169–2.333
single | +529.3 (+519.1 to +538.4) | +4.8 (+2.6 to +7.4) | 1.454 | yes | no | 1.444–1.450

### Stop diagnostics

Missed epochs count failures to confirm. Stop coverage uses only epochs in which the width-only rule fired. Coverage at stop refers to the triggering frame. Pair coverage requires both qualifying frames to cover truth. The post-step column covers the first four frames after the change.

Method | Post-step cover | Missed ±0.22 | Stops ±0.22 | Cover at stop | Pair cover | Missed ±0.10 | Stops ±0.10 | Cover at stop | Pair cover
:--|--:|--:|--:|--:|--:|--:|--:|--:|--:
adaptive | 95.16% | 7 | 960 | 94.38% | 92.92% | 897 | 67 | 94.03% | 94.03%
bocpd | 93.96% | 7 | 960 | 93.33% | 91.04% | 890 | 74 | 94.59% | 94.59%
discount | 94.48% | 4 | 959 | 93.64% | 92.18% | 960 | 0 | — | —
fixed12 | 43.75% | 960 | 0 | — | — | 960 | 0 | — | —
fixed24 | 51.15% | 960 | 0 | — | — | 960 | 0 | — | —
fixed4 | 37.34% | 960 | 0 | — | — | 960 | 0 | — | —
gnu | 93.70% | 934 | 27 | 96.30% | 92.59% | 960 | 0 | — | —
kalman | 92.71% | 0 | 960 | 92.71% | 89.69% | 960 | 0 | — | —
monas | 95.16% | 9 | 960 | 95.42% | 94.17% | 960 | 0 | — | —
single | 95.16% | 960 | 0 | — | — | 960 | 0 | — | —

## Independent · licensed

Method | Bias | RMSE | Width | Cover | Misses | ±0.22 | ±0.10 | CPU | Frames/s | MiB | Static ms | Static cover
:--|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:
**adaptive** | -0.00215 | 0.1266 | 0.3961 | 93.90% | 1406 | 253.1 | 776.8 | 53.1 | 18,836 | 225.1 | 244.2 | 93.86%
bocpd | -0.00225 | 0.1306 | 0.4326 | 94.01% | 1380 | 250.4 | 775.9 | 50.2 | 19,928 | 225.1 | 246.7 | 93.81%
discount | -0.00185 | 0.1370 | 0.4283 | 94.25% | 1325 | 260.6 | 781.2 | 38.9 | 25,697 | 225.1 | 257.1 | 94.17%
fixed12 | +0.01039 | 1.2397 | 7.7515 | 94.73% | 1215 | 781.2 | 781.2 | 52.4 | 19,090 | 225.1 | 238.5 | 94.07%
fixed24 | +0.01949 | 1.8054 | 11.3907 | 94.85% | 1187 | 781.2 | 781.2 | 60.9 | 16,420 | 225.1 | 236.1 | 94.03%
fixed4 | +0.00269 | 0.6460 | 1.8852 | 94.94% | 1166 | 781.2 | 781.2 | 45.7 | 21,901 | 225.1 | 599.0 | 94.48%
gnu | -0.00455 | 0.3729 | 1.1950 | 94.71% | 1218 | 775.7 | 781.2 | 39.4 | 23,213 | 225.1 | 770.6 | 94.88%
kalman | -0.00253 | 0.1238 | 0.3952 | 94.13% | 1353 | 212.6 | 781.2 | 38.1 | 26,213 | 225.1 | 211.6 | 94.49%
monas | -0.00384 | 0.1466 | 0.4574 | 94.62% | 1240 | 315.3 | 781.2 | 23.3 | 42,916 | 304.7 | 311.2 | 94.97%
single | -0.00308 | 0.3327 | 1.2206 | 94.84% | 1190 | 781.2 | 781.2 | 37.4 | 26,708 | 225.1 | 781.2 | 95.03%

### Time saved against each control

Positive ms favor **adaptive**. Parentheses give simultaneous 95% paired bootstrap limits. CPU ratio divides candidate cost by control cost. Eligible requires both coverage tests and both compute caps. Close CPU requires a ratio from 0.8 to 1.25 on the original run. The final column gives the range over three shuffled repeat runs.

Control | ±0.22 Hz | ±0.10 Hz | CPU ratio | Eligible | Close CPU | Repeat ratios
:--|--:|--:|--:|--:|--:|--:
bocpd | -2.7 (-10.3 to +4.9) | -0.9 (-3.7 to +1.7) | 1.058 | yes | yes | 1.039–1.057
discount | +7.6 (+0.6 to +14.2) | +4.5 (+2.6 to +6.8) | 1.364 | yes | no | 1.348–1.400
fixed12 | +528.2 (+517.0 to +538.6) | +4.5 (+2.6 to +6.8) | 1.014 | yes | yes | 1.031–1.047
fixed24 | +528.2 (+517.0 to +538.6) | +4.5 (+2.6 to +6.8) | 0.872 | yes | yes | 0.891–0.907
fixed4 | +528.2 (+517.0 to +538.6) | +4.5 (+2.6 to +6.8) | 1.163 | yes | yes | 1.212–1.244
gnu | +522.7 (+510.9 to +533.5) | +4.5 (+2.6 to +6.8) | 1.347 | yes | no | 1.244–1.319
kalman | -40.5 (-47.3 to -34.3) | +4.5 (+2.6 to +6.8) | 1.392 | yes | no | 1.386–1.429
monas | +62.3 (+53.5 to +70.8) | +4.5 (+2.6 to +6.8) | 2.278 | yes | no | 2.172–2.299
single | +528.2 (+517.0 to +538.6) | +4.5 (+2.6 to +6.8) | 1.418 | yes | no | 1.420–1.458

### Stop diagnostics

Missed epochs count failures to confirm. Stop coverage uses only epochs in which the width-only rule fired. Coverage at stop refers to the triggering frame. Pair coverage requires both qualifying frames to cover truth. The post-step column covers the first four frames after the change.

Method | Post-step cover | Missed ±0.22 | Stops ±0.22 | Cover at stop | Pair cover | Missed ±0.10 | Stops ±0.10 | Cover at stop | Pair cover
:--|--:|--:|--:|--:|--:|--:|--:|--:|--:
adaptive | 93.33% | 9 | 960 | 94.69% | 92.92% | 885 | 88 | 85.23% | 85.23%
bocpd | 91.41% | 8 | 960 | 93.23% | 90.94% | 893 | 75 | 89.33% | 89.33%
discount | 92.34% | 2 | 960 | 95.00% | 93.12% | 960 | 0 | — | —
fixed12 | 43.85% | 960 | 0 | — | — | 960 | 0 | — | —
fixed24 | 55.10% | 960 | 0 | — | — | 960 | 0 | — | —
fixed4 | 39.27% | 960 | 0 | — | — | 960 | 0 | — | —
gnu | 93.65% | 931 | 30 | 96.67% | 96.67% | 960 | 0 | — | —
kalman | 89.17% | 1 | 960 | 92.81% | 89.06% | 960 | 0 | — | —
monas | 93.54% | 11 | 958 | 94.89% | 93.74% | 960 | 0 | — | —
single | 94.01% | 960 | 0 | — | — | 960 | 0 | — | —

## Continuous · synthetic

Method | Bias | RMSE | Width | Cover | Misses | ±0.22 | ±0.10 | CPU | Frames/s | MiB | Static ms | Static cover
:--|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:
**coherent** | -0.00128 | 0.0929 | 0.2788 | 94.97% | 1159 | 152.4 | 448.2 | 62.2 | 16,063 | 225.5 | 153.2 | 94.26%
adaptive | +0.00136 | 0.1240 | 0.4141 | 95.07% | 1135 | 267.7 | 780.2 | 51.6 | 19,382 | 225.5 | 269.4 | 94.99%
bocpd | +0.00145 | 0.1299 | 0.4491 | 95.09% | 1132 | 258.1 | 778.6 | 49.3 | 20,277 | 225.5 | 258.4 | 94.86%
discount | +0.00072 | 0.1361 | 0.4466 | 95.08% | 1134 | 275.0 | 781.2 | 39.5 | 25,283 | 225.5 | 275.4 | 95.06%
fixed12 | +0.01332 | 1.2617 | 7.7521 | 94.46% | 1277 | 781.2 | 781.2 | 49.8 | 20,069 | 225.5 | 255.7 | 94.76%
fixed24 | +0.02479 | 1.8229 | 11.4544 | 94.31% | 1311 | 781.2 | 781.2 | 56.7 | 17,635 | 225.5 | 260.0 | 94.98%
fixed4 | +0.00410 | 0.6723 | 1.9347 | 94.83% | 1192 | 781.2 | 781.2 | 42.3 | 23,627 | 225.5 | 587.0 | 95.02%
gnu | +0.00354 | 0.3622 | 1.2072 | 95.63% | 1006 | 775.6 | 781.2 | 38.4 | 21,834 | 225.5 | 773.5 | 95.60%
kalman | +0.00168 | 0.1247 | 0.4077 | 94.97% | 1160 | 221.7 | 781.2 | 38.4 | 26,067 | 225.5 | 228.6 | 95.05%
monas | +0.00110 | 0.1450 | 0.4724 | 95.80% | 967 | 326.0 | 781.2 | 22.1 | 45,203 | 305.1 | 329.2 | 95.35%
phase_fixed4 | +0.00139 | 0.1965 | 0.6496 | 94.84% | 1190 | 230.7 | 781.2 | 55.1 | 18,160 | 225.5 | 247.8 | 95.01%
phase_kalman | -0.00045 | 0.0965 | 0.3043 | 94.87% | 1181 | 141.0 | 740.6 | 59.1 | 16,920 | 225.5 | 142.6 | 94.78%
phase_white | -0.00133 | 0.0933 | 0.3054 | 95.03% | 1144 | 166.5 | 446.4 | 63.5 | 15,731 | 225.5 | 167.8 | 94.43%
single | +0.00227 | 0.3322 | 1.2224 | 94.71% | 1218 | 781.2 | 781.2 | 36.5 | 27,386 | 225.5 | 781.2 | 94.93%

### Time saved against each control

Positive ms favor **coherent**. Parentheses give simultaneous 95% paired bootstrap limits. CPU ratio divides candidate cost by control cost. Eligible requires both coverage tests and both compute caps. Close CPU requires a ratio from 0.8 to 1.25 on the original run. The final column gives the range over three shuffled repeat runs.

Control | ±0.22 Hz | ±0.10 Hz | CPU ratio | Eligible | Close CPU | Repeat ratios
:--|--:|--:|--:|--:|--:|--:
adaptive | +115.3 (+104.2 to +126.1) | +332.0 (+321.2 to +342.4) | 1.207 | yes | yes | 1.134–1.187
bocpd | +105.7 (+93.3 to +118.7) | +330.4 (+319.7 to +341.0) | 1.262 | yes | no | 1.196–1.224
discount | +122.6 (+111.6 to +134.1) | +333.1 (+322.3 to +343.4) | 1.574 | yes | no | 1.565–1.602
fixed12 | +628.9 (+621.5 to +635.2) | +333.1 (+322.3 to +343.4) | 1.249 | yes | yes | 1.137–1.214
fixed24 | +628.9 (+621.5 to +635.2) | +333.1 (+322.3 to +343.4) | 1.098 | yes | yes | 1.034–1.075
fixed4 | +628.9 (+621.5 to +635.2) | +333.1 (+322.3 to +343.4) | 1.471 | yes | no | 1.412–1.445
gnu | +623.2 (+615.3 to +630.0) | +333.1 (+322.3 to +343.4) | 1.620 | yes | no | 1.432–1.539
kalman | +69.4 (+60.2 to +79.1) | +333.1 (+322.3 to +343.4) | 1.623 | yes | no | 1.600–1.638
monas | +173.7 (+162.7 to +184.3) | +333.1 (+322.3 to +343.4) | 2.814 | yes | no | 2.564–2.731
phase_fixed4 | +78.3 (+65.0 to +92.5) | +333.1 (+322.3 to +343.4) | 1.131 | yes | yes | 1.054–1.088
phase_kalman | -11.4 (-15.3 to -7.2) | +292.4 (+278.0 to +305.8) | 1.053 | yes | yes | 1.005–1.025
phase_white | +14.2 (+11.1 to +17.1) | -1.8 (-5.7 to +2.7) | 0.980 | yes | yes | 0.993–1.006
single | +628.9 (+621.5 to +635.2) | +333.1 (+322.3 to +343.4) | 1.705 | yes | no | 1.642–1.710

### Stop diagnostics

Missed epochs count failures to confirm. Stop coverage uses only epochs in which the width-only rule fired. Coverage at stop refers to the triggering frame. Pair coverage requires both qualifying frames to cover truth. The post-step column covers the first four frames after the change.

Method | Post-step cover | Missed ±0.22 | Stops ±0.22 | Cover at stop | Pair cover | Missed ±0.10 | Stops ±0.10 | Cover at stop | Pair cover
:--|--:|--:|--:|--:|--:|--:|--:|--:|--:
adaptive | 95.57% | 6 | 960 | 94.69% | 93.96% | 942 | 20 | 90.00% | 85.00%
bocpd | 94.11% | 6 | 960 | 93.96% | 92.19% | 926 | 38 | 89.47% | 89.47%
coherent | 94.90% | 2 | 960 | 95.52% | 92.81% | 17 | 960 | 94.79% | 93.54%
discount | 94.90% | 3 | 960 | 94.38% | 93.65% | 960 | 0 | — | —
fixed12 | 42.92% | 960 | 0 | — | — | 960 | 0 | — | —
fixed24 | 51.20% | 960 | 0 | — | — | 960 | 0 | — | —
fixed4 | 37.92% | 960 | 0 | — | — | 960 | 0 | — | —
gnu | 94.90% | 924 | 37 | 97.30% | 97.30% | 960 | 0 | — | —
kalman | 92.60% | 0 | 960 | 92.71% | 90.83% | 960 | 0 | — | —
monas | 95.89% | 7 | 960 | 95.21% | 94.38% | 960 | 0 | — | —
phase_fixed4 | 94.74% | 9 | 956 | 94.67% | 91.84% | 960 | 0 | — | —
phase_kalman | 92.97% | 0 | 960 | 91.56% | 87.60% | 812 | 157 | 93.63% | 93.63%
phase_white | 97.97% | 3 | 960 | 97.19% | 96.04% | 23 | 960 | 93.85% | 92.71%
single | 95.00% | 960 | 0 | — | — | 960 | 0 | — | —

## Continuous · licensed

Method | Bias | RMSE | Width | Cover | Misses | ±0.22 | ±0.10 | CPU | Frames/s | MiB | Static ms | Static cover
:--|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:
**coherent** | -0.00408 | 0.0929 | 0.2767 | 95.27% | 1090 | 148.8 | 446.8 | 61.0 | 16,377 | 226.4 | 148.4 | 95.20%
adaptive | -0.00302 | 0.1251 | 0.4142 | 94.73% | 1215 | 269.1 | 780.7 | 51.6 | 19,386 | 226.4 | 271.2 | 93.83%
bocpd | -0.00379 | 0.1327 | 0.4472 | 94.82% | 1193 | 261.8 | 778.5 | 49.7 | 20,129 | 226.4 | 265.6 | 94.01%
discount | -0.00433 | 0.1386 | 0.4449 | 94.79% | 1201 | 276.9 | 781.2 | 37.7 | 26,554 | 226.4 | 280.0 | 94.19%
fixed12 | +0.01105 | 1.2415 | 7.7181 | 94.61% | 1243 | 781.2 | 781.2 | 49.4 | 20,222 | 226.4 | 256.6 | 94.38%
fixed24 | +0.02019 | 1.8066 | 11.4029 | 94.87% | 1181 | 781.2 | 781.2 | 56.6 | 17,659 | 226.4 | 261.3 | 93.85%
fixed4 | +0.00318 | 0.6460 | 1.9241 | 94.93% | 1168 | 781.2 | 781.2 | 42.2 | 23,667 | 226.4 | 624.3 | 94.89%
gnu | -0.00453 | 0.3639 | 1.2071 | 95.00% | 1153 | 776.9 | 781.2 | 39.1 | 22,162 | 226.4 | 771.4 | 95.03%
kalman | -0.00300 | 0.1241 | 0.4055 | 94.94% | 1166 | 220.9 | 781.2 | 37.1 | 26,951 | 226.4 | 226.4 | 94.51%
monas | -0.00503 | 0.1461 | 0.4722 | 95.14% | 1119 | 333.4 | 781.2 | 22.9 | 43,623 | 306.0 | 335.4 | 94.72%
phase_fixed4 | -0.00176 | 0.1945 | 0.6452 | 94.96% | 1161 | 224.6 | 781.2 | 55.1 | 18,147 | 226.4 | 228.2 | 95.25%
phase_kalman | -0.00320 | 0.0963 | 0.3024 | 95.35% | 1072 | 136.3 | 735.7 | 60.8 | 16,448 | 226.4 | 137.6 | 95.37%
phase_white | -0.00371 | 0.0930 | 0.3031 | 95.56% | 1023 | 164.5 | 443.3 | 59.8 | 16,719 | 226.4 | 163.6 | 95.54%
single | -0.00135 | 0.3340 | 1.2165 | 94.47% | 1273 | 781.2 | 781.2 | 35.6 | 28,056 | 226.4 | 781.2 | 94.42%

### Time saved against each control

Positive ms favor **coherent**. Parentheses give simultaneous 95% paired bootstrap limits. CPU ratio divides candidate cost by control cost. Eligible requires both coverage tests and both compute caps. Close CPU requires a ratio from 0.8 to 1.25 on the original run. The final column gives the range over three shuffled repeat runs.

Control | ±0.22 Hz | ±0.10 Hz | CPU ratio | Eligible | Close CPU | Repeat ratios
:--|--:|--:|--:|--:|--:|--:
adaptive | +120.3 (+111.2 to +129.3) | +333.9 (+323.8 to +343.4) | 1.184 | yes | yes | 1.149–1.164
bocpd | +113.0 (+101.5 to +124.3) | +331.7 (+321.6 to +341.3) | 1.229 | yes | yes | 1.175–1.215
discount | +128.1 (+116.6 to +140.0) | +334.4 (+324.3 to +344.0) | 1.621 | yes | no | 1.510–1.598
fixed12 | +632.4 (+625.8 to +638.6) | +334.4 (+324.3 to +344.0) | 1.235 | yes | yes | 1.208–1.217
fixed24 | +632.4 (+625.8 to +638.6) | +334.4 (+324.3 to +344.0) | 1.078 | yes | yes | 1.042–1.067
fixed4 | +632.4 (+625.8 to +638.6) | +334.4 (+324.3 to +344.0) | 1.445 | yes | no | 1.377–1.413
gnu | +628.0 (+620.4 to +635.0) | +334.4 (+324.3 to +344.0) | 1.561 | yes | no | 1.534–1.582
kalman | +72.1 (+64.6 to +79.7) | +334.4 (+324.3 to +344.0) | 1.646 | yes | no | 1.610–1.629
monas | +184.5 (+173.7 to +196.1) | +334.4 (+324.3 to +344.0) | 2.664 | yes | no | 2.587–2.700
phase_fixed4 | +75.8 (+61.6 to +91.0) | +334.4 (+324.3 to +344.0) | 1.108 | yes | yes | 1.083–1.093
phase_kalman | -12.5 (-16.8 to -8.6) | +288.9 (+274.7 to +302.4) | 1.004 | yes | yes | 0.998–1.019
phase_white | +15.7 (+11.1 to +21.1) | -3.5 (-7.7 to +0.7) | 1.021 | yes | yes | 0.993–1.016
single | +632.4 (+625.8 to +638.6) | +334.4 (+324.3 to +344.0) | 1.713 | yes | no | 1.641–1.663

### Stop diagnostics

Missed epochs count failures to confirm. Stop coverage uses only epochs in which the width-only rule fired. Coverage at stop refers to the triggering frame. Pair coverage requires both qualifying frames to cover truth. The post-step column covers the first four frames after the change.

Method | Post-step cover | Missed ±0.22 | Stops ±0.22 | Cover at stop | Pair cover | Missed ±0.10 | Stops ±0.10 | Cover at stop | Pair cover
:--|--:|--:|--:|--:|--:|--:|--:|--:|--:
adaptive | 94.84% | 6 | 960 | 95.21% | 94.69% | 950 | 11 | 90.91% | 90.91%
bocpd | 93.75% | 9 | 960 | 94.06% | 93.02% | 919 | 42 | 97.62% | 95.24%
coherent | 95.00% | 1 | 960 | 94.79% | 93.44% | 16 | 960 | 95.52% | 94.58%
discount | 94.53% | 7 | 959 | 95.31% | 94.16% | 960 | 0 | — | —
fixed12 | 43.12% | 960 | 0 | — | — | 960 | 0 | — | —
fixed24 | 55.31% | 960 | 0 | — | — | 960 | 0 | — | —
fixed4 | 39.17% | 960 | 0 | — | — | 960 | 0 | — | —
gnu | 93.28% | 932 | 28 | 96.43% | 96.43% | 960 | 0 | — | —
kalman | 92.29% | 0 | 960 | 92.50% | 90.21% | 960 | 0 | — | —
monas | 94.17% | 10 | 960 | 95.21% | 94.38% | 960 | 0 | — | —
phase_fixed4 | 94.74% | 12 | 951 | 95.27% | 93.27% | 960 | 0 | — | —
phase_kalman | 93.44% | 0 | 960 | 91.46% | 88.33% | 798 | 165 | 96.97% | 95.76%
phase_white | 97.55% | 3 | 960 | 95.52% | 94.90% | 18 | 960 | 95.83% | 94.90%
single | 94.79% | 960 | 0 | — | — | 960 | 0 | — | —
