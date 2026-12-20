"use strict";

function financials(events){
  const totals={planned:0,approved:0,spent:0,pending:0};
  for(const event of events) for(const key of Object.keys(totals)) totals[key]+=event.metrics[key];
  return totals;
}
function budgetFacts(host,total,proposed=false){
  facts(host,{...(proposed?{"Proposed":money(total.planned)}:{}),"Approved event budgets":money(total.approved),
    "Actual expenditure":money(total.spent),"Pending expenses":money(total.pending),
    "Remaining approved":money(total.approved-total.spent),Utilization:ratio(total.spent,total.approved)});
}
function sumBy(records,key,amount=()=>1){
  const map=new Map();
  for(const r of records) map.set(key(r),(map.get(key(r))||0)+amount(r));
  return [...map];
}
function chartBox(host,title,caption){
  const section=node(host,"section",null,"viz");
  node(section,"h3",title);
  if(caption) node(section,"p",caption);
  return section;
}
const chartPalette=["#7826c7","#197e86","#c26825","#4268bd","#ba417a","#5c4289"];
function svgElement(parent,tag,attrs,text){
  const el=document.createElementNS("http://www.w3.org/2000/svg",tag);
  for(const [key,value] of Object.entries(attrs)) el.setAttribute(key,value);
  if(text!=null) el.textContent=text;
  parent.append(el);
  return el;
}
function tooltip(el,label){
  el.setAttribute("tabindex","0");
  el.setAttribute("role","img");
  el.setAttribute("aria-label",label);
  svgElement(el,"title",{},label);
}
function legend(host,labels){
  const row=node(host,"div",null,"legend");
  labels.forEach((label,i)=>{
    const item=node(row,"span");
    const swatch=svgElement(item,"svg",{width:12,height:12,"aria-hidden":true});
    svgElement(swatch,"circle",{cx:6,cy:6,r:6,fill:chartPalette[i%chartPalette.length]});
    node(item,"span",label);
  });
}
function bars(parent,title,series,records,caption="",unit="",scale=null){
  const host=chartBox(parent,title,caption);
  const max=scale??Math.max(0,...records.flatMap(r=>r.slice(1)));
  if(!records.length||(!max&&!records.some(r=>r.slice(1).some(x=>x>0)))) return node(host,"p","No recorded values for this selection.");
  legend(host,series);
  for(const [key,...values] of records){
    const row=node(host,"div",null,"bar-group");
    node(row,"b",key);
    values.forEach((value,i)=>{
      const label=unit==="₹"?money(value):value+unit;
      const line=node(row,"div",null,"bar-line");
      const svg=svgElement(line,"svg",{viewBox:"0 0 300 12",preserveAspectRatio:"none",height:12,width:"100%"});
      tooltip(svg,key+" · "+series[i]+" · "+label);
      svgElement(svg,"rect",{width:300,height:12,rx:4,fill:"#f2ebfc"});
      svgElement(svg,"rect",{width:300*value/max,height:12,rx:4,fill:chartPalette[i]});
      node(line,"span",label);
    });
  }
}
function donut(parent,title,records){
  const host=chartBox(parent,title);
  const total=records.reduce((n,[,count])=>n+count,0);
  if(!total) return node(host,"p","No published events in this selection.");
  const svg=svgElement(host,"svg",{class:"donut",viewBox:"0 0 170 170",width:190,height:190});
  let offset=0;
  records.forEach(([name,count],i)=>{
    const length=count/total*100;
    const arc=svgElement(svg,"circle",{cx:85,cy:85,r:64,fill:"none",stroke:chartPalette[i%chartPalette.length],
      "stroke-width":26,pathLength:100,"stroke-dasharray":length+" "+(100-length),"stroke-dashoffset":-offset,transform:"rotate(-90 85 85)"});
    tooltip(arc,name+" · "+count+" ("+ratio(count,total)+")");
    offset+=length;
  });
  svgElement(svg,"text",{x:85,y:91,"text-anchor":"middle",fill:"#581c87","font-weight":700,"font-size":23},total);
  legend(host,records.map(([name,count])=>name+" · "+count));
}
function trend(parent,title,records,currency=false){
  const host=chartBox(parent,title,"Recorded months only");
  if(!records.length) return node(host,"p","No activity for this selection.");
  records.sort(([a],[b])=>a.localeCompare(b));
  const scroll=node(host,"div",null,"trend-scroll");
  const width=Math.max(300,records.length*108);
  const svg=svgElement(scroll,"svg",{viewBox:"0 0 "+width+" 192",width,height:192});
  const max=Math.max(...records.map(([,v])=>v),1);
  const points=records.map(([,v],i)=>[width*(i+.5)/records.length,148-v*110/max]);
  for(const y of [38,93,148]) svgElement(svg,"line",{x1:0,x2:width,y1:y,y2:y,stroke:"#e9def9"});
  svgElement(svg,"polyline",{points:points.map(p=>p.join(",")).join(" "),fill:"none",stroke:chartPalette[0],"stroke-width":3});
  points.forEach(([x,y],i)=>{
    const [month,value]=records[i],label=currency?money(value):String(value);
    const pt=svgElement(svg,"circle",{cx:x,cy:y,r:6,fill:chartPalette[0]});
    tooltip(pt,month+" · "+label);
    for(const [pos,text] of [[y-13,label],[177,month]]) svgElement(svg,"text",{x,y:pos,"text-anchor":"middle","font-size":12,fill:"#581c87"},text);
  });
}

