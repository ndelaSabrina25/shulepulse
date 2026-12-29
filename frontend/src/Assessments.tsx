import { useEffect, useMemo, useState } from "react";
import type { FormEvent } from "react";

type SchoolClass = { id:number; name:string; academic_year:number; stream:string };
type Learner = { id:number; assessment_number:string; first_name:string; last_name:string; school_class:number; is_active:boolean };
type Subject = { id:number; code:string; name:string; is_active:boolean };
type Band = { id:number; label:string; minimum_score:string; maximum_score:string; description:string };
type Scale = { id:number; name:string; scale_type:string; bands:Band[] };
type Assessment = { id:number; title:string; school_class:number; class_name:string; subject:number; subject_name:string; grading_scale:number; grading_scale_name:string; academic_year:number; term:string; assessment_date:string; maximum_score:string; result_count:number; submission_status:"DRAFT"|"SUBMITTED"|"APPROVED"|"REOPENED"; submitted_at:string|null };
type Result = { id:number; student:number; student_name:string; assessment_number:string; score:string; percentage:string; grade:string|null; grade_description:string|null };
type CalendarTerm = { id:number; name:string; label:string; starts_on:string|null; ends_on:string|null; is_current:boolean };
type CalendarYear = { id:number; year:number; is_active:boolean; terms:CalendarTerm[] };
type Submission = { status:"DRAFT"|"SUBMITTED"|"APPROVED"|"REOPENED"; submitted_at:string|null; reviewed_at:string|null; administrator_note:string; marks_count:number };

type Props = { token:string; workspaceId:number; isAdmin:boolean; classes:SchoolClass[]; learners:Learner[]; subjects:Subject[] };

