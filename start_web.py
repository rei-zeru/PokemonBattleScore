from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).parent / "src"))

from champions_calc.web_server import main

main()
