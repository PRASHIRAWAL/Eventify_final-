"use strict";

const istDate=seconds=>new Date((seconds+19800)*1000).toISOString().slice(0,10);

function groupInputs(form,title,names,before){
  const group=node(form,"fieldset",null,"member-group");
  node(group,"legend",title);
  for(const name of names.split(" ")) group.append(form.elements[name].parentElement);
  form.insertBefore(group,before);
  return group;
}

const istInput=t=>new Date((t+19800)*1000).toISOString().slice(0,19);
const istStamp=value=>Date.parse(value+"+05:30")/1000;
const istLabel=t=>istInput(t).replace("T"," ").replace(/:00$/,"")+" IST";

function proposalTimes(d){
  d.required_facilities=d.required_facilities.split(",").map(x=>x.trim()).filter(Boolean);
  if(!d.keep_day){
    const start=istStamp(d.event_date+"T"+d.start_time);
    const end=istStamp((d.end_date||d.event_date)+"T"+d.end_time);
    if(!Number.isFinite(start)||!Number.isFinite(end)||end<=start)
      throw Error("Choose an end after the start. For overnight events, select the end date.");
    Object.assign(d,{start_at:start,end_at:end,setup_start_at:start-Math.round(d.setup_minutes*60),
      teardown_end_at:end+Math.round(d.cleanup_minutes*60)});
    delete d.event_date;
  }
  for(const field of ["keep_day","start_time","end_date","end_time","setup_minutes","cleanup_minutes"]) delete d[field];
}

function applySchedule(form,v){
  const els=form.elements;
  if(els.keep_day) els.keep_day.checked=false;
  els.venue_id.value=v.venue_id||v.id;
  els.event_date.value=istDate(v.start_at);
  els.start_time.value=istInput(v.start_at).slice(11);
  els.end_date.value=istDate(v.end_at)===els.event_date.value?"":istDate(v.end_at);
  els.end_time.value=istInput(v.end_at).slice(11);
  els.setup_minutes.value=(v.start_at-v.setup_start_at)/60;
  els.cleanup_minutes.value=(v.teardown_end_at-v.end_at)/60;
  form.dispatchEvent(new Event("input"));
}

function memberProposal(form,editing,po){
  const els=form.elements;
  if(!editing) handovers(form.parentElement,dashboard.committees[0].id,form);
  groupInputs(form,"Event details","title event_type description",po);
  const times="start_time end_date end_time setup_minutes cleanup_minutes";
  const schedule=groupInputs(form,"Date and venue",(els.keep_day?"keep_day ":"")+"event_date "+times+
    " venue_id capacity expected_attendance accessible required_facilities",po);
  groupInputs(form,"Registration and planning","registration_mode team_max_size complexity budget_limit",po);
  els.event_date.min=istDate(Date.now()/1000);
  if(els.keep_day) els.keep_day.checked=true;
  for(const el of [els.start_time,els.end_time]) el.step=1;
  for(const el of [els.setup_minutes,els.cleanup_minutes]){
    el.min=0;
    el.step="any";
    el.value=0;
  }
  const preview=node(schedule,"p");
  preview.setAttribute("aria-live","polite");
  const refresh=()=>{
    const legacy=els.keep_day?.checked;
    for(const key of times.split(" ")) els[key].disabled=!!legacy;
    if(legacy){
      preview.textContent="Legacy whole-day schedule (IST). Uncheck to enter precise times for a new revision.";
      return;
    }
    try{
      const d=Object.fromEntries(new FormData(form));
      proposalTimes(d);
      preview.textContent="Venue occupied "+istLabel(d.setup_start_at)+" – "+istLabel(d.teardown_end_at)+
        ". Registration closes "+istLabel(d.start_at)+".";
    }catch(err){preview.textContent=err.message;}
  };
  form.addEventListener("input",refresh);
  if(editing&&!editing.event_date) applySchedule(form,editing);
  for(const v of editing?.suggestions||[]) if(v.status==="pending")
    button(schedule,"Use suggested schedule · "+istLabel(v.start_at)+" – "+istLabel(v.end_at),()=>applySchedule(form,v),"alt");
  refresh();
  for(const key of ["capacity","expected_attendance","complexity"]) els[key].min=1;
  els.complexity.max=5;
  els.budget_limit.min=0;
  const size=els.team_max_size;
  size.min=2;
  size.max=20;
  els.registration_mode.onchange=()=>{
    const team=els.registration_mode.value!=="individual";
    size.parentElement.hidden=size.disabled=!team;
    size.required=team;
  };
  els.registration_mode.onchange();
  if(!dashboard.venues.length){
    node(els.venue_id,"option","No venues registered").value="";
    for(const b of form.querySelectorAll("button:not([type=button])")) b.disabled=true;
  }
}

