"""Point d'entree de OFSI-Setup.exe (commande par defaut : setup)."""
import sys
from distributed.exe.cli import main
if __name__ == "__main__": sys.exit(main(default_cmd="setup"))
