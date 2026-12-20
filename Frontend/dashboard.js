"use strict";
const sessionKey=location.pathname.split("/").pop();
let session, dashboard;
async function api(path, data) {
  const headers = {"Content-Type":"application/json"};
  headers["X-Eventify-Session"]=sessionKey;
  const res = await fetch(path, {method:data ? "POST":"GET", headers, body:JSON.stringify(data)});
  if (res.status === 401) location.replace("/login?expired=1");
  if (res.status === 413) throw Error("Use a file up to 4 MB.");
  if (!res.ok) {
    const detail = (await res.json().catch(()=>({}))).detail || "Unable to complete this request.";
    if (detail?.issues) throw Error(detail.issues.join(" · ")+". "+detail.next_step);
    if (Array.isArray(detail)) throw Error(detail.map(x=>x.loc.at(-1)+" · "+x.msg).join(", "));
    throw Error(typeof detail === "string" ? detail : JSON.stringify(detail));
  }
  return res.headers.get("content-type").startsWith("application/json") ? res.json() : res.blob();
}

function fields(parent, spec, label, submit) {
  const f = node(parent,"form");
  f.addEventListener("input",()=>{f.dataset.dirty="true";});
  const inputs = {};
  for (const [name, description] of Object.entries(spec)) {
    const [title,kind="text",optional=false] = description.split("|");
    const l = node(f,"label",title);
    const el = node(l,kind.startsWith("@")?"select":kind==="textarea"?"textarea":"input");
    inputs[name]=el;
    el.name=name;
    el.required=!optional;
    if (kind.startsWith("@")) {
      const list = kind==="@venues" ? dashboard.venues.map(v=>[v.id,v.name+" · "+v.capacity+" seats"]) :
        kind.slice(1).split(",").map(x=>[x,x]);
      for (const [value,text] of list) node(el,"option",text).value=value;
    } else if (kind!=="textarea") el.type=kind;
    if (kind==="file") {
      el.accept="image/jpeg,image/png";
      if (name==="photo") el.setAttribute("capture","environment");
    }
  }
  const b=node(f,"button",label);
  f.onsubmit=ev=>{
    ev.preventDefault();
    if (b.disabled) return;
    run(b, async ()=>{
      f.setAttribute("aria-busy","true");
      try {
        const data={};
        for (const [key,el] of Object.entries(inputs)) {
          if (el.disabled) continue;
          if (el.type==="file") {
            const file=el.files[0];
            if (!file) continue;
            if (file.size>4000000) throw Error("Use a file up to 4 MB.");
            if (key!=="photo" && key!=="template") data.filename=file.name;
            data.content=await new Promise((resolve,reject)=>{
              const reader=new FileReader();
              reader.onload=()=>resolve(reader.result.split(",")[1]);
              reader.onerror=()=>reject(Error("Could not read image"));
              reader.readAsDataURL(file);
            });
          } else if (el.type==="datetime-local") data[key]=el.value?istStamp(el.value):null;
          else if (el.type==="checkbox") data[key]=el.checked;
          else if (el.type==="number" || key==="venue_id") data[key]=Number(el.value);
          else data[key]=el.value;
        }
        await submit(data,ev.submitter);
      } catch(err){
        const dialog=f.closest("dialog");
        if(!dialog) throw err;
        let error=dialog.querySelector(".form-error");
        if(!error) error=node(f,"p",null,"form-error");
        error.role="alert";
        error.textContent=err.message;
      } finally { f.removeAttribute("aria-busy"); }
    });
  };
  return f;
}

async function save(path,data={},msg="Saved") {
  const response=await api(path,data);
  await refresh();
  notice.textContent=response.status || msg;
  return response;
}

