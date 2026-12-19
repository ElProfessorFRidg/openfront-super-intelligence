
### horizon 300 decisions (dec/s : mediane [min-max] sur les parties)
| cas | ref | STR-060 | toutes (OFSI_FAST=1) | STR-060/ref | toutes/ref |
|---|---|---|---|---|---|
| Europe:20 | 7.82 [7.72-7.93] | 8.63 [8.29-8.97] | 9.38 [8.96-9.79] | 1.103 (1.07/1.13) | 1.198 (1.16/1.23) |
| Iceland:100:compact | 38.39 [37.02-39.76] | 46.53 [45.47-47.59] | 54.81 [54.60-55.02] | 1.212 (1.20/1.23) | 1.428 (1.38/1.47) |
| Britannia:100 | 12.96 [12.89-13.02] | 14.33 [14.12-14.54] | 17.03 [16.31-17.75] | 1.106 (1.08/1.13) | 1.315 (1.25/1.38) |
| Africa:20:compact | 24.01 [23.98-24.04] | 32.29 [28.75-35.83] | 36.44 [32.89-39.98] | 1.345 (1.20/1.49) | 1.517 (1.37/1.67) |
| World:100 | 11.91 [11.31-12.51] | 13.83 [13.08-14.58] | 17.08 [16.75-17.41] | 1.161 (1.17/1.16) | 1.434 (1.34/1.54) |
| GiantWorldMap:100 | 5.03 [4.63-5.42] | 5.69 [5.40-5.97] | 6.22 [5.81-6.64] | 1.131 (1.17/1.10) | 1.239 (1.25/1.23) |

### horizon 600 decisions (dec/s : mediane [min-max] sur les parties)
| cas | ref | STR-060 | toutes (OFSI_FAST=1) | STR-060/ref | toutes/ref |
|---|---|---|---|---|---|
| World:100 | 9.94 [6.94-12.94] | 10.48 [7.73-13.22] | 15.85 [14.29-17.41] | 1.054 (1.02/1.11) | 1.595 (1.35/2.06) |
| Europe:20 | 5.62 [3.65-7.60] | 6.37 [4.54-8.20] | 7.22 [5.45-8.99] | 1.132 (1.08/1.24) | 1.284 (1.18/1.49) |
| Britannia:100 | 7.99 [6.75-9.23] | 10.43 [9.06-11.80] | 13.60 [13.31-13.89] | 1.305 (1.28/1.34) | 1.702 (1.44/2.06) |

scaling ref: {'moteurs': 1, 'dec_par_s': 85.4, 'par_moteur': 85.4, 'cpu_util_%': 29, 'teacher_python_s_par_pas': 0.0001, 'env_step_s_par_pas': 0.0116} ; {'moteurs': 4, 'dec_par_s': 147.0, 'par_moteur': 36.7, 'cpu_util_%': 53, 'teacher_python_s_par_pas': 0.0001, 'env_step_s_par_pas': 0.0271}

scaling str060: {'moteurs': 1, 'dec_par_s': 95.2, 'par_moteur': 95.2, 'cpu_util_%': 28, 'teacher_python_s_par_pas': 0.0001, 'env_step_s_par_pas': 0.0104} ; {'moteurs': 4, 'dec_par_s': 148.1, 'par_moteur': 37.0, 'cpu_util_%': 52, 'teacher_python_s_par_pas': 0.0001, 'env_step_s_par_pas': 0.0268}

scaling all: {'moteurs': 1, 'dec_par_s': 142.6, 'par_moteur': 142.6, 'cpu_util_%': 28, 'teacher_python_s_par_pas': 0.0, 'env_step_s_par_pas': 0.0069} ; {'moteurs': 4, 'dec_par_s': 254.5, 'par_moteur': 63.6, 'cpu_util_%': 63, 'teacher_python_s_par_pas': 0.0001, 'env_step_s_par_pas': 0.0156}
