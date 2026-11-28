"""Re-prepare one language of a finished counts run under the code as it now stands, at the run's own B₀, and
write a new run record with that language's entries replaced (Brett, 2026-11-10: Vietnamese labels lowercased
and Vietnamese recomputed; DECISIONS.md 2026-11-10). Claude, 2026-11-10.

It refuses unless the frozen run record matches its own digest and the digest named, the code's
`pipeline.version()` equals the record's (so every other language's preparations stay valid), the corpus manifest
is the one the record names, and the language is one whose labels `linguistic_inputs.LOWERCASE_LABELS` changes.
It then runs the counts phase's own measure, prepare and check stages for that language alone, at the recorded
B₀, sizes, seed, floor and onset source, and refuses the result unless everything the counts determine is
unchanged:
- per run, the measured training total of every text variant;
- per run, the split record, duplicates, dropped stubs and training total;
- per preparation and check view, every run-record field but the manifest digest;
- in each manifest, every field but those that bind the rewritten files (artifacts, their sizes, the per-document
  file digests, the builder's digest, the jobs, the manifest's own digest), with the per-document files laid out
  alike, both manifests matching the digests their run records name, and in each job everything but its
  tokenisation's vocabulary digest, memory estimate, own digest and neural vocabulary size;
- in each syllable record, the documents, line counts, encoded totals, line statuses, syllables per line and word
  starts, with each label equal to `record_label` of the frozen label.
Only then is the new record written, with a `reruns` entry naming the frozen record.

Usage, from the checkout, with the corpora and resources in place as for the counts run:
  python -I -B src/stage7/rerun_language.py LANGUAGE FROZEN_RECORD FROZEN_SHA256 CORPUS_MANIFEST WORK \\
      FROZEN_ROOT OUT_RECORD
WORK is the run's work folder (paths in the record are relative to the checkout) and must hold no files of
LANGUAGE but those of this rerun, resumed (its marker `.rerun-LANGUAGE.json` names the frozen record and the
builder); FROZEN_ROOT holds the frozen run's files for LANGUAGE at their recorded paths, for the comparison.
"""
import sys as _freeze_sys
from pathlib import Path as _FreezePath
__freeze_module_code__ = _freeze_sys._getframe().f_code
__freeze_source__ = _FreezePath(__file__).read_bytes()
import copy, importlib.util, json, struct, sys, zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def _load(name, path):
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec); sys.modules[name] = module; spec.loader.exec_module(module)
    return module


CP = _load('rerun_counts_phase', ROOT / 'src/stage7/counts_phase.py')
L, P, C = CP.L, CP.P, CP.C
# Manifest fields that bind the rewritten syllable records and token files, so may differ; every other field
# must be equal.
MANIFEST_FREE = frozenset({'artifacts', 'artifact_bytes', 'builder_sha256', 'document_files', 'jobs', 'sha256'})
# Job fields that may differ: the job's own digest, its tokenisation (compared below without its vocabulary digest),
# its memory estimate and the neural vocabulary's size (inside `estimator`, compared below without it). The rung
# specifications and source hashes must be the frozen ones (Codex review, 2026-11-11).
JOB_FREE = frozenset({'job_sha256', 'tokenisation', 'peak_bytes', 'peak_source', 'peak_basis'})


def frozen_record(path, sha256):
    record = json.loads(Path(path).read_text())
    if CP.digest({k: v for k, v in record.items() if k != 'sha256'}) != record.get('sha256') or record['sha256'] != sha256:
        raise ValueError('The frozen run record differs from its own digest or from the digest named')
    return record


def record_arrays(path, sha256):
    """A syllable record's header and arrays, checked against its digest, without building per-line reports."""
    data = Path(path).read_bytes()
    if P.digest(data) != sha256:
        raise ValueError(f'Syllable record differs from its recorded digest: {path}')
    raw = zlib.decompress(data)
    (size,) = struct.unpack('<I', raw[:4]); header = json.loads(raw[4:4 + size])
    n_lines = sum(header['line_counts']); offset = 4 + size
    statuses = raw[offset:offset + n_lines]; offset += n_lines
    lengths = raw[offset:offset + 4 * n_lines]; offset += 4 * n_lines
    n = sum(struct.unpack(f'<{n_lines}I', lengths)) if n_lines else 0
    ids = raw[offset:offset + 4 * n]; offset += 4 * n
    initial = raw[offset:offset + n]
    if offset + n != len(raw):
        raise ValueError(f'Syllable record is truncated or has trailing bytes: {path}')
    return header, statuses, lengths, struct.unpack(f'<{n}I', ids) if n else (), initial


