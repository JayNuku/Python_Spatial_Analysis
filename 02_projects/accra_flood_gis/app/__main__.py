import argparse

import uvicorn

parser = argparse.ArgumentParser(prog="python -m app", description="Accra flood GIS dashboard")
parser.add_argument("--host", default="127.0.0.1", help="use 0.0.0.0 to serve other computers")
parser.add_argument("--port", type=int, default=8000)
args = parser.parse_args()
print(f"Dashboard: http://localhost:{args.port}")
uvicorn.run("app.main:app", host=args.host, port=args.port, log_level="warning")
