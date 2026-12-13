import React from "react";

const discovery = "Problem: Agents spend three minutes writing call notes; users: Collection agents; goal: Reduce median note time from three minutes to two.";
const scenarios = [
  ["Ambiguous collection bug", ["The collection dashboard is showing incorrect numbers.", "Pune on 2026-12-10, compared to the finance report."], "Inspect the payment comparison and code review."],
  ["Product discovery", ["We need AI to improve agent productivity.", discovery], "Review the measurable outcome and acceptance criteria."],
  ["Incorrect initial classification", ["The system blocks agents from calling after 7 PM.", "Standard campaign."], "Compare the initial decision with the calling policy."],
  ["Conflicting requirements", ["We need AI to improve agent productivity.", discovery, "Save notes automatically without agent review."], "Compare the original scope with the stakeholder’s change."],
  ["Failed autonomous resolution", ["Customers are missing WhatsApp payment messages.", "Trace message MSG-104."], "Inspect the gateway receipt, two test attempts and engineering handoff."],
];
export default function ScenarioLab({launch,busy}){
  return <><h1>Scenario lab</h1><p className="subtitle">Run the five assignment scenarios through the case workflow. Each run creates a case and stops for any required human decision.</p><div className="article-list">{scenarios.map(([title,turns,outcome])=><section key={title} className="card pad"><h3>{title}</h3><p>{outcome}</p><details><summary>Sample conversation</summary>{turns.map(turn=><p key={turn}>{turn}</p>)}</details><button className="outline" disabled={busy} onClick={()=>launch(turns)}>Run scenario</button></section>)}</div></>
}

