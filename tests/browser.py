"""Run from the repository root with python -m tests.browser and Chrome installed."""

import os
import time
import tempfile
from threading import Thread
from datetime import datetime, timedelta
from unittest.mock import patch
from pathlib import Path
from playwright.sync_api import sync_playwright
import uvicorn


def check(browser, url, password):
    from io import BytesIO
    from docx import Document
    stream=BytesIO()
    doc=Document()
    doc.add_paragraph("Synthetic proposal attachment")
    doc.save(stream)
    attachment=dict(name="Proposal Format.docx",
                    mimeType="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                    buffer=stream.getvalue())
    def click(page, label):
        page.get_by_text(label, exact=True).first.click()

    def form(page, values, label):
        for name, value in values.items():
            page.locator(f'[name="{name}"]').first.fill(str(value))
        page.get_by_role("button", name=label, exact=True).first.click()

    context = browser.new_context(timezone_id="America/Los_Angeles")
    errors=[]
    context.on("page",lambda page:page.on("pageerror",lambda err:errors.append(str(err))))

    def login(name):
        page = context.new_page()
        page.set_default_timeout(10000)
        page.on("pageerror", lambda e: print("page error", e))
        page.goto(url)
        check_layout(page)
        assert page.locator("form input[name=password]").count() == 0
        page.get_by_role("link", name="Sign in").click()
        page.wait_for_url(url + "/login")
        check_layout(page)
        form(page, {"email": name + "@test.edu", "password": password}, "Sign in")
        page.get_by_text("Sign out").wait_for()
        page.reload()
        page.locator("#profile").get_by_text(name + "@test.edu").wait_for()
        check_layout(page)
        return page

    def check_layout(page):
        for width in (375, 1280):
            page.set_viewport_size({"width": width, "height": 850})
            page.evaluate("document.fonts.ready")
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            assert page.evaluate(
                "document.querySelector('header img').naturalWidth > 0"
            )
            if os.getenv("EVENTIFY_SCREENSHOTS"):
                view = (
                    "landing"
                    if page.locator(".landing").count()
                    else page.locator("main small").first.inner_text().split(" ")[0]
                )
                if "/dashboard/" in page.url:
                    view=page.evaluate("session.role+'-'+view()")
                directory=Path(os.environ["EVENTIFY_SCREENSHOTS"])
                directory.mkdir(parents=True,exist_ok=True)
                page.screenshot(path=directory/f"{view}-{width}.png")

    def nav(page, label):
        page.locator("#menu").get_by_text(label, exact=True).click()
        assert page.locator("#menu .active").inner_text() == label
        if label in ("Calendar","Tools","Documents","Overview","Events","Events & Approvals"):
            assert page.locator("article").count() == 0

    admin = login("admin")
    nav(admin, "Committees")
    assert not admin.get_by_text("Add Venue",exact=True).count()
    click(admin,"Create Committee")
    today=datetime.now().date()
    admin.locator("dialog [name=academic_year]").select_option(f"{today.year}-{today.year+1}")
    for key,val in dict(name="Science Club",code="SC",category="Science",description="Workshops").items():
        admin.locator(f"dialog [name={key}]").fill(val)
    click(admin,"Save committee")
    admin.locator(".directory-card",has_text="Science Club").wait_for()
    admin.locator(".directory-card",has_text="arts").get_by_text("View Committee").click()
    click(admin,"Faculty Appointments")
    click(admin,"Assign or replace convener")
    admin.locator("[name=user_id]").select_option("2")
    admin.locator("dialog [name=academic_year]").select_option(f"{today.year}-{today.year+1}")
    admin.locator("[name=replace]").check()
    admin.once("dialog",lambda d:d.accept())
    today=datetime.now().date()
    form(admin,dict(starts=today,ends=today+timedelta(days=300)),"Save appointment")
    admin.locator("#notice",has_text="Appointment saved").wait_for()
    nav(admin,"Venues")
    click(admin, "Add Venue")
    for key,val in dict(name="Arts Hall",location="Campus",capacity="30").items():
        admin.locator(f"dialog [name={key}]").fill(val)
    click(admin,"Save venue")
    admin.locator(".directory-card",has_text="Arts Hall").wait_for()
    check_layout(admin)
    member = login("member")
    nav(member, "Events")
    click(member, "New proposal")
    assert member.locator(".po input").count()==12
    assert member.locator("[name=team_max_size]").is_hidden()
    member.locator("[name=registration_mode]").select_option("team")
    assert member.locator("[name=team_max_size]").is_visible()
    member.locator("[name=registration_mode]").select_option("individual")
    check_layout(member)
    day=(datetime.now()+timedelta(days=2)).date().isoformat()

    member.locator("[name=registration_mode]").select_option("team")
    member.locator('.po input[value="PO2"]').check()
    member.locator('.po input[value="PO11"]').check()
    member.locator(".attach input[type=file]").set_input_files(attachment)
    assert member.evaluate("istStamp('2030-01-02T00:00')") == 1893522600
    member.fill("[name=event_date]", day)
    member.fill("[name=start_time]", "23:30")
    member.fill("[name=end_date]", (datetime.fromisoformat(day)+timedelta(days=1)).date().isoformat())
    member.fill("[name=end_time]", "00:30")
    member.fill("[name=cleanup_minutes]", "45")
    member.get_by_text("Venue occupied", exact=False).filter(has_text="01:15 IST").first.wait_for()
    member.fill("[name=end_date]", "")
    form(
        member,
        dict(
            title="Live concert",
            description="Spring festival",
            event_type="concert",
            event_date=day, start_time="10:00", end_time="12:00", setup_minutes=30, cleanup_minutes=15,
            capacity=25,
            expected_attendance=20,
            complexity=2,
            budget_limit=100,
        ),
        "Save draft",
    )
    click(member, "Edit Draft")
    assert member.input_value("[name=start_time]").startswith("10:00")
    assert member.input_value("[name=setup_minutes]") == "30"
    click(member, "Preview readiness")
    member.locator("dialog").get_by_text("Draft readiness").wait_for()
    click(member, "Close")
    click(member, "Check availability")
    member.locator("dialog").get_by_text("Later times within seven days").wait_for()
    click(member, "Close")
    form(member, dict(title="Campus concert"), "Save draft")
    member.locator("article h2", has_text="Campus concert").wait_for()
    click(member, "Submit Proposal")
    member.locator("article .badge").get_by_text("submitted").or_(
        member.locator("article .badge", has_text="submitted")
    ).first.wait_for()
    chair = login("chair")
    nav(chair,"Events")
    click(chair, "Review proposal")
    check_layout(chair)
    click(chair,"More actions")
    click(chair,"Cancel event")
    chair.locator("#result").get_by_text("Cancel",exact=True).click()
    click(chair,"Request Changes")
    form(chair,dict(note="Add agenda"),"Send Revision Request")
    chair.locator("article .badge",has_text="changes requested").wait_for()
    click(member,"Refresh")
    click(member,"Edit and Resubmit Proposal")
    form(member,dict(description="Updated agenda"),"Save and resubmit")
    member.locator("article .badge",has_text="submitted").wait_for()
    click(chair,"Refresh")
    click(chair, "Edit Proposal")
    form(chair, dict(title="Campus festival"), "Save changes")
    chair.locator("article h2", has_text="Campus festival").wait_for()
    click(chair,"More actions")
    click(chair, "Request priority approval")
    chair.locator("article .badge", has_text="recommended").wait_for()
    click(admin, "Refresh")
    nav(admin, "Events & Approvals")
    click(admin,"View Details")
    admin.locator(".event-panel").get_by_text(
        "PO11 · Project Management & Finance"
    ).wait_for()
    with admin.expect_download() as download:
        admin.locator(".member-file",has_text="Proposal-").get_by_text("Download").first.click()
    assert download.value.suggested_filename.endswith(".docx")
    click(admin,"Request Changes")
    admin.locator("dialog .revision-form button.alt").first.click()
    assert admin.input_value("[name=suggest_start_at]")[11:16] == "10:30"
    form(admin,dict(note="Revise agenda"),"Send Revision Request")
    admin.locator("article .badge",has_text="admin changes requested").wait_for()
    click(chair,"Refresh")
    chair.locator("article .badge",has_text="admin changes requested").wait_for()
    click(chair,"Edit Proposal")
    chair.get_by_role("button", name="Use suggested schedule").click()
    assert chair.input_value("[name=start_time]").startswith("10:30")
    form(chair,dict(description="Final agenda"),"Save changes")
    click(chair,"Approve & Forward to Institute Admin")
    chair.locator("article .badge",has_text="recommended").wait_for()
    click(admin,"Refresh")
    click(admin, "Approve & Publish")
    admin.locator("article .badge", has_text="published").wait_for()
    student = login("a")
    for dashboard in [member, chair, admin, student]:
        click(dashboard, "Refresh")
        nav(dashboard,"Events & Approvals" if dashboard == admin else "Events")
        dashboard.locator("#app .task",has_text="Campus festival").wait_for()
        dashboard.locator("#menu").get_by_text("Calendar", exact=True).click()
        dashboard.locator(
            "#calendar .dates button", has_text="Campus festival"
        ).wait_for()
        assert not dashboard.locator("#events,article,.proposal-form").count()
        dashboard.reload()
        dashboard.locator("#calendar").wait_for()
        dashboard.go_back()
        dashboard.locator("#events").wait_for()
        dashboard.go_forward()
        dashboard.locator("#calendar").wait_for()
        nav(dashboard,"Events & Approvals" if dashboard == admin else "Events")
        click(dashboard,"View Details" if dashboard==admin else "View event")
        dashboard.locator("article .badge", has_text="published").first.wait_for()
    for page in [member,chair,admin]:
        nav(page,"Documents")
        if page == admin:
            page.locator(".folder-tile",has_text="arts").click()
        check_layout(page)
        page.locator(".folder-tile",has_text="Campus festival").click()
        page.locator(".folder-tile",has_text="Proposals").click()
        check_layout(page)
        assert page.locator(".member-file").count()==5
        click(page,"Preview")
        page.locator("#result pre").wait_for()
        click(page,"Close")
    click(member,"← Back")
    member.locator(".folder-tile",has_text="Approval Documents").click()
    member.locator("input[type=file]").set_input_files(attachment)
    click(member,"Upload")
    member.locator(".member-file",has_text="Proposal Format.docx").wait_for()
    with member.expect_download() as uploaded:
        click(member,"Download")
    assert uploaded.value.path().read_bytes()==attachment["buffer"]
    check_layout(member)
    click(chair,"Refresh")
    click(chair,"← Back")
    chair.locator(".folder-tile",has_text="Approval Documents").click()
    chair.locator(".member-file",has_text="Proposal Format.docx").wait_for()
    other=login("other")
    nav(other,"Documents")
    assert not other.locator(".folder-tile").count()
    nav(other,"Calendar")
    other.locator(".dates button",has_text="Campus festival").click()
    assert not other.locator("#result button").count()
    click(other,"Close")
    nav(chair,"Tools")
    click(chair,"Workforce Predictor")
    form(chair,dict(event_type="concert",expected_attendance=20,complexity=2,duration=3,
                    venues=1,activities=2,responsibilities="logistics"),"Plan workforce")
    chair.locator(".tool-results",has_text="Volunteers").wait_for()
    nav(member,"Team")
    assert not member.locator("[name=available_from]").count()
    click(member,"Complete my profile")
    form(member,dict(full_name="Test User",designation="Secretary",contact="1234567890",department="Arts"),"Save profile")
    member.locator(".person h3",has_text="Test User").wait_for()
    click(chair,"Refresh")
    nav(chair,"Team")
    chair.locator(".person h3",has_text="Test User").wait_for()
    nav(member,"Tools")
    assert member.locator(".tool-grid button").count()==4
    click(member,"Workforce Predictor")
    check_layout(member)
    form(member,dict(event_type="concert",expected_attendance=22,complexity=2,duration=3,
                     venues=1,activities=2,responsibilities="logistics"),"Plan workforce")
    member.locator(".tool-results",has_text="Volunteers").wait_for()
    nav(member,"Tools")
    click(member,"Event Success Predictor")
    member.locator("[name=event]").select_option("1")
    check_layout(member)
    form(member,dict(duration=3,days=5,organizers=3),"Predict success")
    member.locator(".tool-results",has_text="Insufficient data").wait_for()
    nav(member,"Tools")
    click(member,"Venue Availability and Capacity Finder")
    form(member,dict(event_type="concert",expected_attendance=12,event_date=day),"Check venues")
    member.locator(".tool-results",has_text="booking conflict").wait_for()
    check_layout(member)
    nav(chair,"Events")
    click(chair,"View event")
    for tab in ["Proposal","Budget & Expenses","History","Documents","Feedback"]:
        chair.locator(".event-tabs").get_by_text(tab,exact=True).click()
        check_layout(chair)
    chair.locator(".event-tabs").get_by_text("Budget & Expenses").click()
    from PIL import Image
    image=BytesIO()
    Image.new("RGB",(20,20),"white").save(image,"PNG")
    chair.locator(".event-panel [name=file]").set_input_files(dict(name="test.png",mimeType="image/png",buffer=image.getvalue()))
    click(chair,"Upload receipt")
    form(chair,dict(vendor="Test vendor",amount=50,category="Printing"),"Submit expense")
    chair.get_by_text("Test vendor",exact=False).first.wait_for()
    click(admin,"Refresh")
    nav(admin,"Events & Approvals")
    click(admin,"View Details")
    admin.locator(".event-tabs").get_by_text("Budget & Expenses").click()
    click(admin,"Approve document")
    admin.get_by_text("Receipt · approved",exact=True).wait_for()
    click(admin,"Approve expense")
    admin.locator(".event-panel b",has_text="Test vendor").filter(has_text="approved").wait_for()
    click(student, "Register")
    student.locator("article .badge",has_text="confirmed").wait_for()
    peer=login("b")
    nav(peer,"Events")
    click(peer,"View event")
    click(peer,"Register")
    peer.locator("article .badge",has_text="confirmed").wait_for()
    click(student,"Teams")
    form(student,dict(name="Duet"),"Create team")
    click(student,"Invite a confirmed participant")
    form(student,dict(email="b@test.edu"),"Invite")
    student.get_by_text("b@test.edu",exact=False).filter(has_text="invited").first.wait_for(state="attached")
    click(peer,"Refresh")
    click(peer,"Teams")
    click(peer,"Join Duet")
    peer.get_by_text("Team · Duet",exact=True).wait_for()
    click(student,"Refresh")
    nav(student,"My Tickets")
    click(student, "Issue new QR ticket")
    code = student.locator("code").inner_text()
    click(chair, "Refresh")
    # Advance just the event transition clock to the approved day.
    with patch("backend.committee.time") as clock:
        clock.time.return_value=time.time()+86400*3
        click(chair, "Start check-in")
        chair.locator("article .badge",has_text="ongoing").wait_for()
    click(chair,"Registrations & Attendance")
    check_layout(chair)
    form(chair, dict(code=code), "Check in")
    chair.locator("#notice", has_text="checked_in").wait_for()
    click(chair,"Feedback")
    form(chair,dict(question="Draft question"),"Save feedback draft")
    chair.get_by_text("Draft saved",exact=False).wait_for()
    form(chair, dict(question="Rate the event"),"Publish form")
    chair.get_by_text("Published · open to verified attendees").wait_for()
    click(chair, "Complete event")
    chair.locator("article .badge",has_text="completed").wait_for()
    click(chair,"Reports & Analysis")
    click(chair,"Assess completed event")
    chair.locator("summary",has_text="Pending review").first.wait_for()
    click(admin,"Refresh")
    nav(admin,"Events & Approvals")
    click(admin,"View Details")
    click(admin,"Reports & Analysis")
    admin.locator("summary",has_text="Pending review").first.click()
    click(admin,"Approve audit")
    admin.locator("summary",has_text="approved").first.wait_for()
    click(chair, "Generate report")
    chair.get_by_text("attendance · 1", exact=True).wait_for()
    click(student, "Close")
    click(chair, "Close")
    click(chair, "Certificates")
    click(chair,"Preview certificate")
    chair.locator("#result a").wait_for()
    click(chair,"Close")
    chair.once("dialog",lambda d:d.accept())
    click(chair, "Release certificates")
    chair.get_by_text("certificates unlocked",exact=False).wait_for(state="attached")
    click(student,"Refresh")
    student.locator("article .badge",has_text="completed").first.wait_for()
    nav(student,"Certificates")
    click(student,"Rate the event")
    student.locator("[name=consent]").check()
    form(student,dict(rating=5,comment="Great event"),"Submit feedback")
    with student.expect_download() as certificate:
        click(student,"Download certificate (PDF)")
    assert certificate.value.suggested_filename.endswith(".pdf")
    click(member,"Refresh")
    member.locator("#app [name=expected_attendance]").wait_for()
    nav(member,"Tools")
    click(member,"Event Feedback Analyzer")
    member.locator("[name=event]").select_option("1")
    click(member,"Analyze feedback")
    member.locator(".tool-results",has_text="Average rating").wait_for()
    member.locator("[name=source]").select_option("CSV upload")
    member.locator("input[type=file]").set_input_files(dict(name="sample.csv",mimeType="text/csv",buffer=b"rating,comment\n2,late"))
    click(member,"Analyze feedback")
    member.locator(".tool-results",has_text="Allow extra time").wait_for()
    check_layout(member)
    for title in ["Committee Performance Indicators","Budget Monitoring and Analysis"]:
        nav(chair,"Tools")
        click(chair,title)
        chair.locator(".chart-row").first.wait_for()
        check_layout(chair)
    click(admin,"Refresh")
    admin.locator("#notice:empty").wait_for(state="attached")
    nav(member,"Team")
    click(member,"Committee handover archive")
    member.locator("summary",has_text="New handover").first.click()
    member.select_option("[name=source]",label="Campus festival")
    form(member,dict(summary="Annual music",risks="Rain",lessons="Use indoor seating"),"Save handover draft")
    member.locator("summary",has_text="Annual music").wait_for(state="attached")
    nav(chair,"Team")
    click(chair,"Committee handover archive")
    chair.locator("summary",has_text="Annual music").first.click()
    click(chair,"Publish handover")
    chair.locator("summary",has_text="published").filter(has_text="Annual music").wait_for(state="attached")
    nav(member,"Events")
    click(member,"New proposal")
    click(member,"Copy a published template")
    member.locator(".assessment button",has_text="Campus festival").first.click()
    assert member.input_value("[name=title]")=="Campus festival"
    assert member.input_value("[name=event_date]")==""
    nav(admin,"Analytics")
    click(admin,"Compare terms and trends")
    admin.get_by_text("Distinct attendees",exact=True).first.wait_for()
    check_layout(admin)
    click(admin,"Compare terms and trends")
    admin.locator(".donut").wait_for()
    check_layout(admin)
    admin.locator("[name=committee]").select_option("2")
    admin.get_by_text("No institute submissions match the selection.").wait_for()
    admin.locator("[name=committee]").select_option("1")
    admin.locator(".donut").wait_for()
    nav(admin,"Calendar")
    admin.locator("[name=view]").select_option("week")
    check_layout(admin)
    private_url = student.url
    click(student, "Sign out")
    student.wait_for_url(url + "/login?signedout=1")
    student.goto(private_url)
    assert student.url.split("#")[0] == url + "/login?expired=1", student.url
    student.get_by_role("link", name="Activate an invitation").click()
    student.wait_for_url(url + "/activate")
    check_layout(student)
    nav(admin,"Committees")
    click(admin,"Accounts · Invite student")
    form(admin,dict(email="invitee@test.edu"),"Create invitation")
    activation=admin.locator("dialog code").inner_text()
    click(admin,"Close")
    form(student,dict(email="invitee@test.edu",code=activation,password=password),"Activate account")
    student.wait_for_url(url+"/login?activated=1")
    for page in (member,chair,admin,login("b")):
        for label in page.locator("#menu a").all_inner_texts():
            nav(page,label)
            page.locator("#app h1").wait_for()
            assert not page.locator("#notice").inner_text()
            check_layout(page)
    admin.reload()
    admin.locator("#profile").get_by_text("admin@test.edu").wait_for()
    assert not errors,errors
    print("Browser workflow passed")


def main(workflow=check):
    with tempfile.TemporaryDirectory() as folder:
        os.environ["EVENTIFY_DB_URL"] = "sqlite:///" + str(Path(folder) / "browser.db")
        from backend.main import app
        from backend.database import migrate, engine
        from tests.test_workflow import accounts

        migrate()
        password = accounts(engine)
        server = uvicorn.Server(uvicorn.Config(app, port=0, log_level="warning"))
        thread = Thread(target=server.run, daemon=True)
        thread.start()
        try:
            while not server.started and thread.is_alive():
                time.sleep(0.05)
            port = server.servers[0].sockets[0].getsockname()[1]
            with sync_playwright() as p:
                browser = p.chromium.launch(**({"executable_path":os.environ["EVENTIFY_CHROME"]} if os.getenv("EVENTIFY_CHROME") else {"channel":"chrome"}), headless=True)
                workflow(browser, f"http://127.0.0.1:{port}", password)
                browser.close()
        finally:
            server.should_exit = True
            thread.join()
            engine.dispose()


if __name__ == "__main__":
    main()
