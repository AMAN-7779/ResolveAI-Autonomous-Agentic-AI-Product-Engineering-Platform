import React, {useState} from "react";
import {Network, ArrowRight, Github, Linkedin, Mail} from "lucide-react";
import {request} from "./WorkspaceApi";
import "./AccountAccessStyles.css";

const providers = {google: "Google", github: "GitHub", linkedin: "LinkedIn"};
export default function AccountAccessPage({session, onAccount, onToken}) {
  const [mode,setMode] = useState("signin");
  const [pending,setPending] = useState(false);
  const [error,setError] = useState(() => {
    const issue = new URLSearchParams(location.search).get("signin_error");
    return issue === "existing_account" ? "That email already has an account. Use your original sign-in method." : issue ? "Sign-in was interrupted. Please try again." : "";
  });
  const register = mode === "signup";
  const tokenMode = mode === "token";
  async function submit(event) {
    event.preventDefault();
    const data = Object.fromEntries(new FormData(event.currentTarget));
    setError(""); setPending(true);
    try {
      if (tokenMode) { await request("cases",data.token); onToken(data.token); }
      else { const account = await request("auth/"+mode,"",data); onAccount(account); }
    } catch (reason) { setError(reason.message); }
    finally { setPending(false); }
  }
  function switchMode(next) { setMode(next); setError(""); }
  return <main className="access-page"><div className="access-wrap">
    <div className="access-brand"><span className="brand-icon"><Network size={22}/></span>Mira</div>
    <section className="access-card">
      <h1>{register ? "Create an account" : tokenMode ? "Workspace access" : "Welcome back"}</h1>
      <p className="subtitle">{register ? "Join the engineering workspace as a requester." : tokenMode ? "Enter the role token provided by your workspace administrator." : "Sign in to your engineering workspace."}</p>
      <form key={mode} onSubmit={submit}>
        {register && <label>Full name<input name="name" autoComplete="name" required maxLength={100}/></label>}
        {tokenMode ? <label>Access token<input name="token" type="password" required autoComplete="off"/></label> : <>
          <label>Email address<input type="email" name="email" autoComplete="email" required/></label>
          <label>Password<input type="password" name="password" autoComplete={register?"new-password":"current-password"} minLength={register?12:1} maxLength={256} required/></label>
          {register && <small>Use at least 12 characters.</small>}
        </>}
        {error && <p className="access-error" role="alert">{error}</p>}
        <button className="primary" disabled={pending}>{pending?"Please wait…":register?"Create account":"Sign in"} <ArrowRight size={16}/></button>
      </form>
      {!tokenMode && <div className="social-list"><span>Or continue with</span>{Object.entries(providers).map(([key,name])=>{
        const Icon = key==="github"?Github:key==="linkedin"?Linkedin:Mail;
        return <button className="outline" key={key} disabled={!session.providers?.[key]} onClick={()=>location.assign("/api/auth/"+key+"/start")}><Icon size={16}/>{name}{!session.providers?.[key] && <small>Awaiting setup</small>}</button>;
      })}</div>}
      <div className="access-switch">{register?"Already have an account?":"New to Mira?"} <button onClick={()=>switchMode(register?"signin":"signup")}>{register?"Sign in":"Create account"}</button></div>
      {session.token_access && <button className="access-secondary" onClick={()=>switchMode(tokenMode?"signin":"token")}>{tokenMode?"Use email sign-in":"Use a workspace token"}</button>}
    </section></div></main>;
}

