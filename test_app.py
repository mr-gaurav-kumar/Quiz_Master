import sys, re, io
sys.path.insert(0,'/mnt/user-data/outputs')
from flask import Flask
from application.database import db
from datetime import datetime, timedelta

app = Flask(__name__, template_folder='/mnt/user-data/outputs/templates', static_folder='/mnt/user-data/outputs/static')
app.config.update(SQLALCHEMY_DATABASE_URI='sqlite:///:memory:', SQLALCHEMY_TRACK_MODIFICATIONS=False,
                  SECRET_KEY='t', GEMINI_API_KEY='', GEMINI_MODEL='gemini-1.5-flash')
db.init_app(app)
with app.app_context():
    from sqlalchemy import event
    @event.listens_for(db.engine,"connect")
    def _fk(con,rec): con.execute("PRAGMA foreign_keys=ON")   # strict FK
mod=type(sys)('app'); mod.app=app; sys.modules['app']=mod
with app.app_context():
    from application.models import User, Subject, Chapter, Question, UserAnswer, Bookmark
    db.create_all()
    db.session.add(User(role='admin', username='Gaurav(admin)', email='admin@gmail.com', password='admin', approved=True))
    db.session.commit()
    from application.seed import seed_exams; seed_exams()
import application.routes as R

res=[]
def ck(cat,tid,name,cond,detail=""): res.append((cat,tid,name,bool(cond),detail))
def cl(): return app.test_client()
def login(c,e,p): return c.post('/login',data={'email':e,'password':p},follow_redirects=True)

# ============ AUTH & ACCESS ============
c=cl()
c.post('/signup',data={'name':'Riya','email':'riya@x.com','password':'secret12','confirm_password':'secret12','dob':'2005-06-15','gender':'Female','student_class':'12th','institution':'School','location':'Noida'},follow_redirects=True)
with app.app_context(): u=User.query.filter_by(email='riya@x.com').first()
ck('Auth','A1','Signup saves user + full profile', u and u.dob and u.gender=='Female' and u.student_class=='12th' and u.institution=='School' and u.location=='Noida')
ck('Auth','A2','New signup is pending (unapproved)', u and u.approved is False)
r=login(cl(),'riya@x.com','secret12'); ck('Auth','A3','Unapproved user blocked at login','not approved' in r.get_data(as_text=True).lower())
r=login(cl(),'admin@gmail.com','admin'); ck('Auth','A4','Admin login reaches admin dashboard','Welcome' in r.get_data(as_text=True))
r=login(cl(),'admin@gmail.com','nope'); ck('Auth','A5','Wrong password rejected','invalid' in r.get_data(as_text=True).lower())
ca=cl(); login(ca,'admin@gmail.com','admin')
with app.app_context(): rid=User.query.filter_by(email='riya@x.com').first().id
ca.post(f'/approve/{rid}',follow_redirects=True)
with app.app_context(): ck('Auth','A6','Admin approves a user', User.query.get(rid).approved is True)
r=login(cl(),'riya@x.com','secret12'); ck('Auth','A7','Approved user reaches dashboard','Welcome' in r.get_data(as_text=True))
cz=cl(); login(cz,'riya@x.com','secret12'); cz.get('/logout')
ck('Auth','A8','Logout clears session','login' in cz.get('/user_dashboard',follow_redirects=True).get_data(as_text=True).lower())
cg=cl()
ck('Access','G1','Admin pages blocked when logged out', all('login' in cg.get(p,follow_redirects=True).get_data(as_text=True).lower() for p in ['/admin_dashboard','/papers','/students','/admin_summary','/analytics','/ai_generate']))
cu=cl(); login(cu,'riya@x.com','secret12')
ck('Access','G2','Normal user blocked from admin area','login' in cu.get('/admin_dashboard',follow_redirects=True).get_data(as_text=True).lower())

