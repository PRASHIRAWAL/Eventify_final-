"use strict";
const isInstitute=()=>session?.role==="institute_admin";
const groupById=id=>dashboard.committees.find(c=>c.id===Number(id));
const groupName=id=>groupById(id)?.name||groupById(id)?.code||"Unavailable";
const facultyName=id=>{
  if(!groupById(id)?.active) return "Committee inactive";
  const person=groupById(id)?.members.find(m=>m.role==="committee_convenor");
  return person?.full_name||person?.email||"Unassigned";
};
const venueById=id=>dashboard.venues.find(v=>v.id===Number(id));
const forCommittee=c=>dashboard.events.filter(e=>e.committee_id===c.id);
const conflict=e=>!!(e.competing?.length||e.blocked_by?.length||e.venue_issues?.length);
const hasBooking=(v,day)=>dashboard.reservations.some(r=>r.venue_id===v.id && r.status==="confirmed" &&
  istDate(r.start_at)<=day && istDate(r.end_at-1)>=day) ||
  dashboard.venue_blocks.some(b=>b.venue_id===v.id&&istDate(b.start_at)<=day&&istDate(b.end_at-1)>=day);
const eventYear=e=>e.academic_year||"Unspecified";
const choices=items=>[...new Set(items.filter(Boolean))].sort().map(x=>[x,x]);
const committeeChoices=()=>dashboard.committees.map(c=>[c.id,groupName(c.id)]);
const venueChoices=()=>dashboard.venues.map(v=>[v.id,v.name]);
const yearChoices=()=>{
  const current=Number(dashboard.appointments.today.slice(0,4));
  return Array.from({length:12},(_,i)=>current-5+i).map(y=>[y+"-"+(y+1),y+"-"+(y+1)]);
};
const activeTerm=t=>!t.superseded && (!t.starts||t.starts<=dashboard.appointments.today) &&
  (!t.ends||t.ends>=dashboard.appointments.today);
const termStatus=t=>t.superseded?"Replaced":activeTerm(t)?"Current":t.starts>dashboard.appointments.today?"Upcoming":"Previous";

function populate(select,items,empty){
  select.replaceChildren();
  if(empty) node(select,"option",empty).value="";
  for(const [value,title] of items) node(select,"option",title).value=value;
}

function filters(host,spec,draw,initial={}){
  const bar=node(host,"div",null,"admin-filters"),values={};
  const content=node(host,"div",null,"admin-results");
  const render=()=>{
    content.replaceChildren();
    if(values.from && values.to && values.from>values.to) return node(content,"p","Choose an end date on or after the start date.");
    draw(content,values);
  };
  for(const [key,[label,kind,blank]] of Object.entries(spec)){
    const input=node(node(bar,"label",label),Array.isArray(kind)?"select":"input");
    input.name=key;
    if(Array.isArray(kind)) populate(input,kind,blank||"All");
    else input.type=kind;
    if(kind==="number") input.min=0;
    input.value=initial[key]??"";
    values[key]=input.value;
    input.oninput=()=>{
      values[key]=input.value;
      bar.dataset.dirty="true";
      render();
    };
  }
  render();
}

function eventFilters(host,spec,draw,initial={}){
  filters(host,{...spec,committee:["Committee",committeeChoices()],category:["Event category",choices(dashboard.events.map(e=>e.event_type))],
    year:["Academic year",choices(dashboard.events.map(eventYear))],from:["From","date"],to:["Through","date"]},
  (out,q)=>draw(out,dashboard.events.filter(e=>
    (!q.committee||e.committee_id===Number(q.committee))&&(!q.category||e.event_type===q.category)&&
    (!q.year||eventYear(e)===q.year)&&(!q.from||istDate(e.end_at-1)>=q.from)&&(!q.to||istDate(e.start_at)<=q.to)),q),initial);
}

function instituteView(data,id,q,selected){
  if(selected) return manageEvent(selected,q.get("tab"));
  node(app,"h1",id==="overview"?"Institute overview":id==="documents"?"Institute Documents":links(session.role).find(([k])=>k===id)[1]);
  switch(id){
    case "overview":return instituteOverview(data);
    case "events":return instituteEvents(q);
    case "committees":return committeePage(q);
    case "venues":return venuePage(q);
    case "calendar":return bookingCalendar(app,data.events);
    case "documents":return instituteDocuments(q);
    case "budget":return instituteBudget(q);
    case "analytics":performanceExplorer(app);return eventFilters(app,{},analyticsCharts);
    case "notifications":return messages(data,id);
  }
}

