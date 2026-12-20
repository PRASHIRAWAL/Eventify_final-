"""Exercise the institute review queue using separate synthetic committees."""
from datetime import date, timedelta

import httpx

from tests.browser import main


def check(browser, url, password):
    with httpx.Client(base_url=url, trust_env=False) as client:
        tokens = {}

        def post(who, path, **data):
            if who not in tokens:
                tokens[who] = client.post("/login", json=dict(email=who+"@test.edu", password=password)).raise_for_status().json()["token"]
            headers = {"Authorization": "Bearer " + tokens[who]}
            return client.post(path, headers=headers, json=data).raise_for_status().json()

        for name in ("Hall", "Studio"):
            post("admin", "/venues", name=name, capacity=70, accessible=True, facilities="WiFi", location="Campus")
        day = date.today() + timedelta(days=8)
        for name, who in [("Music", "chair"), ("Sport", "other")]:
            event = post(who, "/events", title=name, description="Review test", outcomes=["PO1"],
                         event_type="Activity", event_date=str(day), venue_id=1, capacity=50,
                         expected_attendance=45, complexity=1, budget_limit=800, accessible=True)
            for version, state in enumerate(["submitted","recommended"], 1):
                post(who, f"/events/{event['id']}/state", state=state, version=version)

        page = browser.new_page(viewport={"width":1280,"height":900})
        page.set_default_timeout(9000)
        errors = []
        page.on("pageerror", lambda err: errors.append(str(err)))
        page.goto(url+"/login")
        page.fill("[name=email]", "admin@test.edu")
        page.fill("[name=password]", password)
        page.click("button[type=submit]")

        def click(name):
            page.get_by_text(name, exact=True).first.click()

        def nav(name):
            page.locator("#menu").get_by_text(name,exact=True).click()

        nav("Venues")
        click("Venue Capacity Finder")
        page.fill("[name=event_date]",str(day))
        page.fill("[name=event_type]","Activity")
        page.fill("[name=expected_attendance]","50")
        click("Check venues")
        page.locator(".tool-results",has_text="Studio").wait_for()
        nav("Events & Approvals")
        page.select_option("[name=status]", "conflicts")
        assert page.locator("#events .task").count()==2
        click("Compare requests")
        assert page.locator(".compare-grid section").count()==2
        assert "Studio" in page.locator(".compare-grid").inner_text()
        click("Review proposal")
        page.once("dialog", lambda dialog: dialog.accept())
        click("Approve & Publish")
        page.locator("article .badge", has_text="published").wait_for()
        nav("Events & Approvals")
        page.select_option("[name=status]", "conflicts")
        assert page.locator("#events .task").count()==1
        click("View Details")
        assert page.get_by_text("Approve & Publish",exact=True).is_disabled()
        page.set_viewport_size({"width":375,"height":900})
        click("Compare requests")
        page.locator(".compare-grid").get_by_text("Confirmed reservation",exact=True).wait_for()
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
        click("Close")
        click("Request Changes")
        page.fill("[name=note]", "Consider another venue or day")
        page.fill("[name=suggested_date]",str(day+timedelta(days=1)))
        page.select_option("[name=suggested_venue]","2")
        click("Send Revision Request")
        page.locator("article .badge",has_text="admin changes requested").wait_for()
        assert "Studio" in page.locator(".event-panel").inner_text()
        nav("Budget")
        assert "800" in page.locator("section").first.inner_text()
        nav("Venues")
        page.locator(".directory-card",has_text="Hall").get_by_text("View Venue").click()
        start = str(day+timedelta(days=3))
        page.fill("[name=start_at]", start+"T09:00")
        page.fill("[name=end_at]", start+"T10:30")
        page.fill("[name=reason]", "Equipment service")
        click("Block venue")
        page.get_by_text("Equipment service", exact=False).first.wait_for()
        page.select_option("[name=view]", "week")
        page.locator(".time-grid").wait_for()
        page.select_option("[name=view]", "day")
        assert page.locator(".time-grid tr").count() == 25
        click("Release block")
        page.get_by_text("Release block", exact=True).wait_for(state="detached")
        click("Edit Venue")
        page.fill("dialog [name=facilities]", "WiFi, speakers")
        click("Save venue")
        page.get_by_text("WiFi, speakers", exact=True).wait_for()
        page.once("dialog",lambda dialog:dialog.accept())
        click("Deactivate")
        click("Activate")
        page.get_by_text("Operational",exact=True).wait_for()
        nav("Committees")
        page.locator(".directory-card",has_text="arts").get_by_text("View Committee").click()
        page.locator(".event-tabs").get_by_text("Members").click()
        click("Update designation")
        page.fill("dialog [name=designation]", "Treasurer")
        click("Save designation")
        page.get_by_text("Treasurer",exact=True).wait_for()
        assert not errors, errors
        print("Institute browser workflow passed")


if __name__ == "__main__":
    main(check)