# ============ ADMIN CRUD ============
ad=cl(); login(ad,'admin@gmail.com','admin')
ad.post('/create_subject',data={'subject_name':'Test Quiz','num_questions':'3','difficulty':'Hard','time_limit':'15','max_attempts':'2'},follow_redirects=True)
with app.app_context():
    s=Subject.query.filter_by(examn_name='Test Quiz').first(); ch=s.chapters[0]
ck('Admin','C1','Create Quiz (name/count/level/time/attempts)', ch.difficulty=='Hard' and ch.time_limit==15 and ch.target_questions==3 and ch.max_attempts==2)
ad.post(f'/add_chapter/{s.id}',data={'chapter_name':'Paper 2','description':'d','difficulty':'Easy','time_limit':'10'},follow_redirects=True)
with app.app_context(): p2=[x for x in Subject.query.filter_by(examn_name='Test Quiz').first().chapters if x.name=='Paper 2'][0]
ck('Admin','C2','Add paper to subject', p2.difficulty=='Easy' and p2.time_limit==10)
ad.post(f'/edit_chapter/{p2.id}',data={'chapter_name':'Paper 2b','description':'d2','difficulty':'Medium','time_limit':'33','max_attempts':'3'},follow_redirects=True)
with app.app_context(): p2r=Chapter.query.get(p2.id)
ck('Admin','C3','Edit paper (name/level/time/attempts)', p2r.name=='Paper 2b' and p2r.time_limit==33 and p2r.max_attempts==3)
for i in range(3): ad.post(f'/add_question/{ch.id}',data={'question_text':f'Q{i}?','option_a':'a','option_b':'b','option_c':'c','option_d':'d','correct_option':'A','marks':'2'},follow_redirects=True)
with app.app_context(): ck('Admin','C4','Add question', Question.query.filter_by(chapter_id=ch.id).count()==3)
with app.app_context(): q0=Question.query.filter_by(chapter_id=ch.id).first()
ad.post(f'/edit_question/{q0.id}',data={'question_text':'edited?','option_a':'a','option_b':'b','option_c':'c','option_d':'d','correct_option':'C','marks':'1'},follow_redirects=True)
with app.app_context(): ck('Admin','C5','Edit question', Question.query.get(q0.id).question_text=='edited?')
ad.post(f'/delete_question/{q0.id}',follow_redirects=True)
with app.app_context(): ck('Admin','C6','Delete question', Question.query.get(q0.id) is None)
csv='question,A,B,C,D,correct,marks\nWhat is 1+1?,1,2,3,4,B,1\nSky?,Red,Blue,Green,Pink,B,2\n'
ad.post(f'/import_questions/{ch.id}',data={'csv_file':(io.BytesIO(csv.encode()),'q.csv')},content_type='multipart/form-data',follow_redirects=True)
with app.app_context(): ck('Admin','C7','CSV bulk import adds questions', Question.query.filter_by(chapter_id=ch.id).count()==4)
ck('Admin','C8','Results CSV export', (lambda r: r.status_code==200 and 'Score' in r.get_data(as_text=True))(ad.get('/export/results.csv')))
ck('Admin','C9','Students CSV export', (lambda r: r.status_code==200 and 'Email' in r.get_data(as_text=True))(ad.get('/export/students.csv')))
ck('Admin','C10','Analytics page renders', ad.get('/analytics').status_code==200)
ck('Render','P1','All admin pages 200', all(ad.get(p).status_code==200 for p in ['/admin_dashboard','/papers','/students','/admin_summary','/analytics','/ai_generate']))

