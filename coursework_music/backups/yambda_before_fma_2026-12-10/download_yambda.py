"""Download the complete small reaction tables from the official Yambda-50M release."""
from pathlib import Path
import hashlib
import json
import urllib.request

ROOT = Path(__file__).resolve().parent
DATA = ROOT / 'data'
DATA.mkdir(exist_ok=True)
REVISION = '4dcfdd370180347ac75f6ece07d76cac196e3da4'
BASE = f'https://huggingface.co/datasets/yandex/yambda/resolve/{REVISION}'
FILES = ['likes.parquet', 'dislikes.parquet', 'unlikes.parquet', 'undislikes.parquet']

def main():
    records = []
    for name in FILES:
        url = f'{BASE}/flat/50m/{name}'
        dest = DATA / name
        print(f'Downloading {name}', flush=True)
        urllib.request.urlretrieve(url, dest)
        records.append({'file': name, 'url': url, 'bytes': dest.stat().st_size,
                        'sha256': hashlib.sha256(dest.read_bytes()).hexdigest()})
    for source, target in [('README.md', 'SOURCE_CARD.txt'), ('LICENSE', 'LICENSE_YAMBDA.txt')]:
        urllib.request.urlretrieve(f'{BASE}/{source}', DATA / target)
    metadata = {'dataset': 'Yambda-50M', 'publisher': 'Yandex', 'revision': REVISION,
                'source': 'https://huggingface.co/datasets/yandex/yambda',
                'download_date': '2026-11-27', 'license': 'Apache-2.0',
                'scope': 'Complete four reaction tables; listening events and audio embeddings are not downloaded.',
                'files': records}
    (DATA / 'source.json').write_text(json.dumps(metadata, indent=2, ensure_ascii=False), encoding='utf-8')
    print('Download complete.', flush=True)

if __name__ == '__main__':
    main()