function instituteOverview(data){
  const grid=node(app,"div",null,"metrics institute-metrics"),events=data.events;
  const upcoming=events.filter(future).sort((a,b)=>a.start_at-b.start_at);
  const total=financials(events);
  const today=data.appointments.today;
  for(const [label,value,target,params] of [
    ["Active committees",data.committees.filter(c=>c.active).length,"committees",{active:"active"}],
    ["Events conducted",events.filter(e=>e.status==="completed").length,"events",{status:"completed"}],
    ["Upcoming events",upcoming.length,"events",{status:"upcoming"}],
    ["Today",events.filter(e=>e.published_at && e.status!=="cancelled" && istDate(e.start_at)<=today&&istDate(e.end_at-1)>=today).length,"calendar",{date:today}],
    ["Pending proposals",events.filter(e=>e.status==="recommended").length,"events",{status:"recommended"}],
    ["Requests in conflict",events.filter(conflict).length,"events",{status:"conflicts"}],
    ["Approved budget",money(total.approved),"budget"],["Actual expenditure",money(total.spent),"budget"],
    ["Participating students",new Set(events.flatMap(e=>e.attendance.filter(r=>r.status==="checked_in").map(r=>r.email))).size,"analytics"]]){
    const tile=button(grid,"",()=>go(target,params));
    node(tile,"span",label);node(tile,"b",String(value));
  }
  const box=node(app,"section");
  node(box,"h2","Budget utilization");
  if(total.approved) chartRow(box,ratio(total.spent,total.approved),total.spent,total.approved);
  else node(box,"p","No approved budgets yet.");
  node(box,"h2","Upcoming events","subheading");
  if(!upcoming.length) node(box,"p","No upcoming published events.");
  upcoming.slice(0,4).forEach(e=>instituteSummary(box,e));
  node(box,"h2","Recent approval activity","subheading");
  const activity=events.flatMap(e=>e.history.filter(h=>["approved","rejected","admin_changes_requested","recommended"].includes(h.new_status))
    .map(h=>({e,h}))).sort((a,b)=>b.h.created_at.localeCompare(a.h.created_at));
  if(!activity.length) node(box,"p","No review activity yet.");
  for(const {e,h} of activity.slice(0,5)){
    const row=node(box,"div",null,"row task");
    node(row,"span",stampUTC(h.created_at)+" · "+readable(h.new_status));
    button(row,e.title,()=>jumpToEvent(e),"alt");
  }
}

function instituteSummary(host,e){
  const row=node(host,"div",null,"row task");
  const text=node(row,"div");
  node(text,"b",e.title);
  if(e.pending_audits) node(text,"span",e.pending_audits+" integrity reviews pending","badge");
  node(text,"p",[groupName(e.committee_id),eventDay(e),venueById(e.venue_id)?.name,e.event_type].filter(Boolean).join(" · "));
  node(text,"span",readable(e.status),"badge");
  if(e.urgent) node(text,"span","Priority","badge");
  if(conflict(e)) button(row,"Compare requests",()=>compareRequests(e),"alt");
  button(row,"View Details",()=>jumpToEvent(e),e.status==="recommended"?"":"alt");
}

function instituteEvents(q){
  const statuses=[
    ["recommended","Pending administrator approval"],["conflicts","Venue conflicts"],["admin_changes_requested","Revisions requested"],
    ["published","Published"],["upcoming","Upcoming"],["ongoing","Ongoing"],["completed","Completed"],["cancelled","Cancelled"],["rejected","Rejected"]];
  const warnings=dashboard.events.filter(conflict);
  if(warnings.length) button(app,"Venue conflicts · "+warnings.length+" pending requests",()=>go("events",{status:"conflicts"}),"alt");
  eventFilters(app,{search:["Search events","search"],status:["Event status",statuses]},(out,events,{status,search})=>{
    const list=node(out,"section");list.id="events";
    const matches=events.filter(e=>[e.title,e.description,groupName(e.committee_id),e.event_type].join(" ").toLowerCase().includes(search.trim().toLowerCase())
      && (!status||(status==="conflicts"?conflict(e):status==="upcoming"?future(e):e.status===status)));
    matches.sort((a,b)=>Number(b.urgent)-Number(a.urgent)||b.id-a.id);
    if(!matches.length) node(list,"p","No events match these filters.");
    matches.forEach(e=>instituteSummary(list,e));
  },Object.fromEntries(q));
}

