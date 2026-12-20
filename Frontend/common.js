"use strict";
const byId=id=>document.getElementById(id);
const app=byId("app"),account=byId("account"),notice=byId("notice");
function node(parent, tag, text, cls) {
  const n = document.createElement(tag);
  if (text != null) n.textContent = text;
  if (cls) n.className = cls;
  parent.append(n);
  return n;
}


async function run(button, action) {
  notice.textContent = "";
  button.disabled = true;
  try { await action(); }
  catch (err) { notice.textContent = err.message; }
  finally { button.disabled = false; }
}

function button(parent, text, action, cls) {
  const b = node(parent,"button",text,cls);
  b.type = "button";
  b.onclick = () => run(b,action);
  return b;
}

function panel(parent, title) {
  const details = node(parent,"details");
  node(details,"summary",title);
  return details;
}

function modal(title) {
  const out = byId("result");
  out.replaceChildren();
  byId("viewer").onclose=()=>out.replaceChildren();
  node(out,"h2",title);
  byId("viewer").showModal();
  return out;
}


function calendar(host,events,onEvent) {
  const now=new Date(Date.now()+19800000);
  const nearest=events.filter(e=>e.start_at*1000>=Date.now()).sort((a,b)=>a.start_at-b.start_at)[0];
  const focus=nearest?new Date(nearest.start_at*1000+19800000):now;
  const month=new Date(Date.UTC(focus.getUTCFullYear(),focus.getUTCMonth(),1));
  function draw() {
    host.replaceChildren();
    const toolbar=node(host,"div",null,"row");
    const change=delta=>{month.setUTCMonth(month.getUTCMonth()+delta);draw();};
    button(toolbar,"‹",()=>change(-1),"alt").ariaLabel="Previous month";
    node(toolbar,"b",month.toLocaleDateString(undefined,{month:"long",year:"numeric",timeZone:"UTC"}));
    button(toolbar,"›",()=>change(1),"alt").ariaLabel="Next month";
    const grid=node(host,"div",null,"month");
    for(const day of ["Sun","Mon","Tue","Wed","Thu","Fri","Sat"]) node(grid,"b",day);
    for(let i=0;i<month.getUTCDay();i++) node(grid,"span");
    const list=node(host,"div",null,"dates");
    const day=new Date(month);
    while(day.getUTCMonth()===month.getUTCMonth()) {
      const date=day.getUTCDate();
      const items=events.filter(e=>istDate(e.start_at)<=day.toISOString().slice(0,10)&&istDate(e.end_at-1)>=day.toISOString().slice(0,10));
      const cell=node(grid,"div",date,day.toISOString().slice(0,10)===now.toISOString().slice(0,10)?"today":"");
      if (items.length) cell.classList.add("booked");
      for(const e of items) button(list,date+" · "+e.title+" · "+eventDay(e),()=>onEvent(e),"alt");
      day.setUTCDate(date+1);
    }
    if(onEvent && !list.childElementCount) node(list,"p","No events scheduled this month.");
  }
  draw();
}
