"""Venue constraints and deterministic, half-open interval search."""
DAY = 86400
TIMES = ("setup_start_at", "start_at", "end_at", "teardown_end_at")


def tags(value):
    return {v.strip().lower() for v in value.split(",") if v.strip()}


ISSUE_CODES = {
    "Venue inactive or unavailable": "unavailable",
    "Insufficient capacity": "capacity",
    "Accessibility requirement unmet": "accessibility",
    "Event type restricted": "category",
    "Facilities unconfirmed": "facilities",
    "Reservation overlaps setup or event time": "reserved",
    "Venue unavailable during maintenance": "maintenance",
}


def requirements(room, request):
    issues = []
    if not room.active:
        issues.append("Venue inactive or unavailable")
    if room.capacity < request.capacity:
        issues.append("Insufficient capacity")
    if request.accessible and not room.accessible:
        issues.append("Accessibility requirement unmet")
    if tags(room.allowed_types) and request.event_type.lower() not in tags(room.allowed_types):
        issues.append("Event type restricted")
    missing = set(request.required_facilities) - tags(room.facilities)
    if missing:
        issues.append("Facilities unconfirmed: " + ", ".join(sorted(missing)))
    return issues


def overlaps(row, start, end):
    return row.start_at < end and start < row.end_at


def allocate(request, rooms, occupied, blocks, now, limit, search, hours=(0, 24)):
    issues = ["Venue inactive or unavailable"]
    alternatives, slots = [], []
    start, end = request.setup_start_at, request.teardown_end_at
    for room in rooms:
        problems = requirements(room, request)
        reservations = occupied.get(room.id, [])
        maintenance = blocks.get(room.id, [])
        suitable = not problems
        if any(overlaps(r, start, end) for r in reservations):
            problems.append("Reservation overlaps setup or event time")
        if any(overlaps(r, start, end) for r in maintenance):
            problems.append("Venue unavailable during maintenance")
        spare = room.capacity - request.capacity
        choice = dict(id=room.id, name=room.name, spare=spare,
                      reason=f"Free through teardown, meets requirements, {spare} spare seats")
        if room.id == request.venue_id:
            issues = problems
        elif not problems:
            alternatives.append(dict(choice, **{k: getattr(request, k) for k in TIMES}))
        if not search or not suitable or getattr(request, "event_date", None):
            continue
        found = 0
        for shift in range(1800, 7 * DAY + 1, 1800):
            left, right = start + shift, end + shift
            if left < now or right > now + 730 * DAY:
                continue
            local = (left + 19800) % DAY
            if hours != (0, 24) and (local < hours[0]*3600 or local+right-left > hours[1]*3600):
                continue
            if any(overlaps(r, left, right) for r in reservations + maintenance):
                continue
            slots.append(dict(choice, shift=shift, **{k: getattr(request, k)+shift for k in TIMES}))
            found += 1
            if found >= 3:
                break
    alternatives.sort(key=lambda v: (v["spare"], v["id"]))
    slots.sort(key=lambda v: (v["id"] != request.venue_id, v["spare"], v["shift"], v["id"]))
    conflicts = [dict(code=ISSUE_CODES[reason.split(":")[0]], reason=reason) for reason in issues]
    return dict(issues=issues, conflicts=conflicts, alternatives=alternatives[:limit], slots=slots[:6],
                requested={k: getattr(request, k) for k in (*TIMES, "venue_id")},
                next_step="Choose another venue or interval" if issues else "Available until another booking is confirmed")
