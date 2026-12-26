"""Inventory source call sites and PNG dimensions. Use only as a review index, never as timing evidence."""
import csv
import json
from pathlib import Path
import re
import struct
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
SOURCES = ('main', 'client', 'api', 'roleRules', 'prelaunch', 'prelaunchLate')
PATTERNS = {
    'serverHooks': r'ServerTickEvents\.\w+\.register\s*\(',
    'clientHooks': r'(?:ClientTickEvents|WorldRenderEvents)\.\w+\.register\s*\(|HudRenderCallback\.EVENT\.register\s*\(',
    'entityQueries': r'\.(?:getAllEntities|getEntitiesOfClass|entitiesForRendering)\s*\(',
    'sendSites': r'ServerPlayNetworking\.send\s*\(|\.syncWith\s*\(',
    'filesSites': r'Files\.(?:read\w+|write\w*|list|walk|new\w+)\s*\(',
    'sortSites': r'\.sort(?:ed)?\s*\(',
    'playerLists': r'\.(?:getPlayers|players)\(\)',
}


def inspect(folder):
    counts = dict.fromkeys(PATTERNS, 0)
    files = images = pixels = 0
    for source in SOURCES:
        root = folder / 'src' / source
        for path in (root / 'java').rglob('*.java'):
            files += 1
            code = re.sub(r'(?s)/\*.*?\*/|//[^\n]*', '', path.read_text(encoding='utf-8', errors='replace'))
            for name, pattern in PATTERNS.items():
                counts[name] += len(re.findall(pattern, code))
        for path in (root / 'resources').rglob('*.png'):
            with path.open('rb') as stream:
                header = stream.read(24)
            if header[:8] == b'\x89PNG\r\n\x1a\n':
                width, height = struct.unpack('>II', header[16:24])
                images += 1
                pixels += width * height
    if not files:
        raise ValueError(f'Missing sources in {folder.name}')
    return [files, *counts.values(), images, round(pixels * 4 / 2**20, 2)]


def main():
    manifest = json.loads((ROOT / 'workspace.manifest.json').read_text(encoding='utf-8-sig'))
    output = csv.writer(sys.stdout, lineterminator='\n')
    output.writerow(['module', 'revision', 'javaFiles', *PATTERNS, 'pngCount', 'rgbaMiB'])
    for mod in manifest['mods']:
        if mod['status'] != 'active':
            continue
        folder = ROOT / mod['dir']
        revision = subprocess.check_output(['git', 'rev-parse', '--short', 'HEAD'], cwd=folder, text=True).strip()
        output.writerow([mod['id'], revision, *inspect(folder)])


if __name__ == '__main__':
    main()
