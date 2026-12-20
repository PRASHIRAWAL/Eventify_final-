"use strict";
function landingActions() {
  const focusLogin=()=>location.assign("/login");
  for (const b of app.querySelectorAll("[data-login]")) b.onclick=focusLogin;
  calendar(byId("preview"),[]);
  byId("privacy").onclick=()=>{
    const out=modal("Privacy Policy (The Boring Stuff)");
    node(out,"p","Your institute account links your email to registrations, check-ins, complaints and any feedback you choose to submit. Passwords are hashed. The browser uses a private session cookie for up to eight hours. Sign out when you finish on a shared device.");
  };
  byId("terms").onclick=()=>{
    const out=modal("Terms of Service");
    node(out,"p","Be nice. Don't spam the event creation tool. The committee members are already stressed enough.");
    node(out,"p","Clicking “I'm going” doesn't count as attendance. You actually have to show up.");
  };
  byId("guide").onclick=()=>{
    const out=modal("Eventify Bot 🤖");
    node(out,"p","Sup? I'm Eventify Bot. Need a hand getting started?");
    const answer=node(out,"p");
    const options=node(out,"div",null,"row");
    for(const [label,text] of [
      ["Create Event","Sign in as a committee member and choose Planning → Propose an event. Save your draft, then submit it to your convenor."],
      ["Check Venue","Fill in your proposal, including setup and teardown. Select Check availability to see conflicts and ranked alternatives."],
      ["My Tickets","Sign in as a student, open My Tickets and select a confirmed registration to issue a QR ticket."]
    ]) button(options,label,()=>{answer.textContent=text;},"alt");
    button(out,"Login Now",focusLogin);
  };
  app.querySelector("[data-tour]").onclick=()=>{
    const out=modal("From proposal to check-in");
    const slides=[
      ["📝","Start planning","A committee member drafts an event and checks venue availability."],
      ["📅","Get the green light","The convenor recommends the proposal. Institute approval reserves the venue and publishes the event."],
      ["🎟️","Grab your ticket","Students register, get their QR ticket and check in with the event team."],
      ["📊","Wrap it up","The committee turns attendance, feedback and receipts into a report for review."]
    ];
    let step=0;
    const stage=node(out,"div",null,"tour");
    function play() {
      const [symbol,title,copy]=slides[step];
      stage.replaceChildren();
      node(stage,"span",symbol);
      node(stage,"h3",title);
      node(stage,"p",copy);
      button(stage,step===slides.length-1?"Start Planning":"Next →",()=>{
        if (++step===slides.length) focusLogin(); else play();
      });
    }
    play();
  };
  const observer=new IntersectionObserver(entries=>{
    for(const item of entries) if(item.isIntersecting) {
      item.target.classList.add("shown");
      observer.unobserve(item.target);
    }
  });
  app.querySelectorAll(".reveal").forEach(el=>observer.observe(el));
}


landingActions();
