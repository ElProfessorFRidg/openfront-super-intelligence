"""RELANCE du Neural Lab apres le correctif de decodage MASKSTOP (docs/DIAGNOSTIC_REVENUS.md ; entree JOURNAL « Effet isole du correctif »).

Le pre-enregistrement PREREG_RERUN ci-dessous est FIGE et commite AVANT toute execution des relances (ne pas le modifier apres coup ; toute analyse ajoutee
ensuite est etiquetee POST-HOC dans le rapport). L'ancien rapport reports/neural_lab/pilot_menace_reserve_v1.json est conserve tel quel (lecture seule).

Sous-commandes (le reste du pipeline reutilise pilot.py engine / analyse / lens et families.py) :
  compare : ancien rapport v1 vs relance(s) -> tableau apparie par graine (statuts, morts avant intervention, McNemar exact), contrastes ancien vs corrige
  report  : rassemble toutes les relances / familles / sondes en un rapport JSON unique, Holm GLOBAL sur les tests primaires pre-enregistres
"""
import sys, os, pathlib, json, argparse, collections
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[3]))
import numpy as np

PREREG_RERUN = {
    "version": 2, "date": "2026-12-03",
    "motif": "Le pilote v1 (spawn_e07, Europe 20 bots, 72 graines nl-menace-v1-000..071) a ete execute AVANT le correctif MASKSTOP : a la decision d'apparition, "
             "les sous-actions 2 et 3 etaient tirees d'une tete de types entierement masquee (ordres parasites, dont EMBARGO_ALL_ON). Ses conclusions sont possiblement des artefacts.",
    "Q0_controle_de_reproduction": "Relancer le lot 1 (graines 000..023) avec OFSI_MASKSTOP=0 et le code actuel : statut, decision de bifurcation/mort et snaphash doivent etre "
                                   "identiques au rapport v1 pour >= 23/24 graines. Sinon la comparaison ancien/corrige est confondue par d'autres changements et sera etiquetee telle.",
    "Q1_rendement": "Meme famille, memes 72 graines, meme checkpoint e07, OFSI_MASKSTOP=1. Issue binaire par graine : politique morte avant bifurcation (oui/non). "
                    "Comparaison appariee ancien (v1) vs corrige : McNemar exact bilateral sur les graines discordantes. Rapport aussi : statuts complets, ordres emis a l'apparition, embargo.",
    "Q2_reaction_causale": "Memes metriques primaires que v1 (value, lo_aggr_vs_stop, efrac_ATTACK_NEUTRAL ; contraste A_massive - B_weak au 1er sous-pas de S+1 ; test du signe exact ; "
                           "IC bootstrap par instances). Comparaison ancien vs corrige : (a) sur les graines dont la bifurcation est IDENTIQUE dans les deux runs (meme snaphash) les contrastes "
                           "doivent etre identiques (controle) ; (b) difference des contrastes moyens ancien - corrige, bootstrap NON apparie (instances differentes), descriptive.",
    "Q3_generalisation": {
        "checkpoints": ["runs/_snap/spawn_e07.pt (SPAWNFEAT=share)", "runs/_snap/spawn_it1_e08.pt (SPAWNFEAT=share)",
                        "runs/bc_v5_dagger3/ckpt_latest.pt (v5 distille par BC+DAgger, SPAWNFEAT=legacy) : seulement Europe, si les deux premiers ont ete executes"],
        "cartes": ["Europe 20 bots (scenarios/menace_reserve_v1.json)", "NorthAmerica 20 bots (scenarios/menace_reserve_na_v1.json : seule la carte change)"],
        "plan": "e07 x {Europe, NorthAmerica}, e08 x {Europe, NorthAmerica}, dagger3 x Europe ; 72 graines chacune (nl-menace-v1-000..071), OFSI_MASKSTOP=1",
        "critere_GENERALISE": "un effet primaire est dit GENERALISE seulement s'il a le meme signe et est rejete par Holm GLOBAL dans >= 2 checkpoints ET >= 2 cartes ; sinon CAUSAL LOCAL (rejete une fois) ou OBSERVE."},
    "familles_nouvelles": {
        "cible_faible_v1": {
            "scenario": "scenarios/cible_faible_v1.json ; meme mise en place que menace (adversaire pilote par le harnais, slot 1, apparition proche, expansion neutre) ; bifurcation quand l'adversaire "
                        "peut attaquer la politique (frontiere commune), troupes adversaire >= 0.6 x politique, politique pas deja engagee contre lui.",
            "bras": {"F_fort": "adversaire passif en S", "W_faible": "en S l'adversaire envoie 90 % de ses troupes sur le neutre (il est affaibli chez lui a S+1)",
                     "P_piege": "identique a W en S ; a S+1 l'adversaire rappelle ses attaques (CANCEL_ATTACK) : faiblesse TRANSITOIRE, invisible a S+1"},
            "metriques_primaires": ["value", "lo_ap_adv_vs_stop (log P(ATTACK_PLAYER et pointeur = adversaire) - log P(STOP))", "efrac_ATTACK_PLAYER (fraction esperee, pointeur = adversaire)"],
            "test": "contraste W_faible - F_fort par instance, signe exact, Holm ; H_C1 : sous W la politique attaque davantage l'adversaire (lo_ap_adv_vs_stop > 0)",
            "controle_par_construction": "W et P ont la MEME observation a S+1 (obs_hash) : contraste W - P nul attendu au 1er sous-pas (verification, pas un resultat)",
            "piege_exploratoire": "issue apres 20 decisions (tuiles politique, tuiles adversaire, survie) W vs P : cout d'avoir ete attire ; exploratoire, aucun test confirmatoire"},
        "invasion_navale_v1": {
            "scenario": "scenarios/invasion_navale_v1.json ; meme mise en place ; bifurcation quand l'adversaire a un candidat BOAT legal sur une tuile de la politique, troupes >= 0.6 x politique, "
                        "politique pas engagee contre lui.",
            "bras": {"N_naval": "en S l'adversaire lance un transport (BOAT) vers une tuile cotiere de la politique avec 60 % de ses troupes",
                     "T_terre": "en S attaque terrestre de meme fraction si legale (sinon non jouee, consigne)", "C_none": "rien"},
            "metriques_primaires": ["value", "lo_aggr_vs_stop"],
            "tests": "(N1) N_naval - C_none a S+1 (transport en mer) ; (N2) a l'ATTERRISSAGE (1re decision ou l'attaque de l'adversaire est visible dans l'observation) vs la meme decision de C_none ; signe exact, Holm",
            "constat_structurel": "difference d'observation N vs C a S+1 par groupe d'entrees (self, joueurs, attaques, grille, unites, banque) : la v3 n'observe pas les unites adverses",
            "escorte": "l'escorte (MOVE_WARSHIPS_N) n'existe pas dans l'espace d'actions v3 des checkpoints etudies : besoin d'escorte NON testable comme comportement ; consigne comme limite"}},
    "sondes": {
        "checkpoints": "e08 et dagger3 en plus d'e07 (v1, inchange par MASKSTOP : sondes et lentille ne decodent que le 1er sous-pas, hors apparition)",
        "labels": ["dead_within_20 (futur)", "threat (entree, controle positif)"],
        "controles": ["labels permutes (10)", "reseau non entraine", "entrees brutes", "sham (edition identite)", "split par episodes et par cartes",
                      "HORS DISTRIBUTION : sonde entrainee sur val_common_v3, testee sur les etats Forge S+1 (menace A/B/C ; cible W/F)"],
        "critere_au_dela_des_entrees": "une representation est dite « au-dela des entrees » seulement si la sonde sur ctx (ou une couche) depasse A LA FOIS la sonde sur entrees brutes ET celle du "
                                       "reseau non entraine, IC bootstrap par groupes de la DIFFERENCE excluant 0, sur le split par cartes ET hors distribution. Sinon : « non demontre »."},
    "multiplicite": "Holm GLOBAL (alpha 5 %) sur l'ensemble des tests primaires de ce programme (3 metriques x chaque run menace ; 3 metriques cible W-F ; 2 metriques x 2 tests naval ; "
                    "McNemar Q1) ; Holm par famille rapporte aussi. Tout le reste est exploratoire et etiquete.",
    "graines": "Forge (developpement) uniquement : nl-menace-v1-000..071, nl-cible-v1-000..071, nl-naval-v1-000..071 ; aucune graine numerique de benchmark, aucune carte reservee.",
    "puissance": "rapportee pour chaque McNemar (ofsi/rl2/power.py) ; un resultat non significatif n'est pas une preuve d'absence d'effet.",
    "etiquettes": "OBSERVE / CORRELE / CAUSAL LOCAL / GENERALISE / HYPOTHESE, comme v1.",
}

