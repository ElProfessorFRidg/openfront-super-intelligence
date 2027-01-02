# D1 — télémétrie aveugle (compteurs seulement, aucune issue)

| UTC | étape | fichiers collecte | ckpt BC | lignes ident | lignes eval it4 | lignes eval it3 | erreurs journal |
|---|---|---|---|---|---|---|---|
| 2026-12-15 22:20 | collecte | 8 | 0 | 0 | 0 | 0 | 0 |
| 2026-12-15 23:20 | collecte | 19 | 0 | 0 | 0 | 0 | 0 |
| 2026-12-16 00:20 | BC | 26 | 0 | 0 | 0 | 0 | 0 |
| 2026-12-16 00:40 | recyclage du conteneur ≈ 00:39 (BC interrompu après e00, aucun ECHEC/REFUS/ARRET) ; relance exacte, BC repart de zéro | 26 | 0 | 0 | 0 | 0 | 0 |
| 2026-12-16 01:20 | BC | 26 | 1 | 0 | 0 | 0 | 0 |
| 2026-12-16 02:20 | BC | 26 | 3 | 0 | 0 | 0 | 0 |
| 2026-12-16 03:20 | BC | 26 | 5 | 0 | 0 | 0 | 0 |
| 2026-12-16 04:20 | BC | 26 | 7 | 0 | 0 | 0 | 0 |
| 2026-12-16 05:20 | BC | 26 | 9 | 0 | 0 | 0 | 0 |
| 2026-12-16 06:20 | BC | 26 | 11 | 0 | 0 | 0 | 0 |
| 2026-12-16 07:20 | BC fini 06:39 (12 ckpt) ; identité it4 OK ; identité it3 en cours | 26 | 12 | 36 | 0 | 0 | 0 |
| 2026-12-16 08:20 | identité it3 OK ; éval it4 depuis 07:25 | 26 | 12 | 40 | 50 | 0 | 0 |
| 2026-12-16 09:20 | éval it4 | 26 | 12 | 40 | 106 | 0 | 0 |
| 2026-12-16 10:20 | éval it4 | 26 | 12 | 40 | 165 | 0 | 0 |
| 2026-12-16 11:20 | éval it4 | 26 | 12 | 40 | 217 | 0 | 0 |
| 2026-12-16 12:20 | éval it4 | 26 | 12 | 40 | 274 | 0 | 0 |
| 2026-12-16 13:20 | éval it4 | 26 | 12 | 40 | 332 | 0 | 0 |
| 2026-12-16 14:20 | éval it4 | 26 | 12 | 40 | 385 | 0 | 0 |
| 2026-12-16 15:20 | éval it4 | 26 | 12 | 40 | 436 | 0 | 0 |
| 2026-12-16 16:20 | éval it4 | 26 | 12 | 40 | 487 | 0 | 0 |
| 2026-12-16 17:20 | éval it4 | 26 | 12 | 40 | 535 | 0 | 0 |
| 2026-12-16 18:20 | éval it4 | 26 | 12 | 40 | 589 | 0 | 0 |
| 2026-12-16 19:20 | éval it4 | 26 | 12 | 40 | 650 | 0 | 0 |
| 2026-12-16 20:20 | éval it4 | 26 | 12 | 40 | 700 | 0 | 0 |
| 2026-12-16 21:36 | éval it4 (locale) ; coordinateur : test d'équivalence en cours | 26 | 12 | 40 | 764 | 0 | 0 |
| 2026-12-16 22:36 | éval it4 locale ; vérification MSI OK (25/25 identiques) ; témoin MSI 22 parallèles en cours | 26 | 12 | 40 | 803 | 0 | 0 |
| 2026-12-16 23:00 | BASCULE coordinateur : 43 paquets (1 336 graines) ; machines cloud-principal, MSI ; paquets en cours 2 / en file 41 | 26 | 12 | 40 | 824 | 0 | 0 |
| 2026-12-16 23:36 | coordinateur ; machines cloud-principal, MSI ; paquets faits 5 / en cours 2 / en file 36 | 26 | 12 | 40 | 830 | 38 | 0 |
| 2026-12-17 00:36 | coordinateur ; cloud-principal, MSI ; d1_eval faits 8 / en file 35 ; audit faits 6 / en cours 2 / en file 32 (priorité abaissée) | 26 | 12 | 40 | 880 | 38 | 0 |
| 2026-12-17 01:36 | coordinateur ; cloud-principal, MSI ; d1_eval faits 11 / en cours 2 / en file 30 ; audit 24 faits, 16 suspendus | 26 | 12 | 40 | 930 | 126 | 0 |
| 2026-12-17 02:36 | coordinateur ; cloud-principal, MSI ; d1_eval faits 16 / en cours 2 / en file 25 ; audit 24 faits, 16 suspendus | 26 | 12 | 40 | 1005 | 214 | 0 |
| 2026-12-17 03:36 | coordinateur ; cloud-principal, MSI ; d1_eval faits 20 / en cours 2 / en file 21 ; it4 COMPLET ; audit 24 faits, 16 suspendus | 26 | 12 | 40 | 1080 | 258 | 0 |
| 2026-12-17 04:36 | coordinateur ; cloud-principal, MSI ; paquets MSI 100 bots resoumis à 4 en parallèle (24 paquets, deux machines) | 26 | 12 | 40 | 1080 | 333 | 0 |
| 2026-12-17 05:36 | coordinateur ; cloud-principal, MSI ; 24 paquets _w4b resoumis (noms uniques) | 26 | 12 | 40 | 1080 | 430 | 0 |
| 2026-12-17 06:36 | coordinateur ; cloud-principal (k201-250), MSI (23 paquets _w8, 8 en parallèle) ; d1_eval faits 33 / en cours 2 / en file 23 ; it4 COMPLET ; audit 24 faits, 16 suspendus ; doublons différents 0 | 26 | 12 | 40 | 1080 | 524 | 0 |
| 2026-12-17 07:36 | coordinateur ; cloud-principal (8 paquets _c4), MSI (12 paquets _w8, 8 en parallèle) ; d1_eval faits 36 / en cours 2 / en file 20 ; it4 COMPLET ; audit 24 faits, 16 suspendus ; doublons différents 0, à rejouer 0 | 26 | 12 | 40 | 1080 | 596 | 0 |
| 2026-12-17 08:36 | coordinateur ; cloud (_c4) + MSI (k541-562 _w8 lent) ; 13 paquets resoumis en _m4 (4 en parallèle, deux machines) ; d1_eval faits 39 / en cours 2 / en file 17 ; audit 24 faits, 16 suspendus ; doublons 0, à rejouer 0 | 26 | 12 | 40 | 1080 | 662 | 0 |
| 2026-12-17 09:36 | coordinateur ; cloud (_c4) + MSI (_m4 depuis 09:13) ; k541-562 _w8 fini en 2,00 h sur MSI (8 en parallèle, 100 bots : ≈ 11 parties/h) ; d1_eval faits 43 / en cours 2 / en file 13 ; audit 24 faits, 16 suspendus ; doublons 0, à rejouer 0 | 26 | 12 | 40 | 1080 | 750 | 0 |
| 2026-12-17 10:36 | coordinateur ; cloud (_m4/_c4, 0,34-0,35 h par paquet 100 bots) ; MSI k563-584 _m4 en cours depuis 09:13 (lent même à 4) ; d1_eval faits 46 / en cours 2 / en file 10 ; audit 24 faits, 16 suspendus ; doublons 0, à rejouer 0 | 26 | 12 | 40 | 1080 | 816 | 0 |
| 2026-12-17 11:36 | coordinateur ; cloud (_m4, 0,31-0,38 h par paquet) ; MSI k563-584 _m4 toujours en cours depuis 09:13 (2 h 23) ; d1_eval faits 48 / en cours 2 / en file 8 ; audit 24 faits, 16 suspendus ; doublons 0, à rejouer 0 | 26 | 12 | 40 | 1080 | 860 | 0 |
| 2026-12-17 12:36 | coordinateur ; cloud + MSI (bridage EcoQoS retiré à 11:52 : paquet MSI 100 bots en 0,54 h au lieu de 2,47 h) ; d1_eval faits 53 / en cours 2 / en file 3 ; audit 24 faits, 16 suspendus ; doublons 0, à rejouer 0, _dup 0 | 26 | 12 | 40 | 1080 | 970 | 0 |
| 2026-12-17 13:21 | coordinateur ; dernier paquet it3 k871-892 sur MSI depuis 12:59 ; cloud inactif (file vide) ; d1_eval faits 57 / en cours 1 / en file 0 ; audit 24 faits, 16 suspendus ; doublons 0, à rejouer 0, _dup 0 | 26 | 12 | 40 | 1080 | 1058 | 0 |
