"use strict";

const money=n=>n==null?"Awaiting approval":"₹"+n.toLocaleString("en-IN");
const ratio=(a,b)=>b?Number((100*a/b).toFixed(1))+"%":"—";
const readable=s=>s.replaceAll("_"," ");
const stampUTC=s=>new Date(s+"Z").toLocaleString();
const eventDay=e=>e.event_date?e.event_date+" · whole day (IST)":date(e.start_at)+" – "+date(e.end_at);
const eventPath=e=>"/events/"+e.id+"/";
const latestComments=e=>e.history.filter(h=>h.note && ["changes_requested","admin_changes_requested","rejected"].includes(h.new_status));

function facts(parent,values){
  const grid=node(parent,"dl",null,"event-facts");
  for(const [title,value] of Object.entries(values)){
    const cell=node(grid,"div");
    node(cell,"dt",title);
    node(cell,"dd",value??"—");
  }
}

function revisionDialog(e,admin=false,cancel=false){
  const out=modal(cancel?"Cancel event":"Request Changes");
  node(out,"h3",e.title);
  node(out,"p",cancel?"This ends the event and releases any reservation. This action cannot be undone.":
    "The "+(admin?"convener":"proposal author")+" will receive your comments.");
  const error=node(out,"p");
  error.role="alert";
  const spec={note:(cancel?"Cancellation reason":"Required revision comments")+"|textarea"};
  if(admin && !cancel){
    spec.suggested_date="Suggest a different date (optional)|date|optional";
    for(const [key,label] of Object.entries({setup_start_at:"Setup",start_at:"Start",end_at:"End",teardown_end_at:"Cleanup ends"}))
      spec["suggest_"+key]=label+" (IST, timed suggestion)|datetime-local|optional";
    spec.suggested_venue="Suggest a venue (optional)|@|optional";
  }
  const form=fields(out,spec,
    cancel?"Confirm cancellation":"Send Revision Request",async d=>{
      try{
        if(!d.note.trim()) throw Error("Enter a reason before sending.");
        if(!d.suggested_date) delete d.suggested_date;
        if(!d.suggested_venue) delete d.suggested_venue;
        const keys=["setup_start_at","start_at","end_at","teardown_end_at"];
        if(keys.some(k=>d["suggest_"+k])){
          if(!keys.every(k=>d["suggest_"+k])||d.suggested_date)
            throw Error("Enter all four times and leave the whole-day date empty.");
          d.suggestion={venue_id:Number(d.suggested_venue||e.venue_id)};
          for(const k of keys) d.suggestion[k]=d["suggest_"+k];
          delete d.suggested_venue;
        }
        for(const k of keys) delete d["suggest_"+k];
        await save(eventPath(e)+"state",{...d,state:cancel?"cancelled":admin?"admin_changes_requested":"changes_requested",
          version:e.version,note:d.note.trim()});
        byId("viewer").close();
      }catch(err){error.textContent=err.message;}
    });
  if(admin && !cancel){
    const list=form.elements.suggested_venue;
    list.replaceChildren();
    node(list,"option","No suggestion").value="";
    for(const v of dashboard.venues.filter(v=>v.active && v.capacity>=e.capacity))
      node(list,"option",v.name+" · "+v.capacity+" seats").value=v.id;
    for(const input of form.querySelectorAll("input[type=datetime-local]")) input.step=1;
    for(const v of e.slots||[]) button(form,v.name+" · "+istLabel(v.start_at)+" – "+istLabel(v.end_at),()=>{
      list.value=v.id;
      form.elements.suggested_date.value="";
      for(const k of ["setup_start_at","start_at","end_at","teardown_end_at"]) form.elements["suggest_"+k].value=istInput(v[k]);
    },"alt");
    form.elements.suggested_date.min=istDate(Date.now()/1000+86400);
  }
  form.className="revision-form";
  form.elements.note.maxLength=1000;
  form.elements.note.focus();
  if(cancel) form.querySelector("button").className="danger";
  button(form,"Cancel",()=>byId("viewer").close(),"alt");
}