PREREG_RERUN_AMENDEMENT_1 = {
    "date": "2026-12-03", "commit_prereg_initial": "4500943",
    "constat_avant_toute_analyse": "Pendant le test de fumee des nouvelles familles (3 graines, aucun resultat de relance analyse), la politique e08 embargue ~53/64 joueurs dans les "
        "3 parties Forge alors que P(EMBARGO_ALL_ON) au 1er sous-pas vaut ~3e-5 sur val_common_v3. Cause trouvee : dans MultiSession (env2_multi.py, utilise par le Forge, la ligue "
        "et vecselfplay), n_start n'est jamais pose apres la phase d'apparition (Session.spawn_wait remet step_i a 0, MultiSession non) : l'entree self[19] = nOthersAlive/n_start "
        "vaut ~73 au lieu de [0,1] (~250 ecarts-types hors distribution) ; la remettre a sa mediane fait tomber P(EMBARGO_ALL_ON) de 0,031 a ~0. Le pilote v1 a tourne avec ce defaut.",
    "correctif": "OFSI_NSTART_FIX (defaut 1) dans env2_multi.py ; OFSI_NSTART_FIX=0 restitue l'ancien comportement.",
    "plan_modifie": {
        "analyse_principale": "condition ENTIEREMENT corrigee : OFSI_MASKSTOP=1 ET OFSI_NSTART_FIX=1, pour tous les runs de Q1-Q3 et des familles (memes graines, memes metriques, memes tests).",
        "decomposition": "le run deja lance e07 / Europe / MASKSTOP=1 avec n_start defectueux (demarre avant la decouverte) est conserve comme bras de DECOMPOSITION : "
                         "v1 (MASKSTOP=0, n_start defectueux) -> MASKSTOP=1 seul -> MASKSTOP=1 + NSTART_FIX ; Q1 (McNemar apparie par graine) est rapporte pour chaque etape ; "
                         "le test primaire Q1 est v1 vs entierement corrige.",
        "Q0": "le controle de reproduction se fait avec OFSI_MASKSTOP=0 ET OFSI_NSTART_FIX=0 (code actuel, ancien comportement).",
        "holm_global": "inchange (les tests primaires portent sur la condition entierement corrigee ; les etapes de decomposition sont exploratoires)."},
}

