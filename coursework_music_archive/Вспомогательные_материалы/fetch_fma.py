"""Read selected members of the official FMA ZIP with HTTP Range requests."""
from pathlib import Path
import io
import json
import hashlib
import urllib.request
import zipfile

ROOT = Path(__file__).resolve().parent
URL = 'https://os.unil.cloud.switch.ch/fma/fma_metadata.zip'


class RemoteZip(io.RawIOBase):
    def __init__(self):
        req = urllib.request.Request(URL, headers={'Range': 'bytes=-65536'})
        with urllib.request.urlopen(req, timeout=60) as response:
            assert response.status == 206
            self.size = int(response.headers['Content-Range'].split('/')[-1])
            self.tail = response.read()
            self.etag = response.headers.get('ETag')
        self.pos = 0
        self.transferred = len(self.tail)

    def seekable(self):
        return True

    def tell(self):
        return self.pos

    def seek(self, offset, whence=0):
        self.pos = offset if whence == 0 else (self.pos if whence == 1 else self.size) + offset
        return self.pos

    def read(self, size=-1):
        end = self.size if size < 0 else min(self.size, self.pos + size)
        if end <= self.pos:
            return b''
        if self.pos >= self.size - len(self.tail):
            result = self.tail[self.pos - (self.size - len(self.tail)):end - (self.size - len(self.tail))]
        else:
            req = urllib.request.Request(URL, headers={'Range': f'bytes={self.pos}-{end-1}',
                                                       'If-Match': self.etag})
            with urllib.request.urlopen(req, timeout=90) as response:
                assert response.status == 206
                assert response.headers['Content-Range'].startswith(f'bytes {self.pos}-{end-1}/')
                result = response.read()
            self.transferred += len(result)
        self.pos = end
        return result


def main():
    remote = RemoteZip()
    raw = ROOT / 'source_tables'
    raw.mkdir(exist_ok=True)
    records = []
    with zipfile.ZipFile(remote) as archive:
        print([(i.filename, i.file_size, i.compress_size) for i in archive.infolist()], flush=True)
        for name in ['tracks.csv', 'echonest.csv', 'genres.csv', 'README.txt', 'checksums']:
            member = 'fma_metadata/' + name
            content = archive.read(member)  # ZipFile verifies each member's CRC.
            (raw / name).write_bytes(content)
            records.append({'member': member, 'bytes': len(content),
                            'sha256': hashlib.sha256(content).hexdigest()})
            print('Saved', name, len(content), flush=True)
    (raw / 'download_manifest.json').write_text(json.dumps({
        'url': URL, 'etag': remote.etag, 'archive_bytes': remote.size,
        'transferred_bytes': remote.transferred, 'date': '2026-12-10',
        'files': records}, ensure_ascii=False, indent=2), encoding='utf-8')
    print('Transferred bytes:', remote.transferred, flush=True)


if __name__ == '__main__':
    main()