function eventActions(card,e){
  if(isInstitute()) return instituteActions(card,e);
  const chair=session.role==="committee_convenor", author=e.created_by===session.id;
  const reviewing=chair && ["submitted","admin_changes_requested"].includes(e.status);
  const row=node(card,"div",null,"row event-actions");
  const edit=()=>go("events",{edit:e.id});
  const change=(state,urgent=false)=>save(eventPath(e)+"state",{version:e.version,state,urgent});
  if(reviewing){
    if(e.proposal_id && e.status==="submitted") button(row,"Approve & Forward to Institute Admin",()=>change("recommended"),"forward");
    button(row,"Request Changes",()=>revisionDialog(e),"alt");
    button(row,"Edit Proposal",edit,e.status==="submitted"?"alt":"");
  }
  if(author && e.status==="draft"){
    if(e.proposal_id) button(row,"Submit Proposal",()=>change("submitted"),"forward");
    button(row,"Edit Draft",edit,"alt");
  }
  if(author && ["changes_requested","rejected"].includes(e.status))
    button(row,e.status==="rejected"?"Revise Proposal":"Edit and Resubmit Proposal",edit);
  if(chair && e.status==="published") button(row,"Start check-in",()=>change("ongoing"));
  if(chair && e.status==="ongoing") button(row,"Complete event",()=>change("completed"));
  const comments=latestComments(e);
  if(comments.length && !e.published_at){
    button(row,"View Reviewer Comments",()=>reviewComments(modal("Reviewer comments"),e),"alt");
    if(revisions(e)||e.status==="rejected") node(card,"p",comments.at(-1).note,"review-note");
  }
  if(chair && ["draft","submitted","changes_requested","admin_changes_requested","recommended","published"].includes(e.status)){
    const more=button(row,"More actions",()=>{
      const out=modal("More actions");
      const actions=node(out,"div",null,"row");
      if(e.proposal_id && e.status==="submitted") button(actions,"Request priority approval",async()=>{
        byId("viewer").close();
        await change("recommended",true);
      },"alt");
      button(actions,"Cancel event",()=>revisionDialog(e,false,true),"danger");
    },"alt more-actions");
    more.setAttribute("aria-haspopup","dialog");
  }
  if(!row.children.length) row.remove();
}

function reviewComments(host,e){
  for(const h of latestComments(e).reverse()){
    node(host,"b",e.reviewers[h.changed_by]+" · "+stampUTC(h.created_at));
    node(host,"p",h.note,"review-note");
  }
}

function manageEvent(e,tab){
  const venue=dashboard.venues.find(v=>v.id===e.venue_id);
  const live=["published","ongoing","completed"].includes(e.status);
  const done=e.status==="completed",m=e.metrics;
  button(app,"← Back to events",()=>go("events"),"alt");
  const card=node(app,"article",null,"event-card");
  node(card,"small",(isInstitute()?groupName(e.committee_id):e.committee_code)+" · "+e.event_type);
  const row=node(card,"div",null,"row");
  node(row,"h2",e.title);
  node(row,"span",readable(e.status),"badge");
  facts(card,{...(isInstitute()?{"Faculty convener":facultyName(e.committee_id)}:{}),"Event date":eventDay(e),Venue:venue?venue.name+" · "+venue.location:"Unavailable",
    Registrations:m.registered+" / "+e.capacity,[e.budget.approved==null?"Proposed budget":"Approved budget"]:money(e.budget.approved??m.planned)});
  const steps=node(card,"ol",null,"journey");
  const position=e.published_at?3:({submitted:1,admin_changes_requested:1,recommended:2,rejected:2})[e.status]??0;
  ["Draft","Convener","Institute admin","Published"].forEach((label,i)=>node(steps,"li",label,i===position?"current":i<position?"passed":""));
  eventActions(card,e);
  const tabs={proposal:["Proposal",proposalTab]};
  if(live){
    tabs.attendance=["Registrations & Attendance",attendanceTab];
    tabs.feedback=["Feedback",feedbackTab];
  }
  tabs.documents=["Documents",documentsTab];
  if(e.budget.approved!=null) tabs.budget=["Budget & Expenses",budgetTab];
  if(done) tabs.certificates=["Certificates",certificateTab];
  if(!["cancelled","rejected"].includes(e.status)) tabs.reports=["Reports & Analysis",reportsTab];
  tabs.history=["History",historyTab];
  if(!Object.hasOwn(tabs,tab)) tab="proposal";
  const nav=node(app,"nav",null,"event-tabs");
  nav.ariaLabel="Event management";
  for(const [id,[label]] of Object.entries(tabs)){
    const link=button(nav,label,()=>{
      go("events",{event:e.id,tab:id});
      app.querySelector(".event-tabs").scrollIntoView({block:"start"});
    },"alt");
    if(tab===id) link.setAttribute("aria-current","page");
  }
  const body=node(app,"section",null,"event-panel");
  tabs[tab][1](body,e,eventPath(e));
}