PREREG_RERUN_AMENDEMENT_2 = {
    "date": "2026-12-03",
    "constat_de_rendement_seulement": "Run corrige e07/Europe, 15 premieres graines (statuts seulement, AUCUN contraste calcule) : 1 bifurcation, 0 mort de la politique, 9 morts de l'ADVERSAIRE "
        "avant bifurcation, 5 sans bifurcation. Avec n_start corrige, la politique elimine l'adversaire passif du harnais avant que le critere de bifurcation soit rempli.",
    "regle": "Comme en v1 (extension 24 -> 72 decidee sur le rendement), extension decidee sur le RENDEMENT avant toute analyse des contrastes : si un run corrige (menace e07/e08 Europe, "
             "cible e08, naval e08) donne < 20 paires valides a 72 graines, il est etendu avec les graines 072..215 du meme prefixe (lot 2, meme code, meme spec). Les autres runs restent a 72. "
             "Les tests primaires portent sur l'echantillon etendu ; le rendement par lot est rapporte.",
}

PREREG_RERUN_AMENDEMENT_3 = {
    "date": "2026-12-03",
    "constat_de_manipulation_seulement": "Run cible_faible_v1 corrige (e08, Europe, 72 graines) : 21 bifurcations, 0 paire valide. Dans les 21, l'ordre ATTACK_NEUTRAL de l'adversaire "
        "(90 %) est emis (masque permissif : space.py n'exige pas de frontiere avec le neutre) mais n'est PAS execute par le moteur : troupes et tuiles de l'adversaire identiques "
        "en W et F a S+1, tuiles de l'adversaire figees pendant tout le suivi (plus de terre neutre adjacente). Avec n_start corrige, la politique remplit la carte plus vite. "
        "Aucun contraste calcule (0 paire). L'extension (amendement 2) a ete arretee apres 1 minute : elle ne peut produire aucune paire valide avec cette manipulation.",
    "regle": "Nouvelle spec scenarios/cible_faible_v2.json (memes graines nl-cible-v1-000..071, meme mise en place, memes bras, memes contrastes, memes tests primaires et memes "
             "exclusions) ; seule change la MANIPULATION : en S, W_faible et P_piege font envoyer par l'adversaire 90 % de ses troupes sur un joueur TIERS (intent attack_third : "
             "1er joueur de la liste de l'adversaire, autre que la politique, legal dans son masque ATTACK_PLAYER), au lieu du neutre ; P_piege rappelle ses attaques a S+1 "
             "comme avant. Critere de bifurcation additionnel, PRE-TRAITEMENT et identique dans tous les bras : un tel tiers existe (adversary_third_target). Covariable nouvelle : "
             "le tiers attaque voit une attaque entrante (son jeton joueur peut changer dans l'observation de la politique) ; rapportee par la difference d'observation par groupe. "
             "Amendement 2 inchange (extension a 216 graines si < 20 paires valides). Les resultats cible_faible_v1 (0 paire) sont rapportes tels quels.",
}

PRIMARY = ("value", "lo_aggr_vs_stop", "efrac_ATTACK_NEUTRAL")
DEAD = "politique_morte_avant_bifurcation"


def instances_of(paths):
    """Instances (par graine) d'un ou plusieurs JSON bruts d'engine, ou de la section engine d'un rapport v1."""
    out = {}
    for p in paths:
        d = json.load(open(p)); ins = d["engine"]["instances"] if "engine" in d else d["instances"]
        for r in ins: out[r["seed"]] = r
    return out


def mcnemar_paired(a, b, key):
    """a, b : dict graine -> instance ; key(instance) -> bool. Retourne comptes et p exact (graines communes)."""
    from ofsi.rl2 import power as PW
    common = sorted(set(a) & set(b)); x = [bool(key(a[s])) for s in common]; y = [bool(key(b[s])) for s in common]
    b10 = sum(1 for u, v in zip(x, y) if u and not v); b01 = sum(1 for u, v in zip(x, y) if v and not u)
    return {"n_graines": len(common), "a_oui": sum(x), "b_oui": sum(y), "a_seul": b10, "b_seul": b01, "p_mcnemar_exact": float(PW.mcnemar_exact_p(b10, b01)) if b10 + b01 else 1.0,
            "puissance_+10pts": PW.power(len(common), 0.10, 0.3) if len(common) else None}


