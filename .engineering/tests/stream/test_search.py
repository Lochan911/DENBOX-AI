"""Offline Unicode search and chat visibility regressions."""
import os, pathlib, runpy, sys, tempfile, time

HERE = pathlib.Path(__file__).resolve().parent
PROJECT = HERE.parents[2]
results = []


def main(base):
    store_py = PROJECT / 'store.py'
    Store = runpy.run_path(str(store_py))['Store']
    def case(name, fn, known=False):
        os.chdir(tempfile.mkdtemp(prefix='profile-', dir=str(base)))
        os.mkdir('artifacts')
        s = Store()
        try:
            fn(s)
            results.append(('KNOWN' if known else 'PASS', name, ''))
        except AssertionError as e:
            results.append(('FAIL', name, str(e) or 'assertion failed'))
        except Exception as e:
            results.append(('FAIL', name, '%s: %s' % (type(e).__name__, str(e)[:200])))
        finally:
            s.db.close()

    # ---- fixtures -----------------------------------------------------------------------------------------------
    def chat(s, title, messages=(), temp=False):
        s.manage(dict(action='new', temp=temp))
        room = s.current
        ids = [say(s, q, a) for q, a in messages]
        s.db.execute('update rooms set title=? where id=?', (title, room))
        s.db.commit()
        return room, ids

    def say(s, question, answer, slot=None):
        i = s.insert(question, slot)
        s.db.execute('update turns set response=? where id=?', (answer, i))
        s.db.commit()
        return i

    def find(s, term):
        return s.manage(dict(action='find', term=term))

    def found(s, term):
        """The messages a search returns, as (chat, message)."""
        return [(m[0], m[1]) for m in find(s, term)['matches']]

    def chats(s, term):
        return sorted(h[0] for h in find(s, term)['hits'])

    # ---- defects ------------------------------------------------------------------------------------------------
    def unicode_case(s):
        room, ids = chat(s, 'Languages', [
            ('Où se trouve l\'École normale ?', 'Rue d\'Ulm.'), ('Capital of Russia?', 'МОСКВА is the capital.'), ('Greek?', 'Η Αθήνα είναι όμορφη.'),
            ('ÜBER uns', 'Größe und Maße'), ('Nordic', 'ÅNGSTRÖM and Ærø and ØRESUND'), ('plain', 'An ASCII Answer')])
        pairs = [('école', 0), ('ÉCOLE', 0), ('École', 0), ('москва', 1), ('Москва', 1), ('МОСКВА', 1), ('αθήνα', 2), ('ΑΘΉΝΑ', 2),
                 ('über', 3), ('GRÖSSE'.replace('SS', 'ß'), 3), ('ångström', 4), ('ærø', 4), ('øresund', 4), ('ascii answer', 5), ('ASCII ANSWER', 5)]
        missed = [term for term, k in pairs if found(s, term) != [(room, ids[k])]]
        assert not missed, 'not found, or found in the wrong message: %s' % ', '.join(missed)
        snippet = find(s, 'москва')['matches'][0][2]
        assert 'МОСКВА' in snippet, 'the snippet does not show the match: %r' % snippet
        assert find(s, 'ÉCOLE')['matches'][0][2] == 'Où se trouve l\'École normale ?'

    def every_chat_listed(s):
        old, _ = chat(s, 'Old chat', [('one needle from long ago', 'ok')])
        middle, _ = chat(s, 'Middle chat', [('nothing here', 'nothing')])
        new, _ = chat(s, 'Busy chat')
        s.db.executemany("insert into turns(id,question,response,files,room,slot,active) values(?,?,'reply','[]',?,?,1)",
                         [(1000 + i, 'needle number %d' % i, new, 1000 + i) for i in range(230)])
        s.db.commit()
        got = chats(s, 'needle')
        assert got == [old, new], 'chats listed for a term that is in chats %r: %r' % ([old, new], got)
        assert len(find(s, 'needle')['matches']) == 40 and found(s, 'needle')[0] == (new, 1229)
        assert chats(s, 'long ago') == [old] and middle not in got

    # ---- behaviour to preserve ----------------------------------------------------------------------------------
    def punctuation(s):
        room, ids = chat(s, 'Symbols', [
            ('Is 100% literal?', 'yes'), ('What about 1000 and 100 percent?', 'no percent sign'), ('snake_case name', 'x'), ('snakeXcase name', 'x'),
            ('a path C:\\Users\\me', 'x'), ('quote \'single\' and "double"', 'x'), ('glob *.txt and [abc] and file?.md', 'x'), ('regex (a|b)+ ^start$ a.c', 'x'),
            ('abc', 'x'), ('tab\there and a\nnew line', 'x'), ('emoji 👍🏽 done', 'x'), ('end-of-sentence. Next', 'x')])
        want = {'100%': [0], '%': [0], '_': [2], 'snake_case': [2], 'C:\\Users': [4], '\\': [4], "'single'": [5], '"double"': [5], '*.txt': [6], '[abc]': [6], 'file?.md': [6],
                '?': [0, 1, 6], '(a|b)+': [7], '^start$': [7], 'a.c': [7], '.': [6, 7, 11], '👍🏽': [10], '👍': [10], 'sentence. Next': [11], "'; drop table turns;--": [], 'a%c': [], 'a_c': []}
        for term, expected in want.items():
            got = sorted(found(s, term))
            assert got == [(room, ids[k]) for k in expected], '%r found %r, expected messages %r' % (term, [ids.index(t) for _, t in got], expected)
        assert s.db.execute('select count(*) from turns').fetchone()[0] == 12
        assert found(s, 'tab') == [(room, ids[9])] and find(s, 'new')['matches'][0][2] == 'tab here and a new line'

    def empty_and_long(s):
        room, ids = chat(s, 'Chat', [('x' * 150 + ' needle', 'ok'), ('  padded  ', 'ok')])
        for term in ('', '   ', '\t\n'):
            assert find(s, term) == dict(hits=[], matches=[], term=''), term
        assert find(s, '  needle  ')['term'] == 'needle' and found(s, '  needle ') == [(room, ids[0])]
        long = find(s, 'x' * 300)
        assert long['term'] == 'x' * 100 and [(m[0], m[1]) for m in long['matches']] == [(room, ids[0])]
        assert find(s, 12345) == dict(hits=[], matches=[], term='12345')
        snippet = find(s, 'needle')['matches'][0][2]
        assert snippet.startswith('…') and 'needle' in snippet and len(snippet) <= 95, snippet

    def where_it_looks(s):
        kept, k = chat(s, 'Kept', [('alpha in a kept chat', 'ok')])
        archived, a = chat(s, 'Archived', [('alpha in an archived chat', 'ok')])
        trashed, t = chat(s, 'Trashed', [('alpha in the trash', 'ok')])
        temp, _ = chat(s, 'Temporary chat', [('alpha in a temporary chat', 'ok')], temp=True)
        s.db.execute('update rooms set archive=1 where id=?', (archived,))
        s.db.execute('update rooms set trashed=? where id=?', (time.time(), trashed))
        s.db.commit()
        assert sorted(found(s, 'alpha')) == [(kept, k[0]), (archived, a[0])] and chats(s, 'alpha') == [kept, archived], (found(s, 'alpha'), chats(s, 'alpha'))
        assert s.manage(dict(action='find', term='alpha', archive=True, request=7))['matches'][0][:2] == [archived, a[0]]
        assert s.manage(dict(action='find', term='alpha', archive=False))['matches'][0][:2] == [kept, k[0]]
        assert found(s, 'trash') == [] and found(s, 'temporary') == []
        s.manage(dict(action='restore', ids=[trashed]))
        assert (trashed, t[0]) in found(s, 'alpha') and found(s, 'trash') == [(trashed, t[0])]
        s.manage(dict(action='trash', ids=[kept]))
        assert chats(s, 'alpha') == [archived, trashed]
        assert found(s, 'Kept') == [], 'chat titles are not message text'
        s.db.execute('update turns set response=null where id=?', (a[0],))        # an answer still being written
        s.db.commit()
        assert (archived, a[0]) in found(s, 'alpha')

    def identity(s):
        one, a = chat(s, 'One', [('shared words here', 'first reply'), ('other', 'the reply has shared words too')])
        two, b = chat(s, 'Two', [('shared words here', 'first reply')])
        got = find(s, 'shared words')
        assert [(m[0], m[1]) for m in got['matches']] == [(two, b[0]), (one, a[1]), (one, a[0])], got['matches']
        assert got['hits'] == [[two], [one]] and got['term'] == 'shared words'
        for room, turn, snippet in got['matches']:
            assert s.db.execute('select room,active from turns where id=?', (turn,)).fetchone() == (room, 1) and 'shared words' in snippet
        assert found(s, 'reply') == [(two, b[0]), (one, a[1]), (one, a[0])]
        both = say(s, 'echo echo', 'echo back')                       # the term is in the question and the answer: one result
        assert found(s, 'echo') == [(two, both)] and find(s, 'echo')['matches'][0][2] == 'echo echo'
        assert find(s, 'has shared')['matches'][0][2] == 'the reply has shared words too'
        s.manage(dict(action='deleteMessage', id=both))
        assert found(s, 'echo') == []

    def versions(s):
        room, ids = chat(s, 'Versions', [('Draw a plan', 'first try: a castle')])
        second = say(s, 'Draw a plan', 'second try: a lighthouse', s.replacing(ids[0]))
        third = say(s, 'Draw a better plan', 'third try: a windmill', s.replacing(second))
        assert found(s, 'windmill') == [(room, third)] and found(s, 'castle') == [] and found(s, 'lighthouse') == []
        assert found(s, 'plan') == [(room, third)] and found(s, 'better') == [(room, third)]
        s.manage(dict(action='version', id=third, step=-1))
        assert found(s, 'lighthouse') == [(room, second)] and found(s, 'windmill') == [] and found(s, 'better') == [] and found(s, 'plan') == [(room, second)]
        s.manage(dict(action='version', id=second, step=-1))
        assert found(s, 'castle') == [(room, ids[0])] and chats(s, 'lighthouse') == []

    def bounded(s):
        room, _ = chat(s, 'Large')
        filler = 'Lorem ipsum dolor sit amet, consectetur adipiscing elit. ' * 40
        s.db.executemany("insert into turns(id,question,response,files,room,slot,active) values(?,?,?,'[]',?,?,1)",
                         [(5000 + i, 'Question %d Ünïcödé' % i, filler + (' ZIELWORT' if i == 17 else ''), room, 5000 + i) for i in range(3000)])
        s.db.commit()
        start = time.time()
        got = find(s, 'zielwort')
        took = time.time() - start
        print('3000-message search seconds', round(took, 4))
        assert [(m[0], m[1]) for m in got['matches']] == [(room, 5017)] and took < 3.0, 'a search over 3,000 messages (7 MB) took %.2f s' % took
        assert len(find(s, 'question')['matches']) == 40 and find(s, 'question')['hits'] == [[room]]

    # ---- Unicode equivalence ---------------------------------------------------------------------------------------
    def known_accents_and_forms(s):
        room, ids = chat(s, 'Forms', [('café au lait', 'x'), ('cafe\u0301 decomposed', 'x'), ('Straße', 'x'), ('ΣΟΦΟΣ', 'x')])
        assert found(s, 'cafe') == []                   # accents are not ignored
        assert found(s, 'café') == [(room, ids[1]), (room, ids[0])]
        assert found(s, 'strasse') == found(s, 'STRASSE') == [(room, ids[2])]
        assert found(s, 'σοφοσ') == [(room, ids[3])]                                # Greek final sigma

    def known_snippet_drift(s):
        room, ids = chat(s, 'Turkish', [('İ' * 40 + ' İstanbul hedef kelime', 'x')])
        snippet = find(s, 'hedef')['matches'][0][2]
        assert 'hedef' in snippet[:30]

    case('D1 case is ignored beyond ASCII: French, Russian, Greek, German and Nordic words are found whatever their capitals, and the snippet shows the match', unicode_case)
    case('D2 every chat that contains the term is listed, also when another chat has more than 200 newer matches', every_chat_listed)
    case('P1 punctuation is literal: % _ \\ quotes * [ ] ? ( ) | + ^ $ . match themselves only; emoji match; nothing is run as SQL', punctuation)
    case('P2 empty and blank terms return nothing; surrounding spaces are ignored; a term is cut at 100 characters; a long line gets a short snippet', empty_and_long)
    case('P3 where it looks: ordinary and archived chats, and unfinished answers; not the trash until restored, not temporary chats, not chat titles', where_it_looks)
    case('P4 result identity: each result names its chat and message, newest first, one result per message, snippet from the text that matched, gone when deleted', identity)
    case('P5 versions: only the version showing is searched; switching versions switches what is found', versions)
    case('P6 bounded: one match among 3,000 long messages is found in under 3 seconds; results are capped at 40', bounded)
    case('Canonical Unicode forms, German sharp s and Greek final sigma', known_accents_and_forms)
    case('Expanded characters do not shift the snippet', known_snippet_drift)

    failed = [r for r in results if r[0] == 'FAIL']
    counted = [r for r in results if r[0] != 'KNOWN']
    for kind, name, why in results:
        print('%-5s %s%s' % (kind, name, '' if not why else '\n      ' + why[:400]))
    print('\n%s: %d passed, %d failed, %d total; known and unchanged: %d' % ('store', len(counted) - len(failed), len(failed), len(counted), len(results) - len(counted)))
    return 1 if failed else 0


if __name__ == '__main__':
    start = os.getcwd()
    with tempfile.TemporaryDirectory(prefix='chat08a-') as temp:
        try:
            code = main(pathlib.Path(temp).resolve())
        finally:
            os.chdir(start)
    sys.exit(code)