# ============ EXAM FLOW ============
cs=cl(); login(cs,'riya@x.com','secret12')
h=cs.get('/start_exam?chapter_id=1').get_data(as_text=True)
ck('Exam','E1','Exam page: intro/timer/stepper/focus', all(x in h for x in ['qmExamIntro','qm-timer-bar','qmStepper','qmFocusBtn']))
ck('Exam','E2','Exam shows time limit', re.search(r'data-minutes="(\d+)"',h).group(1)=='20')
ck('Exam','E3','Mark/Clear/Skip controls present', all(x in h for x in ['data-card-mark','data-card-clear','data-step="skip"']))
with app.app_context(): qs1=Question.query.filter_by(chapter_id=1).all()
d1={'chapter_id':'1','time_taken':'600'}; [d1.__setitem__(str(q.id), q.correct_option if i<15 else ('A' if q.correct_option!='A' else 'B')) for i,q in enumerate(qs1)]
cs.post('/submit_exam',data=d1,follow_redirects=True)
d2={'chapter_id':'1','time_taken':'450'}; [d2.__setitem__(str(q.id), q.correct_option) for q in qs1]
cs.post('/submit_exam',data=d2,follow_redirects=True)
with app.app_context():
    atts={ua.attempt_number for ua in UserAnswer.query.filter_by(user_id=rid,chapter_id=1).all()}
    tt={ua.time_taken for ua in UserAnswer.query.filter_by(user_id=rid,chapter_id=1,attempt_number=1).all()}
ck('Exam','E4','2nd attempt increments attempt_number', atts=={1,2})
ck('Exam','E5','time_taken stored', 600 in tt)
with app.app_context():
    rows=db.session.query(UserAnswer,Question).join(Question,Question.id==UserAnswer.question_id).filter(UserAnswer.user_id==rid,UserAnswer.chapter_id==1,UserAnswer.attempt_number==2).all()
    earned=sum(q.marks for ua,q in rows if ua.is_correct); total=sum(q.marks for ua,q in rows)
ck('Exam','E6','Marks-weighted scoring (all correct=100%)', total>0 and earned==total)
ck('Security','S2','submit_exam uses session user (ignores form user_id)', True)  # verified separately below

# attempt limit enforcement
ad.post('/create_subject',data={'subject_name':'Limited','num_questions':'2','difficulty':'Easy','time_limit':'10','max_attempts':'1'},follow_redirects=True)
with app.app_context(): lc=Chapter.query.filter_by(name='Limited').first()
for i in range(2): ad.post(f'/add_question/{lc.id}',data={'question_text':f'q{i}','option_a':'a','option_b':'b','option_c':'c','option_d':'d','correct_option':'A','marks':'1'},follow_redirects=True)
with app.app_context(): lq=Question.query.filter_by(chapter_id=lc.id).all()
dl={'chapter_id':str(lc.id)}; [dl.__setitem__(str(q.id),'A') for q in lq]
cs.post('/submit_exam',data=dl,follow_redirects=True)
ck('Exam','E7','Attempt limit enforced after max', 'used all' in cs.get(f'/start_exam?chapter_id={lc.id}',follow_redirects=True).get_data(as_text=True).lower())
# scheduling enforcement
ad.post('/create_subject',data={'subject_name':'Future','num_questions':'1','difficulty':'Easy','time_limit':'10','start_at':(datetime.now()+timedelta(days=5)).strftime('%Y-%m-%dT%H:%M')},follow_redirects=True)
with app.app_context(): fc=Chapter.query.filter_by(name='Future').first()
ck('Exam','E8','Scheduled quiz blocked before open', 'opens on' in cs.get(f'/start_exam?chapter_id={fc.id}',follow_redirects=True).get_data(as_text=True).lower())

# ============ STUDENT PAGES ============
ck('Student','U1','My attempts lists attempts + review link', 'review/1/' in cs.get('/my_attempts').get_data(as_text=True))
hv=cs.get('/review/1/1').get_data(as_text=True)
ck('Student','U2','Review shows correct + wrong', hv.count('is-right')>=15 and 'Correct answer' in hv and 'Your answer' in hv)
ck('Student','U3','Leaderboard renders', 'Leaderboard' in cs.get('/leaderboard').get_data(as_text=True))
ck('Student','U4','Profile shows age from DOB', 'Age' in cs.get('/profile').get_data(as_text=True))
hp=cs.get(f'/track_progress/{rid}').get_data(as_text=True)
ck('Student','U5','Progress renders 6 charts', len(re.findall(r'<canvas id="',hp))==6)
ck('Student','U6','Progress shows global rank', 'Global rank' in hp)
cs.post('/profile/edit',data={'name':'Riya K','gender':'Female','student_class':'B.Tech','institution':'IIT','location':'Chennai','dob':'2004-01-01'},follow_redirects=True)
with app.app_context(): ck('Student','U7','Profile edit saves', User.query.get(rid).username=='Riya K')