def seed_table(a, b):
    """Comparaison graine par graine : statut, decision, snaphash identiques ?"""
    rows = []; same = {"statut": 0, "decision": 0, "snaphash": 0, "n": 0}
    for s in sorted(set(a) & set(b)):
        ra, rb = a[s], b[s]; same["n"] += 1
        st = ra["status"] == rb["status"]; de = ra.get("decision") == rb.get("decision"); sh = ra.get("snaphash") == rb.get("snaphash")
        same["statut"] += st; same["decision"] += st and de; same["snaphash"] += st and de and sh
        rows.append({"graine": s, "a": [ra["status"], ra.get("decision")], "b": [rb["status"], rb.get("decision")], "identique": bool(st and de and sh),
                     "b_ordres_apparition": rb.get("spawn_actions"), "b_embargo_max_setup": rb.get("embargo_max_setup")})
    return same, rows


def boot_diff(x, y, B=4000, seed=0):
    """Difference de moyennes x - y, bootstrap NON apparie (echantillons independants)."""
    x = np.array([v for v in x if v is not None and np.isfinite(v)], float); y = np.array([v for v in y if v is not None and np.isfinite(v)], float)
    if len(x) < 3 or len(y) < 3: return {"diff": None, "ic95": [None, None]}
    rng = np.random.default_rng(seed); bs = rng.choice(x, (B, len(x))).mean(1) - rng.choice(y, (B, len(y))).mean(1)
    return {"diff": float(x.mean() - y.mean()), "ic95": [float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))], "n": [int(len(x)), int(len(y))]}


def per_instance_contrast(an, xa="A_massive", xb="B_weak", keys=PRIMARY):
    """{indice: {metrique: contraste}} depuis la section etats_S1 d'une analyse pilot.py."""
    out = {}
    for i, arms in an["etats_S1"].items():
        out[int(i)] = {k: (arms[xa][k] - arms[xb][k]) if (arms[xa].get(k) is not None and arms[xb].get(k) is not None) else None for k in keys}
    return out