function proposalTab(host,e,path){
  readinessCard(host,e,path);
  const current=e.documents.find(d=>d.id===e.proposal_id);
  node(host,"h3","Proposal"+(current?" · v"+current.version:""));
  node(host,"p",e.description);
  facts(host,{"Submitted by":e.creator,"Expected attendance":e.expected_attendance,
    Registration:e.registration_mode+(e.registration_mode==="individual"?"":" · up to "+e.team_max_size),
    Accessibility:e.accessible?"Required":"No requirement",Complexity:e.complexity+" / 5",
    ...(!e.event_date?{"Setup":date(e.setup_start_at),"Teardown ends":date(e.teardown_end_at)}:{}),
    ...(e.budget.approved!=null && e.budget.approved!==e.budget_limit?{"Requested budget":money(e.budget_limit)}:{}),"Reference":e.public_id});
  node(host,"p","Required facilities · "+(e.required_facilities?.join(", ")||"None"));
  if(!isInstitute()){
    for(const issue of e.venue_issues||[]) node(host,"p",issue,"review-note");
    if(e.pending_conflict) node(host,"p","A competing request is pending. No booking has been made.","review-note");
  }
  for(const v of e.suggestions||[]) node(host,"p","Institute suggestion · "+v.status+" · "+
    venueById(v.venue_id)?.name+" · "+eventDay(v)+" · reserved interval if approved "+date(v.setup_start_at)+" – "+date(v.teardown_end_at));
  if(e.schedule_history?.length){
    const history=panel(host,"Schedule revisions");
    for(const h of e.schedule_history) node(history,"p","v"+h.version+" · "+eventDay(h)+" · "+venueById(h.venue_id)?.name+
      (h.event_date?"":" · setup "+date(h.setup_start_at)+" · cleanup through "+date(h.teardown_end_at)));
  }
  node(host,"h3","Programme Outcomes");
  for(const code of e.outcomes) node(host,"p",code+" · "+dashboard.outcomes[code]);
  for(const d of e.documents.filter(d=>[e.proposal_id,e.attachment_id].includes(d.id)))
    fileControls(node(host,"div",null,"row member-file"),path,d);
  if(latestComments(e).length){
    node(host,"h3","Reviewer comments");
    reviewComments(host,e);
  }
}

function attendanceTab(host,e,path){
  const accepted=e.attendance.filter(r=>["checked_in","confirmed"].includes(r.status));
  const team=accepted.filter(r=>r.team_id);
  facts(host,{"Registered":accepted.length,"Individual":accepted.length-team.length,
    "Team participants":team.length,Teams:new Set(team.map(r=>r.team_id)).size,
    Waitlisted:e.metrics.waitlisted,Verified:e.metrics.attended,Attendance:ratio(e.metrics.attended,accepted.length)});
  if(!isInstitute() && e.status==="ongoing"){
    node(host,"h3","Check in attendees");
    fields(host,{photo:"Camera or QR photo|file"},"Scan QR",d=>save(path+"scan-photo",d));
    fields(host,{code:"Ticket code"},"Check in",d=>save(path+"scan",d));
  }else if(e.status==="published") node(host,"p","Scanning opens when the convener starts check-in.");
  const filters=node(host,"div",null,"row");
  const search=node(node(filters,"label","Search participants"),"input");
  search.type="search";
  const filter=node(node(filters,"label","Registration status"),"select");
  node(filter,"option","All statuses").value="";
  for(const status of new Set(e.attendance.map(r=>r.status))) node(filter,"option",readable(status)).value=status;
  const list=node(host,"div");
  search.oninput=filter.onchange=()=>{
    list.replaceChildren();
    for(const r of e.attendance){
      if(filter.value && r.status!==filter.value) continue;
      if(![r.email,r.team].join(" ").toLowerCase().includes(search.value.toLowerCase().trim())) continue;
      const row=node(list,"div",null,"row task");
      node(row,"b",r.email);
      node(row,"span",r.team||"Individual");
      node(row,"span",readable(r.status),"badge");
    }
    if(!list.children.length) node(list,"p","No matching registrations.");
  };
  search.oninput();
}

