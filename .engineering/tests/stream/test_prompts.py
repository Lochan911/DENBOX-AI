"""Prompt history regression tests using temporary synthetic profiles."""
import os, pathlib, runpy, sqlite3, sys, tempfile, time

HERE = pathlib.Path(__file__).resolve().parent
PROJECT = HERE.parents[2]
results = []

UNICODE = [('Café ☕ résumé', 'Réponds en français.\nSois bref.'), ('👩‍👩‍👧‍👦 family 🏳️‍🌈', 'Astral 𝒳 𐍈, combining é, zero-width a​b, flag 🇯🇵 👍🏽'),
           ('שלום عالم', 'من اليمين إلى اليسار ‮abc‬ עברית'), ('日本語 한국어 ไทย', '中文\tتبويب\r\nline two'),
           ('Quotes "and" \\ %_', "He said \"hi\" \\ {\"json\": [1]} </script> '; drop table prompts;--")]


def main(base):
    store_py = PROJECT / 'store.py'
    Store = runpy.run_path(str(store_py))['Store']
    def case(name, fn):
        os.chdir(tempfile.mkdtemp(prefix='profile-', dir=str(base)))
        os.mkdir('artifacts')
        try:
            fn()
            results.append(('PASS', name, ''))
        except AssertionError as e:
            results.append(('FAIL', name, str(e) or 'assertion failed'))
        except Exception as e:
            results.append(('FAIL', name, '%s: %s' % (type(e).__name__, str(e)[:200])))

    # ---- helpers ------------------------------------------------------------------------------------------------
    def save(s, title, text, id=0):
        reply = s.manage(dict(action='promptSave', id=id, title=title, text=text))
        assert sorted(reply) == ['prompts'], 'saving a prompt answered with %r' % sorted(reply)
        return reply['prompts']

    def add(s, title, text):
        before = {p[0] for p in s.prompts()}
        new = [p[0] for p in save(s, title, text) if p[0] not in before]
        assert len(new) == 1, 'saving a new prompt added %d' % len(new)
        return new[0]

    def history(s, id):
        """Earlier revisions of a prompt, newest first, as (name, text)."""
        reply = s.manage(dict(action='promptHistory', id=id)) or {}
        assert 'promptHistory' in reply, 'there is no prompt history'
        assert sorted(reply) == ['promptHistory'] and reply['promptHistory']['id'] == id
        rows = reply['promptHistory']['revisions']
        assert all(len(r) == 4 and type(r[0]) is int and type(r[3]) is float for r in rows) and [r[0] for r in rows] == sorted((r[0] for r in rows), reverse=True)
        return [(r[1], r[2]) for r in rows]

    def revisions(s, id):
        return [r[0] for r in s.manage(dict(action='promptHistory', id=id))['promptHistory']['revisions']]

    def restore(s, id, revision):
        reply = s.manage(dict(action='promptRestore', id=id, revision=revision))
        assert sorted(reply) == ['promptHistory', 'prompts'] and reply['prompts'] == s.prompts()
        return reply

    def now(s, id):
        return [(p[1], p[2]) for p in s.prompts() if p[0] == id]

    def on_disk():
        raw = sqlite3.connect('history.db')                           # a second reader sees only what was committed
        try:
            return raw.execute('select count(*) from prompt_history').fetchone()[0]
        finally:
            raw.close()

    def reopen(s, cls=None):
        s.db.close()
        return (cls or Store)()

    # ---- new behaviour ------------------------------------------------------------------------------------------
    def edits_are_kept():
        s = Store()
        i = add(s, 'Letter', 'Write a letter')
        assert history(s, i) == []
        start = time.time()
        save(s, 'Letter', 'Write a formal letter', i)
        save(s, 'Formal letter', 'Write a formal letter in French', i)
        assert history(s, i) == [('Letter', 'Write a formal letter'), ('Letter', 'Write a letter')], history(s, i)
        assert s.prompts() == [[i, 'Formal letter', 'Write a formal letter in French']], 'the prompt, its number or the list shape changed'
        stamps = [r[3] for r in s.manage(dict(action='promptHistory', id=i))['promptHistory']['revisions']]
        assert all(start - 1 <= t <= time.time() + 1 for t in stamps)
        s.db.close()

    def restore_loses_nothing():
        s = Store()
        i, other = add(s, 'Plan', 'version one'), add(s, 'Other', 'other text')
        save(s, 'Plan', 'version two', i)
        save(s, 'Plan B', 'version three, the latest', i)
        save(s, 'Other', 'other text, edited', other)
        first = revisions(s, i)[-1]
        reply = restore(s, i, first)
        assert now(s, i) == [('Plan', 'version one')], now(s, i)
        assert history(s, i)[0] == ('Plan B', 'version three, the latest'), 'the latest revision was lost by the restore: %r' % history(s, i)
        assert sorted(history(s, i)) == sorted([('Plan B', 'version three, the latest'), ('Plan', 'version two'), ('Plan', 'version one')])
        assert reply['promptHistory'] == s.manage(dict(action='promptHistory', id=i))['promptHistory'] and reply['promptHistory']['id'] == i
        restore(s, i, revisions(s, i)[0])                             # and back again
        assert now(s, i) == [('Plan B', 'version three, the latest')]
        assert [p[0] for p in s.prompts()] == [other, i] and now(s, other) == [('Other', 'other text, edited')] and history(s, other) == [('Other', 'other text')]
        before = (s.prompts(), history(s, i), history(s, other))
        for bad in (dict(id=i, revision=987654), dict(id=i, revision=revisions(s, other)[0]), dict(id=987654, revision=first), dict(id=i), dict(id=i, revision=0), dict(id=i, revision=None)):
            s.manage(dict(bad, action='promptRestore'))
            assert (s.prompts(), history(s, i), history(s, other)) == before, 'a restore of %r changed something' % bad
        s.db.close()

    def nothing_recorded_for_nothing():
        s = Store()
        i = add(s, 'Letter', 'Write a letter')
        save(s, 'Letter', 'Write a letter', i)                        # saved again without a change
        save(s, '  Letter  ', '  Write a letter\n', i)                # the same after trimming
        save(s, '', 'no name', i); save(s, 'no text', '   ', i)       # refused
        save(s, 'Ghost', 'for a prompt that is not there', 987654)
        assert history(s, i) == [] and history(s, 987654) == [] and s.prompts() == [[i, 'Letter', 'Write a letter']], (history(s, i), s.prompts())
        save(s, 'Letter', 'Changed', i)
        restore(s, i, revisions(s, i)[0]); restore(s, i, revisions(s, i)[0])
        assert now(s, i) == [('Letter', 'Changed')] and len(history(s, i)) == 3        # there and back: each step is kept
        restore(s, i, [r for r in s.manage(dict(action='promptHistory', id=i))['promptHistory']['revisions'] if r[2] == 'Changed'][0][0])
        assert len(history(s, i)) == 3 and now(s, i) == [('Letter', 'Changed')], 'restoring the text a prompt already has added a revision'
        s.db.close()

    def deletion():
        s = Store()
        a, b, c = add(s, 'A', 'a1'), add(s, 'B', 'b1'), add(s, 'C', 'c1')
        for i, t in ((a, 'a2'), (b, 'b2'), (c, 'c2'), (c, 'c3 with a secret')):
            save(s, s.prompts()[[p[0] for p in s.prompts()].index(i)][1], t, i)
        gone = revisions(s, c)[0]
        assert sorted(s.manage(dict(action='promptDelete', id=c))) == ['prompts']
        assert history(s, c) == [] and history(s, a) == [('A', 'a1')] and history(s, b) == [('B', 'b1')]
        assert 'secret' not in repr(s.db.execute('select * from prompt_history').fetchall()), 'a deleted prompt\'s history is still stored'
        restore(s, c, gone)
        assert [p[0] for p in s.prompts()] == [a, b], 'a deleted prompt came back'
        again = add(s, 'New', 'new text')                             # SQLite gives it the number the deleted prompt had
        assert again == c and history(s, again) == [], 'a new prompt inherited %r' % history(s, again)
        save(s, 'New', 'new text 2', again)
        assert history(s, again) == [('New', 'new text')] and revisions(s, again)[0] > gone, 'a revision number was used twice'
        s.manage(dict(action='promptDelete', id=987654))
        assert [p[0] for p in s.prompts()] == [a, b, again]
        # history rows left behind by an older version that deleted the prompt without knowing about them
        s.db.execute("insert into prompt_history(prompt,title,text,saved) values(555,'Orphan','left behind',1.0)")
        s.db.commit()
        s = reopen(s)
        assert s.db.execute('select count(*) from prompt_history where prompt=555').fetchone()[0] == 0, 'history without a prompt survived a restart'
        s.db.execute("insert into prompt_history(prompt,title,text,saved) values(?,'Orphan','left behind',1.0)", (again + 1,))
        s.db.commit()
        assert add(s, 'Next', 'next') == again + 1 and history(s, again + 1) == []
        assert history(s, a) == [('A', 'a1')] and history(s, again) == [('New', 'new text')]
        s.db.close()

    def migration():
        old = sqlite3.connect('history.db')
        old.execute('create table prompts(id integer primary key,title text,text text)')
        listed = [[1, 'Letter', 'Write it'], [3, 'Résumé ☕', 'Unicode 👍🏽']]
        ids = [1, 2, 3]
        old.executemany('insert into prompts values(?,?,?)', listed)
        old.commit()
        old.close()
        s = Store()                                                   # opened by the store under test
        assert s.prompts() == listed and s.packet()['saved'] == listed, 'prompts changed on upgrade'
        assert [history(s, p[0]) for p in listed] == [[], []]
        save(s, 'Letter', 'Write it well', ids[0])
        assert history(s, ids[0]) == [('Letter', 'Write it')]
        s = reopen(s)
        assert history(s, ids[0]) == [('Letter', 'Write it')] and s.prompts()[0] == [ids[0], 'Letter', 'Write it well']
        s.db.close()
        old = sqlite3.connect('history.db')
        old.execute("update prompts set text='Edited by the old version' where id=1")
        old.execute('delete from prompts where id=3')
        old.commit()
        old.close()
        s = Store()
        assert s.prompts() == [[ids[0], 'Letter', 'Edited by the old version']] and history(s, ids[0]) == [('Letter', 'Write it')] and history(s, ids[2]) == []
        s.db.close()

    def unicode_text():
        s = Store()
        ids = [add(s, t, x) for t, x in UNICODE]
        for i, (t, x) in zip(ids, UNICODE):
            save(s, t + ' ✎', x + ' — düzenlendi', i)
        for i, (t, x) in zip(ids, UNICODE):
            assert history(s, i) == [(t, x)], 'history of %r: %r' % (t, history(s, i))
            restore(s, i, revisions(s, i)[0])
            assert now(s, i) == [(t, x)] and history(s, i) == [(t + ' ✎', x + ' — düzenlendi'), (t, x)]
        s = reopen(s)
        assert sorted((p[1], p[2]) for p in s.prompts()) == sorted(UNICODE) and s.db.execute('select count(*) from prompts').fetchone()[0] == len(UNICODE)
        long = add(s, 'é' * 100, '👍' * 9000)
        save(s, 'x', 'y', long)
        assert [(len(t), len(x)) for t, x in history(s, long)] == [(60, 8000)]
        s.db.close()

    def duplicate_names():
        s = Store()
        a, b, c = add(s, 'Summary', 'first'), add(s, 'Summary', 'second'), add(s, 'summary', 'third')
        save(s, 'Summary', 'first, edited', a); save(s, 'Summary', 'second, edited', b); save(s, 'Summary', 'first, edited twice', a)
        assert history(s, a) == [('Summary', 'first, edited'), ('Summary', 'first')] and history(s, b) == [('Summary', 'second')] and history(s, c) == []
        assert s.prompts() == [[a, 'Summary', 'first, edited twice'], [b, 'Summary', 'second, edited'], [c, 'summary', 'third']]
        restore(s, b, revisions(s, b)[0])
        assert s.prompts() == [[a, 'Summary', 'first, edited twice'], [b, 'Summary', 'second'], [c, 'summary', 'third']]
        save(s, 'Summary', 'second', a)                               # two prompts may end up identical; they stay two
        assert len(s.prompts()) == 3 and now(s, a) == now(s, b) and len(history(s, a)) == 3 and history(s, b) == [('Summary', 'second, edited'), ('Summary', 'second')]
        s.manage(dict(action='promptDelete', id=a))
        assert history(s, b) == [('Summary', 'second, edited'), ('Summary', 'second')] and [p[0] for p in s.prompts()] == [b, c]
        s.db.close()

    def restart_and_bound():
        s = Store()
        i, other = add(s, 'Counter', 'text 0'), add(s, 'Other', 'o0')
        save(s, 'Other', 'o1', other)
        for n in range(1, 61):
            save(s, 'Counter', 'text %d' % n, i)
        assert on_disk() == 51, 'a second reader of the file sees %d earlier revisions straight after saving, not 51' % on_disk()
        kept = history(s, i)
        assert len(kept) == 50 and kept[0] == ('Counter', 'text 59') and kept[-1] == ('Counter', 'text 10'), (len(kept), kept[:1], kept[-1:])
        assert history(s, other) == [('Other', 'o0')] and now(s, i) == [('Counter', 'text 60')]
        top = revisions(s, i)[0]
        s = reopen(s)
        assert history(s, i) == kept and revisions(s, i)[0] == top and s.prompts() == [[i, 'Counter', 'text 60'], [other, 'Other', 'o1']]
        restore(s, i, revisions(s, i)[-1])                            # restoring the oldest kept revision
        assert now(s, i) == [('Counter', 'text 10')] and history(s, i)[0] == ('Counter', 'text 60') and len(history(s, i)) == 50
        s = reopen(s)
        assert now(s, i) == [('Counter', 'text 10')] and history(s, i)[0] == ('Counter', 'text 60') and revisions(s, i)[0] == top + 1
        for n in range(2, 7):                                         # the limit is per prompt: edits to another prompt do not push these out
            save(s, 'Other', 'o%d' % n, other)
        save(s, 'Counter', 'one more', i)
        assert len(history(s, i)) == 50 and len(history(s, other)) == 6 and history(s, i)[0] == ('Counter', 'text 10'), (len(history(s, i)), len(history(s, other)))
        s.db.close()
        assert on_disk() == 56

    # ---- unchanged ----------------------------------------------------------------------------------------------
    def library_as_before():
        s = Store()
        assert s.manage(dict(action='prompts')) == dict(prompts=[]) and s.packet()['saved'] == []
        save(s, ' ', 'x'); save(s, 'x', ''); save(s, '', '')
        assert s.prompts() == []
        b, a, c = add(s, 'beta', 'B'), add(s, '  Alpha  ', '  A text \n'), add(s, 'T' * 100, 'X' * 9000)
        assert (a, c) == (b + 1, b + 2)
        assert s.prompts() == [[a, 'Alpha', 'A text'], [b, 'beta', 'B'], [c, 'T' * 60, 'X' * 8000]]
        assert save(s, 'Zeta', 'B2', b) == [[a, 'Alpha', 'A text'], [c, 'T' * 60, 'X' * 8000], [b, 'Zeta', 'B2']] == s.packet()['saved']
        assert s.manage(dict(action='promptDelete', id=a)) == dict(prompts=[[c, 'T' * 60, 'X' * 8000], [b, 'Zeta', 'B2']])
        save(s, 'Ghost', 'unknown number', 987654); save(s, '', 'no name', b)
        assert [p[0] for p in s.prompts()] == [c, b] and now(s, b) == [('Zeta', 'B2')]
        assert all(type(p) is list and len(p) == 3 and type(p[0]) is int for p in s.prompts())
        s = reopen(s)
        assert s.prompts() == [[c, 'T' * 60, 'X' * 8000], [b, 'Zeta', 'B2']]
        assert [list(r) for r in s.db.execute('pragma table_info(prompts)')] == [[0, 'id', 'INTEGER', 0, None, 1], [1, 'title', 'TEXT', 0, None, 0], [2, 'text', 'TEXT', 0, None, 0]]
        s.db.close()

    def rest_of_the_profile():
        s = Store()
        s.manage(dict(action='new')); turn = s.insert('a question'); s.manage(dict(action='memoryAdd', text='a note'))
        chats = (s.db.execute('select * from rooms').fetchall(), s.db.execute('select * from turns').fetchall(), s.db.execute('select * from memory').fetchall())
        i = add(s, 'Letter', 'Write a letter')
        save(s, 'Letter', 'Write it', i); s.manage(dict(action='promptDelete', id=i)); add(s, 'Another', 'text')
        assert (s.db.execute('select * from rooms').fetchall(), s.db.execute('select * from turns').fetchall(), s.db.execute('select * from memory').fetchall()) == chats
        assert 'prompts' not in s.export() and 'Another' not in repr(s.export()) and s.find('Another')['matches'] == []
        s.db.close()

    def reused_number():
        s = Store()
        i = add(s, 'Old', 'private')
        save(s, 'Old', 'new', i)
        s.db.execute('delete from prompts where id=?', (i,))
        s.db.execute("insert into prompts values(?, 'Other', 'different')", (i,))
        s.db.commit()
        assert not history(s, i), 'old history leaked to a reused number'
        s.db.close()

    case('Deletion by an older client cannot leak revisions through reused IDs', reused_number)
    case('N1 every edit keeps what the prompt said before, newest first, with a time; the prompt keeps its number and the list its shape', edits_are_kept)
    case('N2 restoring an earlier revision puts the latest one into the history first, and it can be restored back; other prompts untouched; a wrong revision or prompt changes nothing', restore_loses_nothing)
    case('N3 saving without a change, a refused save, a save to an unknown prompt and restoring the text a prompt already has record nothing', nothing_recorded_for_nothing)
    case('N4 deletion: a deleted prompt\'s history is erased and cannot be restored; a new prompt given the same number starts empty; leftover history is cleared on restart', deletion)
    case('N5 migration: a profile from the released store opens with the same prompts and empty history; the released store can still read, edit and delete in it afterwards', migration)
    case('N6 Unicode: accents, emoji sequences, right-to-left, CJK, quotes and SQL-like text come back identical from history and restore; history keeps the 60 and 8,000 character limits', unicode_text)
    case('N7 duplicate names: prompts with the same name keep separate histories, restoring one leaves the others, identical prompts stay separate', duplicate_names)
    case('N8 restart: history and revision numbers survive closing and reopening; only the newest 50 earlier revisions are kept, and a restore still loses nothing', restart_and_bound)
    case('P1 the library as before: list of [number, name, text] ordered by name, trimming and limits, refused saves, delete, replies with only `prompts`, same table', library_as_before)
    case('P2 prompt changes leave chats, messages and notes alone, and prompts stay out of chat export and search', rest_of_the_profile)

    failed = [r for r in results if r[0] == 'FAIL']
    for kind, name, why in results:
        print('%-5s %s%s' % (kind, name, '' if not why else '\n      ' + why[:300]))
    print('\n%s: %d passed, %d failed, %d total' % ('store', len(results) - len(failed), len(failed), len(results)))
    return 1 if failed else 0


if __name__ == '__main__':
    start = os.getcwd()
    with tempfile.TemporaryDirectory(prefix='chat14a-') as temp:
        try:
            code = main(pathlib.Path(temp).resolve())
        finally:
            os.chdir(start)
    sys.exit(code)
