"""Export saved Snapmaker U1 presets and compare them with installed OrcaSlicer defaults."""
import argparse
import difflib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
from urllib.parse import quote


ROOT = Path(__file__).resolve().parents[1]
DESCRIPTIONS = json.loads(Path(__file__).with_name("orca_parameters.json").read_bytes())
KINDS = {"machine": "Принтер", "process": "Процесс", "filament": "Пластик"}
PRIVATE = re.compile(r"host|password|passwd|token|secret|api_?key|credential|serial_number|user_id|account|certificate", re.I)
META = {"name", "from", "type", "inherits", "version", "setting_id", "filament_id",
        "printer_settings_id", "filament_settings_id", "print_settings_id",
        "printer_extruder_id", "print_extruder_id", "print_extruder_variant",
        "filament_extruder_variant", "printer_extruder_variant"}


def presets(data):
    conf = (data / "OrcaSlicer.conf").read_text(encoding="utf-8-sig")
    match = re.search(r'"preset_folder"\s*:\s*"([^"]+)"', conf)
    folder = match[1] if match else "default"
    if not re.fullmatch(r"[\w-]+", folder):
        raise ValueError("Неизвестный формат каталога профилей")
    user = data / "user" / folder
    result = {}
    machines = set()
    for kind in KINDS:
        profiles = {}
        for path in sorted((user / kind).glob("*.json")):
            raw = json.loads(path.read_bytes())
            profiles[raw["name"]] = (path.name, {k: v for k, v in raw.items() if not PRIVATE.search(k)})
        for name, (filename, profile) in profiles.items():
            merged = profile.copy()
            seen = {name}
            parent = profile.get("inherits")
            while parent in profiles:
                if parent in seen:
                    raise ValueError("Цикл наследования профилей")
                seen.add(parent)
                ancestor = profiles[parent][1]
                merged = ancestor | merged
                parent = ancestor.get("inherits")
            compatible = merged.get("compatible_printers") or []
            if not any("Snapmaker U1" in item or item in machines
                       for item in [name, parent or "", *compatible]):
                continue
            if not parent:
                raise ValueError(f"Не указан базовый профиль: {name}")
            if kind == "machine":
                machines.add(name)
            # Make exported presets independent of any intermediate user presets.
            merged["inherits"] = parent
            public = {k: v for k, v in merged.items() if k != "version"}
            if re.search(r"(?i)(?:\b(?:\d{1,3}\.){3}\d{1,3}\b|api[_-]?key\s*[:=]|bearer\s+|password\s*[:=]|\\Users\\)", str(public)):
                raise ValueError("Обнаружены приватные данные внутри профиля. Экспорт отменён.")
            result[kind, filename] = merged
    if not machines:
        raise ValueError("В текущем каталоге OrcaSlicer нет сохранённого профиля U1")
    return result


def export_settings(exe, work, parents, versions, process_profile=None):
    """Let Orca resolve inheritance and defaults from its own system/*.opc files."""
    files = []
    for kind, parent in zip(KINDS, parents):
        path = work / "user/default" / kind / f"base_{kind}.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        overrides = process_profile if kind == "process" and process_profile else {}
        stub = {**overrides, "type": kind, "name": path.stem, "inherits": parent, "from": "User",
                "version": versions[kind, parent]}
        path.write_text(json.dumps(stub), encoding="utf-8")
        files.append(path.relative_to(work).as_posix())
    output = work / "base.json"
    output.unlink(missing_ok=True)
    cmd = [str(exe), "--datadir", str(work), "--load-settings", ";".join(files[:2]),
           "--load-filaments", files[2], "--export-settings", output.name]
    run = subprocess.run(cmd, cwd=work, capture_output=True, timeout=60)
    if run.returncode or not output.exists():
        raise RuntimeError(f"OrcaSlicer не смог собрать базу: {parents} (код {run.returncode})")
    base = json.loads(output.read_bytes())
    machine, process, filament = parents
    if base.get("printer_model") != "Snapmaker U1" or base.get("inherits_group") != [process, filament, machine]:
        raise ValueError(f"OrcaSlicer не подтвердил базовые профили: {parents}")
    return base


def display(value):
    if isinstance(value, list):
        if not value:
            return "[]"
        if all(v == value[0] for v in value):
            return str(value[0])
        return ", ".join(map(str, value))
    return str(value) or '""'


def scope(profile, key, size, indices):
    if len(indices) == size:
        return ""
    variants = profile.get("filament_extruder_variant", [])
    if len(variants) == size and key.startswith(("filament_", "nozzle_temperature", "during_print_", "complete_print_")):
        return ", ".join(variants[i] for i in indices)
    prefix = "printer" if "printer_extruder_variant" in profile else "print"
    variants = profile.get(prefix + "_extruder_variant", [])
    heads = profile.get(prefix + "_extruder_id", [])
    stride = 2 if key.startswith("machine_max_acceleration_") else 1
    if len(variants) == len(heads) and len(heads) * stride == size and key != "compatible_printers":
        groups = {}
        for i in indices:
            slot, mode = divmod(i, stride)
            label = variants[slot].removeprefix("Direct Drive ")
            if stride == 2:
                label += ", " + ("обычный" if mode == 0 else "тихий")
            groups.setdefault(label, []).append(f"T{int(heads[slot]) - 1}")
        return "; ".join(f"{label}: " + ("T0–T3" if tools == ["T0", "T1", "T2", "T3"]
                                          else ", ".join(tools)) for label, tools in groups.items())
    return "Позиции: " + ", ".join(str(i + 1) for i in indices)