def compare_records(language, new, old):
    """The new record equals the frozen one with each label passed through `record_label`; returns the number of
    syllables whose label changed."""
    (h1, s1, l1, i1, w1), (h0, s0, l0, i0, w0) = new, old
    for key in ('documents', 'line_counts', 'encoded_syllables', 'schema'):
        if h1.get(key) != h0.get(key):
            raise ValueError(f'{language}: the record\'s {key} changed')
    if s1 != s0 or l1 != l0 or w1 != w0:
        raise ValueError(f'{language}: line statuses, syllables per line or word starts changed')
    index = {label: k for k, label in enumerate(h1['labels'])}
    mapped = [index.get(L.record_label(language, label)) for label in h0['labels']]
    if any(m is None for m in mapped):
        raise ValueError(f'{language}: a frozen label has no counterpart in the new record')
    changed = 0
    for new_id, old_id in zip(i1, i0, strict=True):
        if new_id != mapped[old_id]:
            raise ValueError(f'{language}: a syllable\'s label isn\'t the frozen label as records now hold it')
        changed += h1['labels'][new_id] != h0['labels'][old_id]
    return changed


def compare_manifests(language, new_path, new_sha256, old_path, old_sha256, root, frozen_root):
    """The new manifest against the frozen one, each first checked against the digest its run record names
    (Codex review, 2026-11-11); returns the number of syllables whose label changed."""
    new, old = (copy.deepcopy(L.read_preparation(p)) for p in (new_path, old_path))
    if new['sha256'] != new_sha256 or old['sha256'] != old_sha256:
        raise ValueError(f'{language}: {new_path} or its frozen counterpart is not the manifest its run record names')
    differ = sorted(k for k in set(new) | set(old) if new.get(k) != old.get(k) and k not in MANIFEST_FREE)
    if differ:
        raise ValueError(f'{language}: manifest {new_path} differs from the frozen one in {differ}')
    if _shape(new['document_files']) != _shape(old['document_files']):
        raise ValueError(f'{language}: manifest {new_path} has per-document files laid out differently')
    if len(new['jobs']) != len(old['jobs']):
        raise ValueError(f'{language}: manifest {new_path} has a different number of jobs')
    for a, b in zip(new['jobs'], old['jobs']):
        fields = sorted(k for k in set(a) | set(b) if a.get(k) != b.get(k) and k not in JOB_FREE)
        ta = {k: v for k, v in a.get('tokenisation', {}).items() if k != 'vocabulary_sha256'}
        tb = {k: v for k, v in b.get('tokenisation', {}).items() if k != 'vocabulary_sha256'}
        # The neural vocabulary's size is what preparation derives from the new records after pooling, so it may
        # differ either way (merged labels shrink it; a merged pair that is no longer a hapax can grow it: Codex
        # review, 2026-11-11). Every other estimator setting must be the frozen one.
        ea = {k: v for k, v in a.get('estimator', {}).items() if k != 'vocab'}
        eb = {k: v for k, v in b.get('estimator', {}).items() if k != 'vocab'}
        fields = [f for f in fields if f != 'estimator'] + (['estimator'] if ea != eb else [])
        if fields or ta != tb:
            raise ValueError(f'{language}: a job in {new_path} differs from the frozen one in {fields or "tokenisation"}')
        if a.get('estimator', {}).get('name') == 'neural':
            # The declared vocabulary size is the length of the job's own vocabulary file (second Codex review).
            files = [p for p, d in new['artifacts'].items() if d == a['tokenisation']['vocabulary_sha256']
                     and Path(p).name == 'vocabulary.json']
            local = [Path(root) / p if not Path(p).is_absolute() else Path(p) for p in files]
            sizes = {len(json.loads(p.read_text())['vocabulary']) for p in local if P.digest(p.read_bytes()) == a['tokenisation']['vocabulary_sha256']}
            if sizes != {a['estimator'].get('vocab')}:
                raise ValueError(f'{language}: a neural job in {new_path} declares a vocabulary size its vocabulary file lacks')
    changed = 0
    for key, path in new['syllable_records'].items():
        if old['syllable_records'].get(key) != path:
            raise ValueError(f'{language}: manifest {new_path} names another syllable record for {key}')
        changed += compare_records(language, record_arrays(Path(root) / path if not Path(path).is_absolute() else path,
                                                           new['artifacts'][path]),
                                   record_arrays(_frozen_path(path, root, frozen_root), old['artifacts'][path]))
    return changed


