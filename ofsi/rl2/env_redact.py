"""Variables OFSI_* enregistrees dans les bruts publies (provenance), SANS secret.
Le depot est public : un jeton (OFSI_COORD_TOKEN...) recopie dans `profil.env_ofsi` d'un JSON de reports/ est une fuite.
La cle reste presente (provenance identique entre machines), seule la valeur est masquee."""
import os, re
_SECRET = re.compile(r"(TOKEN|SECRET|PASS|PASSWORD|KEY|CREDENTIAL|AUTH|PIN)", re.I)   # PIN : parite avec le masquage de 2d42bd2d
MASQUE = "<REDACTED>"   # meme marque que les fichiers expurges par 2d42bd2d
def ofsi_env(environ=None):
    env = os.environ if environ is None else environ
    return {k: (MASQUE if _SECRET.search(k) else v) for k, v in sorted(env.items()) if k.startswith("OFSI_")}