function planning(role, editing=null, mode="proposal") {
  const section=node(app,"section");
  section.id="planning";

  if (mode==="proposal") {
    if (!dashboard.venues.length) node(section,"p","An institute admin needs to add a venue before you can propose an event.");
    const member=role.startsWith("committee");
    const byDay=member;
    if (dashboard.venues.length || member) {
      const proposal=node(section,"div");
      const form=fields(proposal,{title:"Event name",description:"Activity and expected outcomes|textarea",event_type:"Category",
        venue_id:"Venue|@venues",...(editing?.event_date?{keep_day:"Keep whole-day booking|checkbox|optional"}:{}),
        event_date:"Start date (IST)|date",start_time:"Start time (IST)|time",end_time:"End time (IST)|time",
        end_date:"End date if different (IST)|date|optional",setup_minutes:"Setup minutes|number",cleanup_minutes:"Cleanup minutes|number",
        required_facilities:"Required facilities (comma-separated)|text|optional",capacity:"Seat limit|number",
        expected_attendance:"Expected attendance|number",complexity:"Complexity (1–5)|number",
        budget_limit:"Budget (₹)|number",registration_mode:member && editing?.registration_mode!=="open"?"Registration|@individual,team":"Registration|@individual,team,open",team_max_size:"Maximum team size (2–20)|number",accessible:"Accessible venue required|checkbox|optional"},
        "Save draft",async (data,submitter)=>{
          proposalTimes(data);
          data.outcomes=[...form.querySelectorAll(".po input:checked")].map(el=>el.value);
          if(!data.outcomes.some(code=>code.startsWith("PO"))) { po.scrollIntoView(); throw Error("Select at least one Programme Outcome."); }
          if(submitter===preview){
            const score=await api("/readiness/preview",data);
            assessmentView(modal("Draft readiness"),score);
            return;
          }
          if (submitter!==check) {
            const file=upload.files[0];
            if(file) data.attachment=await readProposalFile(file);
            if(remove?.checked && !file) data.remove_attachment=true;
            const saved=editing ? await save("/events/"+editing.id+"/revise",{...data,version:editing.version}) :
              await save("/events",data);

            if(editing?.status==="changes_requested" && saved.status==="draft"){
              await save("/events/"+saved.id+"/state",{state:"submitted",version:saved.version});
              jumpToEvent(saved);
              notice.textContent="Revision submitted.";
              return;
            }
            jumpToEvent(saved);
            notice.textContent="Word proposal saved. Review it below before sending.";
            return;
          }
          const {issues,alternatives,slots,pending}=await api("/availability",data);
          const out=modal(issues.length?issues.join(" · "):"Venue available");
          if(pending) node(out,"p","Another proposal is pending for this interval. Approval determines the booking.");
          node(out,"p","Alternatives ranked by closest capacity");
          if (!alternatives.length) node(out,"p","No other matching venues.");
          for (const v of alternatives) button(out,v.name+" · "+v.reason,()=>{
            form.elements.venue_id.value=v.id;
            form.dispatchEvent(new Event("input"));
            byId("viewer").close();
          });
          if(!data.event_date){
            node(out,"h3","Later times within seven days");
            if(!slots.length) node(out,"p","No suitable later times found.");
            for(const v of slots) button(out,v.name+" · "+istLabel(v.start_at)+" – "+istLabel(v.end_at)+" · "+v.reason,()=>{
              applySchedule(form,v);
              byId("viewer").close();
            },"alt");
          }
        });
      form.className="proposal-form";
      form.elements.team_max_size.value=editing?.team_max_size||4;
      const saveButton=form.querySelector("button");
      if(editing?.status==="changes_requested") saveButton.textContent="Save and resubmit";
      if(["submitted","admin_changes_requested"].includes(editing?.status)) saveButton.textContent="Save changes";
      const po=node(form,"fieldset",null,"po");
      node(po,"legend",byDay?"Programme Outcomes · select at least one":"PO / PSO mapping · select at least one PO");
      for(const [code,title] of Object.entries(dashboard.outcomes)) {
        if(byDay && code.startsWith("PSO")) continue;
        const label=node(po,"label");
        const input=node(label,"input");
        input.type="checkbox";
        input.value=code;
        input.checked=editing?.outcomes.includes(code)||false;
        node(label,"b",code);
        node(label,"span",title);
      }
      const attach=node(form,"div",null,"attach");
      const upload=node(node(attach,"label","Attach a proposal · optional PDF or DOCX up to 4 MB"),"input");
      upload.type="file";
      upload.accept=".pdf,.docx";
      let remove;
      if(editing?.attachment_id) {
        const current=editing.documents.find(d=>d.id===editing.attachment_id);
        const label=node(attach,"label","Remove existing attachment · "+current.filename);
        remove=node(label,"input");
        remove.type="checkbox";
      }
      node(attach,"p","Saving generates a Word proposal. You can review it before sending.");
      const actions=node(form,"div",null,"row");
      actions.append(saveButton);
      const preview=node(actions,"button","Preview readiness","alt");
      const check=node(actions,"button","Check availability","alt");
      if (editing) {
        for (const el of form.elements) {
          if (!el.name) continue;
          const value=editing[el.name];
          if (el.type==="checkbox") el.checked=value;
          else if (el.type==="datetime-local") {
            el.value=istInput(value);
          } else el.value=value;
        }
        button(actions,"Discard changes",()=>jumpToEvent(editing),"alt");
      }
      if (member) memberProposal(form,editing,po);
    }
  }
  if(mode==="proposal") return;
  if(mode!=="venues" && dashboard.venues.length) {
    fields(mode==="venue"?section:panel(section,"Venue capacity finder"),{event_type:"Event type",venue_id:"Preferred venue|@venues",
      capacity:"Attendees|number",start_at:"From|datetime-local",end_at:"Until|datetime-local",accessible:"Accessible venue required|checkbox|optional"},
      "Check venues",async d=>{
        const result=await api("/venues/check",d);
        const out=modal(result.issues.length?result.issues.join(" · "):"Preferred venue available");
        for(const v of result.alternatives) node(out,"p",v.name+" · "+v.reason);
        if(!result.alternatives.length) node(out,"p","No other qualifying venue in this time window.");
      });
  }
  else if(!dashboard.venues.length) node(section,"p","An institute administrator must add a venue first.");
  const venues=panel(section,"Venues · "+dashboard.venues.length);
  if(mode==="venues") venues.open=true;
  dashboard.venues.forEach(v=>node(venues,"p",v.name+" · "+v.location+" · "+v.capacity+" seats · "+
    (v.accessible?"Accessible":"Access unconfirmed")+" · "+(v.allowed_types||"All types")+" · "+v.facilities));
}