function compareRequests(e){
  const out=modal("Compare venue requests");
  const grid=node(out,"div",null,"compare-grid");
  const ids=[e.id,...e.competing,...e.blocked_by];
  const requests=dashboard.events.filter(x=>ids.includes(x.id)).sort((a,b)=>a.start_at-b.start_at||a.id-b.id);
  for(const {id} of requests){
    const item=dashboard.events.find(x=>x.id===id);
    if(!item) continue;
    const box=node(grid,"section");
    node(box,"h3",item.title);
    node(box,"span",item.status==="recommended"?"Pending · no reservation":"Confirmed reservation","badge");
    const v=venueById(item.venue_id);
    const submitted=item.history.filter(h=>h.new_status==="recommended").at(-1);
    facts(box,{Committee:groupName(item.committee_id),Date:eventDay(item),Venue:v?.name,Expected:item.expected_attendance,
      Occupancy:date(item.setup_start_at)+" – "+date(item.teardown_end_at),Priority:item.urgent?"Urgent":"Normal",
      Capacity:v?.capacity,"Sent to institute":submitted?stampUTC(submitted.created_at):"—",Status:readable(item.status)});
    if(item.status==="recommended"){
      node(box,"p","Available alternatives · "+(item.alternatives.map(x=>x.name).join(", ")||"None"));
      button(box,"Review proposal",()=>jumpToEvent(item));
    }else button(box,"View Details",()=>jumpToEvent(item),"alt");
  }
  node(out,"p","Close this comparison to leave requests pending. Only publication reserves the venue.");
}

function instituteActions(card,e){
  const path=eventPath(e);
  if(e.status==="recommended"){
    if(conflict(e)){
      const warn=node(card,"div",null,"review-note");
      node(warn,"p",e.blocked_by.length?"This venue is already reserved. Request another date or venue.":e.competing.length?"Multiple proposals request this venue. Publishing one reserves it.":"Venue unavailable. Review the constraints below.");
      button(warn,"Compare requests",()=>compareRequests(e),"alt");
      node(warn,"p","Alternatives · "+(e.alternatives.map(v=>v.name).join(", ")||"None available"));
    }
    for(const issue of e.venue_issues) node(card,"p",issue,"review-note");
    if(e.schedule_conflicts.length) node(card,"p","Other institute events at this time · "+e.schedule_conflicts.map(x=>x.title).join(", "));
    const row=node(card,"div",null,"row event-actions");
    const approve=button(row,"Approve & Publish",async()=>{
      const overlap=!!e.schedule_conflicts.length;
      if(overlap&&!confirm("Publish despite other institute events at this time?")) return;
      if(!overlap&&e.competing.length&&!confirm("Reserve the venue for this event and leave competing requests pending?")) return;
      try{await save(path+"state",{state:"approved",version:e.version,acknowledge_overlap:overlap});}
      catch(err){await refresh();throw err;}
    },"forward");
    const inactive=!groupById(e.committee_id)?.active;
    const past=e.start_at<=Date.now()/1000;
    if(inactive||past) node(card,"p",inactive?"Reactivate this committee before publishing.":"The requested start has passed. Request a new date.","review-note");
    approve.disabled=!!e.venue_issues.length||inactive||past;
    button(row,"Request Changes",()=>revisionDialog(e,true),"alt");
    button(row,"Reject Proposal",()=>{
      const out=modal("Reject proposal");
      node(out,"h3",e.title);
      const form=fields(out,{note:"Required rejection reason|textarea"},"Confirm rejection",async d=>{
        await save(path+"state",{...d,state:"rejected",version:e.version});
        byId("viewer").close();
      });
      form.elements.note.maxLength=1000;
      form.querySelector("button").className="danger";
      button(form,"Cancel",()=>byId("viewer").close(),"alt");
    },"danger");
  }
  if(["published","admin_changes_requested"].includes(e.status))
    button(card,"Cancel event",()=>revisionDialog(e,true,true),"danger");
}

function reviewControls(row,path,kind,item){
  if((item.status&&item.status!=="pending")||item.decision||item.created_by===session.id) return;
  for(const decision of ["approved","rejected"]){
    button(row,(decision==="approved"?"Approve ":"Reject ")+(kind==="run"?"assessment":kind),
      ()=>save(path+"review/"+kind+"/"+item.id,{decision}),decision==="approved"?"alt":"danger");
  }
}

function closeEditor(){byId("viewer").close();}
function fillEditor(form,record){
  for(const el of form.elements){
    if(!el.name||record?.[el.name]==null) continue;
    if(el.type==="checkbox") el.checked=record[el.name];
    else el.value=record[el.name];
  }
}
function saveEditor(path,d,message){
  return save(path,d,message).then(closeEditor);
}
function inviteAccount(c,role){
  const student=role==="student";
  const out=modal(student?"Invite student":role==="committee_member"?"Invite committee member":"Invite faculty convener");
  if(c) node(out,"p",groupName(c.id));
  fields(out,{email:"Institute email|email"},"Create invitation",async d=>{
    const invitation=await api("/invite",{...d,role,committee:c?.code||""});
    await refresh();
    out.replaceChildren();
    node(out,"h2","Invitation for "+d.email);
    node(out,"p","Send this one-time code privately. It expires in 24 hours.");
    node(out,"code",invitation.code);
    if(role==="committee_convenor") node(out,"p","Create the faculty appointment before sign-in.");
  });
}

