"""Backup an iOS LiveContainer app container via USB using pymobiledevice3 (house_arrest).

Skips symlinks, sanitizes Windows-invalid filenames, and writes manifest.json
(local relative path -> remote device path) for exact restoration.

Usage:
    python lc_backup.py <bundle_id> <output_dir> [remote_root ...]

Example:
    python lc_backup.py com.kdt.livecontainer.YOURTEAMID ./backup /Documents /Library
"""
import asyncio
import json
import os
import re
import sys

from pymobiledevice3.lockdown import create_using_usbmux
from pymobiledevice3.services.house_arrest import HouseArrestService

BAD_CHARS = re.compile(r'[<>:"|?*\\]')


def safe_name(name: str) -> str:
    cleaned = BAD_CHARS.sub(lambda m: f"%{ord(m.group()):02X}", name)
    return cleaned + "_" if cleaned.endswith((".", " ")) else cleaned


async def backup_dir(svc, out_dir, remote, local, manifest, skipped, errors, counters):
    try:
        names = await svc.listdir(remote)
    except Exception as exc:
        errors.append(f"listdir {remote}: {exc}")
        return
    os.makedirs(local, exist_ok=True)
    for name in names:
        if name in (".", ".."):
            continue
        remote_path = remote.rstrip("/") + "/" + name
        local_path = os.path.join(local, safe_name(name))
        try:
            st = await svc.stat(remote_path)
        except Exception as exc:
            errors.append(f"stat {remote_path}: {exc}")
            continue
        kind = st.get("st_ifmt")
        if kind == "S_IFLNK":
            skipped.append(f"{remote_path} -> {st.get('LinkTarget')}")
            continue
        if kind == "S_IFDIR":
            manifest[os.path.relpath(local_path, out_dir)] = remote_path + "/"
            await backup_dir(svc, out_dir, remote_path, local_path, manifest, skipped, errors, counters)
        else:
            try:
                data = await svc.get_file_contents(remote_path)
                with open(local_path, "wb") as f:
                    f.write(data)
                manifest[os.path.relpath(local_path, out_dir)] = remote_path
                counters[0] += 1
                counters[1] += len(data)
                if counters[0] % 200 == 0:
                    print(f"  {counters[0]} files, {counters[1] / 1048576:.1f} MB ...", flush=True)
            except Exception as exc:
                errors.append(f"read {remote_path}: {exc}")


async def main() -> None:
    if len(sys.argv) < 3:
        print(__doc__)
        sys.exit(2)
    bundle_id = sys.argv[1]
    out_dir = sys.argv[2]
    roots = sys.argv[3:] or ["/Documents", "/Library"]

    manifest, skipped, errors = {}, [], []
    counters = [0, 0]

    lockdown = await create_using_usbmux()
    async with await HouseArrestService.create(
        lockdown=lockdown, bundle_id=bundle_id, documents_only=False
    ) as svc:
        print("container root:", await svc.listdir("/"))
        for root in roots:
            print("==", root, flush=True)
            await backup_dir(
                svc,
                out_dir,
                root,
                os.path.join(out_dir, safe_name(root.strip("/"))),
                manifest,
                skipped,
                errors,
                counters,
            )

    os.makedirs(out_dir, exist_ok=True)
    with open(os.path.join(out_dir, "manifest.json"), "w", encoding="utf-8") as f:
        json.dump(
            {
                "bundle": bundle_id,
                "files": manifest,
                "skipped_symlinks": skipped,
                "errors": errors,
            },
            f,
            ensure_ascii=False,
            indent=1,
        )

    print(
        f"DONE: {counters[0]} files, {counters[1] / 1048576:.1f} MB; "
        f"symlinks skipped: {len(skipped)}; errors: {len(errors)}"
    )
    for item in skipped[:10]:
        print("  link:", item)
    for item in errors[:20]:
        print("  err:", item)


if __name__ == "__main__":
    asyncio.run(main())