function participation(card,e,path,id) {
  const row=node(card,"div",null,"row");
  const status=e.registration;
  if(["events","teams"].includes(id)) {
    if(e.team) {
      const roster=panel(card,"Team · "+e.team.name);
      for(const m of e.team_members) node(roster,"p",m.email+" · "+m.status);
    }
    if (status==="confirmed" && future(e) && e.registration_mode!=="individual") {
      if (!e.team) {
        const teams=panel(card,"Teams");
        fields(teams,{name:"Team name"},"Create team",d=>save(path+"teams",d));
        for (const t of e.invites) button(teams,"Join "+t.name,()=>save(path+"teams/"+t.id+"/join"));
      } else if (e.team.captain_id===session.id) {
        fields(panel(card,"Invite a confirmed participant"),{email:"Student email|email"},
          "Invite",d=>save(path+"teams/"+e.team.id+"/invite",d));
        node(card,"p","Cancelling your registration disbands this team. Other members keep their seats.");
      }
    }
  }
  node(card,"p",future(e)?"Registration closes "+date(e.start_at):"Registration closed");
  if(id==="teams") return;
  if(id==="complaints") return complaint(card,path);
  node(card,"p","Registration · "+(e.registration_mode==="team"?"Team (2–"+e.team_max_size+" members)":e.registration_mode==="individual"?"Individual":"Individual or team"));
  if (status) node(row,"b",status.replace("_"," "),"badge");
  if (future(e)) {
    if (!status || status==="cancelled") button(row,e.seats_taken>=e.capacity?"Join waitlist":"Register",()=>save(path+"register"));
    if (["confirmed","waitlisted"].includes(status)) button(row,"Cancel registration",()=>save(path+"cancel"),"danger");
  }
  const teamReady=e.registration_mode!=="team" || e.team_members.filter(m=>m.status==="accepted").length>=2;
  if(status==="confirmed" && !teamReady) node(card,"p","Join a team of at least two confirmed participants before issuing your ticket.");
  if (status==="confirmed" && teamReady && ["published","ongoing"].includes(e.status)) {
    button(row,"Issue new QR ticket",async ()=>{
      const ticket=await api(path+"ticket",{});
      const out=modal(e.title);
      node(out,"p",eventDay(e)+" · "+(dashboard.venues.find(v=>v.id===e.venue_id)?.name||""));
      node(out,"p",future(e)?"Registration closes "+date(e.start_at):"Registration closed");
      node(out,"p","Only the latest code works. Keep it private.");
      node(out,"img").src="data:image/png;base64,"+ticket.png;
      node(out,"code",ticket.code);
      button(out,"Save QR ticket",()=>{
        const a=document.createElement("a");
        a.href="data:image/png;base64,"+ticket.png;
        a.download="eventify-ticket-"+e.id+".png";
        a.click();
      },"alt");
    });
  }
  if (id==="tickets") return;
  if (status==="checked_in" && e.feedback && !e.feedback_submitted) fields(panel(card,e.feedback.question),
    {rating:"Rating (1–5)|number",comment:"Feedback",consent:"I agree to link my feedback to my account|checkbox"},
    "Submit feedback",d=>save(path+"feedback",d));
  if(status==="checked_in") {
    if(e.feedback_submitted) node(card,"p","Feedback submitted ✓");
    if(e.certificate_code) button(row,"Download certificate (PDF)",()=>downloadFile(path+"certificate","eventify-"+e.certificate_code+".pdf"),"alt");
    else node(card,"p",e.certificate_released?"Complete feedback to unlock your certificate.":"Certificate pending committee release.");
  }
  if(id==="events") complaint(card,path);
}
function complaint(card,path){
  fields(panel(card,"Raise a complaint"),{message:"What happened?"},"Send",d=>save(path+"complaints",d));
}

function oversight(card,e,path,role) {
  const admin=role==="institute_admin";
  proposalDetails(card,e,path);
  const row=node(card,"div",null,"row");
  function state(target,label,reason=false) {
    button(row,label,()=>{
      const note=reason?prompt("Reason"):"";
      if (note===null) return;
      const acknowledge_overlap=target==="approved" && e.schedule_conflicts?.length
        ? confirm("Other published events overlap with this event. Publish anyway after reviewing the schedule?") : false;
      if(target==="approved" && e.schedule_conflicts?.length && !acknowledge_overlap) return;
      return save(path+"state",{state:target,version:e.version,note,acknowledge_overlap});
    },reason?"danger":"");
  }
  if (admin && e.status==="recommended") {
    for(const issue of e.venue_issues||[]) node(card,"p","Venue conflict · "+issue,"review-note");
    if(e.schedule_conflicts?.length) {
      const conflicts=panel(card,"Overlapping institute events");
      conflicts.open=true;
      for(const clash of e.schedule_conflicts) node(conflicts,"p",clash.title+" · "+clash.committee_code+" · "+date(clash.start_at));
    }
    state("approved","Approve & publish");
    button(row,"Request Changes",()=>revisionDialog(e,true),"alt");
    state("rejected","Reject",true);
  }
  if(admin && ["recommended","admin_changes_requested","published"].includes(e.status))
    button(row,"Cancel event",()=>revisionDialog(e,true,true),"danger");
  const closed=["completed","cancelled","rejected"].includes(e.status);
  if (!closed && admin) button(row,"Calculate integrity",async ()=>showRun(await save(path+"integrity")),"alt");
  if (!closed && admin) button(row,"Predict event success",async()=>showRun(await save(path+"success-prediction")),"alt");
  if (admin && e.metrics.feedback_count) button(row,"Analyze feedback",async()=>showRun(await save(path+"feedback-analysis")),"alt");
  const attendance=panel(card,"Attendance · "+e.metrics.attended+" verified");
  node(attendance,"p",e.metrics.registered+" registered · "+e.metrics.waitlisted+" waitlisted · "+e.metrics.feedback_count+" feedback responses");
  for(const participant of e.attendance) node(attendance,"p",participant.email+" · "+participant.status.replaceAll("_"," "));
  function review(parent,kind,item) {
    const status=item.status||item.decision;
    node(parent,"span",status||"Awaiting review","badge");
    if (admin && (!status||status==="pending") && item.created_by!==session.id) {
      for (const decision of ["approved","rejected"]) button(parent,decision==="approved"?"Approve":"Reject",
        ()=>save(path+"review/"+kind+"/"+item.id,{decision}),decision==="approved"?"alt":"danger");
    }
  }
  const files=panel(card,"Evidence & expenses");
  if(admin) uploads(files,path);
  for (const doc of e.documents) {
    const line=node(files,"div",null,"row");
    fileControls(line,path,doc);
    if(isProposalFile(doc)) node(line,"span",doc.status,"badge"); else review(line,"document",doc);
  }
  for (const cost of e.expenses) {
    const line=node(files,"div",null,"row");
    node(line,"span",cost.vendor+" · "+cost.category+" · ₹"+cost.amount+" · receipt #"+cost.receipt_id);
    review(line,"expense",cost);
  }
  const insights=panel(card,"Scores, recommendations & reports · "+e.runs.length);
  for (const r of [...e.runs].reverse()) {
    const line=node(insights,"div",null,"row");
    button(line,r.model_name+" #"+r.id+" · "+new Date(r.created_at+"Z").toLocaleString(),()=>showRun(r),"alt");
    review(line,"run",r);
  }
  const history=panel(card,"Proposal & audit history");
  node(history,"pre",JSON.stringify({event:e.public_id,type:e.event_type,committee:e.committee_id,
    setup:date(e.setup_start_at),teardown:date(e.teardown_end_at),
    expected:e.expected_attendance,accessible:e.accessible,complexity:e.complexity,history:e.history,audit:e.audit},null,2));
}

