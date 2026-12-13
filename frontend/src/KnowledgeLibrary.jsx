import React,{useState} from "react";
export default function KnowledgeLibrary({articles,review,role,busy}){
  const [query,setQuery]=useState("");
  return <><h1>Knowledge library</h1><p className="subtitle">Investigations use current rules and verified outcomes. Disputed and outdated entries remain available for review.</p>
    <label className="search"><input aria-label="Search knowledge" placeholder="Search knowledge" value={query} onChange={e=>setQuery(e.target.value)}/></label>
    <div className="article-list">{articles.filter(a=>(a.title+" "+a.body+" "+a.status).toLowerCase().includes(query.toLowerCase())).map(a=><article className="card pad" key={a.id}>
    <h3>{a.title}</h3><span className="pill">{a.status}</span><p>{a.body}</p>{a.reason&&<p>{a.reviewer} · {a.reason}</p>}
    {(!role || role==="Product owner")&&<details><summary>Review source</summary><form onSubmit={async e=>{e.preventDefault();const form=e.currentTarget; const data=Object.fromEntries(new FormData(form)); if(await review(a,data))form.reset()}}>
    <label>Source status<select name="status" defaultValue={a.status}><option>Current</option><option>Disputed</option><option>Outdated</option></select></label>
    <label>Review reason<textarea name="reason" required minLength={3}/></label><button className="outline" disabled={busy}>Save review</button></form></details>}</article>)}</div></>
}