function feedbackTab(host,e,path){
  if(!e.feedback && isInstitute()) node(host,"p","The committee has not published a feedback form yet.");
  else if(!e.feedback){
    node(host,"h3","Create feedback form");
    node(host,"p","Verified attendees can submit a rating and comment once.");
    const form=fields(host,{question:"Feedback question|textarea"},"Publish form",(d,submitter)=>
      save(path+"form",{...d,published:submitter!==draft}));
    const draft=node(form,"button","Save feedback draft","alt");
    if(e.feedback_draft){
      form.elements.question.value=e.feedback_draft.question;
      node(host,"p","Draft saved · visible only to your committee");
    }
  }else{
    node(host,"h3",e.feedback.question);
    node(host,"p","Published · open to verified attendees");
    facts(host,{"Responses":e.metrics.feedback_count,"Average rating":e.metrics.average_rating==null?"—":e.metrics.average_rating+" / 5"});
    for(const [rating,count] of Object.entries(e.ratings)) chartRow(host,rating+" / 5",count,e.metrics.feedback_count);
    if(e.metrics.feedback_count) analyzeFeedback(host,e);
  }
  for(const c of e.complaints){
    node(host,"h3","Complaint #"+c.id+" · "+c.status);
    node(host,"p",c.message);
    if(c.response) node(host,"p",c.response);
    else if(session.role==="committee_convenor"||isInstitute()) fields(host,{message:"Response"},"Resolve",d=>save(path+"complaints/"+c.id,d));
  }
}

function analyzeFeedback(host,e){
  button(host,"Analyze feedback",async()=>{
    const result=await api("/member/feedback",{event:e.id,source:"Collected feedback"});
    const out=modal("Feedback analysis");
    for(const [title,values] of Object.entries(result)){
      node(out,"h3",title);
      if(typeof values==="string"||Array.isArray(values)) node(out,"p",[values].flat().join(" · "));
      else if(Object.keys(values).length) facts(out,values);
      else node(out,"p","No matching feedback.");
    }
    button(out,"Download analysis",()=>downloadText("feedback-"+e.id+".json",JSON.stringify(result,null,2)));
  },"alt");
}

function documentsTab(host,e,path){
  node(host,"h3","Event files");
  button(host,isInstitute()?"Open event folder":"Open folder and upload",()=>go("documents",{folder:e.id}),"alt");
  const records=folderRecords(e);
  for(const [key,title] of Object.entries(documentGroups)){
    const docs=records.filter(d=>d.category===key);
    if(!docs.length) continue;
    node(host,"h3",title,"subheading");
    for(const d of docs.reverse()){
      const row=node(host,"div",null,"row member-file");
      if(d.report) button(row,d.filename+" · v"+d.version,()=>showRun(d.report),"alt");
      else fileControls(row,path,d);
      node(row,"span",d.status,"badge");
      node(row,"span",stampUTC(d.report?.created_at||d.created_at));
      if(isInstitute()&&!d.report&&!isProposalFile(d)) reviewControls(row,path,"document",d);
    }
  }
  if(!records.length) node(host,"p","No files yet.");
}