export default function Assessments({token,workspaceId,isAdmin,classes,learners,subjects}:Props) {
 const [assessments,setAssessments]=useState<Assessment[]>([]);
 const [scales,setScales]=useState<Scale[]>([]);
 const [calendar,setCalendar]=useState<CalendarYear[]>([]);
 const [selected,setSelected]=useState("");
 const [results,setResults]=useState<Result[]>([]);
 const [submission,setSubmission]=useState<Submission|null>(null);
 const [marks,setMarks]=useState<Record<number,string>>({});
 const [comments,setComments]=useState<Record<number,string>>({});
 const [form,setForm]=useState({title:"",school_class:"",subject:"",grading_scale:"",term:"TERM_1",assessment_date:new Date().toISOString().slice(0,10),maximum_score:"100"});
 const [loading,setLoading]=useState(false),[saving,setSaving]=useState(false),[error,setError]=useState(""),[notice,setNotice]=useState("");

 async function api<T>(path:string,options:RequestInit={}):Promise<T>{
  const response=await fetch((import.meta.env.VITE_API_BASE_URL||"http://127.0.0.1:8000/api").replace(/\/$/,"")+path,{...options,headers:{"Content-Type":"application/json",Authorization:"Basic "+token,"X-Workspace-ID":String(workspaceId),...options.headers}});
  if(!response.ok){let detail="Request failed ("+response.status+")";try{const body=await response.json();detail=Object.entries(body).map(([k,v])=>k+": "+String(Array.isArray(v)?v.map(x=>typeof x==="object"?JSON.stringify(x):x).join(", "):typeof v==="object"?JSON.stringify(v):v)).join(" · ")||detail;}catch{}throw new Error(detail);}
  if(response.status===204)return undefined as T;
  return response.json() as Promise<T>;
 }
 async function loadAssessments(){
  setLoading(true);setError("");
  try{const [a,s,years]=await Promise.all([api<Assessment[]>("/assessments/"),api<Scale[]>("/grading-scales/"),api<CalendarYear[]>("/academic-calendar/")]);setAssessments(a);setScales(s);setCalendar(years);if(!form.grading_scale&&s.length)setForm(f=>({...f,grading_scale:String(s[0].id)}));}
  catch(e){setError(e instanceof Error?e.message:"Could not load assessments.");}
  finally{setLoading(false);}
 }
 useEffect(()=>{void loadAssessments();},[token,workspaceId]);
 const activeAssessment=assessments.find(a=>String(a.id)===selected);
 const selectedScale=scales.find(s=>s.id===Number(form.grading_scale));
 const classLearners=useMemo(()=>activeAssessment?learners.filter(l=>l.is_active&&l.school_class===activeAssessment.school_class):[],[learners,activeAssessment]);
 const createClass=classes.find(c=>String(c.id)===form.school_class);
 const activeSubjects=subjects.filter(s=>s.is_active);
 const activeClasses=classes;
 const classCalendar=calendar.find(y=>y.year===createClass?.academic_year);
 const termOptions=classCalendar?.terms??[{id:1,name:"TERM_1",label:"Term 1",starts_on:null,ends_on:null,is_current:false},{id:2,name:"TERM_2",label:"Term 2",starts_on:null,ends_on:null,is_current:false},{id:3,name:"TERM_3",label:"Term 3",starts_on:null,ends_on:null,is_current:false}];
 const selectedScaleForMarks=scales.find(s=>s.id===activeAssessment?.grading_scale);

 async function chooseAssessment(id:string){
  setSelected(id);setResults([]);setMarks({});setComments({});setError("");setNotice("");
  if(!id)return;
  try{const [data,status,learnerComments]=await Promise.all([api<Result[]>("/assessments/"+id+"/results/"),api<Submission>("/assessments/"+id+"/submission/"),api<{student:number;comment:string}[]>("/assessments/"+id+"/learner-comments/")]);setResults(data);setSubmission(status);setMarks(Object.fromEntries(data.map(r=>[r.student,String(r.score)])));setComments(Object.fromEntries(learnerComments.map(item=>[item.student,item.comment])));}
  catch(e){setError(e instanceof Error?e.message:"Could not load marks.");}
 }
 async function createAssessment(e:FormEvent){
  e.preventDefault();setSaving(true);setError("");setNotice("");
  try{
   const created=await api<Assessment>("/assessments/",{method:"POST",body:JSON.stringify({...form,school_class:Number(form.school_class),subject:Number(form.subject),grading_scale:Number(form.grading_scale),academic_year:createClass?.academic_year??new Date().getFullYear(),maximum_score:Number(form.maximum_score)})});
   setNotice("Assessment created. You can now enter learner marks.");await loadAssessments();await chooseAssessment(String(created.id));setForm(f=>({...f,title:""}));
  }catch(e){setError(e instanceof Error?e.message:"Could not create assessment.");}
  finally{setSaving(false);}
 }
 async function saveSubjectComments(){
  if(!activeAssessment)return;
  setSaving(true);setError("");setNotice("");
  try{await api("/assessments/"+activeAssessment.id+"/learner-comments/",{method:"POST",body:JSON.stringify({comments:classLearners.map(learner=>({student:learner.id,comment:comments[learner.id]??""}))})});setNotice("Learning-area teacher comments saved.");}
  catch(e){setError(e instanceof Error?e.message:"Could not save teacher comments.");}
  finally{setSaving(false);}
 }
 async function submitMarks(){
  if(!activeAssessment)return;
  setSaving(true);setError("");setNotice("");
  try{const status=await api<Submission>("/assessments/"+activeAssessment.id+"/submission/",{method:"POST",body:JSON.stringify({})});setSubmission(status);setNotice("Marks submitted to the school administrator for verification.");await loadAssessments();}
  catch(e){setError(e instanceof Error?e.message:"Could not submit marks.");}
  finally{setSaving(false);}
 }
 async function reviewMarks(decision:"APPROVE"|"REOPEN"){
  if(!activeAssessment)return;
  setSaving(true);setError("");setNotice("");
  try{const status=await api<Submission>("/assessments/"+activeAssessment.id+"/review/",{method:"POST",body:JSON.stringify({decision})});setSubmission(status);setNotice(decision==="APPROVE"?"Marks approved.":"Marks reopened for correction.");await loadAssessments();}
  catch(e){setError(e instanceof Error?e.message:"Could not update mark status.");}
  finally{setSaving(false);}
 }
 async function saveMarks(){
  if(!activeAssessment)return;
  const submitted=Object.entries(marks).filter(([,score])=>score.trim()!=="").map(([student,score])=>({student:Number(student),score:Number(score)}));
  if(!submitted.length){setError("Enter at least one learner mark before saving.");return;}
  setSaving(true);setError("");setNotice("");
  try{const saved=await api<Result[]>("/assessments/"+activeAssessment.id+"/results/",{method:"POST",body:JSON.stringify({results:submitted})});setResults(saved);setMarks(Object.fromEntries(saved.map(r=>[r.student,String(r.score)])));setNotice("Marks saved. Grades and percentages have been calculated.");await loadAssessments();const status=await api<Submission>("/assessments/"+activeAssessment.id+"/submission/");setSubmission(status);}
  catch(e){setError(e instanceof Error?e.message:"Could not save marks.");}
  finally{setSaving(false);}
 }
 function previewGrade(raw:string){
  if(!activeAssessment||raw.trim()==="")return "—";
  const score=Number(raw),max=Number(activeAssessment.maximum_score);
  if(!Number.isFinite(score)||score<0||score>max||max<=0)return "Invalid";
  const pct=score/max*100;
  return selectedScaleForMarks?.bands.find(b=>pct>=Number(b.minimum_score)&&pct<=Number(b.maximum_score))?.label??"—";
 }
 return <div className="assessment-workspace">
  {error&&<div className="error-message api-message">{error}</div>}{notice&&<div className="success-message">{notice}</div>}
  {isAdmin&&<section className="panel form-panel"><div className="assessment-section-heading"><div><h2>Create an assessment</h2><p>Set the class, subject, term and grading scale before entering marks.</p></div></div>
   <form className="data-form" onSubmit={createAssessment}>
    <label>Assessment title<input value={form.title} onChange={e=>setForm({...form,title:e.target.value})} placeholder="e.g. End of Term Examination" required/></label>
    <label>Class / stream<select value={form.school_class} onChange={e=>{const nextClass=activeClasses.find(c=>String(c.id)===e.target.value);const year=calendar.find(y=>y.year===nextClass?.academic_year);setForm({...form,school_class:e.target.value,term:year?.terms.find(t=>t.is_current)?.name??"TERM_1"});}} required><option value="">Select class</option>{activeClasses.map(c=><option key={c.id} value={c.id}>{c.name} {c.stream?c.stream+" ":""}({c.academic_year})</option>)}</select></label>
    <label>Subject<select value={form.subject} onChange={e=>setForm({...form,subject:e.target.value})} required><option value="">Select subject</option>{activeSubjects.map(s=><option key={s.id} value={s.id}>{s.name}</option>)}</select></label>
    <label>Grading scale<select value={form.grading_scale} onChange={e=>setForm({...form,grading_scale:e.target.value})} required><option value="">Select grading scale</option>{scales.map(s=><option key={s.id} value={s.id}>{s.name}</option>)}</select></label>
    <label>Term<select value={form.term} onChange={e=>setForm({...form,term:e.target.value})}>{termOptions.map(term=><option key={term.id} value={term.name}>{term.label}{term.is_current?" · Current":""}</option>)}</select></label>
    <label>Assessment date<input type="date" value={form.assessment_date} onChange={e=>setForm({...form,assessment_date:e.target.value})} required/></label>
    <label>Maximum score<input type="number" min="0.01" step="0.01" value={form.maximum_score} onChange={e=>setForm({...form,maximum_score:e.target.value})} required/></label>
    <div className="form-actions"><button className="primary-button" disabled={saving||!classes.length||!activeSubjects.length||!scales.length}>{saving?"Please wait…":"Create assessment"}</button></div>
   </form>
   {!classes.length||!activeSubjects.length||!scales.length?<p className="form-hint">Add at least one class, one active subject and a grading scale before creating an assessment.</p>:selectedScale&&<p className="form-hint">Selected grading scale: {selectedScale.name} · {selectedScale.bands.length} grade bands.</p>}
  </section>}
  <section className="panel form-panel"><div className="assessment-section-heading"><div><h2>Enter learner marks</h2><p>Select an assessment to load its class list and enter scores.</p></div><span className="connected-tag">{assessments.length} assessments</span></div>
   <div className="assessment-select-row"><label>Select assessment<select value={selected} onChange={e=>void chooseAssessment(e.target.value)}><option value="">Choose an assessment</option>{assessments.map(a=><option key={a.id} value={a.id}>{a.title} · {a.subject_name} · {a.class_name}</option>)}</select></label><button type="button" className="secondary-button" onClick={()=>void loadAssessments()}>Refresh list</button></div>
   {activeAssessment&&<><div className="assessment-meta"><span><b>Class:</b> {activeAssessment.class_name}</span><span><b>Subject:</b> {activeAssessment.subject_name}</span><span><b>Maximum:</b> {activeAssessment.maximum_score}</span><span><b>Scale:</b> {activeAssessment.grading_scale_name}</span></div>
    <div className="assessment-meta"><span><b>Marks status:</b> {submission?.status??"DRAFT"}</span>{submission?.submitted_at&&<span><b>Submitted:</b> {new Date(submission.submitted_at).toLocaleString()}</span>}{submission?.administrator_note&&<span><b>Admin note:</b> {submission.administrator_note}</span>}</div>
    <div className="table-scroll"><table className="marks-table"><thead><tr><th>ASSESSMENT NO.</th><th>LEARNER</th><th>MARK / {activeAssessment.maximum_score}</th><th>PERCENTAGE</th><th>GRADE</th><th>TEACHER'S COMMENT</th></tr></thead><tbody>{classLearners.map(l=>{const raw=marks[l.id]??"";const n=Number(raw);const valid=raw.trim()!==""&&Number.isFinite(n)&&n>=0&&n<=Number(activeAssessment.maximum_score);return <tr key={l.id}><td>{l.assessment_number}</td><td>{l.first_name} {l.last_name}</td><td><input className="mark-input" aria-label={"Mark for "+l.first_name+" "+l.last_name} type="number" min="0" max={activeAssessment.maximum_score} step="0.01" placeholder="—" value={raw} disabled={!isAdmin&&submission?.status==="APPROVED"} onChange={e=>setMarks(m=>({...m,[l.id]:e.target.value}))}/></td><td>{valid?(n/Number(activeAssessment.maximum_score)*100).toFixed(2)+"%":"—"}</td><td><span className="grade-preview">{previewGrade(raw)}</span></td><td><textarea aria-label={"Teacher comment for "+l.first_name+" "+l.last_name} rows={2} value={comments[l.id]??""} placeholder="Comment on this learner's progress…" onChange={e=>setComments(current=>({...current,[l.id]:e.target.value}))}/></td></tr>})}{!classLearners.length&&<tr><td colSpan={6} className="empty">No active learners are registered in this class.</td></tr>}</tbody></table></div>
    <div className="marks-footer"><span>{Object.values(marks).filter(v=>v.trim()!=="").length} marks entered · Status: {submission?.status??"DRAFT"}</span><div className="form-actions"><button className="secondary-button" onClick={()=>void saveMarks()} disabled={saving||!classLearners.length||(!isAdmin&&submission?.status==="APPROVED")}>{saving?"Saving…":"Save marks"}</button><button className="secondary-button" onClick={()=>void saveSubjectComments()} disabled={saving||!classLearners.length}>{saving?"Saving…":"Save teacher comments"}</button>{!isAdmin&&<button className="primary-button" onClick={()=>void submitMarks()} disabled={saving||!results.length||submission?.status==="SUBMITTED"||submission?.status==="APPROVED"}>Submit for verification</button>}{isAdmin&&submission?.status==="SUBMITTED"&&<button className="primary-button" onClick={()=>void reviewMarks("APPROVE")} disabled={saving}>Approve marks</button>}{isAdmin&&(submission?.status==="SUBMITTED"||submission?.status==="APPROVED")&&<button className="secondary-button" onClick={()=>void reviewMarks("REOPEN")} disabled={saving}>Reopen for correction</button>}</div></div>
    {results.length>0&&<p className="form-hint">Last saved: {results.length} learner result(s). Grades shown above are calculated from the selected grading scale. {submission?.status==="SUBMITTED"?"You may still correct these marks while they await administrator approval.":submission?.status==="APPROVED"?"These marks are locked after approval; ask an administrator to reopen them if a correction is needed.":""}</p>}
   </>}
  </section>
  <section className="panel"><h2>Assessment register</h2><div className="table-scroll"><table><thead><tr><th>ASSESSMENT</th><th>CLASS</th><th>SUBJECT</th><th>TERM</th><th>DATE</th><th>MARKS</th><th>STATUS</th></tr></thead><tbody>{assessments.map(a=><tr key={a.id}><td>{a.title}</td><td>{a.class_name}</td><td>{a.subject_name}</td><td>{a.term.replace("_"," ")}</td><td>{a.assessment_date}</td><td>{a.result_count}</td><td>{a.submission_status}</td></tr>)}{!assessments.length&&<tr><td colSpan={7} className="empty">{loading?"Loading assessments…":"No assessments created yet."}</td></tr>}</tbody></table></div></section>
 </div>;
}
