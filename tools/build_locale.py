#!/usr/bin/env python3
"""Build the Persian localization pak for Days Gone from the translation memory.

usage: python3 tools/build_locale.py [--out DIR]

Inputs
  work/locres_en.json   english source table (key, hash, value) extracted from the game
  work/tm.json          translation memory: key -> Persian string
Outputs
  build/Everything.fa.locres
  build/zz_Persian_P.pak   (Persian table placed in the fa, ar and hr culture slots so it can
                            be tested in game without registering a new culture)
  build/report.json        coverage + QA details
"""
import json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from bendloc import LocTable
from uespak import Entry, write_pak

MOUNT = '../../../BendGame/Content/'
SLOTS = ['fa', 'ar', 'hr']
PH = re.compile(r'(\{[A-Za-z0-9_]+\}|\[[A-Za-z0-9_]+\]|<[a-z]+>)')

def main():
    out = 'build'
    for i, a in enumerate(sys.argv):
        if a == '--out':
            out = sys.argv[i + 1]
    os.makedirs(out, exist_ok=True)
    src = json.load(open('work/locres_en.json'))
    tm = json.load(open('work/tm.json'))
    table = LocTable()
    problems, untranslated = [], []
    for k, h, v in src:
        fa = tm.get(k)
        if fa is None or not fa.strip():
            untranslated.append(k)
            fa = v
        else:
            a = PH.findall(v or '')
            b = PH.findall(fa)
            if sorted(a) != sorted(b):
                problems.append(dict(key=k, en=v, fa=fa, tokens_en=a, tokens_fa=b))
        table.entries.append([k, h, fa])
    locres_path = os.path.join(out, 'Everything.fa.locres')
    table.write(locres_path)
    data = open(locres_path, 'rb').read()
    entries = [Entry('Localization/Everything/%s/Everything.locres' % s, data) for s in SLOTS]
    pak_path = os.path.join(out, 'zz_Persian_P.pak')
    write_pak(pak_path, MOUNT, entries)
    report = dict(
        total=len(src), translated=len(src) - len(untranslated),
        coverage_pct=round(100.0 * (len(src) - len(untranslated)) / len(src), 2),
        untranslated=len(untranslated), placeholder_problems=len(problems),
        locres_bytes=len(data), pak_bytes=os.path.getsize(pak_path), slots=SLOTS)
    json.dump(dict(report=report, problems=problems, sample_untranslated=untranslated[:50]),
              open(os.path.join(out, 'report.json'), 'w'), ensure_ascii=False, indent=1)
    print(json.dumps(report, ensure_ascii=False, indent=1))
    return 1 if problems else 0

if __name__ == '__main__':
    sys.exit(main())