def diff(profile, base):
    rows, blocks, missing = [], [], []
    for key in sorted(profile.keys() - META):
        new = profile[key]
        if key not in base:
            missing.append(key)
            continue
        old = base[key]
        if old == new:
            continue
        if isinstance(new, str) and isinstance(old, str) and "\n" in new + old:
            lines = list(difflib.unified_diff(old.splitlines(), new.splitlines(), n=1, lineterm=""))[2:]
            if lines:
                blocks.extend([f"**`{key}`**", "", DESCRIPTIONS.get(key, ""), "", "```diff", *lines, "```", ""])
        elif isinstance(new, list) and isinstance(old, list) and len(new) == len(old):
            changes = {}
            for i, (a, b) in enumerate(zip(old, new)):
                if a != b:
                    changes.setdefault((str(a), str(b)), []).append(i)
            for (a, b), indices in changes.items():
                rows.append((key, scope(profile, key, len(old), indices), a, b))
        else:
            rows.append((key, "", display(old), display(new)))
    out = []
    if rows:
        out.extend(["| Параметр | За что отвечает | База | Мой профиль |", "|---|---|---|---|"])
        previous = None
        for key, label, old, new in rows:
            description = DESCRIPTIONS.get(key, "—") if key != previous else ""
            previous = key
            values = " | ".join("`" + v.replace("|", r"\|") + "`" for v in (old, new))
            suffix = "<br>" + label.replace("|", r"\|") if label else ""
            out.append(f"| `{key}`{suffix} | {description} | {values} |")
        out.append("")
    out.extend(blocks)
    if not out:
        out.extend(["Среди сопоставленных параметров отличий нет.", ""])
    if missing:
        for key in missing:
            out.extend([f"`{key}` — {DESCRIPTIONS.get(key, 'Нет описания.')} В экспорте базы нет, не сравнивался.", ""])
    return out


def sync(data, exe):
    profiles = presets(data)
    defaults = {k: next(p["inherits"] for (kind, _), p in profiles.items() if kind == k)
                for k in KINDS if any(kind == k for kind, _ in profiles)}
    if len(defaults) != 3:
        raise ValueError("Для сравнения нужны профили U1 принтера, процесса и пластика")
    target = ROOT / "orca-configs"
    report = ROOT / "docs/orcaslicer.md"
    versions = {(k, p["inherits"]): p["version"] for (k, _), p in profiles.items()}
    cache, sections = {}, []
    (ROOT / "data").mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=ROOT / "data") as tmp:
        work = Path(tmp)
        shutil.copytree(data / "system", work / "system", ignore=shutil.ignore_patterns("*.log"))
        stage = work / "orca-configs"
        for (kind, filename), profile in profiles.items():
            parents = tuple((defaults | {kind: profile["inherits"]}).values())
            if parents not in cache:
                cache[parents] = export_settings(exe, work, parents, versions)
            comparison = profile.copy()
            if kind == "process":
                # Process nil slots inherit. Filament overrides have different nil semantics.
                inherited = [key for key, v in profile.items() if isinstance(v, list) and "nil" in v]
                if inherited:
                    resolved = export_settings(exe, work, parents, versions, profile)
                    for key in inherited:
                        if key in resolved:
                            comparison[key] = resolved[key]
            path = stage / kind / filename
            path.parent.mkdir(exist_ok=True, parents=True)
            path.write_text(json.dumps(profile, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            title = f"{KINDS[kind]}: {profile['name']}"
            title = title.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
            sections.extend(["<details>", f"<summary><strong>{title}</strong></summary>", "",
                             f"База: `{profile['inherits']}` · [Мой JSON](../orca-configs/{kind}/{quote(filename)})", "",
                             *diff(comparison, cache[parents]), "</details>", ""])
        version = next(iter(cache.values()))["version"]
        intro, marker, _ = report.read_text(encoding="utf-8").partition("<!-- AUTO -->")
        if not marker:
            raise ValueError("Не найден маркер AUTO в документации")
        text = intro.rstrip() + f"\n\n<!-- AUTO -->\n\nOrcaSlicer `{version}` · профилей: {len(profiles)}\n\n"
        page = work / "report.md"
        page.write_text(text + "\n".join(sections), encoding="utf-8")
        # Never delete a hand-added file when replacing the generated directory.
        if target.exists():
            if not (target / ".generated").is_file():
                raise ValueError("Каталог orca-configs не принадлежит скрипту")
            known = set((target / ".generated").read_text(encoding="utf-8").splitlines())
            if any(p.is_file() and p.relative_to(target).as_posix() not in known | {".generated"}
                   for p in target.rglob("*")):
                raise ValueError("В orca-configs есть посторонние файлы")
            target.rename(work / "previous")
        try:
            (stage / ".generated").write_text("".join(f"{k}/{f}\n" for k, f in profiles), encoding="utf-8")
            stage.rename(target)
            page.replace(report)
        except Exception:
            if target.exists():
                target.rename(stage)
            if (work / "previous").exists():
                (work / "previous").rename(target)
            raise
    print(f"Updated {len(profiles)} presets and {report.name}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=Path(os.getenv("APPDATA", ".")) / "OrcaSlicer")
    parser.add_argument("--exe", type=Path, default=Path(os.getenv("ProgramFiles", ".")) / "OrcaSlicer/orca-slicer.exe")
    args = parser.parse_args()
    sync(args.data.resolve(), args.exe.resolve())
