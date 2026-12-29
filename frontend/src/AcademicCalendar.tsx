import { useCallback, useEffect, useState } from "react";

type Term = { id:number; name:string; label:string; starts_on:string|null; ends_on:string|null; is_current:boolean };
type AcademicYear = { id:number; year:number; starts_on:string|null; ends_on:string|null; is_active:boolean; terms:Term[] };
type Props = { token:string; workspaceId:number };

const API=(import.meta.env.VITE_API_BASE_URL||"http://127.0.0.1:8000/api").replace(/\/$/,"");

export default function AcademicCalendar({token,workspaceId}:Props){
 const [years,setYears]=useState<AcademicYear[]>([]);
 const [year,setYear]=useState(String(new Date().getFullYear()));
 const [start,setStart]=useState("");
 const [end,setEnd]=useState("");
 const [error,setError]=useState("");
 const [notice,setNotice]=useState("");
 const [loading,setLoading]=useState(false);
 const [savingTerm,setSavingTerm]=useState<number|null>(null);

 const api=useCallback(async<T,>(path:string,options:RequestInit={}):Promise<T>=>{
  const response=await fetch(API+path,{...options,headers:{"Content-Type":"application/json",Authorization:"Basic "+token,"X-Workspace-ID":String(workspaceId),...options.headers}});
  if(!response.ok){let message="Request failed ("+response.status+")";try{message=JSON.stringify(await response.json());}catch{}throw new Error(message);}
  return response.json() as Promise<T>;
 },[token,workspaceId]);

 const load=useCallback(async()=>{
  setLoading(true);setError("");
  try{setYears(await api<AcademicYear[]>("/academic-calendar/"));}
  catch(e){setError(e instanceof Error?e.message:"Could not load academic calendar.");}
  finally{setLoading(false);}
 },[api]);
 useEffect(()=>{void load();},[load]);

 async function createYear(e:React.FormEvent){
  e.preventDefault();setError("");setNotice("");
  try{await api<AcademicYear>("/academic-calendar/",{method:"POST",body:JSON.stringify({year:Number(year),starts_on:start||null,ends_on:end||null,is_active:years.length===0})});setNotice("Academic year and its three terms have been created.");setStart("");setEnd("");await load();}
  catch(e){setError(e instanceof Error?e.message:"Could not create academic year.");}
 }
 async function activate(id:number){
  setError("");setNotice("");
  try{await api("/academic-years/"+id+"/activate/",{method:"POST",body:"{}"});setNotice("Active academic year updated.");await load();}
  catch(e){setError(e instanceof Error?e.message:"Could not activate academic year.");}
 }
 async function saveTerm(term:Term){
  setError("");setNotice("");setSavingTerm(term.id);
  try{await api("/academic-terms/"+term.id+"/",{method:"PATCH",body:JSON.stringify({starts_on:term.starts_on||null,ends_on:term.ends_on||null})});setNotice(term.label+" dates saved.");await load();}
  catch(e){setError(e instanceof Error?e.message:"Could not save term dates.");}
  finally{setSavingTerm(null);}
 }
 async function setCurrentTerm(id:number){
  setError("");setNotice("");
  try{await api("/academic-terms/"+id+"/",{method:"POST",body:"{}"});setNotice("Current term updated.");await load();}
  catch(e){setError(e instanceof Error?e.message:"Could not update current term.");}
 }
 function updateTerm(yearId:number,termId:number,field:"starts_on"|"ends_on",value:string){
  setYears(items=>items.map(item=>item.id!==yearId?item:{...item,terms:item.terms.map(term=>term.id!==termId?term:{...term,[field]:value||null})}));
 }

 return <div className="assessment-workspace">
  {error&&<div className="error-message api-message">{error}</div>}
  {notice&&<div className="success-message">{notice}</div>}
  <section className="panel form-panel">
   <h2>Create an academic year</h2>
   <p className="form-hint">Every academic year automatically includes Term 1, Term 2 and Term 3. Dates can be entered now or updated later.</p>
   <form className="data-form" onSubmit={createYear}>
    <label>Academic year<input type="number" min="2000" max="2100" value={year} onChange={e=>setYear(e.target.value)} required/></label>
    <label>Year starts (optional)<input type="date" value={start} onChange={e=>setStart(e.target.value)}/></label>
    <label>Year ends (optional)<input type="date" value={end} onChange={e=>setEnd(e.target.value)}/></label>
    <button className="primary-button" disabled={loading}>Create academic year</button>
   </form>
  </section>
  <section className="panel">
   <div className="panel-heading"><h2>Academic years and terms</h2><button className="secondary-button" onClick={()=>void load()}>Refresh</button></div>
   {loading&&!years.length?<p className="empty">Loading academic calendar…</p>:!years.length?<p className="empty">No academic years created yet.</p>:years.map(item=><article className="panel" key={item.id}>
    <div className="panel-heading"><div><h3>{item.year} {item.is_active&&<span className="connected-tag">Active year</span>}</h3><p className="form-hint">{item.starts_on||"Start date not set"} – {item.ends_on||"End date not set"}</p></div>{!item.is_active&&<button className="secondary-button" onClick={()=>void activate(item.id)}>Set as active year</button>}</div>
    <div className="table-scroll"><table><thead><tr><th>TERM</th><th>START DATE</th><th>END DATE</th><th>STATUS</th><th>ACTION</th></tr></thead><tbody>{item.terms.map(term=><tr key={term.id}>
     <td>{term.label}</td>
     <td><input aria-label={term.label+" start date"} type="date" value={term.starts_on||""} onChange={e=>updateTerm(item.id,term.id,"starts_on",e.target.value)}/></td>
     <td><input aria-label={term.label+" end date"} type="date" value={term.ends_on||""} onChange={e=>updateTerm(item.id,term.id,"ends_on",e.target.value)}/></td>
     <td>{term.is_current?"Current term":"—"}</td>
     <td><button className="table-action" disabled={savingTerm===term.id} onClick={()=>void saveTerm(term)}>{savingTerm===term.id?"Saving…":"Save dates"}</button>{!term.is_current&&<button className="table-action" onClick={()=>void setCurrentTerm(term.id)}>Set current</button>}</td>
    </tr>)}</tbody></table></div>
   </article>)}
  </section>
 </div>;
}
