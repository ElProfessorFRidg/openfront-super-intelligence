"""Point d'entree de OFSI-Worker.exe (commande par defaut : supervise)."""
import sys
from distributed.exe.cli import main
if __name__ == "__main__": sys.exit(main(default_cmd="supervise"))
