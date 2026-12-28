"""Restore a LiveContainer backup (created by lc_backup.py) into a target container via USB.

Only restores /Documents/Applications/ and /Documents/Data/ (guest apps and save data).
Never deletes any files on the device.

Usage:
    python lc_restore.py <target_bundle_id> <backup_dir>

Example:
    python lc_restore.py com.kdt.livecontainer.NEWTEAMID ./backup
"""
import asyncio
import json
import os
import sys

from pymobiledevice3.lockdown import create_using_usbmux
from pymobiledevice3.services.house_arrest import HouseArrestService


async def main() -> None:
    if len(sys.argv) < 3:
        print(__doc__)
        sys.exit(2)
    bundle_id = sys.argv[1]
    src_dir = sys.argv[2]

    with open(os.path.join(src_dir, "manifest.json"), encoding="utf-8") as f:
        manifest = json.load(f)["files"]

    items = sorted(
        (local_rel, remote_path)
        for local_rel, remote_path in manifest.items()
        if remote_path.startswith(("/Documents/Applications/", "/Documents/Data/"))
    )

    lockdown = await create_using_usbmux()
    async with await HouseArrestService.create(
        lockdown=lockdown, bundle_id=bundle_id, documents_only=False
    ) as svc:
        print("target container:", await svc.listdir("/"))
        count = 0
        total_bytes = 0
        for local_rel, remote_path in items:
            if remote_path.endswith("/"):
                await svc.makedirs(remote_path.rstrip("/"))
                continue
            parent = remote_path.rsplit("/", 1)[0]
            await svc.makedirs(parent)
            with open(os.path.join(src_dir, local_rel), "rb") as f:
                data = f.read()
            await svc.set_file_contents(remote_path, data)
            count += 1
            total_bytes += len(data)
            if count % 50 == 0:
                print(f"  {count} files, {total_bytes / 1048576:.0f} MB ...", flush=True)

        print(f"DONE: pushed {count} files, {total_bytes / 1048576:.1f} MB")
        print("Applications now:", await svc.listdir("/Documents/Applications"))
        print("Data now:", await svc.listdir("/Documents/Data/Application"))


if __name__ == "__main__":
    asyncio.run(main())
