#!/usr/bin/env python3
"""Restore all archived scientific outputs to a new isolated directory.

This checks every chunk, ZIP and extracted file. Numerical data are unchanged.
Only each restored run_manifest.json's data location is rebased to the new
directory, with its original location and checksum recorded in the audit.
"""
from pathlib import Path, PurePosixPath
import argparse
import hashlib
import io
import json
import shutil
import zipfile


HERE = Path(__file__).resolve().parent


def digest(data):
    return hashlib.sha256(data).hexdigest()


def safe_relative(value):
    rel = PurePosixPath(value)
    if rel.is_absolute() or '..' in rel.parts or not rel.parts:
        raise ValueError(f'Unsafe archive path: {value}')
    return Path(*rel.parts)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--destination', required=True, type=Path,
                        help='New directory; existing paths are rejected.')
    parser.add_argument('--check-only', action='store_true',
                        help='Verify all archived bytes without making a directory.')
    args = parser.parse_args()
    dest = args.destination.expanduser().resolve()
    if dest.exists() or dest == HERE or HERE in dest.parents or dest in HERE.parents:
        parser.error('Choose a new destination separate from the source directory.')
    manifest = json.loads((HERE/'results_manifest.json').read_text())
    entries = {r['path']: r for r in manifest['files']}
    if len(entries) != len(manifest['files']):
        raise ValueError('Duplicate manifest paths')
    checked = set()
    for name, row in entries.items():
        if row['storage'] != 'native':
            continue
        raw = (HERE/safe_relative(name)).read_bytes()
        if len(raw) != row['bytes'] or digest(raw) != row['sha256']:
            raise ValueError(f'Native input checksum mismatch: {name}')
        checked.add(name)
    if not args.check_only:
        dest.mkdir(parents=True, exist_ok=False)
        # This public directory contains no editorial correspondence or source
        # PDFs. The archive bytes stay at the checkout, not in the restored tree.
        for source in sorted(HERE.rglob('*')):
            if not source.is_file() or 'result_archives' in source.relative_to(HERE).parts:
                continue
            if '__pycache__' in source.parts or source.suffix == '.pyc':
                continue
            target = dest/source.relative_to(HERE)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, target)
    for archive in manifest['archives']:
        chunks = []
        for part in archive['parts']:
            raw = (HERE/'result_archives'/safe_relative(part['file'])).read_bytes()
            if len(raw) != part['bytes'] or digest(raw) != part['sha256']:
                raise ValueError(f'Archive chunk checksum mismatch: {part["file"]}')
            chunks.append(raw)
        zipped = b''.join(chunks)
        if len(zipped) != archive['zip_bytes'] or digest(zipped) != archive['zip_sha256']:
            raise ValueError(f'Joined ZIP checksum mismatch: {archive["name"]}')
        with zipfile.ZipFile(io.BytesIO(zipped)) as z:
            if len(z.infolist()) != archive['n_files']:
                raise ValueError(f'Archive member-count mismatch: {archive["name"]}')
            for item in z.infolist():
                rel = safe_relative(item.filename)
                name = rel.as_posix()
                if name in checked or name not in entries or entries[name]['storage'] != archive['name']:
                    raise ValueError(f'Unexpected or duplicate archive member: {name}')
                raw = z.read(item)
                row = entries[name]
                if len(raw) != row['bytes'] or digest(raw) != row['sha256']:
                    raise ValueError(f'Extracted file checksum mismatch: {name}')
                checked.add(name)
                if not args.check_only:
                    target = dest/rel
                    if target.exists():
                        raise ValueError(f'Refusing to overwrite extracted target: {target}')
                    target.parent.mkdir(parents=True, exist_ok=True)
                    target.write_bytes(raw)
    if checked != set(entries):
        raise ValueError(f'Missing archive members: {sorted(set(entries)-checked)}')
    rebased = []
    if not args.check_only:
        for file in sorted((dest/'outputs').glob('*/run_manifest.json')):
            data = json.loads(file.read_text())
            original = data.get('data_file')
            if not original:
                continue
            # New scientific runs already hold one of these two data folders.
            parts = Path(original).parts
            suffix = Path(*parts[parts.index('scientific_revision')+1:]) if 'scientific_revision' in parts else Path(original)
            if suffix.is_absolute() or suffix.parts[0] not in {'data','mechanics'} or '..' in suffix.parts:
                raise ValueError(f'Cannot safely rebase data location: {original}')
            local = dest/suffix
            if not local.is_file() or digest(local.read_bytes()) != data['data_sha256']:
                raise ValueError(f'Rebased data checksum mismatch: {local}')
            old_hash = digest(file.read_bytes())
            data['data_file'] = str(local)
            if 'data' in data.get('arguments', {}):
                data['arguments']['data'] = str(local)
            file.write_text(json.dumps(data, indent=2)+'\n')
            rebased.append({'manifest':str(file.relative_to(dest)), 'archived_data_file':original,
                'restored_data_file':str(local), 'archived_sha256':old_hash,
                'restored_sha256':digest(file.read_bytes()), 'numerical_outputs_modified':False})
    result = {'verified_scientific_files':len(checked), 'all_file_checksums_match_archive':True,
        'archive_groups':len(manifest['archives']), 'check_only':args.check_only,
        'rebased_run_manifests':rebased, 'numerical_outputs_modified':False,
        'note':'This restores archived results; it does not refit models or close primary-source limitations.'}
    if not args.check_only:
        (dest/'RESTORE_AUDIT.json').write_text(json.dumps(result, indent=2)+'\n')
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