function budgetTab(host,e,path){
  const m=e.metrics;
  facts(host,{"Proposed":money(m.planned),Approved:money(m.approved),Expenditure:money(m.spent),
    "Remaining":money(m.approved-m.spent),Pending:money(m.pending),Utilization:ratio(m.spent,m.approved)});
  node(host,"h3","Expense records");
  for(const cost of e.expenses){
    node(host,"b",cost.vendor+" · "+cost.category+" · "+money(cost.amount)+" · "+cost.status);
    const receipt=e.documents.find(d=>d.id===cost.receipt_id);
    if(receipt){
      const row=node(host,"div",null,"row member-file");
      fileControls(row,path,receipt);
      node(row,"span","Receipt · "+receipt.status,"badge");
      if(isInstitute()){
        reviewControls(row,path,"document",receipt);
        reviewControls(row,path,"expense",cost);
      }
    }
  }
  if(!e.expenses.length) node(host,"p","No expenses submitted.");
  if(isInstitute()||e.status==="cancelled") return;
  fields(host,{file:"Receipt · JPEG or PNG|file"},"Upload receipt",d=>save(path+"documents",{...d,kind:"receipt"}));
  const available=e.documents.filter(d=>d.kind==="receipt" && d.status!=="rejected" && !e.expenses.some(c=>c.receipt_id===d.id));
  if(!available.length) return;
  const form=fields(host,{amount:"Amount (₹)|number",category:"Expense category",vendor:"Vendor",receipt_id:"Receipt|@"},
    "Submit expense",d=>save(path+"expenses",d));
  form.elements.amount.min=1;
  form.elements.receipt_id.replaceChildren();
  for(const d of available) node(form.elements.receipt_id,"option",d.filename+" · #"+d.id).value=d.id;
}

function certificateTab(host,e,path){
  facts(host,{"Verified attendees":e.metrics.attended,"Feedback submitted":e.metrics.feedback_count,
    "Eligible":e.metrics.feedback_count,"Released to students":e.certificates_issued});
  node(host,"p",e.certificate_released?"Released · "+e.certificates_issued+" certificates unlocked. Remaining attendees unlock theirs after feedback.":
    "Release generates certificates for verified attendees who submitted feedback. Release is final.");
  async function preview(d){
    const blob=await api(path+"certificate-preview",d);
    const url=URL.createObjectURL(blob);
    const link=node(modal("Certificate preview"),"a","Open preview PDF");
    link.href=url;
    link.target="_blank";
    link.rel="noopener";
    byId("viewer").addEventListener("close",()=>URL.revokeObjectURL(url),{once:true});
  }
  if(isInstitute()&&!e.certificate_released) return node(host,"p","Awaiting committee release.");
  if(e.certificate_released) return button(host,"Preview certificate",()=>preview({}),"alt");
  if(!e.feedback) return node(host,"p","Publish the feedback form before releasing certificates.");
  node(host,"p","Choose a landscape image with space for the recipient name, or use the Eventify template.");
  const form=fields(host,{template:"Certificate background (optional)|file|optional",
    name_y:"Name position from top (20–80%)|number"},"Release certificates",async(d,submitter)=>{
      if(submitter===check) return preview(d);
      if(confirm("Generate and release eligible certificates?")) await save(path+"certificates",d);
    });
  Object.assign(form.elements.name_y,{value:52,min:20,max:80});
  const check=node(form,"button","Preview certificate","alt");
}

function reportsTab(host,e,path){
  if(e.status==="completed") auditCards(host,e,path);
  const m=e.metrics;
  facts(host,{"Expected attendance":e.expected_attendance,Registrations:m.registered,
    "Verified attendance":m.attended,"Attendance rate":ratio(m.attended,m.registered),
    "Average rating":m.average_rating,"Expenditure":money(m.spent),"Budget utilization":ratio(m.spent,m.approved)});
  const row=node(host,"div",null,"row");
  if(e.status==="completed"){if(!isInstitute()) button(row,"Generate report",async()=>showRun(await save(path+"report")));}
  else{
    button(row,"Legacy planning score",async()=>showRun(await save(path+"integrity")));
    button(row,"Predict event success",async()=>showRun(await save(path+"success-prediction")),"alt");
  }
  if(m.feedback_count) analyzeFeedback(row,e);
  for(const r of [...e.runs].reverse()){
    const line=node(host,"div",null,"row member-file");
    node(line,"b",(r.model_name==="integrity"?"Legacy planning score":readable(r.model_name))+" · "+stampUTC(r.created_at));
    node(line,"span",r.result.predicted_class||r.result.status||r.decision||readable(r.result_source));
    if(isInstitute()) reviewControls(line,path,"run",r);
    button(line,"View results",()=>showRun(r),"alt");
    button(line,"Download",()=>downloadText(r.model_name+"-"+r.id+".json",JSON.stringify(r,null,2)),"alt");
  }
  if(!e.runs.length) node(host,"p","No recorded assessments or reports yet.");
}

