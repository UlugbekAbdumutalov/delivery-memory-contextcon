import json
import sys
from pathlib import Path
from .parser import parse

if __name__ == '__main__':
    try: print(json.dumps(parse(sys.argv[1], Path(sys.argv[2]).read_bytes())))
    except Exception as error:
        print(json.dumps({'error': str(error)[:500]}))
        sys.exit(1)
