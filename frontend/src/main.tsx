import React,{FormEvent,useEffect,useRef,useState} from 'react';
import {createRoot} from 'react-dom/client';
import {api,ApiError,dateLabel,Demo,message,Task,Workspace} from './api';
import {Payroll} from './Payroll';
import './style.css';

type Page='Overview'|'Team updates'|'Tasks'|'Feedback'|'Payroll';
const pages:Page[]=['Overview','Team updates','Tasks','Feedback','Payroll'];
const initials=(name:string)=>name.split(' ').map(x=>x[0]).join('').slice(0,2);
function Brand(){return <div className="brand"><span className="logomark" aria-hidden="true"><i/><i/><i/></span>StaffFlow</div>}
function Login({onLogin}:{onLogin:()=>Promise<void>}){
  const [demos,setDemos]=useState<Demo[]>([]),[busy,setBusy]=useState(false),[error,setError]=useState('');
  useEffect(()=>{api<Demo[]>('demo').then(setDemos).catch(e=>setError(message(e)))},[]);
  async function login(email:string,password:string){
    setBusy(true);setError('');
    try{await api('login','POST',{email,password});await onLogin()}catch(e){setError(message(e))}finally{setBusy(false)}
  }
  return <main className="signin"><section className="signinIntro"><Brand/><div><p className="eyebrow">Employee workspace</p><h1>Your team’s<br/>working day.</h1><p>Team updates, assigned tasks and shift feedback in one place.</p></div>
  <div className="sampleStrip"><span className="stack"><b>AM</b><b>ML</b><b>SC</b></span>Operations team</div></section>
  <section className="signinForm"><div className="formInner"><h2>Sign in to StaffFlow</h2>
  <form onSubmit={e=>{e.preventDefault();const f=new FormData(e.currentTarget);void login(String(f.get('email')),String(f.get('password')))}}><fieldset disabled={busy}>
  <label>Email address<input type="email" name="email" autoComplete="username" required/></label>
  <label>Password<input type="password" name="password" autoComplete="current-password" required/></label><button className="wide">Sign in</button></fieldset></form>
  {demos.length>0&&<><div className="divide">Try a demo account</div><div className="demoList">{demos.map(d=><button key={d.email} disabled={busy} className="demoChoice" onClick={()=>void login(d.email,d.password)}><span className="avatar">{initials(d.name)}</span><b>{d.name}</b><span>{d.label}</span></button>)}</div></>}
  {error&&<p role="alert">{error}</p>}</div></section></main>
}
function App(){
  const [w,setW]=useState<Workspace|null>(null),[ready,setReady]=useState(false),[page,setPage]=useState<Page>('Overview');
  const [error,setError]=useState(''),[notice,setNotice]=useState(''),[busy,setBusy]=useState(false),[filter,setFilter]=useState('All');
  const lock=useRef(false);
  async function load(){try{setW(await api<Workspace>('workspace'))}catch(e){if(e instanceof ApiError&&e.status===401){setW(null);setPage('Overview')}else throw e}}
  useEffect(()=>{load().catch(e=>setError(message(e))).finally(()=>setReady(true))},[]);
  async function act(action:()=>Promise<unknown>,success:string,form?:HTMLFormElement){
    if(lock.current)return;
    lock.current=true;setBusy(true);setError('');setNotice('');
    try{await action();await load();form?.reset();setNotice(success)}catch(e){setError(message(e));if(e instanceof ApiError&&e.status===401){setW(null);setPage('Overview')}}
    finally{lock.current=false;setBusy(false)}
  }
  function go(next:Page){setPage(next);setFilter('All');setNotice('');setError('')}
  if(!ready)return <main className="splash"><Brand/><p>Opening your workspace…</p></main>;
  if(!w)return <>{error&&<p role="alert">{error}</p>}<Login onLogin={async()=>{setError('');setNotice('');setPage('Overview');await load()}}/></>;
  const u=w.user, manager=u.role==='manager';
  function submit(e:FormEvent<HTMLFormElement>,path:string,success:string){
    e.preventDefault();const form=e.currentTarget, data:Record<string,FormDataEntryValue|number>=Object.fromEntries(new FormData(form));
    if(path==='tasks')data.assigned_to=Number(data.assigned_to);
    void act(()=>api(path,'POST',data),success,form);
  }
  const complete=(t:Task)=>void act(()=>api('tasks/'+t.id,'PATCH',{done:!t.done}),t.done?'Task reopened.':'Task completed.');
  const taskList=(items:Task[])=>items.length?<ul className="list">{items.map(t=><li key={t.id} className="taskRow">
    <button type="button" disabled={busy} className={'check '+(t.done?'on':'')} onClick={()=>complete(t)} aria-label={(t.done?'Reopen ':'Complete ')+t.title} aria-pressed={Boolean(t.done)}>{t.done?'✓':''}</button>
    <div><strong className={t.done?'finished':''}>{t.title}</strong><small>{t.assignee} · Due {dateLabel(t.due)}</small></div><span className={'tag '+(t.done?'open':'pending')}>{t.done?'Done':'Open'}</span></li>)}</ul>:<p className="empty">No tasks to show.</p>;
  const updates=(limit:number)=>w.updates.length?<div>{w.updates.slice(0,limit).map(p=><article className="post" key={p.id}><h3>{p.title}</h3><p>{p.body}</p><small>{p.author} · {dateLabel(p.created)}</small></article>)}</div>:<p className="empty">Team updates will appear here.</p>;
  const visiblePages=pages.filter(p=>p!=='Payroll'||u.payroll);
  return <div className="shell"><aside><Brand/><nav aria-label="Workspace">{visiblePages.map((p,i)=><button key={p} aria-current={page===p?'page':undefined} className={p===page?'selected':''} onClick={()=>go(p)}><span aria-hidden="true" className="navIcon">{['▦','▤','☑','◌','▥'][i]}</span>{p}</button>)}</nav>
  <div className="profile"><span className="avatar">{initials(u.name)}</span><div><strong>{u.name}</strong><small>{u.payroll?'Payroll':manager?'Manager':'Employee'}</small></div></div>
  <button className="signout" disabled={busy} onClick={()=>void act(()=>api('logout','POST'),'')}>Sign out</button></aside>
  <main className="work"><div className="topbar"><span>{u.team} workspace</span><time>{new Date().toLocaleDateString('en-GB',{weekday:'short',day:'numeric',month:'short',year:'numeric'})}</time></div>
  <div className="pageTitle"><div><h1>{page==='Overview'?'Team overview':page}</h1><p>{page==='Overview'?'Welcome back, '+u.name.split(' ')[0]+'.':page==='Team updates'?'News and handovers from your team manager.':page==='Tasks'?(manager?'Assign and track tasks across your team.':'Track the work assigned to you.'):page==='Feedback'?(manager?'Read feedback from your team.':'Share a note with your team manager.'):'Check deductions before payday.'}</p></div></div>
  {error&&<p role="alert">{error}</p>}{notice&&<p role="status" className="notice">{notice}</p>}
  {page==='Overview'&&<><section className="metrics cards" aria-label="Workspace summary">{[
    ['Open tasks',w.tasks.filter(t=>!t.done).length,'Tasks'],['Completed tasks',w.tasks.filter(t=>t.done).length,'Tasks'],['Team updates',w.updates.length,'Team updates']
  ].map(([label,count,target])=><button className="metric" key={label} onClick={()=>{go(target as Page);if(target==='Tasks')setFilter(label==='Open tasks'?'Open':'Done')}}><small>{label}</small><strong>{count}</strong></button>)}</section>
  <div className="dashboardGrid"><section className="card"><div className="sectionTitle"><h2>Open tasks</h2><button className="quiet" onClick={()=>go('Tasks')}>View tasks</button></div>{taskList(w.tasks.filter(t=>!t.done).slice(0,5))}</section>
  <section className="card"><div className="sectionTitle"><h2>Latest update</h2><button className="quiet" onClick={()=>go('Team updates')}>View updates</button></div>{updates(1)}</section></div></>}
  {page==='Team updates'&&<>{manager&&<section className="card"><h2>Post an update</h2><form onSubmit={e=>submit(e,'updates','Team update posted.')}><fieldset disabled={busy}><label>Title<input required maxLength={120} name="title"/></label><label>Message<textarea required maxLength={2000} name="body" rows={3}/></label><button>Post update</button></fieldset></form></section>}
  <section className="card"><h2>Team feed</h2>{updates(w.updates.length)}</section></>}
  {page==='Tasks'&&<>{manager&&<section className="card"><h2>Assign a task</h2><form onSubmit={e=>submit(e,'tasks','Task assigned.')}><fieldset disabled={busy}><label>Task name<input required maxLength={120} name="title"/></label><div className="two"><label>Assign to<select name="assigned_to" required defaultValue=""><option value="" disabled>Choose a team member</option>{w.people.map(p=><option key={p.id} value={p.id}>{p.name}</option>)}</select></label><label>Due date<input type="date" required name="due"/></label></div><button>Assign task</button></fieldset></form></section>}
  <section className="card"><div className="sectionTitle"><h2>{manager?'Team tasks':'My tasks'}</h2><label className="sr" htmlFor="filter">Filter tasks</label><select id="filter" value={filter} onChange={e=>setFilter(e.target.value)}>{['All','Open','Done'].map(s=><option key={s}>{s}</option>)}</select></div>{taskList(w.tasks.filter(t=>filter==='All'||(filter==='Done')===Boolean(t.done)))}</section></>}
  {page==='Feedback'&&<><section className="card"><h2>Send feedback</h2><form onSubmit={e=>submit(e,'feedback','Feedback sent.')}><fieldset disabled={busy}><label>Your message<textarea name="body" rows={3} required maxLength={2000}/></label><button>Send feedback</button></fieldset></form></section><section className="card"><h2>{manager?'Team feedback':'Your feedback'}</h2>
  {w.feedback.length?w.feedback.map(f=><article key={f.id} className="post"><p>{f.body}</p><small>{f.author} · {dateLabel(f.created)}</small></article>):<p className="empty">No feedback yet.</p>}</section></>}
  {page==='Payroll'&&u.payroll===1&&<Payroll/>}</main></div>
}
createRoot(document.getElementById('root')!).render(<App/>);