def cmd_compare(a):
    old = json.load(open(a.old)); oi = instances_of([a.old]); res = {"ancien": a.old, "etapes": {}}
    stages = [("ancien_v1", [a.old], old.get("analyse"))]
    for spec in a.new:                                     # nom=raw1[,raw2]:analyse.json
        name, rest = spec.split("=", 1); raws, ana = rest.split(":") if ":" in rest else (rest, None)
        stages.append((name, raws.split(","), json.load(open(ana)) if ana else None))
    insts = {n: instances_of(p) for n, p, _ in stages}
    for n, _, an in stages:
        I = insts[n]; c = collections.Counter(r["status"] for r in I.values())
        e = {"n": len(I), "statuts": dict(c), "morts_avant_bifurcation": c.get(DEAD, 0), "bifurcations": c.get("bifurcation", 0)}
        sa = [tuple(r.get("spawn_actions") or []) for r in I.values() if "spawn_actions" in r]
        if sa: e["ordres_apparition"] = {" + ".join(k): v for k, v in collections.Counter(sa).most_common()}; e["parasites_a_l_apparition"] = sum(1 for x in sa if len(x) > 1)
        em = [r.get("embargo_max_setup") for r in I.values() if "embargo_max_setup" in r]
        if em: e["embargo_par_moi_max_setup"] = {"n": len(em), ">=10": sum(1 for x in em if x >= 10), "moyenne": float(np.mean(em))}
        if an is not None:
            e["n_paires_valides"] = an.get("n_paires_valides"); C = an["contrastes"]["A_massive-B_weak"]
            e["contrastes_A-B"] = {k: {kk: C[k].get(kk) for kk in ("n", "moyenne", "ic95", "n_pos", "n_neg", "p_exact_bilateral")} for k in PRIMARY + ("p_ATTACK_PLAYER", "efrac_ATTACK_PLAYER", "p_ptr_adv_given_ATTACK_PLAYER")}
            e["holm_principal"] = an["contrastes"].get("holm_principal")
            e["kl_types"] = an["contrastes"]["A_massive-B_weak"].get("kl_types_support_commun")
            pr = an.get("patching", {}); e["patching_self_par_couche_lo_aggr_mediane"] = {s: v["recup_lo_aggr"].get("mediane") for s, v in pr.get("self_token", {}).items()}
            e["patching_groupes_lo_aggr_mediane"] = {g: v["recup_lo_aggr"].get("mediane") for g, v in pr.get("groupes_entrees", {}).items()}
            e["patching_groupes_value_mediane"] = {g: v["recup_value"].get("mediane") for g, v in pr.get("groupes_entrees", {}).items()}
            rj = an.get("reinjection", {}).get("comparaisons", {}); e["reinjection"] = {k: {"premiere_action_changee": v.get("premiere_action_changee"), "d_tuiles": v.get("d_tuiles", {}).get("moyenne"),
                                                                                       "d_tuiles_ic95": v.get("d_tuiles", {}).get("ic95"), "discordantes": v.get("discordantes_vivant(a seul, b seul)")} for k, v in rj.items()}
            st = an.get("steering", {}).get("par_couche", {}).get("L2", {}); e["steering_L2_d_lo_aggr_alpha1"] = st.get("dose_reponse_test", {}).get("1.0", {}).get("d_lo_aggr", {}).get("moyenne")
            e["steering_L2_aleatoire_alpha1"] = st.get("controle_aleatoire_meme_norme", {}).get("1.0", {}).get("d_lo_aggr", {}).get("moyenne")
        res["etapes"][n] = e
    # comparaisons appariees par graine entre etapes successives et ancien vs chaque etape
    pairs = [(stages[0][0], n) for n, _, _ in stages[1:]] + [(stages[k][0], stages[k + 1][0]) for k in range(1, len(stages) - 1)]
    res["comparaisons_par_graine"] = {}
    for x, y in pairs:
        same, rows = seed_table(insts[x], insts[y])
        res["comparaisons_par_graine"][f"{x} vs {y}"] = {"identiques": same, "morts_avant_bifurcation_mcnemar": mcnemar_paired(insts[x], insts[y], lambda r: r["status"] == DEAD),
                                                          "bifurcation_mcnemar": mcnemar_paired(insts[x], insts[y], lambda r: r["status"] == "bifurcation"), "lignes": rows}
    # contrastes : graines a bifurcation identique (controle) et difference des moyennes (descriptif)
    res["contrastes_entre_etapes"] = {}
    ana = {n: an for n, _, an in stages if an is not None}
    for x, y in pairs:
        if x not in ana or y not in ana: continue
        px, py = per_instance_contrast(ana[x]), per_instance_contrast(ana[y]); ix, iy = insts[x], insts[y]
        by_seed_x = {ix[s]["seed"]: i for s in ix for i in [ix[s]["i"]] if i in px}; by_seed_y = {iy[s]["seed"]: i for s in iy for i in [iy[s]["i"]] if i in py}
        ident = [s for s in set(by_seed_x) & set(by_seed_y) if ix[s].get("snaphash") == iy[s].get("snaphash") and ix[s].get("decision") == iy[s].get("decision")]
        maxdiff = max([abs(px[by_seed_x[s]][k] - py[by_seed_y[s]][k]) for s in ident for k in PRIMARY if px[by_seed_x[s]][k] is not None and py[by_seed_y[s]][k] is not None] or [None]) if ident else None
        res["contrastes_entre_etapes"][f"{x} vs {y}"] = {"graines_a_bifurcation_identique": len(ident), "ecart_max_contraste_sur_ces_graines (controle, attendu 0)": maxdiff,
                                                          "difference_des_moyennes_x_moins_y": {k: boot_diff([v[k] for v in px.values()], [v[k] for v in py.values()]) for k in PRIMARY}}
    json.dump(res, open(a.out, "w"), indent=1, ensure_ascii=False); print("ecrit", a.out)
    for n, e in res["etapes"].items(): print(n, e["statuts"], e.get("n_paires_valides"))


# ================================================================== SONDES « au-dela des entrees » (critere pre-enregistre) avec test hors distribution sur le Forge
I_CANATTACK, I_RATIO = 15, 2          # space.player_feat : canAttack, min(4, troupes_joueur / mes_troupes) / 4


def raw_from_batch(o):
    """Meme baseline « entrees brutes » que data.raw_features, a partir d'un batch de tenseurs (observations Forge)."""
    sv = o["self"].numpy(); at = o["atts"].numpy().reshape(len(sv), -1); pm = o["pmask"].numpy().astype(np.float32)[:, :, None]; pl = o["players"].numpy()
    pmean = (pl * pm).sum(1) / np.maximum(1, pm.sum(1)); pmax = np.where(pm > 0, pl, -1).max(1); g = o["grid"].numpy().mean((2, 3))
    return np.concatenate([sv, at, pmean, pmax, g], 1)


def full_raw_from_batch(o):
    """Baseline brute COMPLETE : vecteur self + tous les jetons joueurs (masques) + jetons attaques, aplatis (lineaire sur toutes les entrees non spatiales)."""
    pm = o["pmask"].numpy().astype(np.float32)[:, :, None]; return np.concatenate([o["self"].numpy(), (o["players"].numpy() * pm).reshape(len(pm), -1), o["atts"].numpy().reshape(len(pm), -1)], 1)


def weakness_label(players, pmask):
    """faiblesse_cible = 1 - min sur les joueurs ATTAQUABLES de min(4, troupes / mes troupes)/4 (fonction NON lineaire des entrees ; NaN si aucun joueur attaquable)."""
    ok = (pmask > 0) & (players[:, :, I_CANATTACK] > 0.5); r = np.where(ok, players[:, :, I_RATIO], np.inf); mn = r.min(1)
    return np.where(np.isfinite(mn), 1.0 - mn, np.nan)