function committeeEditor(c){
  const out=modal(c?"Edit Committee":"Create Committee");
  const form=fields(out,{name:"Committee name",code:"Unique committee code",description:"Description|textarea|optional",
    category:"Department / category",academic_year:"Academic year|@",active:"Active committee|checkbox|optional",
    faculty_id:"Assign faculty convener (optional)|@|optional",starts:"Appointment starts|date|optional",ends:"Appointment ends|date|optional",
    replace:"Replace overlapping terms|checkbox|optional"},"Save committee",d=>{
      if(!d.faculty_id){delete d.faculty_id;delete d.starts;delete d.ends;}
      if(d.faculty_id && d.replace && !confirm("Replace overlapping appointments from this date?")) return;
      return saveEditor(c?"/committees/"+c.id:"/committees",d,"Committee saved");
    });
  form.className="proposal-form";
  const el=form.elements;
  el.active.checked=true;
  populate(el.academic_year,yearChoices(),"Choose academic year");
  populate(el.faculty_id,peopleChoices("committee_convenor"),c?"Keep existing appointments":"Assign later");
  fillEditor(form,c);
  el.faculty_id.onchange=()=>{
    for(const key of ["starts","ends","replace"]){
      el[key].parentElement.hidden=el[key].disabled=!el.faculty_id.value;
      el[key].required=key!=="replace"&&!!el.faculty_id.value;
    }
  };
  el.faculty_id.onchange();
  if(c) node(out,"p","Current faculty convener · "+facultyName(c.id));
}

function peopleChoices(role){
  return dashboard.appointments.people.filter(p=>p.role===role).map(p=>[p.id,p.email+(p.active?"":" · invited")]);
}
function appointmentEditor(c,faculty){
  const out=modal(faculty?"Assign or replace convener":"Add or renew membership");
  const role=faculty?"committee_convenor":"committee_member";
  const form=fields(out,{user_id:faculty?"Faculty account|@":"Member account|@",academic_year:"Academic year|@",
    starts:"Start date (IST)|date",ends:"End date (IST)|date",designation:"Designation|text|optional",
    replace:"Replace overlapping terms|checkbox|optional"},"Save appointment",d=>{
      if(d.replace&&!confirm("End overlapping terms for the person and any incumbent convener from this date?")) return;
      return saveEditor("/appointments",{...d,committee_id:c.id},"Appointment saved");
    });
  form.className="proposal-form";
  const el=form.elements;
  populate(el.user_id,peopleChoices(role),"Choose an account");
  populate(el.academic_year,yearChoices(),"Choose academic year");
  if(c.academic_year) el.academic_year.value=c.academic_year;
  el.ends.min=dashboard.appointments.today;
  node(out,"p","One committee per account at a time. Invite a new account first if it is missing.");
}

function committeePage(q){
  const c=groupById(q.get("committee"));
  if(c) return committeeDetail(c,q.get("tab"));
  const row=node(app,"div",null,"row");
  button(row,"Create Committee",()=>committeeEditor(),"new-proposal");
  button(row,"Accounts · Invite student",()=>inviteAccount(null,"student"),"alt");
  const groups=dashboard.committees;
  const years=c=>[c.academic_year,...dashboard.appointments.terms.filter(t=>t.committee_id===c.id).map(t=>t.academic_year)];
  filters(app,{search:["Search committees","search"],year:["Academic year",choices(groups.flatMap(years))],
    category:["Department / category",choices(groups.map(g=>g.category))],active:["Committee status",[["active","Active"],["inactive","Inactive"]]]},
  (out,f)=>{
    const grid=node(out,"div",null,"member-grid");
    for(const group of groups){
      if(f.year&&!years(group).includes(f.year)||f.category&&f.category!==group.category||
        f.active&&group.active!==(f.active==="active")||
        ![group.name,group.code,group.category,facultyName(group.id)].join(" ").toLowerCase().includes(f.search.trim().toLowerCase())) continue;
      const card=node(grid,"section",null,"directory-card");
      node(card,"small",group.code+" · "+(group.active?"Active":"Inactive"));
      node(card,"h2",groupName(group.id));
      node(card,"p",group.category||"Category not recorded");
      const current=dashboard.appointments.terms.find(t=>t.committee_id===group.id&&t.role==="committee_convenor"&&activeTerm(t));
      facts(card,{"Current convener":facultyName(group.id),"Academic year":group.academic_year||current?.academic_year,
        "Active members":group.active?group.members.filter(m=>m.role==="committee_member").length:0,
        "Events conducted":group.metrics.completed});
      button(card,"View Committee",()=>go("committees",{committee:group.id}),"alt");
    }
    if(!grid.children.length) node(grid,"p","No matching committees.");
  },Object.fromEntries(q));
}

