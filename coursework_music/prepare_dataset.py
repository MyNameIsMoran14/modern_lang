"""Prepare a small, reproducible FMA/Echonest teaching dataset."""
from pathlib import Path
import argparse
import hashlib
import json
import tempfile
import pandas as pd
import numpy as np
from fetch_fma import main as fetch

GENRES = ['Rock', 'Electronic', 'Hip-Hop', 'Folk', 'Pop']
FEATURES = ['acousticness', 'danceability', 'energy', 'instrumentalness',
            'liveness', 'speechiness', 'tempo', 'valence']
ROOT = Path(__file__).resolve().parent


def prepare(source_dir):
    raw = Path(source_dir)
    for line in (raw / 'checksums').read_text().splitlines():
        expected, name = line.split()
        if name in ['tracks.csv', 'echonest.csv', 'genres.csv']:
            assert hashlib.sha1((raw / name).read_bytes()).hexdigest() == expected
    tracks = pd.read_csv(raw / 'tracks.csv', header=[0, 1], index_col=0, low_memory=False)
    echo = pd.read_csv(raw / 'echonest.csv', header=[0, 1, 2], index_col=0)
    audio = echo['echonest', 'audio_features'][FEATURES]
    metadata = pd.DataFrame({
        'track_title': tracks['track', 'title'], 'artist_name': tracks['artist', 'name'],
        'artist_id': tracks['artist', 'id'], 'genre': tracks['track', 'genre_top'],
        'original_split': tracks['set', 'split'], 'original_subset': tracks['set', 'subset']})
    joined = metadata.join(audio, how='inner')
    finite = np.isfinite(joined[FEATURES]).all(axis=1)
    valid = joined.loc[finite & joined.genre.notna() & joined.tempo.gt(0)].copy()
    assert valid.index.is_unique
    counts = valid.groupby('genre').size().rename('eligible_tracks').to_frame()
    pool = valid.loc[valid.genre.isin(GENRES)].sort_index()
    assert pool.groupby('genre').size().ge(200).all()
    selected = pd.concat([pool[pool.genre.eq(g)].sample(n=200, random_state=20)
                          for g in GENRES]).sort_index()
    selected.index.name = 'track_id'
    selected.artist_id = selected.artist_id.astype('int64')
    assert not selected.duplicated(FEATURES).any()
    assert selected[['track_title', 'artist_name']].notna().all().all()
    data = ROOT / 'data'
    data.mkdir(exist_ok=True)
    csv = data / 'fma_tracks_1000.csv'
    selected.to_csv(csv, encoding='utf-8-sig', float_format='%.10g')
    counts['selected_tracks'] = counts.index.to_series().map(selected.genre.value_counts()).fillna(0).astype(int)
    counts.to_csv(data / 'genre_selection.csv', encoding='utf-8-sig')
    manifest = {
        'dataset': 'FMA: custom stratified subset of tracks with Echonest audio features',
        'source': 'https://github.com/mdeff/fma', 'paper': 'https://arxiv.org/abs/1612.01840',
        'license_metadata': 'CC BY 4.0', 'prepared_date': '2026-12-10',
        'selection': '200 tracks per genre without replacement, pandas sample random_state=20, sorted track_id',
        'genres': GENRES, 'features': FEATURES, 'random_state': 20, 'per_genre': 200,
        'original_tracks': len(tracks), 'echonest_tracks': len(echo),
        'eligible_labeled_tracks': len(valid), 'eligible_selected_genres': len(pool),
        'selected_tracks': len(selected), 'selected_artists': int(selected.artist_id.nunique()),
        'sha256_csv': hashlib.sha256(csv.read_bytes()).hexdigest(),
        'source_files': json.loads((raw / 'download_manifest.json').read_text(encoding='utf-8')),
        'selected_track_ids': [int(i) for i in selected.index],
        'notes': ['Not the official FMA Small subset.', 'No audio files included.',
                  'Genre and identifiers are not clustering features.',
                  'Balanced teaching sample, not the genre distribution of all music.',
                  'Keep artist-disjoint holdout and fit preprocessing only on training data for future classification.']}
    (data / 'source.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding='utf-8')
    (data / 'SOURCE_README.txt').write_text((raw / 'README.txt').read_text(), encoding='utf-8')
    (data / 'ATTRIBUTION.txt').write_text(
        'FMA: A Dataset For Music Analysis\nMichaël Defferrard, Kirell Benzi, Pierre Vandergheynst, Xavier Bresson. ISMIR 2017.\n'
        'https://github.com/mdeff/fma\nhttps://arxiv.org/abs/1612.01840\n'
        'Metadata: CC BY 4.0 https://creativecommons.org/licenses/by/4.0/\n'
        'Changes: joined track metadata and Echonest features; selected 5 genres and 200 tracks per genre; '
        'reduced columns and rounded CSV feature representation to 10 significant digits.\n', encoding='utf-8')
    print('Selected', len(selected), 'tracks;', selected.artist_id.nunique(), 'artists;', csv.stat().st_size, 'bytes', flush=True)
    print(counts.to_string(), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--source-dir', type=Path)
    args = parser.parse_args()
    if args.source_dir:
        prepare(args.source_dir)
    else:
        # Source tables are large when unpacked; keep them temporary on reproduction.
        import fetch_fma
        with tempfile.TemporaryDirectory(prefix='fma_metadata_') as temporary:
            fetch_fma.ROOT = Path(temporary)
            fetch()
            prepare(Path(temporary) / 'source_tables')
