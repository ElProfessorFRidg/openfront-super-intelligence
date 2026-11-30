"""Point d'entree de OFSI-Updater.exe (commande par defaut : update)."""
import sys
from distributed.exe.cli import main
if __name__ == "__main__": sys.exit(main(default_cmd="update"))