function committeeDetail(c,tab){
  const tabs={overview:"Overview",members:"Members",faculty:"Faculty Appointments",events:"Events",performance:"Performance"};
  if(!Object.hasOwn(tabs,tab)) tab="overview";
  button(app,"← All committees",()=>go("committees"),"alt");
  node(app,"h2",groupName(c.id),"subheading");
  const nav=node(app,"nav",null,"event-tabs");
  for(const [key,label] of Object.entries(tabs)){
    const b=button(nav,label,()=>go("committees",{committee:c.id,tab:key}),"alt");
    if(key===tab) b.setAttribute("aria-current","page");
  }
  const host=node(app,"section");
  const events=forCommittee(c).sort((a,b)=>b.start_at-a.start_at);
  if(tab==="overview"){
    node(host,"p",c.description||"No description recorded.");
    facts(host,{Code:c.code,Category:c.category,"Academic year":c.academic_year,Status:c.active?"Active":"Inactive",
      "Faculty convener":facultyName(c.id),"Events conducted":c.metrics.completed,Registrations:c.metrics.registered,
      "Approved budget":money(c.metrics.approved)});
    button(host,"Edit Committee",()=>committeeEditor(c),"alt");
    node(host,"h3","Recent events","subheading");
    events.slice(0,4).forEach(e=>instituteSummary(host,e));
    if(!events.length) node(host,"p","No events submitted for institute review.");
  }else if(tab==="events"){
    for(const [name,items] of [["Pending and returned",events.filter(e=>["recommended","admin_changes_requested"].includes(e.status))],
      ["Published and historical",events.filter(e=>!["recommended","admin_changes_requested"].includes(e.status))]]){
      node(host,"h3",name);
      if(!items.length) node(host,"p","No events in this group.");
      items.forEach(e=>instituteSummary(host,e));
    }
  }else if(tab==="performance"){
    facts(host,{"Registrations":c.metrics.registered,Verified:c.metrics.attended,"Average rating":c.metrics.average_rating,
      "Completed":c.metrics.completed,"Completion rate":ratio(c.metrics.completed,events.filter(e=>e.published_at).length),
      "Budget utilization":ratio(c.metrics.spent,c.metrics.approved)});
    button(host,"View financial details",()=>go("budget",{committee:c.id}),"alt");
    performanceExplorer(host,c.id);
    handovers(host,c.id);
    analyticsCharts(host,events);
  }else{
    const faculty=tab==="faculty";
    const role=faculty?"committee_convenor":"committee_member";
    if(c.active){
      const row=node(host,"div",null,"row");
      button(row,faculty?"Assign or replace convener":"Add or renew membership",()=>appointmentEditor(c,faculty));
      button(row,faculty?"Invite faculty":"Invite member",()=>inviteAccount(c,role),"alt");
    }
    const loading=node(host,"p","Loading records…");
    const request=faculty?Promise.resolve([]):api("/committees/"+c.id+"/members");
    request.then(people=>{
      loading.remove();
      const terms=dashboard.appointments.terms.filter(t=>t.committee_id===c.id&&t.role===role).reverse();
      if(!terms.length) node(host,"p","No appointments recorded.");
      for(const term of terms){
        const person=dashboard.appointments.people.find(p=>p.id===term.user_id);
        const profile=people.find(p=>p.id===term.id);
        const box=node(host,"div",null,"term-row");
        node(box,"b",profile?.name||person.email);
        node(box,"span",activeTerm(term)?(!c.active?"Inactive":person.active?"Current":"Invited"):termStatus(term),"badge");
        facts(box,{Email:person.email,...(!faculty?{"Full name":profile?.name,Contact:profile?.contact,
          Department:profile?.department,Designation:profile?.designation}:{}),
          "Academic year":term.academic_year,Start:term.starts||"Original access",End:term.ends||"Open"});
        if(profile?.active) button(box,"Update designation",()=>{
          const form=fields(modal("Update designation"),{designation:"Designation"},"Save designation",
            d=>saveEditor("/committees/"+c.id+"/members/"+term.id,d,"Designation updated"));
          form.elements.designation.value=profile.designation||"";
        },"alt");
        if(["Current","Upcoming"].includes(termStatus(term))) button(box,"End term",()=>{
          if(confirm("End this term immediately?")) return save("/appointments/"+term.id+"/end",{},"Term ended");
        },"danger");
      }
    }).catch(err=>loading.textContent=err.message);
  }
}

