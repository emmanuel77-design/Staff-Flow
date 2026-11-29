import argparse
from pathlib import Path
import uvicorn
from staffflow.app import create_app

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run the local StaffFlow demo")
    parser.add_argument("--port", default=8000, type=int)
    parser.add_argument("--database", type=Path, default=Path(__file__).resolve().parent / ".data" / "demo.sqlite3")
    args = parser.parse_args()
    uvicorn.run(create_app(args.database, demo=True), host="127.0.0.1", port=args.port)
