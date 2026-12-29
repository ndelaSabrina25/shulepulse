import { useEffect, useState } from "react";
import type { FormEvent } from "react";

type Row = Record<string, unknown>;
type CalendarYear = {id:number;year:number;is_active:boolean;terms:{id:number;name:string;label:string;is_current:boolean}[]};
type Props = { page:string; token:string; classes:{id:number;name:string;academic_year:number}[]; learners:{id:number;first_name:string;last_name:string;assessment_number:string;school_class:number}[]; subjects:{id:number;name:string}[]; workspaceId?:number; isAdmin:boolean };

const API=(import.meta.env.VITE_API_BASE_URL||"http://127.0.0.1:8000/api").replace(/\/$/,"");
const endpoints:Record<string,string>={"Analytics":"/analytics/","Attendance":"/attendance/","Guardians":"/guardians/","Finance":"/finance/accounts/","Communication":"/announcements/","CBE Curriculum":"/strands/","Parent Portal":"/parent-portal/","Teacher Assignments":"/teacher-assignments/"};

export default function Modules({page,token,classes,learners,subjects,workspaceId,isAdmin}:Props){
 const [rows,setRows]=useState<Row[]>([]),[loading,setLoading]=useState(false),[error,setError]=useState(""),[notice,setNotice]=useState("");
 const [student,setStudent]=useState(""),[schoolClass,setSchoolClass]=useState(""),[day,setDay]=useState(new Date().toISOString().slice(0,10));
 const [status,setStatus]=useState("PRESENT"),[fullName,setFullName]=useState(""),[phone,setPhone]=useState(""),[email,setEmail]=useState(""),[relationship,setRelationship]=useState("");
 const [kind,setKind]=useState("PAYMENT"),[amount,setAmount]=useState(""),[description,setDescription]=useState(""),[year,setYear]=useState(String(new Date().getFullYear()));
 const [title,setTitle]=useState(""),[body,setBody]=useState(""),[published,setPublished]=useState(false);
 const [subject,setSubject]=useState(""),[code,setCode]=useState(""),[name,setName]=useState("");
 const [membership,setMembership]=useState(""),[assignmentClass,setAssignmentClass]=useState(""),[assignmentSubject,setAssignmentSubject]=useState("");
 const [teacherOptions,setTeacherOptions]=useState<{id:number;membership_id:number;username:string;email:string;first_name:string;last_name:string}[]>([]);
 const [reportLearner,setReportLearner]=useState(""),[reportClass,setReportClass]=useState(""),[reportYear,setReportYear]=useState(""),[reportTerm,setReportTerm]=useState("");
 const [classTeacherRemarks,setClassTeacherRemarks]=useState(""),[principalRemarks,setPrincipalRemarks]=useState("");
 const [guardianInvite,setGuardianInvite]=useState(""),[guardianUsername,setGuardianUsername]=useState(""),[guardianPassword,setGuardianPassword]=useState("");
 const [channel,setChannel]=useState("SMS"),[communicationMessage,setCommunicationMessage]=useState("");
 const [calendar,setCalendar]=useState<CalendarYear[]>([]),[analyticsYear,setAnalyticsYear]=useState(""),[analyticsTerm,setAnalyticsTerm]=useState("");
 const [analyticsData,setAnalyticsData]=useState<Row>({});

 async function api<T>(path:string,options:RequestInit={}):Promise<T>{
  const res=await fetch(API+path,{...options,headers:{"Content-Type":"application/json",Authorization:"Basic "+token,"X-Workspace-ID":String(workspaceId||""),...options.headers}});
  if(!res.ok){let message="Request failed ("+res.status+")";try{const data=await res.json();message=JSON.stringify(data);}catch{}throw new Error(message);}
  return res.json() as Promise<T>;
 }
 async function loadAnalytics(selectedYear?:string,selectedTerm=analyticsTerm){
  const years=await api<CalendarYear[]>("/academic-calendar/");
  setCalendar(years);
  const chosenYear=selectedYear===undefined?(analyticsYear||String(years.find(item=>item.is_active)?.year??"")):selectedYear;
  if(chosenYear!==analyticsYear)setAnalyticsYear(chosenYear);
  const params=new URLSearchParams();
  if(chosenYear)params.set("academic_year",chosenYear);
  if(selectedTerm)params.set("term",selectedTerm);
  const data=await api<Row>("/analytics/"+(params.toString()?"?"+params.toString():""));
  setAnalyticsData(data);
  setRows(Object.entries(data).map(([metric,value])=>({metric,value})));
 }
 async function load(){
  const endpoint=endpoints[page];if(!endpoint)return;
  setLoading(true);setError("");
  try{
   if(page==="Analytics"){
    await loadAnalytics();
   }else if(page==="Communication"){
    const [announcements,queue]=await Promise.all([api<Row[]>("/announcements/"),api<Row[]>("/communications/queue/")]);
    setRows([...announcements.map(x=>({...x,record_type:"Announcement"})),...queue.map(x=>({...x,record_type:"Message"}))]);
   }else if(page==="Parent Portal"){
    const data=await api<{children:Row[]}>("/parent-portal/");
    setRows(data.children.map(child=>({...((child.learner||{}) as Row),assessment_count:Array.isArray(child.assessments)?child.assessments.length:0,attendance:child.attendance,fees:child.fees,announcements:child.announcements})));
   }else{
    const data=await api<unknown>(endpoint);
    setRows(Array.isArray(data)?data:(data&&typeof data==="object"?Object.entries(data as Row).map(([key,value])=>({metric:key,value})):[]));
   }
  }catch(e){setError(e instanceof Error?e.message:"Could not load module data.");}
  finally{setLoading(false);}
 }
 useEffect(()=>{void load();},[page,token,workspaceId]);
 useEffect(()=>{if(page==="Reports"){api<CalendarYear[]>("/academic-calendar/").then(items=>{setCalendar(items);setReportYear(String(items.find(item=>item.is_active)?.year??""));}).catch(e=>setError(e instanceof Error?e.message:"Could not load academic years."));}},[page,token,workspaceId]);
 useEffect(()=>{if(page==="Reports"&&reportLearner&&reportYear&&reportTerm){const query="?academic_year="+encodeURIComponent(reportYear)+"&term="+encodeURIComponent(reportTerm);api<{class_teacher_remarks:string;principal_remarks:string}[]>("/reports/learners/"+reportLearner+"/remarks/"+query).then(items=>{const item=items[0];setClassTeacherRemarks(item?.class_teacher_remarks??"");setPrincipalRemarks(item?.principal_remarks??"");}).catch(e=>setError(e instanceof Error?e.message:"Could not load report remarks."));}else{setClassTeacherRemarks("");setPrincipalRemarks("");}},[page,reportLearner,reportYear,reportTerm,token,workspaceId]);
 useEffect(()=>{if(page==="Teacher Assignments"&&workspaceId){api<{id:number;membership_id:number;username:string;email:string;first_name:string;last_name:string}[]>(`/workspaces/${workspaceId}/teachers/`).then(setTeacherOptions).catch(e=>setError(e instanceof Error?e.message:"Could not load teachers."));}},[page,token,workspaceId]);
 async function submit(e:FormEvent){
  e.preventDefault();setError("");setNotice("");
  try{
   if(page==="Attendance"){
    if(!schoolClass||!student)throw new Error("Choose a class and learner.");
    await api("/attendance/",{method:"POST",body:JSON.stringify({school_class:Number(schoolClass),date:day,records:[{student:Number(student),status}]})});
   }else if(page==="Guardians"){
    const created=await api<{id:number}>("/guardians/",{method:"POST",body:JSON.stringify({student:Number(student),full_name:fullName,phone_number:phone,email,relationship})});
    setGuardianInvite(String(created.id));setGuardianUsername("");setGuardianPassword("");
   }else if(page==="Finance"){
    await api("/finance/accounts/",{method:"POST",body:JSON.stringify({student:Number(student),academic_year:Number(year),kind,amount:Number(amount),description,date:day})});
   }else if(page==="Communication"){
    await api("/announcements/",{method:"POST",body:JSON.stringify({title,body,published})});
   }else if(page==="CBE Curriculum"){
    await api("/strands/",{method:"POST",body:JSON.stringify({subject:Number(subject),code,name})});
   }else if(page==="Teacher Assignments"){
    await api("/teacher-assignments/",{method:"POST",body:JSON.stringify({membership:Number(membership),school_class:Number(assignmentClass),subject:Number(assignmentSubject)})});
   }
   setNotice("Saved successfully.");await load();
  }catch(e){setError(e instanceof Error?e.message:"Could not save this record.");}
 }

 async function downloadClassReport(format:"csv"|"pdf"="csv"){
  if(!reportClass){setError("Choose a class first.");return;}
  try{const params=new URLSearchParams();if(reportYear)params.set("academic_year",reportYear);if(reportTerm)params.set("term",reportTerm);if(format==="pdf")params.set("output","pdf");const query=params.toString();const res=await fetch(API+"/reports/classes/"+reportClass+"/"+(query?"?"+query:""),{headers:{Authorization:"Basic "+token,"X-Workspace-ID":String(workspaceId||"")}});
   if(!res.ok)throw new Error("Could not generate class report ("+res.status+").");
   const blob=await res.blob();const url=URL.createObjectURL(blob);const a=document.createElement("a");a.href=url;a.download="shulepulse-class-report."+format;a.click();URL.revokeObjectURL(url);
  }catch(e){setError(e instanceof Error?e.message:"Class report download failed.");}
 }
 async function inviteGuardian(e:FormEvent){
  e.preventDefault();setError("");setGuardianPassword("");
  try{const result=await api<{temporary_password:string}>("/guardians/"+guardianInvite+"/invite/",{method:"POST",body:JSON.stringify({username:guardianUsername})});setGuardianPassword(result.temporary_password);setNotice("Parent portal account created. Share the temporary password securely.");}
  catch(e){setError(e instanceof Error?e.message:"Could not create parent portal account.");}
 }
 async function queueCommunication(e:FormEvent){
  e.preventDefault();setError("");setNotice("");
  try{const result=await api<{queued:number;delivery:string}>("/communications/queue/",{method:"POST",body:JSON.stringify({channel,message:communicationMessage})});setNotice(result.queued+" message(s) queued. "+result.delivery);setCommunicationMessage("");}
  catch(e){setError(e instanceof Error?e.message:"Could not queue communication.");}
 }
 async function saveReportRemarks(){
  if(!reportLearner||!reportYear||!reportTerm){setError("Choose a learner, academic year and term before saving remarks.");return;}
  setError("");setNotice("");
  try{await api("/reports/learners/"+reportLearner+"/remarks/?academic_year="+reportYear+"&term="+reportTerm,{method:"POST",body:JSON.stringify({academic_year:Number(reportYear),term:reportTerm,class_teacher_remarks:classTeacherRemarks,...(isAdmin?{principal_remarks:principalRemarks}:{})})});setNotice("Learner report remarks saved.");}
  catch(e){setError(e instanceof Error?e.message:"Could not save report remarks.");}
 }
 async function downloadReport(){
  if(!reportLearner){setError("Choose a learner first.");return;}
  setError("");
  try{const params=new URLSearchParams();if(reportYear)params.set("academic_year",reportYear);if(reportTerm)params.set("term",reportTerm);const query=params.toString();const res=await fetch(API+"/reports/learners/"+reportLearner+"/"+(query?"?"+query:""),{headers:{Authorization:"Basic "+token,"X-Workspace-ID":String(workspaceId||"")}});
   if(!res.ok)throw new Error("Could not generate learner report ("+res.status+").");
   const blob=await res.blob();const url=URL.createObjectURL(blob);const a=document.createElement("a");a.href=url;a.download="shulepulse-learner-transcript.pdf";a.click();URL.revokeObjectURL(url);
  }catch(e){setError(e instanceof Error?e.message:"Report download failed.");}
 }
 const label=(key:string)=>key.replace(/_/g," ");
 const renderRows=()=>rows.length?<div className="table-scroll"><table><thead><tr>{Array.from(new Set(rows.flatMap(row=>Object.keys(row)))).map(k=><th key={k}>{label(k)}</th>)}</tr></thead><tbody>{rows.map((row,i)=><tr key={String(row.id??i)}>{Array.from(new Set(rows.flatMap(item=>Object.keys(item)))).map(k=><td key={k}>{typeof row[k]==="object"?JSON.stringify(row[k]):String(row[k]??"—")}</td>)}</tr>)}</tbody></table></div>:<p className="empty">{loading?"Loading…":"No records available yet."}</p>;
 const cbeDistribution=(analyticsData.cbe_assessment_distribution||{}) as Record<string,number>;
 const missingMarkRows=Array.isArray(analyticsData.missing_marks)?analyticsData.missing_marks as Row[]:[];
 const learningAreaRows=Array.isArray(analyticsData.by_learning_area)?analyticsData.by_learning_area as Row[]:[];
 const classRows=Array.isArray(analyticsData.by_class)?analyticsData.by_class as Row[]:[];
 return <div className="assessment-workspace">
  {error&&<div className="error-message api-message">{error}</div>}{notice&&<div className="success-message">{notice}</div>}
  {page==="Analytics"&&<section className="panel"><div className="panel-heading"><h2>School performance analytics</h2><button className="secondary-button" onClick={()=>void load()}>Refresh</button></div><div className="data-form"><label>Academic year<select value={analyticsYear} onChange={e=>{setAnalyticsYear(e.target.value);void loadAnalytics(e.target.value,analyticsTerm).catch(err=>setError(err instanceof Error?err.message:"Could not load analytics."));}}><option value="">All academic years</option>{calendar.map(item=><option key={item.id} value={item.year}>{item.year}{item.is_active?" · Active":""}</option>)}</select></label><label>Term<select value={analyticsTerm} onChange={e=>{setAnalyticsTerm(e.target.value);void loadAnalytics(analyticsYear,e.target.value).catch(err=>setError(err instanceof Error?err.message:"Could not load analytics."));}}><option value="">All three terms</option><option value="TERM_1">Term 1</option><option value="TERM_2">Term 2</option><option value="TERM_3">Term 3</option></select></label></div><p className="form-hint">Results are grouped by learning area and class. Average percentage is calculated from each learner's score as a percentage of that assessment's maximum mark, making assessments with different maximum marks more comparable. Raw score averages are also shown for reference. CBE levels count individual assessment entries, not unique learners or an official overall learner placement.</p><h3>CBE assessment-level distribution</h3><div className="table-scroll"><table><thead><tr><th>Level</th><th>Recorded entries</th></tr></thead><tbody>{Object.entries(cbeDistribution).map(([level,count])=><tr key={level}><td>{level}</td><td>{count}</td></tr>)}</tbody></table></div><h3>Learning area performance</h3><div className="table-scroll"><table><thead><tr><th>Learning area</th><th>Marks recorded</th><th>Average raw score</th><th>Average percentage</th></tr></thead><tbody>{learningAreaRows.map((row,i)=><tr key={String(row.learning_area??i)}><td>{String(row.learning_area??"—")}</td><td>{String(row.entries??0)}</td><td>{String(row.average_raw_score??"—")}</td><td>{String(row.average_percentage??"—")}%</td></tr>)}</tbody></table></div><h3>Class performance</h3><div className="table-scroll"><table><thead><tr><th>Class</th><th>Marks recorded</th><th>Average raw score</th><th>Average percentage</th></tr></thead><tbody>{classRows.map((row,i)=><tr key={String(row.class_name??i)}><td>{String(row.class_name??"—")}</td><td>{String(row.entries??0)}</td><td>{String(row.average_raw_score??"—")}</td><td>{String(row.average_percentage??"—")}%</td></tr>)}</tbody></table></div><h3>Missing marks register</h3><div className="table-scroll"><table><thead><tr><th>Class</th><th>Learning area</th><th>Assessment</th><th>Expected</th><th>Recorded</th><th>Missing</th></tr></thead><tbody>{missingMarkRows.map((row,i)=><tr key={String(row.assessment_id??i)}><td>{String(row.class_name??"—")}</td><td>{String(row.learning_area??"—")}</td><td>{String(row.assessment??"—")}</td><td>{String(row.expected_learners??0)}</td><td>{String(row.marks_recorded??0)}</td><td>{String(row.missing_marks??0)}</td></tr>)}</tbody></table></div></section>}
  {page==="Attendance"&&<><section className="panel form-panel"><h2>Record attendance</h2><form className="data-form" onSubmit={submit}><label>Class<select value={schoolClass} onChange={e=>setSchoolClass(e.target.value)} required><option value="">Select class</option>{classes.map(c=><option key={c.id} value={c.id}>{c.name}</option>)}</select></label><label>Learner<select value={student} onChange={e=>setStudent(e.target.value)} required><option value="">Select learner</option>{learners.filter(l=>!schoolClass||l.school_class===Number(schoolClass)).map(l=><option key={l.id} value={l.id}>{l.first_name} {l.last_name} ({l.assessment_number})</option>)}</select></label><label>Date<input type="date" value={day} onChange={e=>setDay(e.target.value)}/></label><label>Status<select value={status} onChange={e=>setStatus(e.target.value)}><option value="PRESENT">Present</option><option value="ABSENT">Absent</option><option value="LATE">Late</option><option value="EXCUSED">Excused</option></select></label><button className="primary-button">Save attendance</button></form></section><section className="panel"><h2>Attendance records</h2>{renderRows()}</section></>}
  {page==="Guardians"&&<><section className="panel form-panel"><h2>Link a guardian to a learner</h2><form className="data-form" onSubmit={submit}><label>Learner<select value={student} onChange={e=>setStudent(e.target.value)} required><option value="">Select learner</option>{learners.map(l=><option key={l.id} value={l.id}>{l.first_name} {l.last_name} ({l.assessment_number})</option>)}</select></label><label>Guardian name<input value={fullName} onChange={e=>setFullName(e.target.value)} required/></label><label>Phone number<input value={phone} onChange={e=>setPhone(e.target.value)} required/></label><label>Email<input type="email" value={email} onChange={e=>setEmail(e.target.value)}/></label><label>Relationship<input value={relationship} onChange={e=>setRelationship(e.target.value)} placeholder="Parent / guardian"/></label><button className="primary-button">Save guardian</button></form>{guardianInvite&&<form className="data-form" onSubmit={inviteGuardian}><h3>Create parent portal login</h3><label>Portal username<input value={guardianUsername} onChange={e=>setGuardianUsername(e.target.value)} required/></label><button className="primary-button">Create portal account</button>{guardianPassword&&<p className="success-message">Temporary password: <b>{guardianPassword}</b></p>}</form>}</section><section className="panel"><h2>Guardian register</h2>{renderRows()}</section></>}
  {page==="Finance"&&<><section className="panel form-panel"><h2>Record a fee transaction</h2><p className="form-hint">Record charges, payments or credits. This module records school accounts; online payment collection is not connected yet.</p><form className="data-form" onSubmit={submit}><label>Learner<select value={student} onChange={e=>setStudent(e.target.value)} required><option value="">Select learner</option>{learners.map(l=><option key={l.id} value={l.id}>{l.first_name} {l.last_name} ({l.assessment_number})</option>)}</select></label><label>Transaction<select value={kind} onChange={e=>setKind(e.target.value)}><option value="PAYMENT">Payment</option><option value="CHARGE">Charge</option><option value="CREDIT">Credit</option></select></label><label>Amount (KES)<input type="number" min="0.01" step="0.01" value={amount} onChange={e=>setAmount(e.target.value)} required/></label><label>Academic year<input type="number" value={year} onChange={e=>setYear(e.target.value)}/></label><label>Description<input value={description} onChange={e=>setDescription(e.target.value)} required/></label><label>Date<input type="date" value={day} onChange={e=>setDay(e.target.value)}/></label><button className="primary-button">Save transaction</button></form></section><section className="panel"><h2>Learner fee balances</h2>{renderRows()}</section></>}
  {page==="Communication"&&<><section className="panel form-panel"><h2>Create school announcement</h2><p className="form-hint">Announcements are stored in ShulePulse. SMS and email delivery require a connected messaging provider and are not sent by this form.</p><form className="data-form" onSubmit={submit}><label>Title<input value={title} onChange={e=>setTitle(e.target.value)} required/></label><label>Message<textarea value={body} onChange={e=>setBody(e.target.value)} required/></label><label className="checkbox-label"><input type="checkbox" checked={published} onChange={e=>setPublished(e.target.checked)}/> Publish announcement</label><button className="primary-button">Save announcement</button></form></section><section className="panel form-panel"><h2>Queue a parent message</h2><p className="form-hint">Messages are queued for the selected channel. Actual SMS/email delivery needs a configured provider.</p><form className="data-form" onSubmit={queueCommunication}><label>Channel<select value={channel} onChange={e=>setChannel(e.target.value)}><option value="SMS">SMS</option><option value="EMAIL">Email</option><option value="IN_APP">In-app</option></select></label><label>Message<textarea value={communicationMessage} onChange={e=>setCommunicationMessage(e.target.value)} required/></label><button className="primary-button">Queue message to guardians</button></form></section><section className="panel"><h2>Announcements and message queue</h2>{renderRows()}</section></>}
  {page==="CBE Curriculum"&&<><section className="panel form-panel"><h2>Add a CBE strand</h2><form className="data-form" onSubmit={submit}><label>Learning area<select value={subject} onChange={e=>setSubject(e.target.value)} required><option value="">Select learning area</option>{subjects.map(s=><option key={s.id} value={s.id}>{s.name}</option>)}</select></label><label>Strand code<input value={code} onChange={e=>setCode(e.target.value)} required/></label><label>Strand name<input value={name} onChange={e=>setName(e.target.value)} required/></label><button className="primary-button">Save strand</button></form></section><section className="panel"><h2>Curriculum strands</h2>{renderRows()}</section></>}
  {page==="Teacher Assignments"&&<><section className="panel form-panel"><h2>Assign teacher to class and learning area</h2><p className="form-hint">Use the teacher's workspace membership ID. This endpoint is restricted to administrators.</p><form className="data-form" onSubmit={submit}><label>Teacher<select value={membership} onChange={e=>setMembership(e.target.value)} required><option value="">Select teacher</option>{teacherOptions.map(t=><option key={t.membership_id} value={t.membership_id}>{t.first_name} {t.last_name} ({t.username})</option>)}</select></label><label>Class<select value={assignmentClass} onChange={e=>setAssignmentClass(e.target.value)} required><option value="">Select class</option>{classes.map(c=><option key={c.id} value={c.id}>{c.name}</option>)}</select></label><label>Learning area<select value={assignmentSubject} onChange={e=>setAssignmentSubject(e.target.value)} required><option value="">Select learning area</option>{subjects.map(s=><option key={s.id} value={s.id}>{s.name}</option>)}</select></label><button className="primary-button">Save assignment</button></form></section><section className="panel"><h2>Current teaching assignments</h2>{renderRows()}</section></>}
  {page==="Reports"&&<section className="panel form-panel"><h2>Academic reports</h2><p className="form-hint">Generate a learner transcript or class broadsheet for a selected academic year and term. Leave the term blank to include all three terms.</p><label>Academic year<select value={reportYear} onChange={e=>setReportYear(e.target.value)}><option value="">All academic years</option>{calendar.map(item=><option key={item.id} value={item.year}>{item.year}{item.is_active?" · Active":""}</option>)}</select></label><label>Term<select value={reportTerm} onChange={e=>setReportTerm(e.target.value)}><option value="">All three terms</option><option value="TERM_1">Term 1</option><option value="TERM_2">Term 2</option><option value="TERM_3">Term 3</option></select></label><div className="form-divider"/><h3>Learner transcript</h3><label>Learner<select value={reportLearner} onChange={e=>setReportLearner(e.target.value)}><option value="">Select learner</option>{learners.map(l=><option key={l.id} value={l.id}>{l.first_name} {l.last_name} ({l.assessment_number})</option>)}</select></label><label>Class teacher's remarks<textarea rows={3} value={classTeacherRemarks} onChange={e=>setClassTeacherRemarks(e.target.value)} placeholder="Overall comment on the learner's progress…"/></label>{isAdmin&&<label>Principal's remarks<textarea rows={3} value={principalRemarks} onChange={e=>setPrincipalRemarks(e.target.value)} placeholder="Principal's overall remarks…"/></label>}<button className="secondary-button" onClick={()=>void saveReportRemarks()} disabled={!reportLearner||!reportYear||!reportTerm}>Save report remarks</button><button className="primary-button" onClick={()=>void downloadReport()}>Download learner report</button><div className="form-divider"/><h3>Class broadsheet</h3><label>Class report<select value={reportClass} onChange={e=>setReportClass(e.target.value)}><option value="">Select class</option>{classes.map(x=><option key={x.id} value={x.id}>{x.name}</option>)}</select></label><div className="button-row"><button className="secondary-button" onClick={()=>void downloadClassReport("pdf")}>Download printable PDF</button><button className="secondary-button" onClick={()=>void downloadClassReport("csv")}>Download CSV spreadsheet</button></div></section>}
  {page==="Parent Portal"&&<section className="panel"><h2>Parent portal</h2><p className="form-hint">This view only returns children linked to the signed-in guardian account. A school administrator must link a guardian login to the learner before portal access works.</p>{renderRows()}</section>}
 </div>;
}