def _shape(value):
    """A nested table with each leaf row of file digests replaced by a placeholder: which files exist, not their bytes."""
    if isinstance(value, dict):
        return {k: _shape(v) for k, v in value.items()}
    if isinstance(value, list) and value and all(isinstance(x, list) and len(x) == 2 and isinstance(x[0], str) for x in value):
        return len(value)
    if isinstance(value, list):
        return [_shape(x) for x in value]
    return 'leaf'


def _frozen_path(path, root, frozen_root):
    p = Path(path)
    rel = p.relative_to(Path(root).resolve()) if p.is_absolute() else p
    return Path(frozen_root) / rel


def compare_entries(language, run_name, new, old):
    for key in ('split', 'duplicates', 'dropped_stubs', 'training_total'):
        if new.get(key) != old.get(key):
            raise ValueError(f'{language} {run_name}: {key} changed')
    if len(new['preparations']) != len(old['preparations']):
        raise ValueError(f'{language} {run_name}: a different number of preparations')
    for a, b in zip(new['preparations'], old['preparations']):
        fields = sorted(k for k in set(a) | set(b) if a.get(k) != b.get(k) and k != 'inputs_sha256')
        if fields:
            raise ValueError(f'{language} {run_name} {b.get("budget")}: {fields} changed')


def compare_checks(language, new, old):
    if len(new['checks']) != len(old['checks']):
        raise ValueError(f'{language}: a different number of check views')
    for a, b in zip(new['checks'], old['checks']):
        fields = sorted(k for k in set(a) | set(b) if a.get(k) != b.get(k) and k != 'inputs_sha256')
        if fields:
            raise ValueError(f'{language} check {b["view"].get("id")}: {fields} changed')


def clear_language(entropy_work, language):
    """Before an entropy run on the new record reuses an earlier run's work folder: remove every cached score of
    `language` (so each of its jobs is fitted afresh, as the plan states, even where lowercasing left a job's inputs
    unchanged: Codex review, 2026-11-11), its NS-closest preparations and their cache-check marker. Every other
    language's cache is kept. Returns the paths removed, for the log."""
    import shutil
    work = Path(entropy_work).resolve(); removed = []
    # Every score cache under the three phases: the aggregate `<phase>/cache`, the workers' `<phase>/jobs/*/cache`
    # and the check arms' `checks/*/cache`, whose files are hard links to one another, so every name is unlinked
    # (second Codex review, 2026-11-11).
    for stage in ('kenlm', 'neural', 'checks'):
        caches = sorted(p for p in (work / stage).rglob('cache') if p.is_dir()) if (work / stage).exists() else []
        for cache in caches:
            for path in sorted(cache.glob('*.json')):
                identity = json.loads(path.read_text()).get('identity', {})
                found = identity.get('tokenisation', {}).get('declaration', {}).get('language')
                if not isinstance(found, str):
                    raise ValueError(f'A cached score names no language: {path}')
                if found == language:
                    path.unlink(); removed.append(path)
    marker = work / 'ns-closest' / 'cache-checked' / f'{language}.json'
    if marker.exists():
        marker.unlink(); removed.append(marker)
    base = work / 'ns-closest'
    if base.exists():
        for folder in sorted(p for p in base.rglob('*-ns-closest') if p.is_dir()):
            if language in folder.relative_to(base).parts:
                shutil.rmtree(folder); removed.append(folder)
    return removed


