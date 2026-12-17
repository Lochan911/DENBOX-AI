"""MODEL-06A. Removing and discarding models, on made-up registries and tiny dummy files in a temporary folder.
Usage: python3 -IB test_remove.py [path to models.py]. No network, no real model store."""
import importlib.util, json, os, pathlib, sys, tempfile

PROJECT = pathlib.Path(__file__).resolve().parents[3]
results = []


def load(base, src):
    os.chdir(tempfile.mkdtemp(prefix='profile-', dir=str(base)))
    spec = importlib.util.spec_from_file_location('models_under_test', str(src))
    M = importlib.util.module_from_spec(spec); spec.loader.exec_module(M)
    M._opener = None                                   # any request would fail at once
    assert M.ROOT.resolve().is_relative_to(pathlib.Path(base).resolve())
    M.ROOT.mkdir(parents=True, exist_ok=True)
    return M


def folder(p, name='model.safetensors'):
    p.mkdir(parents=True, exist_ok=True); (p / name).write_bytes(b'x' * 64); (p / 'config.json').write_text('{}'); return p


def entry(M, key, state='READY', **more):
    path = M.ROOT / key
    M.update(key, **dict(dict(repo='org/m', commit='a' * 40, path=str(path), runtime='bundled', kind='text', state=state), **more))
    return path


def refused(M, fn, *a):
    try: fn(*a)
    except M.HubError: return True
    return False


def main(base, src):
    def case(name, fn):
        M = load(base, src)
        try: fn(M); results.append(('PASS', name))
        except Exception as e: results.append(('FAIL', '%s  [%s: %s]' % (name, type(e).__name__, str(e)[:160])))

    K, K2 = 'org__m@aaaaaaaaaaaa', 'org__n@bbbbbbbbbbbb'

    def p1(M):
        a, b = folder(entry(M, K)), folder(entry(M, K2)); M.set_active(K)
        assert M.remove(K) is True and not a.exists() and b.exists() and K not in M.registry() and K2 in M.registry() and M.active() is None
        assert M.remove(K2) is False and not b.exists()
        assert refused(M, M.remove, 'nope') and refused(M, M.remove, 'local:x/y')
    case('P1 an installed model is deleted, another is untouched, the model in use is reported, unknown and owner keys are refused', p1)

    def p2(M):
        own = folder(pathlib.Path('elsewhere/mine').resolve())
        M.update('import:abc', repo='local/mine', path=str(own), state='READY', imported=True, runtime='bundled', kind='text')
        M.remove('import:abc'); assert (own / 'model.safetensors').exists() and 'import:abc' not in M.registry()
        entry(M, K, 'PAUSED'); folder(M.STAGING / K)
        M.discard(K); assert K not in M.registry() and not (M.STAGING / K).exists()
        folder(entry(M, K2)); assert refused(M, M.discard, K2) and (M.ROOT / K2).exists()
    case('P2 an imported folder is only forgotten; a paused download is discarded with its partial files; an installed model is not discarded', p2)

    def d1(M):
        # a registry that was edited or damaged: the key or the path points at the models folder itself
        keep = folder(entry(M, K)); folder(M.STAGING / K2)
        for key, path in [('..', M.ROOT / 'x'), ('.', M.ROOT / 'x'), ('x', M.STAGING), ('y', M.ROOT / 'registry.json'), ('a/../../' + K, M.ROOT / 'x'), ('z', M.ROOT / K)]:
            M.update(key, repo='org/x', path=str(path), state='READY')
            assert refused(M, M.remove, key), 'removed with key %r path %s' % (key, path.name)
            assert keep.exists() and (M.STAGING / K2).exists() and M.REGISTRY.exists(), 'key %r path %s deleted other files' % (key, path.name)
    case('D1 an entry whose key or path does not name its own folder deletes nothing', d1)

    def d2(M):
        # the same folder registered twice: downloaded, then also chosen with "use a folder on this Mac"
        a = folder(entry(M, K))
        M.update('import:abc', repo='local/m', path=str(a), state='READY', imported=True, runtime='bundled', kind='text')
        M.set_active('import:abc')
        was = M.remove(K)
        assert not a.exists() and was is True, 'the model in use was deleted without saying so'
        assert 'import:abc' not in M.registry(), 'an entry for the deleted folder was left behind'
    case('D2 deleting a model that is also registered as an imported folder reports the model in use and leaves no dead entry', d2)

    def d3(M):
        # what a download leaves when it fails before it starts (no exact revision, not enough disk space)
        M.update(K, state='FAILED', error='Not enough free disk space')
        M.discard(K); assert K not in M.registry()
        M.update(K2, state='FAILED', error='x', path=None); M.discard(K2); assert K2 not in M.registry()
    case('D3 a download that failed before it started can be dismissed', d3)

    def d4(M):
        a = folder(entry(M, K)); M.set_active(K)
        os.chmod(a, 0o500)                                # the folder cannot be emptied
        try:
            ok = refused(M, M.remove, K)
            assert ok and K in M.registry() and a.exists(), 'the entry was dropped while the files stayed'
            assert (M.active() or {}).get('key') == K, 'the model in use was unset though nothing was deleted'
        finally: os.chmod(a, 0o700)
        assert M.remove(K) is True and not a.exists()
    case('D4 when the files cannot be deleted the model stays listed and in use, and removal works once they can', d4)

    def d5(M):
        entry(M, K, 'DOWNLOADING'); part = folder(M.STAGING / K)
        entry(M, K2, 'VERIFYING'); folder(M.STAGING / K2)
        assert refused(M, M.remove, K) and refused(M, M.remove, K2) and part.exists() and K in M.registry()
    case('D5 a model that is being downloaded or checked is not removed under the download', d5)

    def d6(M):
        for bad in (None, 5, [], 'x'):
            M._save({K: bad}); assert refused(M, M.remove, K) and refused(M, M.discard, K)
        M._save({K: dict(state='READY', path=7)}); assert refused(M, M.remove, K)
        M._save({K: dict(state='PAUSED', path=7)}); M.discard(K)
        folder(M.STAGING / K); (M.STAGING / 'gone').symlink_to(M.STAGING / 'nowhere'); os.symlink(str(M.STAGING / 'nowhere'), str(M.STAGING / K / 'dangling'))
        assert M.cleanup_partials() >= 64 and not (M.STAGING / K).exists()
    case('D6 damaged registry rows and dangling links give a plain refusal, not a crash', d6)

    for r in results: print('%s  %s' % r)
    bad = sum(r[0] == 'FAIL' for r in results)
    print('\nremove: %d passed, %d failed, %d total' % (len(results) - bad, bad, len(results)))
    return 1 if bad else 0


if __name__ == '__main__':
    with tempfile.TemporaryDirectory(prefix='model06a-') as base:
        sys.exit(main(base, pathlib.Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else PROJECT / 'models.py'))
