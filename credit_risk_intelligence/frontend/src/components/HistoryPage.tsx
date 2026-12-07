import { useEffect, useRef, useState } from 'react';
import { api } from '../api';
import { CONFIG, type Assessment, type HistoryList, type StorageAvailability } from '../contract';
import { Results, percent } from './Results';

export function HistoryPage() {
  const [status,setStatus]=useState<StorageAvailability|null>(null),[list,setList]=useState<HistoryList|null>(null);
  const [value,setValue]=useState<Assessment|null>(null),[selected,setSelected]=useState(''),[error,setError]=useState(''),[notice,setNotice]=useState('');
  const [loading,setLoading]=useState(false),[detailLoading,setDetailLoading]=useState(false),[confirm,setConfirm]=useState(false),[offset,setOffset]=useState(0),[revision,setRevision]=useState(0);
  const sequence=useRef(0),mounted=useRef(true),heading=useRef<HTMLHeadingElement>(null);
  useEffect(()=>{heading.current?.focus();mounted.current=true;return()=>{mounted.current=false;++sequence.current;};},[]);
  useEffect(()=>{
    if(!list?.items.length)return;
    const next=Math.min(...list.items.map(row=>Date.parse(row.storage_status.expires_at!)));
    const timer=setTimeout(()=>{++sequence.current;setValue(null);setSelected('');setRevision(v=>v+1);},Math.max(0,next-Date.now()+20));
    return()=>clearTimeout(timer);
  },[list]);
  useEffect(()=>{
    let active=true;const controller=new AbortController();++sequence.current;
    setLoading(true);setList(null);setValue(null);setSelected('');setConfirm(false);setError('');setDetailLoading(false);
    (async()=>{try {const s=await api.storage(controller.signal);if(!active)return;setStatus(s);if(!s.enabled||!s.available)throw new Error(s.enabled?'Local PostgreSQL is unavailable. No history is shown.':'Local PostgreSQL storage is disabled. No history is shown.');
      const l=await api.history(offset,controller.signal);if(active)setList(l);
    }catch(e){if(active)setError(e instanceof Error?e.message:'Saved history unavailable.');}finally{if(active)setLoading(false);}})();
    return()=>{active=false;controller.abort();};
  },[offset,revision]);
  async function open(id:string) {
    const current=++sequence.current;setSelected(id);setValue(null);setConfirm(false);setError('');setNotice('');setDetailLoading(true);
    try{const result=await api.savedAssessment(id);if(mounted.current&&current===sequence.current)setValue(result);}
    catch(e){if(mounted.current&&current===sequence.current)setError(e instanceof Error?e.message:'Saved result unavailable. It may have expired or been deleted.');}
    finally{if(mounted.current&&current===sequence.current)setDetailLoading(false);}
  }
  async function remove() {
    if(!value||!confirm)return;const id=value.assessment_id,current=++sequence.current;setDetailLoading(true);setError('');
    try{await api.deleteAssessment(id);if(mounted.current&&current===sequence.current){setValue(null);setSelected('');setConfirm(false);setNotice('Assessment and all contributions deleted. Retry suppression metadata remains until the original expiry.');setRevision(v=>v+1);}}
    catch(e){if(mounted.current&&current===sequence.current){setValue(null);setConfirm(false);setError(e instanceof Error?e.message:'Deletion could not be confirmed. Reload history to check.');}}
    finally{if(mounted.current&&current===sequence.current)setDetailLoading(false);}
  }
  async function maintain() {
    const current=++sequence.current;setValue(null);setSelected('');setDetailLoading(true);setError('');
    try{const n=await api.maintainHistory();if(mounted.current&&current===sequence.current){setNotice(`Expired-record maintenance complete: ${n} assessments removed.`);setRevision(v=>v+1);}}
    catch(e){if(mounted.current&&current===sequence.current)setError(e instanceof Error?e.message:'Maintenance could not be confirmed.');}
    finally{if(mounted.current&&current===sequence.current)setDetailLoading(false);}
  }
  return <div className="integrated-page"><div className="page-heading"><div><p className="eyebrow">Optional local PostgreSQL history</p><h1 ref={heading} tabIndex={-1}>Saved assessments</h1><p>Reopen or delete results you chose to save. This is separate from the historical demonstration catalogue.</p></div><a href="#main" className="secondary">Back to assessments</a></div>
      <div className="scope-banner"><p><strong>24-hour output-only retention.</strong> Only explicitly opted-in fictional/manual tests and approved demonstration assessments belong here. Manual predictor values are not stored. Expired results are hidden; physical deletion runs at backend startup, every 60 seconds while available, or through maintenance below. No background maintenance runs while the app is stopped. This local prototype has no user accounts; anyone with access to this computer can access its saved history.</p></div>
      <p role="status">{loading?'Loading saved history…':status?.available?'Local PostgreSQL available · 24-hour policy':'Saved history unavailable'}</p>
      <div className="history-actions"><button className="secondary" disabled={loading||detailLoading} onClick={()=>{setNotice('');setRevision(v=>v+1);}}>Reload saved history</button><button className="secondary" disabled={loading||detailLoading||!status?.available} onClick={()=>void maintain()}>Remove expired records</button></div>
      {error&&<div className="connection-error" role="alert">{error} No unverified saved result is displayed.</div>}{notice&&<p role="status">{notice}</p>}
      {list&&<section className="card history-panel"><h2>Unexpired saved results</h2><p>{list.total} {list.total===1?'record':'records'} · Newest first · Up to 20 per page · No saved input forms</p>{!list.items.length?<p>No saved assessments on this page. Return to Assess and explicitly opt in to save a fictional test or approved demonstration.</p>:<div className="table-scroll history-table" role="region" aria-label="Saved assessment history" tabIndex={0}><table className="contributions"><caption>Saved outputs · Human review support only</caption><thead><tr><th scope="col">Assessment</th><th scope="col">Mode / model</th><th scope="col">Estimate / review flag</th><th scope="col">Created / expires</th><th scope="col">Action</th></tr></thead><tbody>{list.items.map(row=><tr key={row.assessment_id}><th scope="row" data-label="Assessment"><span className="history-id">{row.assessment_id}</span></th><td data-label="Mode / model">{row.mode} · {row.bundle_id===CONFIG.F6.bundle?'F6':'F4'}{row.case_id&&<small className="source-key">Case {row.case_id}</small>}</td><td data-label="Estimate / review flag">{percent(row.probability)} · {row.predicted_class===1?'Flagged for review':'Not flagged'}</td><td data-label="Created / expires">{new Date(row.storage_status.created_at!).toLocaleString()}<br/>{new Date(row.storage_status.expires_at!).toLocaleString()}</td><td data-label="Action"><button className="text-button" aria-pressed={selected===row.assessment_id} disabled={detailLoading} onClick={()=>void open(row.assessment_id)}>View result <span className="sr-only">{row.assessment_id}</span></button></td></tr>)}</tbody></table></div>}
        <div className="history-actions"><button className="secondary" disabled={loading||detailLoading||offset===0} onClick={()=>setOffset(Math.max(0,offset-20))}>Previous page</button><button className="secondary" disabled={loading||detailLoading||offset+20>=list.total||offset>=480} onClick={()=>setOffset(offset+20)}>Next page</button></div></section>}
      {detailLoading&&<p role="status">Verifying saved result or storage action…</p>}
      {value&&<><Results value={value} model={value.bundle_id===CONFIG.F6.bundle?'F6':'F4'}/><section className="card history-panel"><h2>Delete this saved assessment</h2><p>Removes the result and all source contributions. Minimal retry suppression metadata remains until the original 24-hour expiry to prevent an accidental retry from restoring it.</p><label className="confirm-delete"><input type="checkbox" checked={confirm} disabled={detailLoading} onChange={e=>setConfirm(e.target.checked)}/> Confirm deletion of this assessment</label><p><button className="secondary" disabled={!confirm||detailLoading} onClick={()=>void remove()}>Delete saved assessment</button></p></section></>}
      <footer className="page-footer">Localhost academic prototype · Not a lending decision or production record system</footer>
    </div>;
}