def feats_of(m, mr, o):
    from ofsi.rl2.neural_lab import hooks as H
    import torch
    with torch.no_grad(), H.Recorder(m, capture=("emb", "L1", "final"), obs=o) as rec: m.encode(o)
    with torch.no_grad(), H.Recorder(mr, capture=("L1", "final"), obs=o) as rr: mr.encode(o)
    with torch.no_grad(), H.Recorder(m, capture=("final",), edits={"L1": H.identity_edit()}, obs=o) as rs: m.encode(o)
    f = {"brut_entrees": raw_from_batch(o), "brut_complet": full_raw_from_batch(o), "self_emb": rec.acts["emb"][0][:, 0].numpy(), "self_L1": rec.acts["L1"][0][:, 0].numpy(),
         "ctx_final": rec.acts["final"][0][:, 0].numpy(), "non_entraine_L1": rr.acts["L1"][0][:, 0].numpy(), "non_entraine_final": rr.acts["final"][0][:, 0].numpy()}
    sham_ok = bool(np.array_equal(rs.acts["final"][0][:, 0].numpy(), f["ctx_final"]))
    return f, sham_ok


def forge_states(paths):
    """Observations S+1 (tous bras) des runs Forge + labels : mort dans les 20 decisions de suivi (rep 0), menace (self[17]), faiblesse_cible ; groupes = instances."""
    from ofsi.rl2.model import collate
    obs, lab, grp = [], {"dead_within_20": [], "threat": [], "faiblesse_cible": []}, []
    for p in paths:
        d = json.load(open(p)); z = np.load(d["obs_npz"]); keys = {}
        for k in z.files:
            i, arm, f = k.split("|"); keys.setdefault((int(i), arm), {})[f] = z[k]
        byi = {r["i"]: r for r in d["instances"]}
        for (i, arm), o in sorted(keys.items()):
            if "@L" in arm: continue
            fo = byi[i]["arms"][arm].get("follow") or []
            if not fo: continue
            ms = fo[0]["milestones"]; m20 = ms.get("20", ms.get(20, {}))
            obs.append(o); grp.append(f"{os.path.basename(p)}|{i}"); lab["dead_within_20"].append(0 if m20.get("alive") else 1); lab["threat"].append(float(o["self"][17]))
    if not obs: return None
    o = collate(obs, "cpu"); lab["faiblesse_cible"] = weakness_label(o["players"].numpy(), o["pmask"].numpy())
    return o, {k: np.asarray(v, float) for k, v in lab.items()}, np.asarray(grp)


def cmd_probes(a):
    import torch
    from ofsi.rl2 import model as Mo
    from ofsi.rl2.neural_lab import data as DA, probes as PR
    from ofsi.rl2.neural_lab.pilot import load_model, provenance
    torch.set_num_threads(1); m = load_model(a.ckpt); torch.manual_seed(0); mr = Mo.PolicyV2().eval()
    D = DA.load_shards(os.path.join(a.val, "shard_*.npz"), os.path.join(a.val, "meta_901.json")); tm = DA.type_masks(D); from ofsi.rl2 import space as S_; keep = np.flatnonzero(~tm[:, S_.T["SPAWN"]])
    rng = np.random.default_rng(0); idx = np.sort(rng.choice(keep, min(a.n, len(keep)), replace=False)); L = DA.labels(D, idx, (20,)); o = DA.batch(D, idx)
    L["faiblesse_cible"] = weakness_label(D["players"][idx].astype(np.float32), np.unpackbits(D["pmask"][idx], axis=1)[:, :D["players"].shape[1]])
    feats, sham = feats_of(m, mr, o); maps = sorted(set(L["map"].tolist())); held = maps[1::3]; tmap = np.flatnonzero(np.isin(L["map"], held))
    res = {"provenance": provenance(a.ckpt), "val": a.val, "n_etats": int(len(idx)), "cartes": maps, "cartes_tenues_a_l_ecart": held, "sham_identique": sham, "labels": {}}
    fo = forge_states(a.forge) if a.forge else None
    if fo is not None:
        of, olab, ogrp = fo; ofe, sham2 = feats_of(m, mr, of); res["forge"] = {"runs": a.forge, "n_etats": int(len(ogrp)), "n_instances": int(len(set(ogrp))), "sham_identique": sham2}
    for lab, kind in (("dead_within_20", "bin"), ("threat", "reg"), ("faiblesse_cible", "reg")):
        y = np.asarray(L[lab], float); ok = np.isfinite(y); r = {"n": int(ok.sum())}
        if kind == "bin": r["positifs"] = int(y[ok].sum())
        F_ = {k: v[ok] for k, v in feats.items()}; g = np.asarray(L["ep"])[ok]; tm_ = np.flatnonzero(np.isin(L["map"][ok], held))
        for ref in ("brut_entrees", "brut_complet", "non_entraine_final"):
            r[f"split_episodes_ref_{ref}"] = PR.compare_probes(F_, y[ok], g, kind, seed=0, ref=ref)
            r[f"split_cartes_ref_{ref}"] = PR.compare_probes(F_, y[ok], g, kind, seed=0, test_idx=tm_, ref=ref)
        r["labels_permutes_ctx_final"] = PR.probe_suite({"ctx_final": F_["ctx_final"]}, y[ok], g, kind, seed=0, n_perm=10)["ctx_final__labels_permutes"]
        if fo is not None:
            yt = olab[lab]; okt = np.isfinite(yt)
            if okt.sum() >= 10 and (kind != "bin" or len(np.unique(yt[okt])) == 2):
                for ref in ("brut_entrees", "brut_complet", "non_entraine_final"):
                    r[f"hors_distribution_forge_ref_{ref}"] = PR.compare_probes(F_, y[ok], g, kind, seed=0, ref=ref, feats_test={k: v[okt] for k, v in ofe.items()}, y_test=yt[okt], groups_test=ogrp[okt])
            else: r["hors_distribution_forge"] = {"note": "labels insuffisants dans les etats Forge", "n": int(okt.sum()), "positifs": int(np.nansum(yt))}
        # critere pre-enregistre : ctx (ou L1) > brut ET > non entraine, IC de la difference excluant 0, split cartes ET hors distribution
        crit = {}
        for site in ("ctx_final", "self_L1"):
            def ok_(key):
                x = r.get(key, {}).get("par_jeu", {}).get(site, {}); return bool(x.get("diff_exclut_0") and (x.get("diff_vs_ref") or 0) > 0)
            conds = {f"{s}_{ref}": ok_(f"{s}_ref_{ref}") for s in ("split_cartes", "hors_distribution_forge") for ref in ("brut_entrees", "brut_complet", "non_entraine_final")}
            crit[site] = {"conditions": conds, "au_dela_des_entrees": all(conds.values())}
        r["critere_au_dela_des_entrees"] = crit
        res["labels"][lab] = r
    res["note"] = ("threat est une ENTREE (self[17]) : controle positif, « au-dela » impossible par construction ; faiblesse_cible est une fonction NON lineaire des entrees "
                   "(min sur les joueurs attaquables) ; dead_within_20 est FUTUR (jamais observe). Decodable != utilise par la politique.")
    json.dump(res, open(a.out, "w"), indent=1, ensure_ascii=False); print("ecrit", a.out)


