import React from "react";
const groups = [
  ["Engineering",["Awaiting review","Configuration review","Tests failed","Escalated","In delivery"]],
  ["Product owner",["Awaiting approval","Conflict review"]],
  ["Requester",["Gathering context","Needs evidence","Awaiting confirmation","Reopened"]]
];
export default function WorkflowQueue({cases,openCase}){
  return <><h1>Workflow queue</h1><p className="subtitle">Open the case to see its evidence and take the next action.</p><div className="article-list">{groups.map(([owner,states])=>{
    const rows=cases.filter(item=>states.includes(item.status));
    return <section className="card" key={owner}><h3 className="pad">{owner} · {rows.length}</h3>{rows.length===0?<p className="pad muted">No pending work.</p>:rows.map(item=><button className="case-row" key={item.id} onClick={()=>openCase(item.id)}><div><strong>{item.title}</strong><small>{item.category}</small></div><span className="pill">{item.status}</span></button>)}</section>;
  })}</div></>
}

