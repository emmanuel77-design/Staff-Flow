import React,{useState} from 'react';
import {api,message} from './api';
type Entry={employee_id:string;pay_period:string;expected_pence:number[];recorded_pence:number[];issues:string[]};
type Report={expected_total_pence:number;recorded_total_pence:number;review_count:number;rows:Entry[]};
const pounds=(v:number)=>new Intl.NumberFormat('en-GB',{style:'currency',currency:'GBP'}).format(v/100);
export function Payroll(){
  const [report,setReport]=useState<Report|null>(null);
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState('');
  async function compare(data?:FormData,corrected=false){
    setError('');setReport(null);setBusy(true);
    try{
      if(!data){
        data=new FormData();
        for(const key of ['expected','payroll']){
          const name=corrected && key==='payroll'?'corrected':key;
          const res=await fetch('/api/payroll/examples/'+name);
          if(!res.ok)throw new Error('Could not load the payroll sample.');
          data.append(key,await res.blob(),name+'.csv');
        }
      }
      setReport(await api<Report>('payroll/reconcile','POST',data));
    }catch(e){setError(message(e))}finally{setBusy(false)}
  }
  return <><section className="card"><h2>Compare deductions</h2><p>Upload one expected deduction and one payroll total per employee and month.</p>
    <form onSubmit={e=>{e.preventDefault();void compare(new FormData(e.currentTarget))}} onChange={()=>{setReport(null);setError('')}}><fieldset disabled={busy}><div className="two">
    <label>Expected deductions<input type="file" required name="expected" accept=".csv,text/csv"/></label>
    <label>Payroll export<input type="file" required name="payroll" accept=".csv,text/csv"/></label></div><div className="actions">
    <button>Compare files</button><button type="button" className="outline" onClick={()=>void compare()}>Try swapped deductions</button>
    <button type="button" className="quiet" onClick={()=>void compare(undefined,true)}>Try corrected payroll</button></div></fieldset></form>
    <details><summary>CSV format</summary><p>Use employee_id, pay_period and deduction_pence. Use YYYY-MM for the period and whole pence for the amount. Each file can contain up to 10,000 rows and 1 MB.</p></details>{error&&<p role="alert">{error}</p>}{busy&&<p role="status">Comparing files…</p>}</section>
    {report&&<section className="card" aria-live="polite"><h2>Comparison results</h2><div className="metrics">
    <div><small>Expected total</small><strong>{pounds(report.expected_total_pence)}</strong></div><div><small>Payroll total</small><strong>{pounds(report.recorded_total_pence)}</strong></div>
    <div><small>Rows to review</small><strong>{report.review_count}</strong></div></div>
    {report.rows.length===0?<p>No deductions in either file.</p>:<div className="scroll"><table><thead><tr>{['Employee','Month','Expected','Payroll','Result'].map(s=><th key={s}>{s}</th>)}</tr></thead><tbody>{report.rows.map(r=><tr key={JSON.stringify([r.employee_id,r.pay_period])}>
    <td>{r.employee_id}</td><td>{r.pay_period}</td><td>{r.expected_pence.map(pounds).join(', ')||'Missing'}</td><td>{r.recorded_pence.map(pounds).join(', ')||'Missing'}</td>
    <td>{r.issues.length?r.issues.join(', '):'Matched'}</td></tr>)}</tbody></table></div>}</section>}</>
}