function memberDirectory(data){
  handovers(app,data.committees[0].id);
  performanceExplorer(app,data.committees[0].id);
  for(const group of data.committees){
    node(app,"h2",group.code+" · "+group.members.length+" members");
    const grid=node(app,"div",null,"member-grid");
    for(const m of group.members){
      const card=node(grid,"section",null,"person");
      node(card,"div",(m.full_name||m.email)[0].toUpperCase(),"avatar");
      node(card,"h3",m.full_name||"Name not provided");
      node(card,"span",m.designation||"Post not provided","badge");
      for(const [label,value] of [["Email",m.email],["Contact number",m.contact],["Department",m.department]]){
        node(card,"small",label);
        node(card,"div",value||"Not provided");
      }
      if(m.id!==session.id) continue;
      const editor=panel(card,m.full_name?"Edit my profile":"Complete my profile");
      editor.open=new URLSearchParams(location.search).has("profile");
      const form=fields(editor,{full_name:"Full name",designation:"Committee designation / post",
        contact:"Contact number|tel",department:"Department"},"Save profile",d=>save("/member/profile",d,"Profile updated"));
      for(const input of form.querySelectorAll("input")){
        input.value=m[input.name]||"";
        input.maxLength=input.name==="contact"?24:100;
      }
      form.elements.designation.placeholder="e.g. Treasurer";
    }
  }
}

const documentGroups={proposal:"Proposals",supporting:"Supporting Documents",approval:"Approval Documents",
  report:"Event Reports",certificate:"Certificates",financial:"Financial Documents"};

function folderTile(parent,title,count,action){
  const tile=button(parent,"",action,"folder-tile");
  node(tile,"span",null,"folder-icon").ariaHidden="true";
  node(tile,"b",title);
  node(tile,"span",count+" document"+(count===1?"":"s"));
}

function folderRecords(e){
  const kinds={generated:"proposal",proposal:"proposal",approval:"approval",receipt:"financial",report:"report"};
  const docs=e.documents.map(d=>({...d,category:d.category||kinds[d.kind]||"supporting"}));
  const reports=e.runs.filter(r=>r.model_name==="report");
  return docs.concat(reports.map((r,i)=>({category:"report",filename:"Event-report-"+r.id+".json",
    version:i+1,report:r,status:r.decision||"Recorded"})));
}

function downloadText(name,text){
  const link=document.createElement("a");
  link.href=URL.createObjectURL(new Blob([text],{type:"text/plain;charset=utf-8"}));
  link.download=name;
  link.click();
  setTimeout(()=>URL.revokeObjectURL(link.href),30000);
}

function memberDocuments(data,query){
  const e=data.events.find(ev=>ev.id===Number(query.get("folder")));
  const category=query.get("category");
  const group=Object.hasOwn(documentGroups,category)?documentGroups[category]:null;
  const grid=()=>node(app,"div",null,"member-grid");
  if(!e){
    if(!data.events.length) node(app,"p","Save a proposal to create its event folder.");
    const folders=grid();
    for(const ev of data.events) folderTile(folders,ev.title+" · #"+ev.id,folderRecords(ev).length,
      ()=>go("documents",{folder:ev.id}));
    return;
  }
  const home=()=>go("documents",isInstitute()?{committee:e.committee_id}:{}), open=()=>go("documents",{folder:e.id});
  const trail=node(app,"nav",null,"row member-trail");
  trail.ariaLabel="Breadcrumb";
  button(trail,"← Back",group?open:home,"alt");
  if(isInstitute()){
    button(trail,"Institute Documents",()=>go("documents"),"alt");
    button(trail,groupName(e.committee_id),home,"alt");
  }else button(trail,"Documents",home,"alt");
  node(trail,"span","/");
  if(group){
    button(trail,e.title,open,"alt");
    node(trail,"span","/");
  }
  node(trail,"b",group||e.title);
  const docs=folderRecords(e);
  if(!group){
    const folders=grid();
    for(const [id,title] of Object.entries(documentGroups)){
      folderTile(folders,title,docs.filter(d=>d.category===id).length,()=>go("documents",{folder:e.id,category:id}));
    }
    return;
  }
  const path="/events/"+e.id+"/";
  const box=node(app,"section");
  if(!isInstitute()){
  const form=fields(box,{file:"PDF, DOCX, JPEG or PNG · up to 4 MB|file"},"Upload",async d=>{
    d.category=category;
    const image=/\.(jpe?g|png)$/i.test(d.filename);
    if(image) d.kind=({financial:"receipt",supporting:"photo",certificate:"photo"})[category]||category;
    await save(path+(image?"documents":"files"),d,"Document uploaded");
  });
  form.elements.file.accept=".docx,.pdf,.jpg,.jpeg,.png";
  }
  const files=docs.filter(d=>d.category===category).reverse();
  if(!files.length) node(box,"p","No files in this folder yet.");
  for(const d of files){
    const row=node(box,"div",null,"row member-file");
    const type=d.report?"JSON":d.kind==="generated"?"DOCX":d.kind.replace("file_","").toUpperCase();
    node(row,"b",["PDF","DOCX","JSON"].includes(type)?type:"JPG","file-icon");
    if(d.report){
      node(row,"span",d.filename+" · v"+d.version);
      const text=JSON.stringify(d.report,null,2);
      button(row,"Preview",()=>node(modal(d.filename),"pre",text),"alt");
      button(row,"Download",()=>downloadText(d.filename,text),"alt");
    }else fileControls(row,path,d);
    node(row,"span",d.status,"badge");
    node(row,"span",stampUTC(d.report?.created_at||d.created_at));
  }
}

