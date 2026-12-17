"""Fenetre native du Manager (tkinter, aucune dependance) : etat, profil, pause/reprise/demarrage/arret propre, derniers journaux. Rafraichie toutes les 3 s ; la fermer n'arrete rien.
Accessible au clavier (Tab/Entree, raccourcis Alt+lettre). Si tkinter ou l'affichage manquent : message clair, la page web locale (`gui`) reste disponible."""
import sys
from distributed.exe import core, manager, supervisor

REFRESH_MS = 3000
LABELS = {"stopped": "Arrete", "ready": "En marche", "paused": "En pause", "draining": "Arret en cours", "crashed": "Redemarrage", "fatal": "Erreur fatale", "crashloop": "Boucle de crash", "starting": "Demarrage", "running-unsupervised": "En marche (sans superviseur)", "worker-absent": "Worker absent (bloque ou plante)"}


def view_model(home):
    """Donnees affichees (testable sans ecran)."""
    snap = manager.snapshot(home); st = snap["status"]
    return {"state": LABELS.get(st["state"], st["state"]), "reason": st.get("reason", ""), "running": st["running"], "paused": st["paused"], "profile": snap["profile"], "autostart": snap["autostart"],
            "coordinator": snap["config"]["coordinator"] or "(non configure)", "runtime": ", ".join(r["variant"] + (" ok" if r["smoke_ok"] else " ?") for r in snap["runtime"]) or "(non installe)", "version": snap["update"]["current"], "log": "\n".join(snap["log_tail"])}


def run(home):
    try:
        import tkinter as tk
        from tkinter import ttk
        root = tk.Tk()
    except Exception as e:
        print(f"Interface native indisponible ({type(e).__name__}: {e}). Utiliser `gui` (page web locale).", file=sys.stderr); return core.EXIT_USAGE
    root.title("OpenFront SI - Manager"); root.minsize(560, 420)
    v = {k: tk.StringVar() for k in ("state", "info")}
    ttk.Label(root, textvariable=v["state"], font=("TkDefaultFont", 16, "bold")).pack(anchor="w", padx=12, pady=(12, 0))
    ttk.Label(root, textvariable=v["info"], wraplength=520, justify="left").pack(anchor="w", padx=12, pady=4)
    bar = ttk.Frame(root); bar.pack(anchor="w", padx=12, pady=6)
    def act(fn): return lambda: (fn(), root.after(600, refresh))
    for text, ul, fn in (("Demarrer", 0, lambda: supervisor.start_background(home)), ("Pause", 0, lambda: supervisor.set_pause(home, True)), ("Reprendre", 0, lambda: supervisor.set_pause(home, False)), ("Arreter proprement", 0, lambda: supervisor.request_stop(home, 5))):
        ttk.Button(bar, text=text, underline=ul, command=act(fn)).pack(side="left", padx=3)
    prof = tk.StringVar(); box = ttk.Combobox(bar, textvariable=prof, values=("eco", "balanced", "high"), state="readonly", width=10); box.pack(side="left", padx=8)
    def set_profile(_e=None):
        cfg = core.read_json(home.config, None)
        if cfg is not None and prof.get() in supervisor.PROFILES: cfg["profile"] = prof.get(); core.write_json_atomic(home.config, cfg)
    box.bind("<<ComboboxSelected>>", set_profile)
    log = tk.Text(root, height=14, state="disabled", wrap="none"); log.pack(fill="both", expand=True, padx=12, pady=8)
    def refresh():
        try:
            m = view_model(home); v["state"].set(m["state"] + (f" - {m['reason']}" if m["reason"] else ""))
            v["info"].set(f"Coordinateur : {m['coordinator']}\nRuntime : {m['runtime']} - Version : {m['version']} - Demarrage auto : {m['autostart']}")
            if not box.focus_displayof() == box: prof.set(m["profile"])
            log.configure(state="normal"); log.delete("1.0", "end"); log.insert("end", m["log"]); log.see("end"); log.configure(state="disabled")
        finally: root.after(REFRESH_MS, refresh)
    root.bind("<Alt-d>", lambda e: supervisor.start_background(home)); root.bind("<Alt-p>", lambda e: supervisor.set_pause(home, True)); root.bind("<Alt-r>", lambda e: supervisor.set_pause(home, False))
    refresh(); root.mainloop(); return core.EXIT_OK
