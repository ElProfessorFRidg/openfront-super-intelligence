"""Point d'entree de OFSI-Connect.exe (commande par defaut : connect)."""
import sys
from distributed.exe.cli import main
if __name__ == "__main__": sys.exit(main(default_cmd="connect"))