function showRun(r) {
  const out=modal(r.model_name==="integrity"?"Legacy planning score · "+r.result.score+"/100":r.model_name+" #"+r.id);
  node(out,"p",r.result_source.replace("_"," ")+" · v"+r.model_version+" · "+(r.decision||"Awaiting review"));
  if (r.model_name==="integrity") {
    for (const [name,f] of Object.entries(r.result.factors)) {
      node(out,"strong",name+" · "+f.points+" / "+f.maximum);
      node(out,"p",f.fix||"Ready");
    }
  } else {
    if(r.result.reconciliation) assessmentView(out,{...r.result.reconciliation,stage:"completed",ruleset:"integrity_audit-1"});
    for (const [key,value] of Object.entries(r.result)) if(key!=="reconciliation") node(out,"p",key.replaceAll("_"," ")+" · "+(typeof value==="object" && value!==null?JSON.stringify(value):value??"No data"));
  }
  node(panel(out,"Inputs and sources"),"pre",JSON.stringify(r.inputs,null,2));
  button(out,"Download record",()=>{
    const link=document.createElement("a");
    link.href=URL.createObjectURL(new Blob([JSON.stringify(r,null,2)],{type:"application/json"}));
    link.download=r.model_name+"-"+r.id+".json";
    link.click();
    setTimeout(()=>URL.revokeObjectURL(link.href),1000);
  });
}

