"""Back up printer files and data via Moonraker using read-only HTTP requests."""
import hashlib
import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote, urlencode
from urllib.request import urlopen

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--destination", type=Path)
parser.add_argument("--base-url", required=True)
parser.add_argument("--resume", action="store_true", help="Complete an interrupted backup directory")
args = parser.parse_args()
BASE = args.base_url.rstrip("/")
DEST = args.destination or Path(__file__).resolve().parents[1] / "data" / "backup" / datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
DEST.mkdir(parents=True, exist_ok=args.resume)
manifest = {"source": BASE, "started_utc": datetime.now(timezone.utc).isoformat(),
            "files": [], "errors": [], "method": "HTTP GET only"}


def save(relative, data):
    path = DEST / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    manifest["files"].append({"path": relative, "size": len(data),
                              "sha256": hashlib.sha256(data).hexdigest()})


def get_json(endpoint, relative):
    try:
        with urlopen(BASE + endpoint, timeout=60) as response:
            data = response.read()
        value = json.loads(data)
        save(relative, data)
        return value.get("result", {})
    except Exception as error:
        manifest["errors"].append({"path": relative, "error": str(error)})
        return {}


def walk(root, sub="", depth=0):
    if ".udisk" in sub.split("/"):
        return
    if depth > 16:
        manifest["errors"].append({"path": root + "/" + sub, "error": "Depth limit"})
        return
    remote = root + ("/" + sub if sub else "")
    listing = get_json("/server/files/directory?" + urlencode({"path": remote, "extended": "false"}),
                       "metadata/directories/" + remote + "/listing.json")
    for entry in listing.get("files", []):
        name = entry["filename"]
        if name in (".", "..") or any(c in name for c in "/\\:"):
            manifest["errors"].append({"path": remote, "error": "Unsafe filename skipped"})
            continue
        relative = remote + "/" + name
        try:
            with urlopen(BASE + "/server/files/" + quote(relative, safe="/"), timeout=120) as response:
                data = response.read()
            save("files/" + relative, data)
        except Exception as error:
            manifest["errors"].append({"path": relative, "error": str(error)})
    for entry in listing.get("dirs", []):
        name = entry["dirname"]
        if name in (".", "..") or any(c in name for c in "/\\:"):
            continue
        walk(root, sub + "/" + name if sub else name, depth + 1)


initial_state = get_json("/printer/objects/query?print_stats", "metadata/initial_print_state.json")
roots = get_json("/server/files/roots", "metadata/roots.json")
for root in roots:
    walk(root["name"])

for endpoint, name in [
    ("/server/info", "server_info"),
    ("/printer/info", "printer_info"),
    ("/machine/system_info", "system_info"),
    ("/printer/objects/query?configfile&print_stats", "runtime_config_and_print_state"),
    ("/server/history/list?limit=10000", "history"),
    ("/server/webcams/list", "webcams"),
]:
    get_json(endpoint, "metadata/" + name + ".json")

database = get_json("/server/database/list", "metadata/database_namespaces.json")
for namespace in database.get("namespaces", []):
    get_json("/server/database/item?" + urlencode({"namespace": namespace}),
             "database/" + quote(namespace, safe="") + ".json")

manifest["finished_utc"] = datetime.now(timezone.utc).isoformat()
(DEST / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
(DEST / "README.md").write_text(
    "# Snapmaker U1 HTTP backup\n\n"
    "Read-only export from the file roots and API data exposed by Moonraker. "
    "This is not a disk image or a full system backup. SSH was not used.\n\n"
    "See metadata/initial_print_state.json for the initial print state. Logs, statistics and other mutable files "
    "are not an atomic snapshot. File hashes verify the local copies, not snapshot consistency.\n\n"
    "Files are under `files/`; configuration is under `files/config/`. "
    "Database namespaces are JSON exports, not a native database backup. "
    "Metadata includes directory listings and capture-time API information. "
    "See `manifest.json` for SHA-256 hashes and any failed requests.\n\n"
    "Treat this directory as private: configuration and database exports may contain credentials. "
    "Do not upload it to a public repository. Restoration must be planned separately; "
    "do not blindly overwrite calibration or runtime data.\n", encoding="utf-8")

bad = []
for entry in manifest["files"]:
    if hashlib.sha256((DEST / entry["path"]).read_bytes()).hexdigest() != entry["sha256"]:
        bad.append(entry["path"])
print(json.dumps({"destination": str(DEST), "saved": len(manifest["files"]),
                  "bytes": sum(f["size"] for f in manifest["files"]),
                  "errors": manifest["errors"], "hash_failures": bad}, ensure_ascii=False))