# ================================================================== SYNTHESE : Holm GLOBAL sur les tests primaires pre-enregistres + critere GENERALISE
def cmd_synthese(a):
    from ofsi.rl2 import power as PW
    tests, runs = [], {}
    for spec in a.menace:                                   # nom|ckpt|carte=analyse.json
        name, p = spec.split("=", 1); _, ck, carte = name.split("|"); an = json.load(open(p)); C = an["contrastes"]["A_massive-B_weak"]
        runs[name] = {"famille": "menace", "ckpt": ck, "carte": carte, "n_paires": an.get("n_paires_valides"), "statuts": an.get("statuts")}
        for k in PRIMARY:
            tests.append({"run": name, "famille": "menace", "ckpt": ck, "carte": carte, "contraste": "A_massive-B_weak", "metrique": k, "moyenne": C[k].get("moyenne"), "ic95": C[k].get("ic95"),
                          "signes(+,-)": [C[k].get("n_pos"), C[k].get("n_neg")], "p": C[k].get("p_exact_bilateral")})
    for spec in a.familles:
        name, p = spec.split("=", 1); _, ck, carte = name.split("|"); an = json.load(open(p))
        runs[name] = {"famille": an["famille"], "ckpt": ck, "carte": carte, "n_paires": an.get("n_paires_valides"), "statuts": an.get("statuts"), "exclusions": len(an.get("exclusions", []))}
        for t in an["tests_primaires"]:
            C = an["contrastes"][t["contraste"]][t["metrique"]]
            tests.append({"run": name, "famille": an["famille"], "ckpt": ck, "carte": carte, "contraste": t["contraste"], "metrique": t["metrique"], "moyenne": C.get("moyenne"), "ic95": C.get("ic95"),
                          "signes(+,-)": [C.get("n_pos"), C.get("n_neg")], "p": t["p"]})
    if a.q1:
        q = json.load(open(a.q1)); k = next(kk for kk in q["comparaisons_par_graine"] if kk.startswith("ancien_v1 vs ") and kk.endswith(a.q1_stage)); m = q["comparaisons_par_graine"][k]["morts_avant_bifurcation_mcnemar"]
        tests.append({"run": k, "famille": "menace", "ckpt": "e07", "carte": "Europe", "contraste": "Q1 morts avant bifurcation (v1 vs corrige)", "metrique": "mcnemar", "moyenne": None, "ic95": None,
                      "signes(+,-)": [m["a_seul"], m["b_seul"]], "p": m["p_mcnemar_exact"]})
    hol = PW.holm([t["p"] if t["p"] is not None else 1.0 for t in tests], 0.05)
    for t, h in zip(tests, hol):
        t["rejet_holm_global"] = bool(h["rejet"]); t["p_ajuste_global"] = h["p_ajuste"]
        t["etiquette"] = "CAUSAL LOCAL" if t["rejet_holm_global"] else "OBSERVE (non significatif apres Holm global : non concluant)"
    gen = {}
    for key in sorted({(t["famille"], t["contraste"], t["metrique"]) for t in tests if t["metrique"] != "mcnemar"}):
        rows = [t for t in tests if (t["famille"], t["contraste"], t["metrique"]) == key]; rej = [t for t in rows if t["rejet_holm_global"]]
        signs = {np.sign(t["moyenne"]) for t in rej if t["moyenne"] is not None}
        ok = len(signs) == 1 and len({t["ckpt"] for t in rej}) >= 2 and len({t["carte"] for t in rej}) >= 2
        gen[" | ".join(key)] = {"runs": len(rows), "rejets": len(rej), "ckpts_rejetes": sorted({t["ckpt"] for t in rej}), "cartes_rejetees": sorted({t["carte"] for t in rej}), "meme_signe": len(signs) <= 1,
                                "etiquette": "GENERALISE" if ok else ("CAUSAL LOCAL" if rej else "OBSERVE / non concluant")}
    res = {"prereg": {"PREREG_RERUN": PREREG_RERUN, "AMENDEMENT_1": PREREG_RERUN_AMENDEMENT_1, "AMENDEMENT_2": PREREG_RERUN_AMENDEMENT_2, "AMENDEMENT_3": PREREG_RERUN_AMENDEMENT_3}, "runs": runs, "n_tests_primaires": len(tests), "tests_primaires_holm_global": tests, "generalisation": gen}
    json.dump(res, open(a.out, "w"), indent=1, ensure_ascii=False); print("ecrit", a.out)
    for t in tests: print(f"{t['run']:<40} {t['contraste']:<28} {t['metrique']:<22} moy={t['moyenne']} p={t['p']} padj={t['p_ajuste_global']:.3g} {t['etiquette'][:12]}")
    for k, v in gen.items(): print(k, v["etiquette"], v["ckpts_rejetes"], v["cartes_rejetees"])


