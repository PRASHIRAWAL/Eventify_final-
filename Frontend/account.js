"use strict";
const form=document.querySelector(".login form");
const password=form.elements.password;
const show=form.querySelector(".visibility");
const submit=form.querySelector('[type="submit"]');
const trim=byId("trim");
const params=new URLSearchParams(location.search);
if(params.has("activated")) notice.textContent="Account activated. Sign in with your new password.";
else if(params.has("signedout")) notice.textContent="You’ve signed out.";
else if(params.has("expired")) notice.textContent="Please sign in to access this dashboard.";

show.onclick=()=>{
  const hidden=password.type==="password";
  password.type=hidden?"text":"password";
  show.textContent=hidden?"Hide":"Show";
  show.setAttribute("aria-label",show.textContent+" password");
};
if(trim) {
  password.oninput=()=>{trim.hidden=password.value===password.value.trim();};
  trim.onclick=()=>{
    password.value=password.value.trim();
    trim.hidden=true;
    password.focus();
  };
}

form.onsubmit=event=>{
  event.preventDefault();
  if(submit.disabled) return;
  run(submit,async ()=>{
    const data=Object.fromEntries(new FormData(form));
    data.email=data.email.trim();
    if(data.code) {
      data.code=data.code.trim();
      if(data.code.length!==43) throw Error("Check your invitation code and include all 43 characters.");
    }
    const response=await fetch(form.action,{
      method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(data)
    });
    if(!response.ok) {
      if(response.status===401) throw Error("Email or password didn’t match. Check both and try again.");
      if(response.status===403 && !data.code) throw Error("No active committee appointment. Contact your institute administrator.");
      if(response.status===403) throw Error("This code is invalid or expired. Ask your institute for a new invitation.");
      throw Error("Unable to complete this request. Please try again.");
    }
    const result=await response.json();
    form.reset();
    location.replace(data.code?"/login?activated=1":result.destination);
  });
};
