"use strict";
const loginForm=document.getElementById("login-form");
const loginButton=document.getElementById("login-submit");
const loginError=document.getElementById("login-error");
const reveal=document.getElementById("reveal");
const setText=(id,de,en)=>document.getElementById(id).textContent=t(de,en);
document.title=t("Privacy Desk · Anmeldung","Privacy Desk · Sign in");
setText("login-title","Willkommen zurück","Welcome back");
setText("login-intro","Melde dich an, um deine Datenschutzanfragen zu verwalten.","Sign in to manage your privacy requests.");
setText("username-label","Benutzername","Username");
setText("password-label","Passwort","Password");
setText("login-submit","Anmelden","Sign in");
setText("login-local","Lokale Instanz · Geschützte HTTPS-Verbindung","Local instance · Secured HTTPS connection");
setText("login-foot","Deine Zugangsdaten bleiben auf deinem Server.","Your credentials stay on your server.");
function togglePassword(show){
  loginForm.elements.password.type=show?"text":"password";
  reveal.textContent=show?t("Verbergen","Hide"):t("Anzeigen","Show");
  reveal.setAttribute("aria-label",show?t("Passwort verbergen","Hide password"):t("Passwort anzeigen","Show password"));
  reveal.setAttribute("aria-pressed",String(show));
}
togglePassword(false);
reveal.onclick=()=>togglePassword(loginForm.elements.password.type==="password");
loginForm.addEventListener("submit",async e=>{
  e.preventDefault();
  if(loginButton.disabled) return;
  loginError.hidden=true;
  loginError.textContent="";
  loginButton.disabled=true;
  loginButton.setAttribute("aria-busy","true");
  try{
    const response=await fetch("/api/login",{method:"POST",headers:{"Content-Type":"application/json"},
      body:JSON.stringify({username:loginForm.elements.username.value,password:loginForm.elements.password.value})});
    if(response.ok){loginForm.reset();location.replace("/");return;}
    loginError.textContent=response.status===429?t("Zu viele Anmeldeversuche. Bitte eine Minute warten.","Too many attempts. Wait one minute."):
      response.status===401?t("Benutzername oder Passwort falsch.","Incorrect username or password."):
      t("Anmeldung fehlgeschlagen. Bitte Systemstatus prüfen.","Sign-in failed. Check the system status.");
  }catch{
    loginError.textContent=t("Verbindung zum Server fehlgeschlagen.","Could not connect to the server.");
  }finally{
    togglePassword(false);
    loginForm.elements.password.value="";
    loginError.hidden=!loginError.textContent;
    loginButton.disabled=false;
    loginButton.removeAttribute("aria-busy");
  }
});
