"""Create a header-only CSV for actual human-written held-out commands."""
import argparse
import csv
from common import ROOT


def make_template(path):
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        raise ValueError('Template already exists; refusing to overwrite human work')
    with path.open('w', encoding='utf-8', newline='') as stream:
        csv.writer(stream).writerow(['command', 'intent', 'slots'])
    return path


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output', type=__import__('pathlib').Path,
                   default=ROOT / 'data/raw/natural_test/commands.csv')
    args = p.parse_args()
    try:
        print(make_template(args.output))
        print('No commands generated. Fill about 100 human-written rows, including about 15 OUT_OF_SCOPE.')
        print('slots: JSON array of type/start/end/text; offsets are Unicode [start,end). OUT_OF_SCOPE uses [].')
        print('Import: python scripts/import_natural_test.py --input YOUR_CSV --reviewer YOUR_ACTUAL_NAME')
    except ValueError as exc:
        p.exit(1, str(exc) + '\n')


if __name__ == '__main__':
    main()