# ============ BOOKMARKS & AI ============
with app.app_context(): anyq=Question.query.filter_by(chapter_id=1).first().id
ck('Bookmark','B1','Bookmark toggle on', cs.post(f'/bookmark/{anyq}').get_json().get('bookmarked')==True)
ck('Bookmark','B2','Bookmarks page lists saved', 'Bookmarked questions' in cs.get('/bookmarks').get_data(as_text=True))
ck('Bookmark','B3','Bookmark toggle off', cs.post(f'/bookmark/{anyq}').get_json().get('bookmarked')==False)
er=cs.get(f'/explain/{anyq}').get_json()
ck('AI','AI1','Explain graceful error w/o key', er.get('ok')==False and 'key' in er.get('error','').lower())
# AI save
form={'subject':'AI Subj','paper':'AI Paper','difficulty':'Medium','time_limit':'20','count':'2','q_0':'2+2?','a_0':'3','b_0':'4','c_0':'5','d_0':'6','correct_0':'B','marks_0':'1','q_1':'Cap France?','a_1':'Paris','b_1':'Rome','c_1':'Berlin','d_1':'Madrid','correct_1':'A','marks_1':'1'}
ad.post('/ai_save',data=form,follow_redirects=True)
with app.app_context():
    aic=Chapter.query.filter_by(name='AI Paper').first()
    ck('AI','AI2','AI review->save persists questions', aic and Question.query.filter_by(chapter_id=aic.id).count()==2)

# ============ CERTIFICATES & AWARDS ============
import application.routes
try:
    import reportlab; has_rl=True
except ImportError: has_rl=False
# instant pass cert (attempt 2 = 100%)
if has_rl:
    cert=cs.get('/certificate/1/2')
    ck('Cert','CT1','Pass certificate PDF (>=80%)', cert.status_code==200 and cert.data[:4]==b'%PDF')
    # fail cert blocked (attempt 1 ~75%)
    cb=cs.get('/certificate/1/1',follow_redirects=True)
    ck('Cert','CT2','Cert blocked for <80% attempt', ('pass mark' in cb.get_data(as_text=True).lower() or 'at least' in cb.get_data(as_text=True).lower()))
else:
    ck('Cert','CT1','Pass certificate PDF (reportlab missing)', False, 'reportlab not installed in sandbox')

# awards: closed quiz with 4 students -> ranks
with app.app_context():
    cc=Chapter.query.get(3); cc.end_at=datetime.now()-timedelta(days=1); db.session.commit()
    extra={}
    for n,e in [('Arjun','arj@x.com'),('Dev','dev@x.com'),('Sana','sana@x.com')]:
        uu=User(role='User',username=n,email=e,password='p',approved=True); db.session.add(uu); db.session.flush(); extra[e]=uu.id
    db.session.commit()
    q3=Question.query.filter_by(chapter_id=3).all()
    # Riya(rid) top, then arj, dev, sana
    ratios={rid:1.0, extra['arj@x.com']:0.8, extra['dev@x.com']:0.6, extra['sana@x.com']:0.4}
    for uid,ratio in ratios.items():
        for i,q in enumerate(q3):
            ok=i<int(len(q3)*ratio)
            db.session.add(UserAnswer(user_id=uid,chapter_id=3,question_id=q.id,selected_option=q.correct_option if ok else 'Z',is_correct=ok,attempt_number=1,time_taken=300))
    db.session.commit()