function instituteBudget(q){
  const c=groupById(q.get("committee"));
  const events=c?forCommittee(c):dashboard.events;
  if(c){
    button(app,"← Institute budget",()=>go("budget"),"alt");
    node(app,"h2",groupName(c.id),"subheading");
  }
  const summary=node(app,"section");
  budgetFacts(summary,financials(events),!!c);
  node(summary,"p","Totals cover event budgets only. Actual expenditure includes approved expenses. Pending claims are shown separately.");
  const grid=node(app,"div",null,"viz-grid");
  const rows=c?events.map(e=>[e.title,e.metrics]):dashboard.committees.map(g=>[groupName(g.id),financials(forCommittee(g))]);
  bars(grid,c?"Spending by event":"Spending by committee",["Approved","Spent"],rows.map(([name,m])=>[name,m.approved,m.spent]),"","₹");
  const expenses=events.flatMap(e=>e.expenses.filter(x=>x.status==="approved"));
  bars(grid,"Expense categories",["Approved expenses"],sumBy(expenses,x=>x.category,x=>x.amount),"","₹");
  trend(grid,"Monthly expenditure",sumBy(expenses,x=>istDate(Date.parse(x.created_at+"Z")/1000).slice(0,7),x=>x.amount),true);
  bars(grid,"Budget utilization",["Utilized"],rows.filter(([,m])=>m.approved).map(([name,m])=>[name,Number((100*m.spent/m.approved).toFixed(1))]),"","%",100);
  if(c){
    if(!events.length) node(app,"p","No submitted events for this committee.");
    for(const e of events){
      const box=node(app,"section");
      node(box,"h3",e.title);
      budgetFacts(box,e.metrics,true);
      button(box,"View Details",()=>go("events",{event:e.id,tab:"budget"}),"alt");
      for(const x of e.expenses){
        const row=node(box,"div",null,"row member-file");
        node(row,"b",x.category+" · "+money(x.amount)+" · "+x.status);
        const d=e.documents.find(d=>d.id===x.receipt_id);
        if(d) fileControls(row,eventPath(e),d);
      }
    }
  }else{
    for(const g of dashboard.committees){
      const box=node(app,"section");
      node(box,"h3",groupName(g.id));
      budgetFacts(box,financials(forCommittee(g)),true);
      button(box,"View expenditure",()=>go("budget",{committee:g.id}),"alt");
    }
  }
}

function analyticsCharts(parent,events){
  const published=events.filter(e=>e.published_at);
  const completed=published.filter(e=>e.status==="completed");
  const sum=(rows,fn)=>rows.reduce((n,e)=>n+fn(e),0);
  const registered=rows=>sum(rows,e=>e.metrics.registered);
  const attended=rows=>sum(rows,e=>e.metrics.attended);
  const ratings=rows=>[1,2,3,4,5].map(i=>[i+" / 5",sum(rows,e=>e.ratings[i]||0)]);
  const mean=rows=>{
    const counts=ratings(rows),n=sum(counts,x=>x[1]);
    return n?Number((counts.reduce((s,[,v],i)=>s+v*(i+1),0)/n).toFixed(2)):null;
  };
  const withSeats=completed.filter(e=>e.metrics.registered);
  const ids=new Set(published.map(e=>e.id));
  const confirmed=dashboard.reservations.filter(r=>r.status==="confirmed"&&ids.has(r.event_id));
  const box=node(parent,"section");
  facts(box,{"Events conducted":completed.length,Registrations:registered(published),"Verified attendance":attended(published),
    "Average feedback":mean(published),"Completion rate":ratio(completed.length,published.length),
    "Average attendance":ratio(sum(withSeats,e=>e.metrics.attended/e.metrics.registered),withSeats.length),
    "Venues used":new Set(confirmed.map(r=>r.venue_id)).size,"Confirmed bookings":confirmed.length});
  node(box,"p","Completion uses all published events. Attendance rate averages completed events with registrations. Ratings are weighted by response count.");
  if(!events.length) return node(box,"p","No institute submissions match the selection.");
  const groups=[...new Set(events.map(e=>e.committee_id))].map(id=>[groupName(id),published.filter(e=>e.committee_id===id)]);
  const grid=node(parent,"div",null,"viz-grid");
  bars(grid,"Committee performance",["Conducted","Registered","Verified"],groups.map(([name,list])=>
    [name,list.filter(e=>e.status==="completed").length,registered(list),attended(list)]));
  donut(grid,"Published events by category",sumBy(published,e=>e.event_type));
  bars(grid,"Expected vs actual attendance",["Expected","Verified"],completed.map(e=>[e.title,e.expected_attendance,e.metrics.attended]),"Completed events");
  trend(grid,"Monthly event activity",sumBy(published,e=>istDate(e.start_at).slice(0,7)));
  bars(grid,"Feedback distribution",["Responses"],ratings(published));
  bars(grid,"Average committee rating",["Mean / 5"],groups.filter(([,list])=>mean(list)!=null).map(([name,list])=>[name,mean(list)]),"","",5);
  bars(grid,"Venue utilization",["Confirmed bookings"],dashboard.venues.map(v=>[v.name,confirmed.filter(r=>r.venue_id===v.id).length]));
  bars(grid,"Proposal decisions",["Proposals"],[
    ["Pending",events.filter(e=>e.status==="recommended").length],
    ["Approved",events.filter(e=>e.history.some(h=>h.new_status==="approved")).length],
    ["Returned",events.filter(e=>e.history.some(h=>h.new_status==="admin_changes_requested")).length],
    ["Rejected",events.filter(e=>e.history.some(h=>h.new_status==="rejected")).length],
    ["Published",published.length]],"Pending is current. Each decision counts an event once, so stages may overlap.");
}
