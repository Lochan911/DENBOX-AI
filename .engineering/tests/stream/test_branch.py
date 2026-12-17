"""Synthetic branching, attachment and navigation tests."""
import hashlib, json, os, pathlib, runpy, sys, tempfile

HERE = pathlib.Path(__file__).resolve().parent
PROJECT = HERE.parents[2]
sys.path.insert(0, str(HERE))
import fakeworker                                                     # noqa: E402
from fakeworker import FakeWorker                                     # noqa: E402

results = []
COLUMNS = 'id,question,response,files,slot,active,kind,stats,attached,extract'
STATS = json.dumps({'tokens': 42, 'seconds': 1.5})


def main(base):
    source = PROJECT
    Store = runpy.run_path(str(source / 'store.py'))['Store']
    def fresh():
        os.chdir(tempfile.mkdtemp(prefix='profile-', dir=str(base)))
        for folder in ('artifacts', 'drafts'):
            os.mkdir(folder)

    def case(name, fn, known=False, backend=False):
        fresh()
        subject = fakeworker.Backend(source / 'release.py') if backend else Store()
        try:
            fn(subject)
            if backend:
                assert not subject.faults(), 'the rig is missing a stand-in: %r' % subject.faults()
            results.append(('KNOWN' if known else 'PASS', name, ''))
        except AssertionError as e:
            results.append(('FAIL', name, str(e) or 'assertion failed'))
        except Exception as e:
            results.append(('FAIL', name, '%s: %s' % (type(e).__name__, e)))
        finally:
            (subject.store if backend else subject).db.close()

    # ---- fixtures -----------------------------------------------------------------------------------------------
    def made(name, text):
        pathlib.Path('artifacts', name).write_text(text)
        return name

    def answer(s, i, text, files=(), attached=None, stats=STATS):
        s.db.execute('update turns set response=?,files=?,attached=?,stats=? where id=?', (text, json.dumps([made(f, text) for f in files]), json.dumps(attached or []), stats, i))
        s.db.commit()

    def card(s, room, sid, name='waiting.txt'):
        """A file waiting in a chat's composer, with its prepared copy in drafts/."""
        raw = ('synthetic waiting file ' + sid).encode()
        pathlib.Path('drafts', sid + '.txt').write_bytes(raw)
        s.stage(room, dict(id=sid, file=sid + '.txt', name=name, kind='text', label='Text', size=len(raw), sha256=hashlib.sha256(raw).hexdigest(), ext='.txt'))

    def conversation(s):
        """Three messages: the first with an attached file, the second regenerated twice (the middle version showing)."""
        room = s.current
        a = s.insert('Read the attached note')
        note = dict(file='Harbor-%d.txt' % a, name='note.txt', kind='text', label='Text', size=4, sha256='0' * 64)
        answer(s, a, 'It says: buy milk.', ['Harbor-%d.txt' % a], [note])
        s.db.execute('update turns set extract=? where id=?', ('[Attachment 1: note.txt] buy milk', a))
        b1 = s.insert('Draw a plan')
        answer(s, b1, 'Plan, first try', ['Harbor-%d.png' % b1])
        b2 = s.insert('Draw a plan', s.replacing(b1))
        answer(s, b2, 'Plan, second try', ['Harbor-%d.png' % b2])
        b3 = s.insert('Draw a plan', s.replacing(b2))
        answer(s, b3, 'Plan, third try', ['Harbor-%d.png' % b3])
        s.manage(dict(action='version', id=b3, step=-1))              # the second try is the one showing
        c = s.insert('Thanks, anything else?')
        answer(s, c, 'No, that is all.')
        s.db.commit()
        return dict(room=room, a=a, b1=b1, b2=b2, b3=b3, c=c)

    def snapshot(s, room):
        """Everything stored for a chat: every message and version, and the chat's own row."""
        return ([tuple(r) for r in s.db.execute('select %s from turns where room=? order by id' % COLUMNS, (room,))],
                tuple(s.db.execute('select title,project,pin,archive,instructions,fav,temp,trashed,draft from rooms where id=?', (room,)).fetchone() or ()),
                [c['id'] for c in s.staged(room)])

    def shown(s, room):
        """What a chat shows: question, answer, files, kind, statistics, attachments, extract of each message, in order."""
        return [tuple(r) for r in s.db.execute('select question,response,files,kind,stats,attached,extract from turns where room=? and active=1 order by slot', (room,))]

    def exists(*names):
        return [n for n in names if pathlib.Path('artifacts', n).is_file()]

    # ---- problems -----------------------------------------------------------------------------------------------
    def waiting_files_stay(s):
        k = conversation(s)
        card(s, k['room'], 'wait1')
        s.manage(dict(action='draft', id=k['room'], text='A message I am still writing'))
        before = snapshot(s, k['room'])
        assert s.replacing(k['a']) is None and s.current != k['room']      # Try again on the first message opens a branch
        after = snapshot(s, k['room'])
        assert after == before, 'the parent chat changed: its waiting files went from %r to %r (its draft text stayed: %r)' % (before[2], after[2], after[1][-1])
        assert s.staged() == [], 'the branch received files that were waiting in the parent'

    def retry_keeps_attachment(b):
        s = b.store
        parent = s.current
        card(s, parent, 'report1', 'report.txt')
        first = b.ask('Summarise the report', FakeWorker([{'answer': 'Three points.'}]), files=['report1'], room=parent)
        b.work()
        b.ask('Expand the second point', FakeWorker([{'answer': 'It is about tides.'}]))
        b.work()
        held = json.loads(s.db.execute('select attached from turns where id=?', (first,)).fetchone()[0])
        assert [a['name'] for a in held] == ['report.txt'] and exists(held[0]['file'])
        before = snapshot(s, parent)
        retry = FakeWorker([{'answer': 'Three points, said differently.'}])
        again = b.ask('Summarise the report', retry, replace=first)   # what the page sends for Try again
        b.work()
        assert s.current != parent and snapshot(s, parent) == before, 'the parent chat changed'
        got = json.loads(s.db.execute('select attached from turns where id=?', (again,)).fetchone()[0])
        assert [a['name'] for a in got] == ['report.txt'], 'the retried message in the branch has attachments %r; the original had report.txt' % [a['name'] for a in got]
        told = json.loads(b.started[-1]['env'].get('HARBOR_ATTACH', '[]'))
        assert [t['name'] for t in told] == ['report.txt'] and exists(got[0]['file']), 'the worker was not given the file'
        s.manage(dict(action='trash', ids=[parent]))
        s.manage(dict(action='purge', ids=[parent]))                  # the parent is deleted for good
        assert exists(got[0]['file']), 'deleting the parent removed the file the branch still uses'
        s.manage(dict(action='trash', ids=[s.current]))
        s.manage(dict(action='purge', ids=[s.db.execute('select id from rooms where trashed>0').fetchone()[0]]))
        assert not exists(got[0]['file']), 'the file outlived every message that used it'

    def statistics_copied(s):
        k = conversation(s)
        s.manage(dict(action='branch', id=k['c']))
        assert shown(s, s.current) == shown(s, k['room']), 'the branch differs from what the parent shows:\n      %r\n      %r' % (shown(s, s.current)[0], shown(s, k['room'])[0])
        s.manage(dict(action='duplicate', id=k['room']))
        assert shown(s, s.current) == shown(s, k['room']), 'the copy differs from what the parent shows'

    # ---- behaviour to preserve ----------------------------------------------------------------------------------
    def branch_here(s):
        k = conversation(s)
        before = snapshot(s, k['room'])
        s.manage(dict(action='branch', id=k['b2']))
        branch = s.current
        assert branch != k['room'] and snapshot(s, k['room']) == before, 'the parent chat changed'
        assert [r[:3] for r in shown(s, branch)] == [r[:3] for r in shown(s, k['room'])[:2]], shown(s, branch)
        assert s.db.execute('select title from rooms where id=?', (branch,)).fetchone()[0].startswith('Branch · ')
        ids = {r[0] for r in s.db.execute('select id from turns where room=?', (branch,))}
        assert not ids & {r[0] for r in before[0]}, 'the branch reuses message numbers of the parent'
        new = s.insert('Only in the branch')
        answer(s, new, 'Yes.')
        assert snapshot(s, k['room']) == before
        s.manage(dict(action='select', id=k['room']))
        kept = shown(s, branch)
        s.manage(dict(action='deleteMessage', id=k['c']))
        answer(s, s.insert('Only in the parent'), 'Indeed.')
        assert shown(s, branch) == kept, 'the branch changed when the parent was edited'

    def versions_independent(s):
        k = conversation(s)
        s.manage(dict(action='branch', id=k['c']))
        branch = s.current
        assert shown(s, branch)[1][1] == 'Plan, second try' and s.rows()[1][5:7] == (1, 1), s.rows()[1]
        s.manage(dict(action='select', id=k['room']))
        assert s.rows()[1][2] == 'Plan, second try' and s.rows()[1][5:7] == (2, 3), s.rows()[1]
        s.manage(dict(action='version', id=k['b2'], step=1))
        assert s.rows()[1][2] == 'Plan, third try' and shown(s, branch)[1][1] == 'Plan, second try'
        s.manage(dict(action='select', id=branch))
        middle = s.rows()[1][0]
        v2 = s.insert('Draw a plan', s.replacing(s.rows()[-1][0]))    # regenerate the newest message of the branch
        answer(s, v2, 'A branch-only answer')
        s.manage(dict(action='select', id=k['room']))
        assert [r[2] for r in s.rows()] == ['It says: buy milk.', 'Plan, third try', 'No, that is all.'] and middle not in [r[0] for r in s.rows()]

    def files_shared(s):
        k = conversation(s)
        note, plans = 'Harbor-%d.txt' % k['a'], ['Harbor-%d.png' % k[v] for v in ('b1', 'b2', 'b3')]
        made('Harbor-9999.txt', 'belongs to no message')
        s.manage(dict(action='branch', id=k['c']))
        branch = s.current
        s.manage(dict(action='deleteMessage', id=s.rows()[0][0]))     # the branch drops its copy of the first message
        assert exists(note) == [note], 'a file the parent still shows was deleted from the branch side'
        s.manage(dict(action='trash', ids=[k['room']]))
        s.manage(dict(action='purge', ids=[k['room']]))               # the parent is deleted for good
        assert exists(note) == [] and exists(*plans) == [plans[1]], 'after deleting the parent, files left: %r (the branch uses only %s)' % (exists(note, *plans), plans[1])
        assert [r[1] for r in shown(s, branch)] == ['Plan, second try', 'No, that is all.'] and exists('Harbor-9999.txt')
        s.manage(dict(action='trash', ids=[branch]))
        s.manage(dict(action='purge', ids=[branch]))
        assert exists(*plans) == [] and exists('Harbor-9999.txt') == ['Harbor-9999.txt']

    def restart(s):
        k = conversation(s)
        card(s, k['room'], 'wait1')
        s.manage(dict(action='draft', id=k['room'], text='Parent draft'))
        s.manage(dict(action='branch', id=k['b2']))
        branch = s.current
        answer(s, s.insert('Only in the branch'), 'Yes.')
        top = s.db.execute('select max(id) from turns').fetchone()[0]
        before = snapshot(s, k['room']), snapshot(s, branch)
        s.db.close()
        s2 = Store()                                                  # the app is opened again
        try:
            assert s2.current == branch and (snapshot(s2, k['room']), snapshot(s2, branch)) == before, 'a chat changed across the restart'
            s2.manage(dict(action='select', id=k['room']))
            assert s2.rows()[1][2] == 'Plan, second try' and s2.rows()[1][5:7] == (2, 3) and [c['id'] for c in s2.staged()] == ['wait1']
            assert s2.insert('After restart') == top + 1
        finally:
            s2.db.close()

    def temporary_parent(s):
        s.manage(dict(action='new', temp=1))
        temp = s.current
        a = s.insert('one')
        answer(s, a, 'first')
        answer(s, s.insert('two'), 'second')
        card(s, temp, 'tempcard')
        assert s.replacing(a) is None and s.current != temp
        assert [c['id'] for c in s.staged()] == ['tempcard'] and pathlib.Path('drafts/tempcard.txt').is_file(), 'the waiting file of the temporary chat was lost'

    def edit_with_new_file(b):
        s = b.store
        parent = s.current
        first = b.ask('First question', FakeWorker([{'answer': 'First answer.'}]))
        b.work()
        b.ask('Second question', FakeWorker([{'answer': 'Second answer.'}]))
        b.work()
        card(s, parent, 'new1', 'extra.txt')
        before = snapshot(s, parent)
        edited = b.ask('First question, with a file', FakeWorker([{'answer': 'Read it.'}]), replace=first, files=['new1'], room=parent)   # an edit, sent with its file
        b.work()
        got = json.loads(s.db.execute('select attached from turns where id=?', (edited,)).fetchone()[0])
        assert s.current != parent and [a['name'] for a in got] == ['extra.txt'] and exists(got[0]['file']), got
        assert s.staged() == [] and s.staged(parent) == [] and not pathlib.Path('drafts/new1.txt').exists()
        assert snapshot(s, parent)[0] == before[0], 'the parent\'s messages changed'

    def retry_newest_in_place(b):
        s = b.store
        parent = s.current
        card(s, parent, 'report1', 'report.txt')
        first = b.ask('Summarise the report', FakeWorker([{'answer': 'Three points.'}]), files=['report1'], room=parent)
        b.work()
        again = b.ask('Summarise the report', FakeWorker([{'answer': 'Again, three points.'}]), replace=first)
        b.work()
        got = json.loads(s.db.execute('select attached from turns where id=?', (again,)).fetchone()[0])
        assert s.current == parent and [a['name'] for a in got] == ['report.txt'] and s.rows()[-1][5:7] == (2, 2), (s.current, got)
        assert s.db.execute('select count(*) from rooms').fetchone()[0] == 1

    def foreign_message(s):
        k = conversation(s)
        s.manage(dict(action='new'))
        rooms = s.db.execute('select count(*) from rooms').fetchone()[0]
        assert s.replacing(k['a']) is None and s.db.execute('select count(*) from rooms').fetchone()[0] == rooms, 'a branch was made from a message of another chat'
        assert s.manage(dict(action='branch', id=999999)) is None
        assert s.manage(dict(action='branch', id=k['a'])) is None

    def parent_link(s):
        k = conversation(s)
        s.manage(dict(action='branch', id=k['b2']))
        child = s.current
        s.db.close()
        s = Store()
        try:
            assert s.packet()['parent'] == k['room']
            assert s.manage(dict(action='select', id=k['room']))['branches'] == [child]
            s.manage(dict(action='select', id=child))
            s.manage(dict(action='trash', ids=[k['room']]))
            assert s.packet()['parent'] is None
            s.manage(dict(action='restore', ids=[k['room']]))
            assert s.packet()['parent'] == k['room']
            s.manage(dict(action='trash', ids=[k['room']]))
            s.manage(dict(action='purge', ids=[k['room']]))
            assert s.db.execute('select parent from rooms where id=?', (child,)).fetchone() == (None,)
            assert s.packet()['parent'] is None
        finally:
            s.db.close()

    def temporary_branch(s):
        s.manage(dict(action='new', temp=1))
        temp = s.current
        a = s.insert('a private question')
        answer(s, a, 'a private answer')
        answer(s, s.insert('a later private question'), 'a later private answer')
        s.replacing(s.rows()[0][0])                                   # Try again on the first message
        branch = s.current
        s.db.commit()
        assert not s.db.execute('select 1 from rooms where id=?', (temp,)).fetchone(), 'the temporary parent was expected to be deleted'
        s.db.close()
        s2 = Store()
        try:
            assert not s2.db.execute('select 1 from rooms where temp=1').fetchone()
            assert not s2.db.execute('select 1 from turns where room=?', (branch,)).fetchone()
            assert not s2.db.execute('select 1 from rooms where title like "Branch%"').fetchone()
        finally:
            s2.db.close()

    def stale_edit(b):
        first = b.ask('Original', FakeWorker([{'answer':'One'}]))
        b.work()
        b.store.manage(dict(action='new'))
        b.ask('Wrong room', FakeWorker([{'answer':'Unexpected'}]), replace=first)
        assert b.store.rows() == [] and len(b.started) == 1 and b.job is None

    case('A stale edit cannot post in a different room', stale_edit, backend=True)

    def temp_retry(b):
        s = b.store
        s.manage(dict(action='new', temp=1))
        card(s, s.current, 'report1', 'report.txt')
        first = b.ask('Read', FakeWorker([{'answer':'One'}]), files=['report1'], room=s.current)
        b.work()
        b.ask('Next', FakeWorker([{'answer':'Two'}]))
        b.work()
        again = b.ask('Read', FakeWorker([{'answer':'Three'}]), replace=first)
        b.work()
        held = json.loads(s.db.execute('select attached from turns where id=?', (again,)).fetchone()[0])
        assert exists(held[0]['file']) and s.rows()[-1][2] == 'Three'
        s.manage(dict(action='new'))
        assert not exists(held[0]['file'])

    case('A temporary retry retains its input until leaving the branch', temp_retry, backend=True)

    def known_earlier_versions_not_copied(s):
        k = conversation(s)
        s.manage(dict(action='branch', id=k['c']))
        assert s.db.execute('select count(*) from turns where room=?', (s.current,)).fetchone()[0] == 3
        assert s.db.execute('select count(*) from turns where room=?', (k['room'],)).fetchone()[0] == 5

    case('D1 Try again on an earlier message while files wait in the composer: the parent keeps its files and draft, the branch gets none', waiting_files_stay)
    case('D2 (backend) Try again on an earlier message that had an attachment: the retried message in the branch has it, the worker gets it, and it lives as long as either chat uses it', retry_keeps_attachment, backend=True)
    case('D3 Branch here and Duplicate: the copy shows the same messages, including answer statistics', statistics_copied)
    case('P1 Branch here: messages up to that point copied under new numbers; parent untouched; later edits on either side do not reach the other', branch_here)
    case('P2 regenerated versions: the branch takes the version showing; switching or regenerating on either side leaves the other alone', versions_independent)
    case('P3 files: a file shared with a branch survives deleting it on one side and deleting the parent; it goes when the last user goes; unrelated files stay', files_shared)
    case('P4 restart after branching: the branch is open, both chats are exactly as before, the parent keeps its version, draft and waiting file', restart)
    case('P5 editing an earlier message of a temporary chat: its waiting file moves to the branch and is not deleted', temporary_parent)
    case('P6 (backend) editing an earlier message and adding a file: the file is sent with the edit in the branch; the parent\'s messages are untouched', edit_with_new_file, backend=True)
    case('P7 (backend) Try again on the newest message with an attachment: a new version in the same chat, attachment kept, no branch', retry_newest_in_place, backend=True)
    case('P8 a message of another chat, or one that does not exist: no branch is made', foreign_message)
    case('Branch links survive restart and clear on purge', parent_link)
    case('Temporary branches disappear on restart', temporary_branch)
    case('K3 a branch does not carry the earlier versions of a regenerated message', known_earlier_versions_not_copied, known=True)

    failed = [r for r in results if r[0] == 'FAIL']
    counted = [r for r in results if r[0] != 'KNOWN']
    for kind, name, why in results:
        print('%-5s %s%s' % (kind, name, '' if not why else '\n      ' + why[:420]))
    print('\n%s: %d passed, %d failed, %d total; known and unchanged: %d' % ('store', len(counted) - len(failed), len(failed), len(counted), len(results) - len(counted)))
    return 1 if failed else 0


if __name__ == '__main__':
    start = os.getcwd()
    with tempfile.TemporaryDirectory(prefix='chat07a-') as temp:
        try:
            code = main(pathlib.Path(temp).resolve())
        finally:
            os.chdir(start)
    sys.exit(code)
