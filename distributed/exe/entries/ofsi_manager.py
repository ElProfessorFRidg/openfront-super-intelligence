"""Point d'entree de OFSI-Manager.exe (commande par defaut : gui)."""
import sys
from distributed.exe.cli import main
if __name__ == "__main__": sys.exit(main(default_cmd="gui"))