function historyTab(host,e,path){
  if(e.status==="completed") auditCards(host,e,path,true);
  const timeline=node(host,"ol",null,"event-history");
  const records=[
    ...e.history.map(h=>({time:h.created_at,title:(h.old_status?readable(h.old_status)+" → ":"")+readable(h.new_status),
      text:[e.reviewers[h.changed_by],h.note].filter(Boolean).join(" · ")})),
    ...e.documents.filter(d=>d.kind==="generated").map(d=>({time:d.created_at,title:"Proposal revision "+d.version,doc:d})),
    ...e.audit.filter(a=>!["create","revise","state"].includes(a.action)&&!e.history.some(h=>h.new_status===a.action)).map(a=>({time:a.created_at,
      title:readable(a.action),text:["Account #"+a.actor_id,a.details.kind,a.details.decision,a.details.duplicate?"Duplicate scan":""].filter(Boolean).join(" · ")}))
  ];
  for(const r of records.sort((a,b)=>b.time.localeCompare(a.time))){
    const item=node(timeline,"li");
    node(item,"small",stampUTC(r.time));
    node(item,"h3",r.title);
    if(r.doc) button(item,r.doc.filename,()=>downloadProposal(path,r.doc),"alt");
    else node(item,"p",r.text);
  }
}

function chartRow(host,label,value,max){
  const row=node(host,"div",null,"chart-row");
  node(row,"span",label);
  const bar=node(row,"progress");
  bar.max=Math.max(max,1);
  bar.value=value;
  bar.ariaLabel=label;
  node(row,"b",String(value));
}

function convenerOverview(data){
  const c=data.committees[0],m=c.metrics,events=data.events;
  node(app,"h1",c.code+" overview");
  const today=istDate(Date.now()/1000);
  const grid=node(app,"div",null,"metrics convener-metrics");
  for(const [label,count,filter] of [
    ["Events conducted",m.completed,"Completed"],["Upcoming",events.filter(future).length,"Upcoming"],
    ["Today",events.filter(e=>["published","ongoing","completed"].includes(e.status)&&istDate(e.start_at)<=today&&istDate(e.end_at-1)>=today).length,null],
    ["Pending proposals",events.filter(e=>e.status==="submitted").length,"Submitted"],
    ["Revisions required",events.filter(revisions).length,"Revisions required"],
    ["Awaiting institute",events.filter(e=>e.status==="recommended").length,"Awaiting institute"]]){
    const tile=button(grid,"",()=>filter?go("events",{filter}):go("calendar"));
    node(tile,"span",label);node(tile,"b",count);
  }
  const summary=node(app,"section");
  facts(summary,{"Approved budget":money(m.approved),"Actual expenditure":money(m.spent),
    Utilization:ratio(m.spent,m.approved),"Average feedback":m.average_rating==null?"—":m.average_rating+" / 5"});
  if(m.approved) chartRow(summary,"Spent (₹)",m.spent,m.approved);
  button(summary,"Committee performance",()=>go("tools",{tool:"performance"}),"alt");
  node(summary,"h3","Recent approval activity","subheading");
  const activity=events.flatMap(e=>e.history.filter(h=>["submitted","recommended","approved","rejected","changes_requested","admin_changes_requested"].includes(h.new_status))
    .map(h=>({h,e}))).sort((a,b)=>b.h.created_at.localeCompare(a.h.created_at));
  for(const {e,h} of activity.slice(0,5)){
    const row=node(summary,"div",null,"row task");
    node(row,"span",stampUTC(h.created_at)+" · "+readable(h.new_status));
    button(row,e.title,()=>jumpToEvent(e),"alt");
  }
  if(!activity.length) node(summary,"p","No decisions or submissions yet.");
  node(summary,"h3","Recent notifications","subheading");
  alerts(summary,data.notifications.slice(-4));
}

