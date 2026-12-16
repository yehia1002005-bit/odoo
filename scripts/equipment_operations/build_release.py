"""Build and read back a custom-addon-only development release ZIP."""

import argparse
import ast
import hashlib
import json
import zipfile
from pathlib import Path, PurePosixPath

root = Path(__file__).resolve().parents[2]
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--output-dir", type=Path, default=Path("/workspace/releases"))
parser.add_argument("--channel", choices=["dev", "rc"], default="dev")
args = parser.parse_args()
output = args.output_dir
output.mkdir(parents=True, exist_ok=True)
version = ast.literal_eval(
    (root / "addons/equipment_operations_management/__manifest__.py").read_text()
)["version"]
archive = output / f"equipment-operations-{version}-{args.channel}.zip"
files = {}
for pattern in (
    "addons/equipment_operations_*/**/*",
    "docs/equipment_operations/**/*",
    "scripts/equipment_operations/**/*",
):
    for file in root.glob(pattern):
        if file.is_file() and "__pycache__" not in file.parts and file.suffix != ".pyc":
            files[str(file.relative_to(root))] = file.read_bytes()
files["requirements.txt"] = (
    root / "requirements-equipment-operations.txt"
).read_bytes()
files["README.md"] = (root / "EQUIPMENT_OPERATIONS_README.md").read_bytes()
files["scripts/dev"] = (root / "scripts/dev").read_bytes()
files["LICENSE"] = (root / "LICENSE").read_bytes()
files["COPYRIGHT"] = (
    b"Custom addon developer and maintainer: Yahya alnajjar <y.alnajjar@outlook.sa>. Custom addons LGPL-3. Native Arabic terminology retains Odoo source copyright; see dependencies/license documentation.\n"
)
files[".github/workflows/equipment-operations.yml"] = (
    root / ".github/workflows/equipment-operations.yml"
).read_bytes()
manifest = {
    name: hashlib.sha256(content).hexdigest() for name, content in sorted(files.items())
}
files["SOURCE_SHA256.json"] = (json.dumps(manifest, indent=2) + "\n").encode()
with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as release:
    for name, content in sorted(files.items()):
        item = zipfile.ZipInfo(PurePosixPath(name).as_posix())
        item.create_system = 3
        item.external_attr = (0o100755 if name == "scripts/dev" else 0o100644) << 16
        item.compress_type = zipfile.ZIP_DEFLATED
        release.writestr(item, content)
with zipfile.ZipFile(archive) as release:
    assert release.testzip() is None
    assert (
        len([name for name in release.namelist() if name.endswith("/__manifest__.py")])
        == 9
    )
    for name, digest in manifest.items():
        assert hashlib.sha256(release.read(name)).hexdigest() == digest
checksum = hashlib.sha256(archive.read_bytes()).hexdigest()
(output / (archive.name + ".sha256")).write_text(checksum + "  " + archive.name + "\n")
print(
    json.dumps(
        {
            "archive": str(archive),
            "files": len(files),
            "bytes": archive.stat().st_size,
            "sha256": checksum,
            "integrity": "PASS",
        }
    )
)