function venueEditor(v){
  const form=fields(modal(v?"Edit Venue":"Add Venue"),{name:"Venue name",location:"Location",capacity:"Maximum capacity|number",
    facilities:"Facilities (comma-separated)|text|optional",allowed_types:"Suitable categories (blank for all)|text|optional",
    accessible:"Accessible|checkbox|optional",active:"Operational|checkbox|optional"},"Save venue",
    d=>saveEditor(v?"/venues/"+v.id:"/venues",d,"Venue saved"));
  form.className="proposal-form";
  form.elements.capacity.min=1;
  form.elements.active.checked=true;
  fillEditor(form,v);
}

function venueFacts(host,v){
  node(host,"small",v.active?"Operational":"Inactive");
  node(host,"h2",v.name);
  node(host,"p",v.location);
  facts(host,{Capacity:v.capacity,Facilities:v.facilities||"Unspecified",Categories:v.allowed_types||"All",
    Access:v.accessible?"Accessible":"Unconfirmed","Upcoming reservations":dashboard.reservations.filter(r=>
      r.venue_id===v.id && r.status==="confirmed" && r.start_at>Date.now()/1000).length});
}

function venuePage(q){
  const v=venueById(q.get("venue"));
  if(q.has("finder")){
    button(app,"← Venues",()=>go("venues"),"alt");
    node(app,"h2","Venue Capacity Finder","subheading");
    return memberTool(dashboard,"venue");
  }
  if(v){
    button(app,"← Venues",()=>go("venues"),"alt");
    const host=node(app,"section");
    venueFacts(host,v);
    button(host,"Edit Venue",()=>venueEditor(v),"alt");
    button(host,v.active?"Deactivate":"Activate",()=>{
      if(v.active&&!confirm("Stop new bookings? Confirmed reservations will be retained.")) return;
      const {name,location,capacity,facilities,accessible,allowed_types}=v;
      return save("/venues/"+v.id,{name,location,capacity,facilities,accessible,allowed_types,active:!v.active},"Venue updated");
    },v.active?"danger":"alt");
    node(host,"h3","Maintenance and unavailability");
    const path="/venues/"+v.id+"/blocks";
    const blockForm=fields(host,{start_at:"From (IST)|datetime-local",end_at:"Until (IST)|datetime-local",reason:"Private reason"},
      "Block venue",d=>save(path,d,"Venue blocked"));
    blockForm.elements.reason.maxLength=100;
    for(const b of dashboard.venue_blocks.filter(b=>b.venue_id===v.id)){
      node(host,"p",date(b.start_at)+" – "+date(b.end_at)+" · "+b.reason);
      button(host,"Release block",()=>save(path+"/"+b.id+"/release",{},"Venue block released"),"alt");
    }
    const events=dashboard.events.filter(e=>e.venue_id===v.id);
    const bookings=dashboard.reservations.filter(r=>r.venue_id===v.id).sort((a,b)=>a.start_at-b.start_at);
    for(const [label,list] of [
      ["Upcoming reservations",bookings.filter(r=>r.status==="confirmed"&&r.start_at>Date.now()/1000)],
      ["Reservation history",bookings.filter(r=>r.status!=="confirmed"||r.start_at<=Date.now()/1000)]]){
      node(host,"h3",label,"subheading");
      if(!list.length) node(host,"p","No reservations.");
      for(const r of list){
        const e=events.find(e=>e.id===r.event_id);
        if(e) button(host,e.title+" · "+eventDay(e)+" · "+r.status,()=>jumpToEvent(e),"alt");
      }
    }
    node(host,"h3","Pending booking requests","subheading");
    const pending=events.filter(e=>e.status==="recommended");
    if(!pending.length) node(host,"p","No pending requests.");
    pending.forEach(e=>instituteSummary(host,e));
    node(host,"h3","Published events","subheading");
    const published=events.filter(e=>["published","ongoing"].includes(e.status));
    if(!published.length) node(host,"p","No currently published events.");
    published.forEach(e=>instituteSummary(host,e));
    return bookingCalendar(app,events,v);
  }
  const tools=node(app,"div",null,"row");
  button(tools,"Add Venue",()=>venueEditor(),"new-proposal");
  button(tools,"Venue Capacity Finder",()=>go("venues",{finder:1}),"alt");
  const problems=dashboard.events.filter(conflict);
  if(problems.length){
    const box=node(app,"section");
    node(box,"h2","Venue conflicts");
    problems.forEach(e=>instituteSummary(box,e));
  }
  filters(app,{search:["Search venues","search"],capacity:["Minimum seats","number"],day:["Availability date (IST)","date"],
    available:["Availability",[["free","Available"],["booked","Reserved"],["inactive","Inactive"]]]},(out,f)=>{
    const grid=node(out,"div",null,"member-grid");
    for(const v of dashboard.venues){
      const booked=hasBooking(v,f.day||dashboard.appointments.today);
      if(v.capacity<Number(f.capacity)||![v.name,v.location,v.facilities].join(" ").toLowerCase().includes(f.search.trim().toLowerCase())||
         (f.available==="inactive"&&v.active)||(f.available==="free"&&(!v.active||booked))||(f.available==="booked"&&!booked)) continue;
      const box=node(grid,"section",null,"directory-card");
      venueFacts(box,v);
      node(box,"p",(f.day||"Today")+" · "+(booked?"Reserved":v.active?"Available":"Inactive"));
      button(box,"View Venue",()=>go("venues",{venue:v.id}),"alt");
    }
    if(!grid.children.length) node(grid,"p","No venues match these filters.");
  });
}