function committeeCalendar(data){
  const box=node(app,"section");
  box.id="calendar";
  const filters=node(box,"div",null,"row");
  const own=data.committees[0].code;
  function select(name,key){
    const el=node(node(filters,"label",name),"select");
    node(el,"option","All").value="";
    for(const v of new Set(data.calendar.map(e=>e[key]))) node(el,"option",v).value=v;
    return el;
  }
  const committee=select("Committee","committee_code"),category=select("Category","event_type");
  const target=node(box,"div");
  const draw=()=>{
    target.replaceChildren();
    const events=data.calendar.filter(e=>(!committee.value||e.committee_code===committee.value)&&(!category.value||e.event_type===category.value))
      .map(e=>({...e,title:(e.committee_code===own?"★ My committee":e.committee_code)+" · "+e.title}));
    calendar(target,events,e=>{
      const out=modal(e.title);
      node(out,"p",e.event_type+" · "+e.status+" · "+eventDay(e));
      const v=data.venues.find(v=>v.id===e.venue_id);
      if(v) node(out,"p",v.name+" · "+v.location);
      if(e.committee_code===own) button(out,"View event",()=>jumpToEvent(e));
    });
  };
  committee.onchange=category.onchange=draw;
  draw();
}

function committeeAnalysis(data,key){
  const events=data.events, completed=events.filter(e=>e.status==="completed");
  const sum=(list,fn)=>list.reduce((total,e)=>total+fn(e),0);
  const box=node(app,"section"),c=data.committees[0];
  node(box,"h3",c.code);
  const spending=key==="budget";
  if(!spending) performanceExplorer(box,c.id);
  if(spending){
    const costs=Object.create(null);
    const approved=sum(events,e=>e.metrics.approved),spent=sum(events,e=>e.metrics.spent);
    facts(box,{"Proposed · all events":money(sum(events,e=>e.metrics.planned)),Approved:money(approved),
      Expenditure:money(spent),Remaining:money(approved-spent),Utilization:ratio(spent,approved)});
    for(const e of events){
      const m=e.metrics;
      button(box,e.title,()=>jumpToEvent(e),"alt");
      node(box,"p","Proposed "+money(m.planned)+" · "+budgetText(m)+(e.budget.approved!=null?" · Remaining "+money(m.approved-m.spent):""));
      for(const x of e.expenses.filter(x=>x.status==="approved")) costs[x.category]=(Object.hasOwn(costs,x.category)?costs[x.category]:0)+x.amount;
    }
    node(box,"h3","Approved expenses by category");
    for(const [category,amount] of Object.entries(costs)) chartRow(box,category+" (₹)",amount,spent);
    if(!spent) node(box,"p","No approved expenses.");
  }else{
    const attended=sum(completed,e=>e.metrics.attended),registered=sum(completed,e=>e.metrics.registered);
    facts(box,{"Events conducted":completed.length,"Expected":sum(completed,e=>e.expected_attendance),
      "Registered":registered,"Verified":attended,"Registration to attendance":ratio(attended,registered),
      "Mean feedback":c.metrics.average_rating,"Completed / published":ratio(completed.length,events.filter(e=>e.published_at).length)});
    node(box,"p","Attendance and feedback cover completed events. Completion uses all published events, including later cancellations.");
  }
  node(box,"h3",spending?"Expenditure by event month (₹)":"Verified attendance by event month");
  const months=new Map();
  for(const e of spending?events.filter(e=>e.published_at):completed){
    const key=istDate(e.start_at).slice(0,7);
    months.set(key,(months.get(key)||0)+(spending?e.metrics.spent:e.metrics.attended));
  }
  if(!months.size) node(box,"p","No recorded history yet.");
  for(const key of [...months.keys()].sort()) chartRow(box,key,months.get(key),Math.max(...months.values()));
}