function uploads(files,path){
  fields(files,{kind:"Type|@proposal,receipt,photo,approval,report",file:"JPEG or PNG · up to 4 MB|file"},
    "Upload",d=>save(path+"documents",d));
  {
    const attach=node(node(files,"label","Upload supporting PDF or DOCX"),"input");
    attach.type="file";
    attach.accept=".pdf,.docx";
    button(files,"Upload document",async()=>{
      if(!attach.files.length) throw Error("Select a PDF or DOCX");
      await save(path+"files",await readProposalFile(attach.files[0]));
    });
  }
}
function navigation(role,email) {
  document.body.className="workspace";
  byId("sidebar").hidden=false;
  const menu=byId("menu"), profile=byId("profile");
  menu.replaceChildren();
  profile.replaceChildren();
  node(profile,"span",email[0].toUpperCase(),"avatar");
  node(profile,"b",email);
  node(profile,"p",role.replaceAll("_"," "));
  node(menu,"small","Main menu");

  for(const [id,title] of links(role)){
    const a=node(menu,"a");
    a.href=address(id);
    if(id===view()){
      a.className="active";
      a.setAttribute("aria-current","page");
    }
    a.onclick=ev=>{
      if(ev.ctrlKey||ev.metaKey||ev.shiftKey||ev.altKey) return;
      ev.preventDefault();
      go(id);
    };
    const icon=icons[id]||"M4 4h16v16H4z M8 9h8 M8 14h5";
    const svg=document.createElementNS("http://www.w3.org/2000/svg","svg");
    svg.setAttribute("viewBox","0 0 24 24");
    svg.setAttribute("aria-hidden","true");
    const path=document.createElementNS(svg.namespaceURI,"path");
    path.setAttribute("d",icon);
    svg.append(path);
    a.append(svg,title);
  }
}
async function refresh() {
  const current=session;
  const data=await api("/dashboard");
  if (session!==current) return;
  session=data.account;
  dashboard=data;
  render();
}
function render(){
  const data=dashboard, {role,email}=session;
  const student=role==="student",admin=role==="institute_admin",committee=role.startsWith("committee");
  const id=view(), query=new URLSearchParams(location.search);
  const events=data.events;
  const selected=id==="events" && events.find(e=>e.id===Number(query.get("event")));
  app.replaceChildren();
  account.replaceChildren();
  navigation(role,email);
  document.title="Eventify++ | "+role.replaceAll("_"," ");
  button(account,"Refresh",refresh,"alt");
  button(account,"Sign out",async ()=>{await api("/logout",{}); location.replace("/login?signedout=1");});
  node(app,"small",role.replaceAll("_"," ")+" · Account "+session.id);

  if(admin) return instituteView(data,id,query,selected);
  if(id==="overview") return role==="committee_convenor"?convenerOverview(data):overview(role,data);
  if(committee && selected) return manageEvent(selected,query.get("tab"));
  if(committee && query.has("event") && id==="events") return node(app,"p","Event unavailable.");
  node(app,"h1",links(role).find(([key])=>key===id)[1]);
  if(id==="calendar" && committee) return committeeCalendar(data);
  if(id==="calendar"){
    const host=node(app,"section");
    host.id="calendar";
    calendar(host,data.calendar,e=>{
      const out=modal(e.title);
      node(out,"p",e.committee_code+" · "+e.event_type+" · "+e.status);
      node(out,"p",eventDay(e));
      if(role==="student") node(out,"p",future(e)?"Registration closes "+date(e.start_at):"Registration closed");
      const venue=data.venues.find(v=>v.id===e.venue_id);
      if(venue) node(out,"p",venue.name+" · "+venue.location);
      if(events.some(item=>item.id===e.id)) button(out,"View event",()=>jumpToEvent(e));
    });
    return;
  }
  if(id==="notifications"||id==="profile") return messages(data,id);
  if(id==="documents" && committee) return memberDocuments(data,query);
  if(id==="documents") return repository(data,admin);
  if(id==="team"||id==="committees"){

    if(committee) return memberDirectory(data);

    return directory(data,admin);
  }
  if(id==="tools") return toolsView(data,query.get("tool"));
  if(id==="analytics"||id==="budget") return analysisView(data,id);
  if(id==="venues") return planning(role,null,"venues");
  if(id==="events" && committee && (query.has("new")||query.has("edit"))){
    const editing=events.find(e=>e.id===Number(query.get("edit")));
    button(app,"Back to events",()=>go("events"),"alt");
    if(query.has("edit") && !editing) return node(app,"p","Proposal unavailable.");
    node(app,"h2",editing?"Edit proposal":"New proposal");
    return planning(role,editing);
  }
  if(selected && id==="events") button(app,"Back to events",()=>go("events"),"alt");
  else if(id==="events"){
    if(committee){
      {
        const header=node(app,"div",null,"member-heading");
        header.append(app.querySelector("h1"));
        button(header,"New proposal",()=>go("events",{new:1}),"new-proposal");
      }
      if(!data.venues.length) node(app,"p","Before saving a proposal, ask an institute administrator to open Committees → Add a venue.");
    }
    return listingView(data,student);
  }
  const subset=selected?[selected]:events.filter(e=>({
    tickets:["confirmed","checked_in","waitlisted"].includes(e.registration),
    teams:e.registration_mode!=="individual" && (e.team||e.invites?.length||e.registration==="confirmed"),
    certificates:e.registration==="checked_in",
    complaints:true
  })[id]);
  if(!subset.length) node(app,"p","Nothing here yet.");
  for (const e of subset) {
    const card=node(app,"article");
    card.id="event-"+e.id;
    card.dataset.type=e.event_type;
    if(e.urgent) {
      card.classList.add("urgent-card");
      node(card,"strong","● Priority approval requested","alert-label");
    }
    const path="/events/"+e.id+"/";
    const venue=data.venues.find(v=>v.id===e.venue_id);
    const row=node(card,"div",null,"row");
    node(row,"h2",e.title);
    node(row,"span",e.status,"badge");
    node(card,"strong",eventDay(e));
    node(card,"p",(venue?venue.name+" · "+venue.location:"Venue unavailable")+" · "+e.seats_taken+"/"+e.capacity+" seats filled");
    node(card,"p",e.description);
    node(card,"p",(e.committee_code||"")+" · "+e.event_type);
    if (role==="student") participation(card,e,path,id);
    else {
      node(card,"p","Planned ₹"+e.budget.planned+" · "+(e.budget.approved==null?"Budget awaiting approval":"Approved ₹"+e.budget.approved));
      oversight(card,e,path,role);
    }
    if(["events","complaints"].includes(id)) for (const c of e.complaints) {
      const issue=panel(card,"Complaint #"+c.id+" · "+c.status);
      node(issue,"p",c.message);
      if (c.response) node(issue,"p",c.response);
      else if (role!=="student") fields(issue,{message:"Response"},"Resolve",d=>save(path+"complaints/"+c.id,d));
    }
  }
}
async function readProposalFile(file) {
  if(file.size>4000000 || !file.size) throw Error("Select a nonempty file of up to 4 MB.");
  const content=await new Promise((resolve,reject)=>{
    const reader=new FileReader();
    reader.onload=()=>resolve(reader.result.split(",")[1]);
    reader.onerror=()=>reject(Error("Could not read the attachment"));
    reader.readAsDataURL(file);
  });
  return {filename:file.name,content};
}

function isProposalFile(doc) {
  return ["generated","docx","pdf"].includes(doc.kind);
}

async function downloadProposal(path,doc) {
  return downloadFile(path+"documents/"+doc.id,doc.filename);
}

async function downloadFile(path,filename) {
  const blob=await api(path);
  const link=document.createElement("a");
  link.href=URL.createObjectURL(blob);
  link.download=filename;
  link.click();
  setTimeout(()=>URL.revokeObjectURL(link.href),30000);
}