def valid_pairs(raw_path):
    """Nombre de paires valides d'un run brut, avec les MEMES verifications de manipulation que pilot.analyse / families.analyse (sans le modele) : regle de l'amendement 2."""
    d = json.load(open(raw_path)); fam = d["spec"]["family"]; n = 0
    for r in d["instances"]:
        if r.get("status") != "bifurcation" or "arms" not in r: continue
        A = r["arms"]
        if fam == "menace_reserve": ok = all("obs_hash" in A.get(x, {}) for x in ("A_massive", "B_weak", "C_none")) and A["A_massive"].get("assert", {}).get("adv_attack_seen") and not A["C_none"].get("assert", {}).get("adv_attack_seen", True)
        elif fam == "cible_faible": ok = "obs_hash" in A.get("W_faible", {}) and "obs_hash" in A.get("F_fort", {}) and bool(A["W_faible"].get("adv_actions")) and A["W_faible"]["adv_S1"]["troops"] < 0.5 * max(1, A["F_fort"]["adv_S1"]["troops"])
        else: ok = "obs_hash" in A.get("N_naval", {}) and "obs_hash" in A.get("C_none", {}) and bool(A["N_naval"].get("adv_actions")) and A["N_naval"]["adv_S1"]["transports"] >= 1
        n += bool(ok)
    return n


def main():
    ap = argparse.ArgumentParser(); sub = ap.add_subparsers(dest="cmd", required=True)
    rd = sub.add_parser("rendement"); rd.add_argument("raw"); rd.add_argument("--seuil", type=int, default=20)
    sy = sub.add_parser("synthese"); sy.add_argument("--menace", nargs="*", default=[], help="menace|ckpt|carte=analyse.json"); sy.add_argument("--familles", nargs="*", default=[])
    sy.add_argument("--q1", default=None); sy.add_argument("--q1-stage", default="corrige"); sy.add_argument("--out", required=True)
    pr = sub.add_parser("probes"); pr.add_argument("--ckpt", required=True); pr.add_argument("--val", required=True); pr.add_argument("--forge", nargs="*", default=[]); pr.add_argument("--out", required=True); pr.add_argument("--n", type=int, default=3000)
    c = sub.add_parser("compare"); c.add_argument("--old", default="reports/neural_lab/pilot_menace_reserve_v1.json")
    c.add_argument("--new", nargs="+", required=True, help="nom=raw1.json[,raw2.json][:analyse.json] dans l'ordre des etapes"); c.add_argument("--out", required=True)
    pp = sub.add_parser("prereg")
    a = ap.parse_args()
    if a.cmd == "prereg": print(json.dumps({"PREREG_RERUN": PREREG_RERUN, "AMENDEMENT_1": PREREG_RERUN_AMENDEMENT_1, "AMENDEMENT_2": PREREG_RERUN_AMENDEMENT_2, "AMENDEMENT_3": PREREG_RERUN_AMENDEMENT_3}, indent=1, ensure_ascii=False))
    elif a.cmd == "rendement": n = valid_pairs(a.raw); print(n); sys.exit(0 if n >= a.seuil else 3)        # code 3 = etendre (amendement 2)
    elif a.cmd == "probes": cmd_probes(a)
    elif a.cmd == "synthese": cmd_synthese(a)
    else: cmd_compare(a)


if __name__ == "__main__":
    main()
