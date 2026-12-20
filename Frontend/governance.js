 "use strict";
function assessmentView(host,result){
  node(host,"h3",readable(result.stage)+" · "+result.status+" · "+result.score+"/100");
  node(host,"p",result.ruleset+" · "+result.coverage+"% evidence coverage · "+result.denominator+" applicable points");
  node(host,"p",result.recommendation,result.blockers.length?"review-note":"");
  for(const c of result.checks){
    const box=panel(host,c.name+" · "+c.earned+"/"+c.weight+" · "+c.status);
    node(box,"p",c.explanation+" · "+c.evidence.join(", "));
    for(const action of c.actions) node(box,"p",action);
  }
}

async function readinessCard(host,e,path){
  const box=node(host,"section",null,"assessment");
  const message=node(box,"p","Checking readiness…");
  message.role="status";
  try{
    const result=await api(path+"readiness");
    message.textContent="Readiness · event version "+result.version;
    assessmentView(box,result);
    button(box,"Save readiness snapshot",async()=>{
      await api(path+"readiness",{version:e.version});
      box.remove();
      await readinessCard(host,e,path);
    },"alt");
    const list=panel(box,"Readiness history · "+result.history.length);
    for(const h of result.history.slice().reverse()){
      const detail=panel(list,"#"+h.id+" · "+h.stage+" · "+(h.stale?"Stale":"Current")+" · "+h.evaluated_at);
      assessmentView(detail,h);
    }
  }catch(error){message.textContent=error.message;}
}

async function auditCards(host,e,path,historyOnly=false){
  const area=node(host,"section",null,"assessment");
  node(area,"h3","Post-event integrity");
  const status=node(area,"p","Loading evidence reviews…");
  status.role="status";
  const route=path+"integrity-audit";
  try{
    const records=await api(route);
    status.textContent=records.length?"Findings need human interpretation. Duplicate attempts alone do not establish wrongdoing.":"No audit snapshots yet.";
    if(!historyOnly&&!isInstitute()) button(area,"Assess completed event",()=>save(route,{version:e.version},"Assessment recorded"));
    for(const r of records.reverse()){
      const detail=panel(area,"Audit #"+r.id+" · "+(r.stale?"Stale · ":"")+(r.decision||"Pending review")+" · "+r.evaluated_at);
      assessmentView(detail,r);
      facts(detail,{"Verified attendees":r.metrics.verified,"Expected":r.metrics.expected,"Duplicate attempts":r.metrics.duplicates,
        "Approved claims":money(r.metrics.claims.approved),"Pending claims":money(r.metrics.claims.pending),
        "Rejected claims":money(r.metrics.claims.rejected),"Budget remaining":money(r.metrics.remaining),
        "Responses":r.metrics.responses,"Response rate":r.metrics.response_percent==null?"Unavailable":r.metrics.response_percent+"%",
        "Open complaints":r.metrics.open_complaints,"Resolved":r.metrics.resolved_complaints});
      button(detail,"Inspect evidence",async()=>{
        const data=await api(route+"/"+r.id);
        const out=modal("Audit evidence #"+r.id);
        node(out,"pre",JSON.stringify(data.inputs,null,2));
        button(out,"Download snapshot",()=>downloadText("audit-"+r.id+".json",JSON.stringify(data,null,2)));
      },"alt");
      if(isInstitute()&&!historyOnly&&!r.stale&&!r.decision)
        for(const decision of ["approved","rejected"]) button(detail,decision==="approved"?"Approve audit":"Return audit",
          ()=>save(route+"/"+r.id+"/review",{version:e.version,decision,fingerprint:r.fingerprint},"Review saved"),"alt");
    }
  }catch(err){status.textContent=err.message;}
}