function proposalDetails(card,e,path) {
  const last=e.history.at(-1);
  if(last?.note) node(card,"p",last.new_status.replaceAll("_"," ")+" · "+last.note,"review-note");
  const process=node(card,"ol",null,"journey");
  const steps=["Draft","Convenor","Institute admin","Published"];
  const index=({draft:0,changes_requested:0,submitted:1,recommended:2,admin_changes_requested:1,published:3,ongoing:3,completed:3})[e.status];
  if(index!==undefined) steps.forEach((title,i)=>node(process,"li",title,i===index?"current":i<index?"passed":""));
  const info=panel(card,"Proposal details");
  info.open=["submitted","recommended","changes_requested","admin_changes_requested"].includes(e.status);
  const list=node(info,"dl",null,"facts");
  const date=istLabel;
  for(const [label,value] of [
    ["Committee",e.committee_code],["Submitted by",e.creator],["Type",e.event_type],
    ...(e.event_date?[["Event date",eventDay(e)]]:[["Setup",date(e.setup_start_at)],["Teardown ends",date(e.teardown_end_at)]]),
    ["Expected attendance",e.expected_attendance+" of "+e.capacity],
    ["Accessibility",e.accessible?"Required":"No requirement"],["Complexity",e.complexity+" / 5"],
    ["Registration",e.registration_mode+(e.registration_mode==="individual"?"":" · up to "+e.team_max_size)],["Proposal reference",e.public_id]
  ]) {
    const cell=node(list,"div");
    node(cell,"dt",label);
    node(cell,"dd",value);
  }
  node(info,"b","Programme Outcomes");
  for(const code of e.outcomes) node(info,"p",code+" · "+dashboard.outcomes[code]);
  const files=node(card,"div",null,"row");
  for(const id of [e.proposal_id,e.attachment_id]) {
    const doc=e.documents.find(d=>d.id===id);
    if(doc) button(files,id===e.proposal_id?"Download Word proposal · v"+doc.version:"Attachment · "+doc.filename,
      ()=>downloadProposal(path,doc),"alt");
  }
}