function instituteDocuments(q){
  const c=groupById(q.get("committee"));
  if(q.has("folder") && dashboard.events.some(e=>e.id===Number(q.get("folder")))) return memberDocuments(dashboard,q);
  if(c){
    const trail=node(app,"nav",null,"row member-trail");
    button(trail,"← Back",()=>go("documents"),"alt");
    button(trail,"Institute Documents",()=>go("documents"),"alt");
    node(trail,"b","/ "+groupName(c.id));
  }
  filters(app,{search:["Search committees, events or files","search"],...(!c?{committee:["Committee",committeeChoices()]}:{})},(out,f)=>{
    const search=f.search.trim().toLowerCase();
    const grid=node(out,"div",null,"member-grid");
    for(const group of c?[c]:dashboard.committees){
      if(f.committee&&group.id!==Number(f.committee)) continue;
      const events=forCommittee(group);
      const matches=events.filter(e=>[e.title,...folderRecords(e).map(d=>d.filename)].join(" ").toLowerCase().includes(search));
      if(c) for(const e of matches) folderTile(grid,e.title+" · #"+e.id,folderRecords(e).length,()=>go("documents",{folder:e.id}));
      else if(matches.length||[groupName(group.id),group.code].join(" ").toLowerCase().includes(search))
        folderTile(grid,groupName(group.id),events.reduce((sum,e)=>sum+folderRecords(e).length,0),()=>go("documents",{committee:group.id}));
    }
    if(!grid.children.length) node(grid,"p","No matching institute records.");
  });
}

