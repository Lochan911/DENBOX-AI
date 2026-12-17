import pathlib,tempfile,runpy,os
Store=runpy.run_path('store.py')['Store']
with tempfile.TemporaryDirectory() as d:
 os.chdir(d);s=Store()
 i=s.insert('An unusual bluebird')
 s.db.execute("update turns set response='a blue bird' where id=?",(i,));s.db.commit()
 s.manage(dict(action='branch',id=i,project='Nature'));assert s.current==2 and len(s.rows())==1
 s.manage(dict(action='update',key='pin',value=True));s.manage(dict(action='update',key='instructions',value='brief'))
 assert len(s.manage(dict(action='find',term='bluebird'))['hits'])==2
 s.manage(dict(action='new',project='New'));assert s.rows()==[]
 s.manage(dict(action='select',id=2));s.setting('theme','Dark');s.db.close()
 s=Store();assert s.current==2 and s.prefs['theme']=='Dark' and s.packet()['rooms'][0][5]=='brief'
 s.manage(dict(action='update',key='archive',value=True));assert s.packet()['rooms'][0][4]==1
 print('PASS project, branch, search, archive, instructions, pin, settings and restart')