const icons={
  overview:"M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z",
  calendar:"M4 4h16v16H4z M8 2v4 M16 2v4 M4 10h16",
  events:"M3 6h18v4a2 2 0 0 0 0 4v4H3v-4a2 2 0 0 0 0-4z M14 6v12",
  notifications:"M4 17h16l-2-4V9a6 6 0 0 0-12 0v4z M10 21h4",
  documents:"M3 5h7l2 3h9v12H3z",
  analytics:"M4 3v17h17 M9 17V9 M14 17V5 M19 17v-6"
};
function links(role){
  const admin=role==="institute_admin";
  const items=role==="student"?
    {tickets:"My Tickets",teams:"My Teams",certificates:"Certificates",venues:"Venues",complaints:"Complaint Box",profile:"Profile"}:
    admin?{committees:"Committees",venues:"Venues",documents:"Documents",budget:"Budget",analytics:"Analytics"}:
    {documents:"Documents",team:"Team",tools:"Tools"};
  return Object.entries({overview:"Overview",events:admin?"Events & Approvals":"Events",calendar:"Calendar",...items,notifications:"Notifications"});
}
function view(){
  const id=new URLSearchParams(location.search).get("view");
  return links(session.role).some(([key])=>key===id)?id:"overview";
}
function address(id,params={}){
  return location.pathname+"?"+new URLSearchParams({view:id,...params});
}
function navigate(){
  byId("viewer").close();
  notice.textContent="";
  render();
  app.focus({preventScroll:true});
  window.scrollTo(0,0);
}
function go(id,params){
  const url=address(id,params);
  if(url!==location.pathname+location.search) history.pushState(null,"",url);
  navigate();
}
window.addEventListener("popstate",()=>{if(session) navigate();});
function jumpToEvent(e){go("events",{event:e.id});}
const date=istLabel;
const future=e=>e.status==="published" && e.start_at>Date.now()/1000;
const revisions=e=>["changes_requested","admin_changes_requested"].includes(e.status);
function eventSummary(parent,e){
  const row=node(parent,"div",null,"row task");
  const text=node(row,"div");
  node(text,"b",e.title);
  node(text,"p",eventDay(e)+" · "+e.committee_code+" · "+e.event_type+" · "+e.status.replaceAll("_"," "));
  if(e.history?.at(-1)?.note) node(text,"p",e.history.at(-1).note);
  const review=(session.role==="committee_convenor" && ["submitted","admin_changes_requested"].includes(e.status)) ||
    (session.role==="institute_admin" && e.status==="recommended");
  button(row,e.urgent&&review?"Priority · review now":review?"Review proposal":"View event",()=>jumpToEvent(e),e.urgent?"priority":"alt");
}
function listingView(data,student){
  const filters={"All events":()=>true,Pending:e=>session.role==="committee_convenor"?["submitted","admin_changes_requested"].includes(e.status):["submitted","recommended"].includes(e.status),
    Drafts:e=>e.status==="draft",Submitted:e=>e.status==="submitted",
    "Awaiting institute":e=>e.status==="recommended","Revisions required":revisions,
    Approved:e=>!!e.published_at,Upcoming:future,Ongoing:e=>e.status==="ongoing",Completed:e=>e.status==="completed"};
  const events=data.events.filter(e=>!student||["published","ongoing"].includes(e.status));
  const bar=node(app,"div",null,"row");
  bar.id="events";
  const search=node(bar,"input");
  search.type="search";
  search.placeholder="Search events";
  search.ariaLabel="Search events";
  const category=node(bar,"select");
  category.ariaLabel="Filter by event category";
  node(category,"option","All categories").value="";
  for(const type of new Set(events.map(e=>e.event_type))) node(category,"option",type);
  const status=node(bar,"select");
  status.ariaLabel="Proposal status";
  for(const key of Object.keys(filters)){
    if(student&&!["All events","Upcoming","Ongoing"].includes(key)) continue;
    if(session.role==="institute_admin"&&["Pending","Drafts","Submitted"].includes(key)) continue;
    node(status,"option",key);
  }
  const initial=new URLSearchParams(location.search).get("filter");
  if([...status.options].some(o=>o.value===initial)) status.value=initial;
  const list=node(app,"section",null,"queue");
  function draw(){
    list.replaceChildren();
    const matches=events.filter(e=>filters[status.value](e)&&(!category.value||category.value===e.event_type)&&
      [e.title,e.description,e.committee_code,e.event_type].join(" ").toLowerCase().includes(search.value.toLowerCase().trim()));
    matches.sort((a,b)=>Number(!!b.urgent)-Number(!!a.urgent)||(student?a.start_at-b.start_at:b.id-a.id));
    for(const e of matches) eventSummary(list,e);
    if(!matches.length) node(list,"p",events.length?"No events match these filters.":"No events available yet.");
  }
  search.oninput=category.onchange=draw;
  status.onchange=()=>{
    history.replaceState(null,"",address("events",{filter:status.value}));
    draw();
  };
  draw();
}
function overview(role,data){
  const student=role==="student",admin=role==="institute_admin",member=role==="committee_member";
  const events=data.events;
  const upcoming=events.filter(future).sort((a,b)=>a.start_at-b.start_at);
  const today=istStamp(istDate(Date.now()/1000)+"T00:00")*1000;
  const tomorrow=today+86400000;
  const daily=events.filter(e=>["published","ongoing","completed"].includes(e.status)&&e.start_at*1000<tomorrow&&e.end_at*1000>today);
  const pending=events.filter(e=>admin?e.status==="recommended":member?["submitted","recommended"].includes(e.status):["submitted","admin_changes_requested"].includes(e.status));
  node(app,"h1",student?"Welcome back, "+(data.preferences.display_name||"Student")+"!":admin?"Dashboard Overview":member?"Welcome, Member":"Welcome, Convenor");
  if(member && !data.committees[0]?.members.find(m=>m.id===session.id)?.full_name)
    button(app,"Complete my team profile",()=>go("team",{profile:1}),"alt");
  const metrics=node(app,"div",null,"metrics");
  function metric(title,count,target){
    const filter={"Events conducted":"Completed","Revisions required":"Revisions required",Upcoming:"Upcoming",
      "Pending proposals":admin?"Awaiting institute":"Pending"}[title];
    const tile=button(metrics,"",()=>go(target,filter?{filter}:{}));
    node(tile,"span",title);
    node(tile,"b",count);
  }
  if(admin) metric("Committees",data.committees.length,"committees");
  if(!student) metric("Events conducted",events.filter(e=>e.status==="completed").length,"events");
  metric("Upcoming",upcoming.length,"events");
  metric("Today",daily.length,"calendar");
  if(student){
    for(const [key,title] of Object.entries({confirmed:"Confirmed",waitlisted:"Waitlisted",checked_in:"Checked in"}))
      metric(title,events.filter(e=>e.registration===key).length,"tickets");
  }else{
    metric("Pending proposals",pending.length,"events");
    if(!admin) metric("Revisions required",events.filter(revisions).length,"events");
    if(!member){
      const sum=key=>data.committees.reduce((n,c)=>n+c.metrics[key],0);
      node(app,"p",budgetText({approved:sum("approved"),spent:sum("spent"),pending:sum("pending")}));
    }
  }
  function highlights(title,list){
    if(!list.length) return;
    const box=node(app,"section");
    node(box,"h2",title);
    list.slice(0,3).forEach(e=>eventSummary(box,e));
  }
  highlights("Today",daily);
  const later=upcoming.filter(e=>!daily.includes(e));
  if(!student) highlights("Upcoming events",later);
  if(student){
    const interests=data.preferences.interests.toLowerCase().split(",").map(x=>x.trim()).filter(Boolean);
    const suggested=later.filter(e=>interests.includes(e.event_type.toLowerCase())&&!e.registration);
    const featured=suggested[0]||later[0];
    const banner=node(app,"div",null,"spotlight");
    node(banner,"small",suggested.length?"Recommended for you":"Upcoming events");
    node(banner,"h2",featured?.title||"Ready for your next campus adventure?");
    node(banner,"p",featured?eventDay(featured)+" · "+featured.event_type:"New events will appear here.");
    if(featured) button(banner,"View event",()=>jumpToEvent(featured),"alt");
    highlights("More upcoming events",later.filter(e=>e!==featured));
    if(!suggested.length) node(app,"p",interests.length?"No new events match your interests yet.":"Set interests in Notifications for personalized recommendations.");
  }else{
    highlights("Pending proposals",pending);
    if(admin) for(const c of data.committees.slice(0,5)) node(app,"p",c.code+" · "+performanceText(c.metrics));
    const activity=events.flatMap(e=>e.audit.map(a=>({e,a}))).sort((x,y)=>y.a.id-x.a.id);
    node(app,"h2","Recent activity");
    if(!activity.length) node(app,"p","No activity yet.");
    for(const {e,a} of activity.slice(0,4)) node(app,"p",e.title+" · "+a.action+" · "+new Date(a.created_at+"Z").toLocaleString());
  }
  node(app,"h2","Recent notifications");
  alerts(app,data.notifications.slice(-4));
}
function alerts(parent,items){
  if(!items.length) node(parent,"p","You're all caught up.");
  for(const n of [...items].reverse()) node(parent,"p",n.message);
}
function messages(data,id){
  const pref=data.preferences;
  const profile=id==="profile";
  if(profile) node(app,"p",session.email+" · Student");
  if(pref){
    const spec=profile?{display_name:"Name for certificates|text|optional"}:{
      interests:"Interests and notification categories, comma separated (blank = all)|text|optional",
      event_notifications:"Notify me about published events|checkbox|optional"};
    const form=fields(app,spec,profile?"Save profile":"Save preferences",d=>save("/student/preferences",{...pref,...d}));
    for(const key of Object.keys(spec)){
      const input=form.elements[key];
      if(input.type==="checkbox") input.checked=pref[key];
      else input.value=pref[key];
    }
  }
  if(!profile){
    for(const e of data.events) for(const team of e.invites||[]) button(app,e.title+" · Invitation to "+team.name,()=>go("teams"));
    alerts(app,data.notifications);
  }
}
function fileControls(parent,path,doc){
  node(parent,"span","#"+doc.id+" · "+doc.filename+" · v"+doc.version);
  const url=path+"documents/"+doc.id;
  button(parent,"Preview",async()=>{
    if(isProposalFile(doc)||doc.kind.startsWith("file_")){
      const result=await api(url+"/preview");
      const out=modal(doc.filename);
      node(out,"p","Text preview · up to 20,000 characters and five PDF pages");
      node(out,"pre",result.text||"No readable text. Download to view the original.");
    }else{
      const blob=await api(url);
      const img=node(modal(doc.filename),"img");
      img.onload=()=>URL.revokeObjectURL(img.src);
      img.src=URL.createObjectURL(blob);
    }
  },"alt");
  button(parent,"Download",()=>downloadProposal(path,doc),"alt");
}
function repository(data,admin){
  if(!data.events.length) node(app,"p","No accessible event folders yet.");
  const folders=new Map();
  for(const e of data.events){
    if(admin&&!folders.has(e.committee_code)) folders.set(e.committee_code,panel(app,e.committee_code));
    const folder=panel(folders.get(e.committee_code)||app,e.title+" · #"+e.id+" · "+e.documents.length+" files");
    const path="/events/"+e.id+"/";
    uploads(folder,path);
    for(const doc of e.documents){
      const row=node(folder,"div",null,"row");
      fileControls(row,path,doc);
      node(row,"span",doc.status,"badge");
    }
  }
}
function directory(data,admin){
  if(!data.committees.length) node(app,"p","No active committees.");
  for(const c of data.committees){
    const box=node(app,"section");
    node(box,"h2",c.code+" · "+c.members.length+" members");
    const events=data.events.filter(e=>e.committee_code===c.code);
    for(const m of c.members){
      node(box,"h3","#"+m.id+" · "+m.email+" · "+m.role.replaceAll("_"," "));
    }
    if(admin){
      node(box,"p",performanceText(c.metrics));
      for(const e of events) eventSummary(box,e);
    }
  }
}
function budgetText(m){
  return "Approved ₹"+m.approved+" · Spent ₹"+m.spent+" · Pending ₹"+m.pending+" · "+(m.approved?Math.round(m.spent*100/m.approved)+"% utilized":"No approved budget");
}
function performanceText(m){
  return m.event_count+" events · "+m.completed+" completed · "+m.cancelled+" cancelled after publication · "+m.registered+" registrations · "+m.attended+" attended · "+(m.average_rating==null?"No ratings":m.average_rating+"/5")+" · "+(m.attendance_target_pct==null?"No attendance target":m.attendance_target_pct+"% of target");
}
function analysisView(data,id){
  if(id!=="budget"){
    const decided=data.events.filter(e=>e.published_at||e.status==="rejected");
    node(app,"p","Approval rate · "+(decided.length?Math.round(100*decided.filter(e=>e.published_at).length/decided.length)+"%":"No decisions yet"));
  }
  if(!data.committees.length) node(app,"p","No committees to compare yet.");
  for(const c of data.committees){
    const box=node(app,"section");
    node(box,"h2",c.code);
    if(id!=="budget") node(box,"p",performanceText(c.metrics));
    node(box,"p",budgetText(c.metrics));
    if(id==="budget") for(const e of data.events.filter(e=>e.committee_code===c.code&&e.budget.approved!=null))
      button(box,e.title+" · "+budgetText(e.metrics),()=>jumpToEvent(e),"alt");
  }
}
function toolsView(data,key){
  const names=new Map([["success-prediction","Event Success Predictor"],["feedback-analysis","Event Feedback Analyzer"],
    ["venue","Venue Availability and Capacity Finder"],["workforce","Workforce Predictor"]]);
  if(session.role==="committee_convenor"){
    names.set("performance","Committee Performance Indicators");
    names.set("budget","Budget Monitoring and Analysis");
  }
  if(!names.has(key)){
    const grid=node(app,"div",null,"resources tool-grid");
    for(const [id,title] of names) button(grid,title,()=>go("tools",{tool:id}),"alt");
    return;
  }
  button(app,"All tools",()=>go("tools"),"alt");
  node(app,"h2",names.get(key));
  if(["performance","budget"].includes(key)) return committeeAnalysis(data,key);
  return memberTool(data,key);
}
// Refresh shared event changes without interrupting edits or closing tickets.
let syncing=false;
async function syncEvents() {
  const idle=()=>session && !document.hidden && !byId("viewer").open &&
    !app.querySelector(".admin-filters:focus-within,.admin-filters[data-dirty],details[open] form, form[data-dirty], article form:focus-within, input[type=search]:focus") &&
    !app.querySelector("input[type=search]")?.value && !app.querySelector("#events select:has(option:checked:not(:first-child)),select:focus") && !document.querySelector("button:disabled");
  if(syncing || !idle()) return;
  syncing=true;
  const current=dashboard;
  try {
    const next=await api("/dashboard");
    if(current===dashboard && idle() && JSON.stringify(next)!==JSON.stringify(current)) {
      await refresh();
    }
  } catch(err) {
    notice.textContent=err.message;
  } finally { syncing=false; }
}
document.addEventListener("visibilitychange",syncEvents);
setInterval(syncEvents,15000);


window.addEventListener("pagehide",()=>{document.body.hidden=true;});
window.addEventListener("pageshow",event=>{if(event.persisted) location.reload();});
refresh().catch(err=>{
  notice.textContent=err.message;
  button(account,"Try again",()=>location.reload());
});
