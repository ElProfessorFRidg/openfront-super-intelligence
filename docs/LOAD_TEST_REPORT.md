# Charge réelle du coordinateur — mesure locale

> Mesure **locale** (coordinateur et clients sur la même machine : 4 cœurs, Python 3.13.18, Linux-6.18.44-fc-v1045-x86_64-with-glibc2.39). Elle montre la tenue du code, **pas** la capacité d'un VPS : refaire la mesure sur la machine cible avant d'en tirer des seuils.

**Scénario** : 40 workers (battement toutes les 5.0 s), 25 navigateurs WebSocket, 10 lecteurs HTTP (status + tâches chaque seconde), 8.0 créations de tâches par seconde, pendant 60 s.

| Mesure | Résultat |
|---|---|
| Mémoire du coordinateur (début → fin, max) | 29.0 → 32.1 Mo, max 32.3 Mo |
| CPU du coordinateur | 8.8 s, soit 13.5 % d'un cœur |
| Battement de cœur worker (ms) p50 / p95 / p99 | 1.7 / 6.8 / 10.3 (n=498) |
| `GET /status` (ms) p50 / p95 / p99 | 5.6 / 16.8 / 37.7 (n=610) |
| `GET /tasks` (ms) p50 / p95 / p99 | 7.2 / 12.3 / 16.0 (n=610) |
| Livraison d'un événement par WebSocket (ms) p50 / p95 / p99 | 130.5 / 246.2 / 264.6 (n=23250) |
| Événements en base / reçus par client (min–max) | 971 / 930–930 |
| Doublons reçus / clients WebSocket déconnectés | 0 / 0 |
| Débit WebSocket par client | 33.0 Kio/s (750 messages d'état au total) |
| Erreurs (HTTP + WebSocket) | 0 |
| Intégrité : chaque client a reçu tous les événements | oui |