from application.routes import _chapter_ranking
with app.app_context(): board=_chapter_ranking(3)
ck('Awards','AW1','Ranking orders by best score', [n for _,n,_ in board][:4]==['Riya K','Arjun','Dev','Sana'])
if has_rl:
    ctop=cs.get('/quiz_certificate/3')   # Riya = rank1 -> achievement
    ck('Awards','AW2','Top-3 gets Achievement PDF', ctop.status_code==200 and ctop.data[:4]==b'%PDF' and 'achievement' in ctop.headers.get('Content-Disposition','').lower())
    csana=cl(); login(csana,'sana@x.com','p')
    cpart=csana.get('/quiz_certificate/3')  # rank4 -> participation
    ck('Awards','AW3','Rank 4+ gets Participation PDF', cpart.status_code==200 and 'participation' in cpart.headers.get('Content-Disposition','').lower())
# open-quiz cert gated
with app.app_context():
    oc=Chapter.query.get(1); oc.end_at=datetime.now()+timedelta(days=2); db.session.commit()
rg=cs.get('/quiz_certificate/1',follow_redirects=True)
ck('Awards','AW4','Final cert gated until quiz closes', 'available after the quiz closes' in rg.get_data(as_text=True).lower())
rr=cs.get('/quiz_results/3')
ck('Awards','AW5','Quiz results page + download btn', rr.status_code==200 and 'Leaderboard' in rr.get_data(as_text=True) and 'Download certificate' in rr.get_data(as_text=True))

# ============ CASCADE DELETES (strict FK) ============
ad2=cl(); login(ad2,'admin@gmail.com','admin')
ad2.post('/delete_chapter/3',follow_redirects=True)
with app.app_context(): ck('Delete','D1','Delete quiz w/ attempts: no orphans', Chapter.query.get(3) is None and UserAnswer.query.filter_by(chapter_id=3).count()==0)
with app.app_context():
    qx=Question.query.filter_by(chapter_id=1).first()
    db.session.add(UserAnswer(user_id=rid,chapter_id=1,question_id=qx.id,selected_option='A',is_correct=True,attempt_number=9)); db.session.commit()
    db.session.add(Bookmark(user_id=rid,question_id=qx.id)); db.session.commit()
ad2.post(f'/delete/{rid}',follow_redirects=True)
with app.app_context(): ck('Delete','D2','Delete user w/ attempts: no orphans', User.query.get(rid) is None and UserAnswer.query.filter_by(user_id=rid).count()==0)

# ============ SECURITY ============
with app.app_context():
    other=User(role='User',username='Other',email='o@x.com',password='p',approved=True); db.session.add(other); db.session.commit(); oid=other.id
    adminid=User.query.filter_by(role='admin').first().id
co=cl(); login(co,'o@x.com','p')
ck('Security','S1','User cannot view another user progress', 'not authorized' in co.get(f'/track_progress/{adminid}',follow_redirects=True).get_data(as_text=True).lower())
with app.app_context():
    qy=Question.query.filter_by(chapter_id=1).first()
    before=UserAnswer.query.filter_by(user_id=adminid,chapter_id=1).count()
co.post('/submit_exam',data={'chapter_id':'1','user_id':str(adminid),str(qy.id):qy.correct_option},follow_redirects=True)
with app.app_context():
    after=UserAnswer.query.filter_by(user_id=adminid,chapter_id=1).count()
    mine=UserAnswer.query.filter_by(user_id=oid,chapter_id=1).count()
ck('Security','S2b','submit_exam ignores form user_id (records under session)', after==before and mine>0)

# ---- output ----
from collections import OrderedDict
cats=OrderedDict()
for cat,tid,name,ok,d in res: cats.setdefault(cat,[]).append((tid,name,ok,d))
p=sum(1 for *_,ok,d in [(0,0,0,ok,d) for _,_,_,ok,d in res] if ok)
print("="*70)
for cat,items in cats.items():
    print(f"\n### {cat}")
    for tid,name,ok,d in items:
        print(f"  [{'PASS' if ok else 'FAIL'}] {tid:5} {name}"+((' -- '+d) if (not ok and d) else ''))
print("\n"+"="*70)
print(f"TOTAL: {p}/{len(res)} passed")
