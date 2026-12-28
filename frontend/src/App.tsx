import { useState } from "react";
import {
  Activity, ArrowDownRight, ArrowUpRight, BookOpen, ChartNoAxesCombined,
  ChevronDown, CircleHelp, GraduationCap, LayoutDashboard, Menu,
  Search, Settings, ShieldCheck, Users, X
} from "lucide-react";
import {
  Area, AreaChart, CartesianGrid, ResponsiveContainer, Tooltip,
  XAxis, YAxis
} from "recharts";

const trend = [
  { term: "Term 1", score: 61 }, { term: "Term 2", score: 65 },
  { term: "Term 3", score: 63 }, { term: "Term 1", score: 69 },
  { term: "Term 2", score: 72 }, { term: "Term 3", score: 76 }
];

const learners = [
  { name: "Amina Otieno", code: "SP-001", className: "Grade 9 East", score: 88, status: "Excellent" },
  { name: "Brian Mwangi", code: "SP-002", className: "Grade 9 West", score: 74, status: "On track" },
  { name: "Faith Wanjiku", code: "SP-003", className: "Grade 8 East", score: 48, status: "Needs support" },
  { name: "Kevin Ochieng", code: "SP-004", className: "Grade 9 East", score: 82, status: "Excellent" }
];

function App() {
  const [active, setActive] = useState("Overview");
  const [query, setQuery] = useState("");
  const [menuOpen, setMenuOpen] = useState(false);
  const nav = [
    { label: "Overview", icon: LayoutDashboard },
    { label: "Learners", icon: Users },
    { label: "Classes & streams", icon: GraduationCap },
    { label: "Subjects", icon: BookOpen },
    { label: "Assessments", icon: Activity },
    { label: "Analytics", icon: ChartNoAxesCombined }
  ];
  const filtered = learners.filter((learner) =>
    (learner.name + learner.code + learner.className).toLowerCase().includes(query.toLowerCase())
  );

  return (
    <div className="app-shell">
      <aside className={`sidebar ${menuOpen ? "sidebar-open" : ""}`}>
        <div className="brand">
          <div className="brand-mark"><Activity size={21} /></div>
          <div><strong>ShulePulse</strong><span>School intelligence</span></div>
          <button className="mobile-close" onClick={() => setMenuOpen(false)} aria-label="Close menu"><X size={19}/></button>
        </div>
        <div className="school-switch"><div className="school-avatar">SP</div><div><b>Sample Academy</b><span>Demo workspace</span></div><ChevronDown size={16}/></div>
        <p className="nav-caption">WORKSPACE</p>
        <nav>{nav.map(({label, icon: Icon}) => (
          <button key={label} className={active === label ? "nav-item active" : "nav-item"}
            onClick={() => { setActive(label); setMenuOpen(false); }}>
            <Icon size={18}/><span>{label}</span>
          </button>
        ))}</nav>
        <div className="sidebar-bottom">
          <button className="nav-item"><Settings size={18}/><span>Settings</span></button>
          <button className="nav-item"><CircleHelp size={18}/><span>Help centre</span></button>
          <div className="profile"><div className="profile-avatar">AD</div><div><b>School Admin</b><span>Administrator</span></div><ChevronDown size={15}/></div>
        </div>
      </aside>

      <main className="main-area">
        <header className="topbar">
          <button className="mobile-menu" onClick={() => setMenuOpen(true)} aria-label="Open menu"><Menu/></button>
          <div className="crumb">Workspace <span>/</span> <b>{active}</b></div>
          <div className="top-actions"><span className="term-pill"><span/> Academic year 2026</span><div className="top-avatar">AD</div></div>
        </header>
        <div className="page-content">
          <div className="welcome-row">
            <div><p className="eyebrow">MONDAY, 28 DECEMBER 2026</p><h1>{active === "Overview" ? "Good morning, Admin" : active}</h1>
              <p className="subheading">{active === "Overview" ? "Here’s what is happening across your school." : `Manage and review your school's ${active.toLowerCase()}.`}</p>
            </div>
            <button className="primary-button" onClick={() => setActive("Assessments")}> + &nbsp; New assessment</button>
          </div>

          {active === "Overview" ? <>
            <div className="notice"><ShieldCheck size={18}/><span><b>Demo workspace</b> — all learner records and figures shown here are fictional sample data.</span></div>
            <section className="stat-grid">
              <article className="stat-card"><div className="stat-top"><span>Total learners</span><span className="stat-icon blue"><Users size={19}/></span></div><strong>1,248</strong><div className="stat-foot positive"><ArrowUpRight size={15}/> 8.2% <span>vs last term</span></div></article>
              <article className="stat-card"><div className="stat-top"><span>Active classes</span><span className="stat-icon purple"><GraduationCap size={19}/></span></div><strong>32</strong><div className="stat-foot muted">Across all grade levels</div></article>
              <article className="stat-card"><div className="stat-top"><span>Average performance</span><span className="stat-icon green"><ChartNoAxesCombined size={19}/></span></div><strong>68.4<span className="small-unit">%</span></strong><div className="stat-foot positive"><ArrowUpRight size={15}/> 4.6% <span>vs last term</span></div></article>
              <article className="stat-card"><div className="stat-top"><span>Need support</span><span className="stat-icon orange"><Activity size={19}/></span></div><strong>86</strong><div className="stat-foot warning"><ArrowDownRight size={15}/> 2.1% <span>vs last term</span></div></article>
            </section>

            <section className="content-grid">
              <article className="panel performance-panel">
                <div className="panel-heading"><div><h2>Performance overview</h2><p>Average learner scores over recent terms</p></div><button className="select-button">All classes <ChevronDown size={15}/></button></div>
                <div className="chart-legend"><span/> Average score (%)</div>
                <div className="chart-wrap"><ResponsiveContainer width="100%" height="100%"><AreaChart data={trend} margin={{top:12,right:8,left:-18,bottom:0}}>
                  <defs><linearGradient id="scoreFill" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stopColor="#2b75d6" stopOpacity={0.2}/><stop offset="95%" stopColor="#2b75d6" stopOpacity={0.01}/></linearGradient></defs>
                  <CartesianGrid stroke="#edf1f6" strokeDasharray="4 4" vertical={false}/>
                  <XAxis dataKey="term" tick={{fontSize:11,fill:"#8793a5"}} axisLine={false} tickLine={false}/>
                  <YAxis domain={[0,100]} tick={{fontSize:11,fill:"#8793a5"}} axisLine={false} tickLine={false}/>
                  <Tooltip contentStyle={{borderRadius:10,border:"1px solid #e7edf5",fontSize:12}}/>
                  <Area type="monotone" dataKey="score" stroke="#2874d0" strokeWidth={2.5} fill="url(#scoreFill)" />
                </AreaChart></ResponsiveContainer></div>
              </article>
              <article className="panel insight-panel">
                <div className="panel-heading"><div><h2>Learner insights</h2><p>Performance distribution</p></div><span className="insight-dots">•••</span></div>
                <div className="insight-total"><strong>1,248</strong><span>learners assessed</span></div>
                <div className="distribution"><div className="dist-row"><span className="dot excellent"/><span>Exceeding expectations</span><b>28%</b></div><div className="dist-bar"><i style={{width:"28%",background:"#239b73"}}/></div>
                  <div className="dist-row"><span className="dot meeting"/><span>Meeting expectations</span><b>46%</b></div><div className="dist-bar"><i style={{width:"46%",background:"#3985dc"}}/></div>
                  <div className="dist-row"><span className="dot approaching"/><span>Approaching expectations</span><b>19%</b></div><div className="dist-bar"><i style={{width:"19%",background:"#e8a33d"}}/></div>
                  <div className="dist-row"><span className="dot below"/><span>Below expectations</span><b>7%</b></div><div className="dist-bar"><i style={{width:"7%",background:"#d76a67"}}/></div>
                </div>
              </article>
            </section>

            <section className="panel learners-panel">
              <div className="panel-heading learners-heading"><div><h2>Recent learner performance</h2><p>A quick look at selected learner records</p></div><button className="text-button" onClick={() => setActive("Learners")}>View all learners <ArrowUpRight size={15}/></button></div>
              <div className="table-tools"><div className="search-box"><Search size={16}/><input value={query} onChange={e=>setQuery(e.target.value)} placeholder="Search learners..." /></div><span className="sample-label">SAMPLE RECORDS</span></div>
              <div className="table-scroll"><table><thead><tr><th>LEARNER</th><th>ADMISSION NO.</th><th>CLASS</th><th>AVERAGE SCORE</th><th>STATUS</th></tr></thead>
                <tbody>{filtered.map((learner)=><tr key={learner.code}><td><div className="learner-name"><span>{learner.name.split(" ").map(n=>n[0]).join("")}</span><b>{learner.name}</b></div></td><td>{learner.code}</td><td>{learner.className}</td><td><b>{learner.score}%</b></td><td><span className={`status ${learner.status==="Excellent"?"status-good":learner.status==="On track"?"status-track":"status-low"}`}>{learner.status}</span></td></tr>)}
                {filtered.length===0 && <tr><td colSpan={5} className="empty">No matching sample learners.</td></tr>}</tbody></table></div>
            </section>
          </> : <section className="panel placeholder-panel"><div className="placeholder-icon"><Activity size={24}/></div><h2>{active} module</h2><p>This workspace section is scaffolded for the next development milestone. The overview currently uses fictional sample data.</p><button className="primary-button" onClick={()=>setActive("Overview")}>Back to overview</button></section>}
          <footer>© 2026 ShulePulse <span>Built for better learning outcomes.</span></footer>
        </div>
      </main>
      {menuOpen && <button className="mobile-scrim" aria-label="Close navigation" onClick={()=>setMenuOpen(false)}/>}
    </div>
  );
}

export default App;