def rerun(language, frozen_path, frozen_sha256, manifest_path, work, frozen_root, out_record, *, root=ROOT,
          backends=None):
    root = Path(root).resolve(); work = Path(work).resolve(); frozen_root = Path(frozen_root).resolve()
    if language not in L.LOWERCASE_LABELS:
        raise ValueError(f'{language}: this code changes no label of it, so there is nothing to re-prepare')
    frozen = frozen_record(frozen_path, frozen_sha256)
    if frozen.get('versions') != P.version():
        raise ValueError('pipeline.version() differs from the frozen record\'s: every preparation would be refused')
    if C.sha256_file(manifest_path) != frozen['corpus_manifest_sha256']:
        raise ValueError('The corpus manifest is not the one the frozen record names')
    if not work.is_relative_to(root):
        raise ValueError('The work folder must be inside the checkout')
    # A rerun writes a marker when it starts, so that a chunk resumed after a cut continues its own preparations
    # (the counts phase reuses a finished one only under the same builder); files of the language from any other
    # origin, such as the frozen run's, are refused.
    builder = P.digest(Path(L.__file__).read_bytes())
    marker = work / f'.rerun-{language}.json'
    started = P.canonical(dict(language=language, frozen_run_record_sha256=frozen['sha256'], builder_sha256=builder))
    leftovers = [p for run in ('main', 'wikipedia', 'checks') for p in [work / run / language] if p.exists()]
    if leftovers and not (marker.exists() and marker.read_text().strip() == started):
        raise ValueError(f'The work folder already holds {language} files: {leftovers}')
    work.mkdir(parents=True, exist_ok=True)
    if not marker.exists():
        P.atomic(marker, (started + '\n').encode())
    elif marker.read_text().strip() != started:
        raise ValueError(f'The work folder holds another rerun of {language}: {marker}')
    manifest = C.read_manifest(manifest_path, root)
    chosen = CP.stage_scan_workers()
    n = 1 if backends else CP.workers()
    backends = dict(backends or {})
    new = copy.deepcopy(frozen)
    changed = 0
    for run_name in ('main', 'wikipedia'):
        rows = [e for e in manifest['entries'] if e['run'] == run_name and e['language'] == language]
        if not rows:
            continue
        common = dict(root=root, work=work, backends=backends, sizes=frozen['sizes'], seed=frozen['seed'])
        # Measured first, as the counts run did: a text variant's preparation reads the first-listed variant's
        # saved counts, which a parallel preparation could otherwise reach before they exist (Codex review,
        # 2026-11-11). The totals must be the frozen run's; B₀ stays the frozen run's, set over every language.
        with CP._scan_workers_for(chosen, 'measure', run_name):
            measured = CP._by_language('measure', run_name, {language: rows}, n, **common)[language]
        totals = {language + ' ' + P.canonical(v['settings']): v['total'] for v in measured['variants']}
        recorded = {k: v for k, v in frozen['runs'][run_name]['totals'].items() if k.split(' ', 1)[0] == language}
        if totals != recorded:
            raise ValueError(f'{language} {run_name}: measured training totals differ from the frozen run\'s')
        options = dict(common, b0=frozen['runs'][run_name]['B0'], floor=frozen['floor'],
                       onset_source=frozen['onset_source'], simulated=frozen['simulated'], neural_settings=None)
        with CP._scan_workers_for(chosen, 'prepare', run_name):
            entry = CP._by_language('prepare', run_name, {language: rows}, n, **options)[language]
        compare_entries(language, run_name, entry, frozen['runs'][run_name]['languages'][language])
        for a, b in zip(entry['preparations'], frozen['runs'][run_name]['languages'][language]['preparations']):
            changed += compare_manifests(language, root / a['inputs'], a['inputs_sha256'], frozen_root / b['inputs'],
                                         b['inputs_sha256'], root, frozen_root)
        new['runs'][run_name]['languages'][language] = entry
    main_rows = [e for e in manifest['entries'] if e['run'] == 'main' and e['language'] == language]
    if language in frozen.get('checks', {}):
        with CP._scan_workers_for(chosen, 'check', 'checks'):
            checks = CP._by_language('check', 'checks', {language: main_rows}, n, root=root, work=work,
                                     backends=backends, simulated=frozen['simulated'])[language]
        compare_checks(language, checks, frozen['checks'][language])
        for a, b in zip(checks['checks'], frozen['checks'][language]['checks']):
            changed += compare_manifests(language, root / a['inputs'], a['inputs_sha256'], frozen_root / b['inputs'],
                                         b['inputs_sha256'], root, frozen_root)
        new['checks'][language] = checks
    new.pop('sha256', None)
    new['reruns'] = list(frozen.get('reruns', [])) + [dict(
        language=language, frozen_run_record_sha256=frozen['sha256'],
        reason='labels lowercased (linguistic_inputs.LOWERCASE_LABELS); counts, splits, budgets and masks unchanged',
        builder_sha256=builder, labels_changed=changed)]
    new['sha256'] = CP.digest(new)
    P.atomic(Path(out_record), (P.canonical(new) + '\n').encode())
    return new


if __name__ == '__main__':
    if len(sys.argv) != 8:
        raise SystemExit(__doc__.split('Usage')[1])
    record = rerun(*sys.argv[1:8])
    rerun_entry = record['reruns'][-1]
    print(f"{rerun_entry['language']}: new run record {record['sha256']}, {rerun_entry['labels_changed']} labels changed",
          flush=True)
