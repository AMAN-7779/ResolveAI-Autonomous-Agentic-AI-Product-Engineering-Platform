import React,{useEffect,useState} from "react";
import {request} from "./WorkspaceApi";
export default function EvaluationResults({token}){
  const [report,setReport]=useState(null);
  const [error,setError]=useState("");
  useEffect(()=>{let active=true;request("evaluations/latest",token).then(data=>{if(active)setReport(data)}).catch(e=>{if(active)setError(e.message)});return()=>{active=false}},[token]);
  return <><h1>Evaluation results</h1>{error?<p role="alert">{error}</p>:!report?<p>Loading results…</p>:<><p className="subtitle">Latest saved regression run · {report.storage} · {report.interpreter} interpreter</p>
    <section className="card pad"><h2>{report.passed} of {report.total} checks passed</h2><div className="table-scroll"><table><thead><tr><th>Behavior</th><th>Result</th></tr></thead><tbody>{report.checks.map(row=><tr key={row.check}><td>{row.check}</td><td>{row.passed?"Passed":"Failed"}</td></tr>)}</tbody></table></div></section></>}</>
}