function bookingCalendar(parent,events,venue=null){
  const host=node(parent,"section");
  host.id="calendar";
  if(venue) node(host,"h3","Booking calendar · "+venue.name);
  const today=dashboard.appointments.today;
  const nearest=events.filter(future).sort((a,b)=>a.start_at-b.start_at)[0];
  const initial=new URLSearchParams(location.search).get("date");
  const parse=day=>new Date(day+"T00:00:00Z");
  let focus=parse(initial|| (nearest?istDate(nearest.start_at):today));
  if(!Number.isFinite(focus.getTime())) focus=parse(today);
  const dayKey=date=>date.toISOString().slice(0,10);
  const addDays=(date,n)=>new Date(date.getTime()+n*86400000);
  const colors=["violet","teal","blue","amber","rose","indigo"];
  filters(host,{committee:["Committee",committeeChoices()],type:["Category",choices(events.map(e=>e.event_type))],
    ...(!venue?{venue:["Venue",venueChoices()]}:{}),view:["View",[["week","Week"],["day","Day"]],"Month"],
    pending:["Bookings",[["include","Include pending proposals"]],"Confirmed events"]},(out,q)=>{
    const list=events.filter(e=>((e.published_at&&e.status!=="cancelled")||(q.pending&&e.status==="recommended"))&&
      (!q.committee||e.committee_id===Number(q.committee))&&(!q.type||e.event_type===q.type)&&(!q.venue||e.venue_id===Number(q.venue)));
    const daily=q.view==="day", week=q.view==="week"||daily, span=daily?1:7;
    const blocks=dashboard.venue_blocks.filter(b=>(!venue||b.venue_id===venue.id)&&(!q.venue||b.venue_id===Number(q.venue)));
    const draw=()=>{
      out.replaceChildren();
      const start=daily?focus:week?addDays(focus,-focus.getUTCDay()):new Date(Date.UTC(focus.getUTCFullYear(),focus.getUTCMonth(),1));
      const end=week?addDays(start,span):new Date(Date.UTC(start.getUTCFullYear(),start.getUTCMonth()+1,1));
      const move=dir=>{
        focus=week?addDays(focus,dir*span):new Date(Date.UTC(start.getUTCFullYear(),start.getUTCMonth()+dir,1));
        draw();
      };
      const row=node(out,"div",null,"row");
      button(row,"‹",()=>move(-1),"alt").ariaLabel="Previous period";
      node(row,"b",week?dayKey(start)+" – "+dayKey(addDays(end,-1)):start.toLocaleDateString("en-IN",{month:"long",year:"numeric",timeZone:"UTC"}));
      button(row,"›",()=>move(1),"alt").ariaLabel="Next period";
      button(row,"Today",()=>{focus=parse(today);draw();},"alt");
      node(out,"p","IST · Confirmed bookings include setup and cleanup · Pending requests are unreserved · Blocked times are unavailable");
      if(week) timeGrid(out,start,span,list,blocks);
      const grid=node(out,"div",null,"month institute-month");
      if(daily) grid.hidden=true;
      for(const day of ["Sun","Mon","Tue","Wed","Thu","Fri","Sat"]) node(grid,"b",day);
      for(let i=0;i<start.getUTCDay();i++) node(grid,"span");
      const dates=node(out,"div",null,"dates");
      const color=e=>"calendar-"+colors[(e.committee_id-1)%colors.length];
      for(let day=start;day<end;day=addDays(day,1)){
        const key=dayKey(day);
        const cell=node(grid,"div",String(day.getUTCDate()),key===today?"today":"");
        const matches=list.filter(e=>istDate(e.setup_start_at)<=key && istDate(e.teardown_end_at-1)>=key);
        const dots=node(cell,"div",null,"calendar-dots");
        for(const b of blocks.filter(b=>istDate(b.start_at)<=key&&istDate(b.end_at-1)>=key)){
          node(dots,"span",null,"calendar-rose").title="Blocked";
          node(dates,"p","Blocked · "+venueById(b.venue_id)?.name+" · "+date(b.start_at)+" – "+date(b.end_at));
        }
        for(const e of matches.sort((a,b)=>a.setup_start_at-b.setup_start_at)){
          const pending=e.status==="recommended";
          node(dots,"span",null,color(e)+(pending?" pending-dot":"")).title=e.title;
          const occupancy=e.event_date?"Whole day":"Room "+date(e.setup_start_at)+" – "+date(e.teardown_end_at);
          const label=[key,groupName(e.committee_id),e.title,eventDay(e),occupancy,venueById(e.venue_id)?.name,pending?"Pending · unreserved":"Confirmed"].join(" · ");
          button(dates,label,()=>jumpToEvent(e),"alt "+color(e)+(pending?" pending-booking":""));
        }
      }
      if(!dates.children.length) node(dates,"p","No matching bookings in this period.");
    };
    draw();
  });
}

function timeGrid(host,start,span,events,blocks){
  const wrap=node(host,"div",null,"time-scroll");
  const table=node(wrap,"table",null,"time-grid");
  const headings=node(table,"tr");
  node(headings,"th","IST");
  const days=Array.from({length:span},(_,i)=>start.getTime()/1000-19800+i*86400);
  for(const day of days) node(headings,"th",istDate(day));
  for(let hour=0;hour<24;hour++){
    const row=node(table,"tr");
    node(row,"th",String(hour).padStart(2,"0")+":00");
    for(const day of days){
      const cell=node(row,"td");
      const from=day+hour*3600;
      for(const b of blocks) if(b.start_at<from+3600&&b.end_at>from)
        node(cell,"span","Blocked · "+venueById(b.venue_id)?.name,"slot-blocked");
      for(const e of events) if(e.setup_start_at<from+3600&&e.teardown_end_at>from){
        const pending=e.status==="recommended";
        const phase=e.event_date?"Whole day":e.start_at>=from+3600?"Setup":e.end_at<=from?"Cleanup":"Event";
        const entry=button(cell,(pending?"Pending":"Confirmed")+" · "+phase+" · "+e.title,()=>jumpToEvent(e),
          pending?"slot-pending":phase==="Setup"||phase==="Cleanup"?"slot-buffer":"slot-confirmed");
        entry.title=venueById(e.venue_id)?.name+" · "+date(e.setup_start_at)+" – "+date(e.teardown_end_at);
      }
    }
  }
}