function performanceExplorer(parent,cid){
  const box=panel(parent,"Compare terms and trends");
  box.classList.add("assessment");
  const endpoint=cid?"/analytics/committee/"+cid:"/analytics/institute";
  const controls=fields(box,{period:"Academic year or Unspecified|text|optional",after:"From (IST)|date|optional",
    before:"Until, exclusive (IST)|date|optional",categoryName:"Category|text|optional",
    phase:"Status|@,draft,submitted,recommended,published,ongoing,completed,cancelled,rejected,changes_requested,admin_changes_requested|optional",
    locationId:"Venue|@|optional",...(!cid?{groupId:"Committee|@|optional"}:{})},"Apply trend filters",()=>load(0));
  controls.elements.phase.options[0].text="All";
  for(const [name,items] of [["locationId",dashboard.venues],["groupId",dashboard.committees]]){
    const list=controls.elements[name];
    if(!list) continue;
    list.replaceChildren();
    node(list,"option","All").value="";
    for(const x of items) node(list,"option",x.name||x.code).value=x.id;
  }
  const output=node(box,"div");
  output.setAttribute("aria-live","polite");
  let request=0;
  async function load(offset){
    const id=++request;
    output.replaceChildren();
    const status=node(output,"p","Loading institutional records…");
    const params=new URLSearchParams({offset,limit:10});
    for(const [key,name] of Object.entries({academic_year:"period",start:"after",end:"before",category:"categoryName",
      status:"phase",venue:"locationId",committee:"groupId"})){
      const value=controls.elements[name]?.value.trim();
      if(value) params.set(key,value);
    }
    try{
      const a=await api(endpoint+"?"+params);
      if(id!==request) return;
      status.textContent=a.total?a.total+" matching events":"No matching records";
      const pct=n=>n==null?"Unavailable":n+"%";
      if(a.total){
        facts(output,{"Completed / final":pct(a.completion_percent),"Distinct attendees":a.unique_people,
          "Verified visits":a.totals.verified,"Attendance conversion":pct(a.attendance_percent),
          "Actual minus expected":a.variance,"Approved spend / budget":pct(a.budget_percent),
          "Pending claims":money(a.totals.pending),"Feedback mean":a.feedback_mean??"Unavailable",
          "Response rate":pct(a.feedback_percent),"Requests blocked":a.upcoming_conflicts,
          "Returned for revision":a.totals.returns||0});
        function chart(title,pairs){
          if(!pairs.length) return;
          const group=panel(output,title);
          const max=Math.max(1,...pairs.map(x=>x[1]));
          for(const [label,value] of pairs) chartRow(group,label,value,max);
        }
        for(const [name,series] of Object.entries(a.trends)){
          const values=Object.entries(series).sort(([x],[y])=>x.localeCompare(y));
          const keys=name==="committees"?["approved","spent"]:["events","completed","expected","verified"];
          chart(name==="committees"?"Budget by committee (₹)":readable(name)+" · events and people",
            values.flatMap(([label,row])=>keys.map(k=>[label+" · "+k,row[k]||0])));
        }
        chart("Occupied hours",a.venues.map(v=>[v.name+" · "+v.whole_day+" whole-day · "+pct(v.utilization),v.booked_hours]));
        node(output,"p","Utilization needs both date bounds and configured operating hours.");
        chart("Turnaround (hours)",Object.entries(a.turnaround).flatMap(([k,v])=>[
          [readable(k)+" · mean",v.mean_hours],[readable(k)+" · median",v.median_hours]]));
        chart("Rating counts",Object.entries(a.ratings));
        chart("Feedback keyword mentions",Object.entries(a.topics));
        chart("PO mappings · not measured attainment",Object.entries(a.mapped_outcomes));
        for(const e of a.events) button(output,e.title+" · "+e.year+" · "+readable(e.status),()=>{
          const event=dashboard.events.find(x=>x.id===e.id);
          if(event) jumpToEvent(event);
        },"alt");
        if(offset) button(output,"Previous events",()=>load(offset-10),"alt");
        if(offset+10<a.total) button(output,"Next events",()=>load(offset+10),"alt");
      }
    }catch(err){if(id===request) status.textContent=err.message;}
  }
  box.addEventListener("toggle",()=>{if(box.open&&!request) load(0);});
}

async function handovers(parent,cid,proposal=null){
  const host=panel(parent,proposal?"Copy a published template":"Committee handover archive");
  host.classList.add("assessment");
  const status=node(host,"p","Loading handovers…");
  const path="/committees/"+cid+"/handover";
  try{
    const {year,records}=await api(path);
    const list=proposal?records.filter(h=>h.status==="published"&&h.template_event_id):records;
    status.textContent=list.length?list.length+" handover records":"No handover records available.";
    for(const h of list){
      const title=h.academic_year+" · v"+h.version+" · "+h.status;
      if(proposal){
        button(host,title+" · "+h.template.title,()=>{
          for(const [key,value] of Object.entries(h.template)){
            const input=proposal.elements[key];
            if(!input) continue;
            if(input.type==="checkbox") input.checked=value;
            else if(input.tagName!=="SELECT"||[...input.options].some(o=>o.value===String(value))) input.value=value;
          }
          for(const input of proposal.querySelectorAll(".po input")) input.checked=h.template.outcomes.includes(input.value);
          proposal.elements.registration_mode.onchange();
          proposal.dispatchEvent(new Event("input"));
          status.textContent="Copied planning fields. Choose the new venue and schedule before saving.";
        },"alt");
        continue;
      }
      const item=panel(host,title+" · "+h.summary);
      facts(item,{Risks:h.risks,Lessons:h.lessons,"Completed events":h.finance.completed,
        "Approved budget":h.finance.approved==null?"Unavailable":money(h.finance.approved),"Approved costs":money(h.finance.spent),
        "Approved report IDs":h.report_ids.join(", ")||"None",Template:h.template.title||"None",
        "Author ID":h.author_id,"Term ID":h.term_id,"Reviewer ID":h.reviewer});
      if(h.status==="draft"&&session.role==="committee_convenor"&&h.author_id!==session.id)
        for(const decision of ["published","returned"]) button(item,decision==="published"?"Publish handover":"Return handover",
          ()=>save("/handover/"+h.id+"/review",{decision,version:h.version},"Review recorded"));
    }
    if(!proposal&&session.role==="committee_member"){
      const editor=panel(host,"New handover · "+year);
      const form=fields(editor,{summary:"Summary|textarea",risks:"Recurring risks|textarea",lessons:"Lessons learned|textarea",
        source:"Reusable proposal|@|optional",references:"Approved report IDs, comma separated|text|optional"},
        "Save handover draft",async d=>{
          const {summary,risks,lessons}=d;
          const report_ids=d.references.split(",").map(x=>x.trim()).filter(Boolean).map(Number);
          await save(path,{summary,risks,lessons,report_ids,template_event_id:Number(d.source)||null},"Draft sent for review");
        });
      form.elements.source.options[0].text="No template";
      for(const e of dashboard.events.filter(e=>e.status==="completed"&&(e.academic_year||"Unspecified")===year))
        node(form.elements.source,"option",e.title).value=e.id;
    }
  }catch(err){status.textContent=err.message;}
}
