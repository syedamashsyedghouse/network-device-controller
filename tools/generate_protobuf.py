import argparse
import re
import subprocess
import sys
from pathlib import Path


def generate(proto_path, output_dir):
    proto_path = Path(proto_path).resolve()
    output_dir = Path(output_dir).resolve()
    output_dir.mkdir(parents=True, exist_ok=True)

    subprocess.run(
        [
            sys.executable,
            "-m",
            "grpc_tools.protoc",
            f"--proto_path={proto_path.parent}",
            f"--python_out={output_dir}",
            f"--grpc_python_out={output_dir}",
            proto_path.name,
        ],
        cwd=proto_path.parent,
        check=True,
    )

    grpc_module = output_dir / "device_pb2_grpc.py"
    source = grpc_module.read_text()
    source, replacements = re.subn(
        r"^import device_pb2 as (\w+)$",
        r"from . import device_pb2 as \1",
        source,
        flags=re.MULTILINE,
    )
    if replacements != 1:
        raise RuntimeError(
            "Generated gRPC module did not contain the expected device_pb2 import"
        )
    grpc_module.write_text(source)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--proto", default="proto/device.proto")
    parser.add_argument("--output-dir", required=True)
    args = parser.parse_args()
    generate(args.proto, args.output_dir)


if __name__ == "__main__":
    main()