function memberTool(data,key){
  const success=key==="success-prediction", feedback=key==="feedback-analysis", venue=key==="venue";
  const route=success?"success":feedback?"feedback":venue?"venues":"workforce";
  const box=node(app,"section");
  const event={event:"Use an existing event (optional)|@|optional"};
  const details={event_type:"Event category",registration_mode:"Registration type|@individual,team",
    expected_attendance:"Expected attendance|number",duration:"Estimated duration (hours)|number"};
  const complexity="Event complexity (1–5)|number";
  const spec=feedback?{
    source:"Feedback source|@Collected feedback,CSV upload",event:"Completed committee event|@|optional"
  }:venue?{
    ...event,event_date:"Event date (IST)|date",from_time:"From (IST, optional)|time|optional",
    until_time:"Until (IST, optional)|time|optional",until_date:"End date if different (IST)|date|optional",event_type:details.event_type,expected_attendance:details.expected_attendance,
    preferred:"Preferred venue (optional)|@|optional",facilities:"Required facilities (comma-separated)|text|optional",
    accessible:"Accessible venue required|checkbox|optional"
  }:success?{
    ...event,title:"Event name (optional)|text|optional",...details,capacity:"Venue capacity|number",
    budget_limit:"Proposed budget (₹)|number",complexity,publicity:"Publicity level|@None,Low,Moderate,High,Extensive",
    channels:"Promotion channels used|text|optional",days:"Promotion days|number",
    experience:"Organized similar events before?|@No,Yes",organizers:"Organizers and volunteers|number",
    collaboration:"Collaboration with other committees|@No,Yes"
  }:{
    ...event,...details,complexity,venues:"Number of venues|number",activities:"Rounds or activities|number",
    responsibilities:"Required responsibilities (comma-separated)|textarea"
  };
  const form=fields(box,spec,feedback?"Analyze feedback":venue?"Check venues":success?"Predict success":"Plan workforce",async d=>{
    results.replaceChildren();
    const selected=Number(d.event);
    delete d.event;
    if(selected && feedback) d.event=selected;
    if(venue){
      if(d.preferred) d.preferred=Number(d.preferred);
      else delete d.preferred;
    }
    if(feedback && d.source==="CSV upload"){
      const file=csv.files[0];
      if(!file || !file.size || file.size>500000 || !/\.csv$/i.test(file.name)) throw Error("Choose a CSV file up to 500 KB.");
      d.csv_text=await file.text();
    }
    if(venue){
      if(d.from_time||d.until_time){
        if(!d.from_time||!d.until_time) throw Error("Enter both times or leave both blank for the full day.");
        d.start_at=istStamp(d.event_date+"T"+d.from_time);
        d.end_at=istStamp((d.until_date||d.event_date)+"T"+d.until_time);
        if(d.end_at<=d.start_at) throw Error("Choose a later end time or specify the end date.");
      }
      delete d.from_time;
      delete d.until_time;
      delete d.until_date;
    }
    const output=await api("/member/"+route,d);
    node(results,"h2","Results");
    for(const [heading,values] of Object.entries(output)){
      const block=node(results,"div",null,"tool-result");
      node(block,"h3",heading);
      const renderValue=value=>Array.isArray(value)?value.join(" · ")||"None identified":String(value);
      if(Array.isArray(values)||typeof values!=="object") node(block,"p",renderValue(values));
      else if(!Object.keys(values).length) node(block,"p","None identified");
      else for(const [name,value] of Object.entries(values)){
        const line=node(block,"div");
        node(line,"b",name);
        node(line,"span",renderValue(value));
      }
    }
    button(results,"Download report",()=>downloadText(route+"-report.json",JSON.stringify(output,null,2)),"alt");
    results.scrollIntoView({block:"start"});
  });
  form.className="proposal-form member-tool";
  const els=form.elements, submit=form.querySelector("button");
  const results=node(box,"div",null,"tool-results");
  results.setAttribute("aria-live","polite");
  form.addEventListener("input",()=>results.replaceChildren());
  const picker=els.event;
  picker.replaceChildren();
  node(picker,"option",feedback?"Choose a completed event":"Start from scratch").value="";
  const events=data.events.filter(e=>feedback?e.status==="completed":!["completed","cancelled","rejected"].includes(e.status));
  for(const e of events) node(picker,"option",e.title+" · #"+e.id).value=e.id;
  let csv;
  if(feedback){
    const group=groupInputs(form,"Feedback source","source event",submit);
    const label=node(group,"label","UTF-8 CSV · rating (1–5) and comment columns · up to 500 KB");
    csv=node(label,"input");
    csv.type="file";
    csv.accept=".csv";
    const hint=node(group,"p","No completed committee events yet. Choose CSV upload to analyze feedback independently.");
    els.source.onchange=()=>{
      const upload=els.source.value==="CSV upload";
      csv.required=upload;
      label.hidden=csv.disabled=!upload;
      picker.required=!upload;
      hint.hidden=upload||!!events.length;
      submit.disabled=!upload&&!events.length;
      picker.options[0].text=upload?"Standalone CSV":"Choose a completed event";
    };
    els.source.onchange();
    return;
  }
  if(venue){
    els.preferred.replaceChildren();
    node(els.preferred,"option","Any venue").value="";
    for(const v of data.venues.filter(v=>v.active)) node(els.preferred,"option",v.name+" · "+v.capacity+" seats").value=v.id;
    els.from_time.step=els.until_time.step=1;
    groupInputs(form,"Event details","event event_date from_time until_time until_date event_type expected_attendance",submit);
    groupInputs(form,"Venue preferences","preferred facilities accessible",submit);
  }else{
    groupInputs(form,"Event details",success?"event title event_type registration_mode expected_attendance capacity duration":
      "event event_type registration_mode expected_attendance duration complexity",submit);
    groupInputs(form,"Planning details",success?"budget_limit complexity publicity channels days experience organizers collaboration":
      "venues activities responsibilities",submit);
    if(!success) els.responsibilities.placeholder="e.g. registration, hospitality, photography";
  }
  for(const input of form.querySelectorAll("input[type=number]")){
    input.min=["budget_limit","organizers","days"].includes(input.name)?0:1;
    if(input.name==="duration"){input.min=.01;input.step="any";}
    if(input.name==="complexity") input.max=5;
  }
  picker.onchange=()=>{
    const e=events.find(item=>item.id===Number(picker.value));
    if(!e){form.reset();return;}
    const room=data.venues.find(v=>v.id===e.venue_id);
    const values={...e,facilities:e.required_facilities?.join(", ")||"",
      from_time:e.event_date?"":istInput(e.setup_start_at).slice(11),
      until_time:e.event_date?"":istInput(e.teardown_end_at).slice(11),
      until_date:e.event_date?"":istDate(e.teardown_end_at),
      capacity:room?.capacity??"",preferred:room?.id??"",event_date:e.event_date||istDate(e.setup_start_at),
      duration:e.event_date?"":((e.end_at-e.start_at)/3600).toFixed(2),venues:1,
      organizers:""};
    for(const [name,value] of Object.entries(values)){
      const el=els.namedItem(name);
      if(!el) continue;
      if(el.type==="checkbox") el.checked=value;
      else el.value=value;
    }
  };
  const initial=new URLSearchParams(location.search).get("event");
  if(events.some(e=>String(e.id)===initial)){
    picker.value=initial;
    picker.onchange();
  }
}
