# Nouri v1 - starting point

from datetime import datetime, date

# Allowed storage types (for validation)
ALLOWED_STORAGE_TYPES = ("hot", "cold", "frozen", "shelf-stable")

# A "donation" from a business
donations = []

# A "request" from a shelter or charity
requests = []

# A list of completed (or confirmed) transactions
transactions = []
next_transaction_id = 1  # simple incremental ID for each transaction
next_donation_id = 1
next_request_id = 1


def parse_time(time_str):
    """Parse a 'HH:MM' time string into a time object, or return None if invalid."""
    if not time_str:
        return None
    try:
        return datetime.strptime(time_str.strip(), "%H:%M").time()
    except (ValueError, AttributeError):
        return None


def format_time_for_display(time_str):
    """
    Conver a 'HH:MM' string to a human-readable 'H:MM AM/PM' format.
    Returns 'unknown' if the input is empty or invalid.
    """
    if not time_str:
        return "unknown"

    t = parse_time(time_str)
    if t is None:
        return time_str

    return t.strftime("%I:%M %p").lstrip("0")


def minutes_until_expiry(now_t, avail_t):
    """Return minutes from now_t to avail_t (same day), or None if either is missing."""
    if now_t is None or avail_t is None:
        return None

    today = date.today()
    now_dt = datetime.combine(today, now_t)
    avail_dt = datetime.combine(today, avail_t)
    delta = avail_dt - now_dt
    return int(delta.total_seconds() // 60)


def find_donation_by_id(donations, donation_id):
    for d in donations:
        if d.get("id") == donation_id:
            return d
    return None


def find_request_by_id(requests, request_id):
    for r in requests:
        if r.get("id") == request_id:
            return r
    return None


def match_donations_to_requests(donations, requests, current_time_str=None):
    """
    Match available donations to open requests.

    For each request:
      - Repeatedly build a list of safe, same-city candidate donations
        (even if they only partially cover the need).
      - Let the operator choose a donor from the candidate list.
      - Support full and partial matches from multiple donors until:
          * the request is fully satisfied,
          * no donors remain, or
          * the operator stops matching that request.
      - Update donation["servings"] and request["needed_servings"].
      - Set request["status"] to "completed" or "partial".
      - Append a summary record to `matches` and detailed rows to `transactions`.
    """
    global next_transaction_id
    matches = []

    # Decide "now" for this matching run
    if current_time_str:
        now_t = parse_time(current_time_str)
    else:
        now_t = datetime.now().time()

    for req in requests:
        # Skip requests that are already done or canceled
        if req.get("status") in ("completed", "canceled"):
            continue

        made_progress = False

        # If for some reason needed_servings is 0 or less, skip as well
        if req.get("needed_servings", 0) <= 0:
            req["status"] = "completed"
            continue

        # Keep matching this request against donors until it is satisfied
        # or we run out of donors or the operator stops.
        while True:
            remaining_need = req["needed_servings"]

            if remaining_need <= 0:
                req["status"] = "completed"
                break

            candidates = []

            for don in donations:
                # City check (case-insensitive)
                same_city = (
                        don["city"].strip().lower() == req["city"].strip().lower()
                )

                # Inventory check
                reserved = don.get("reserved_servings", 0)
                donor_available = don["servings"] - reserved

                has_food_left = donor_available > 0
                can_fully_cover = donor_available >= remaining_need

                # Food category check
                don_category = don["food_category"].strip().lower()
                pref_category = req["preferred_food_category"]
                if pref_category is not None:
                    pref_category = pref_category.strip().lower()
                food_matches = (
                        pref_category is None or don_category == pref_category
                )

                # Allergen safety
                donation_allergens = don.get("allergens", []) or []
                avoid_allergens = req.get("avoid_allergens", []) or []

                donation_allergens = [
                    str(a).strip().lower() for a in donation_allergens
                ]
                avoid_allergens = [
                    str(a).strip().lower() for a in avoid_allergens
                ]

                allergen_conflict = bool(
                    set(donation_allergens) & set(avoid_allergens)
                )

                # Time-based safety
                expires_soon = False
                minutes_left = None
                expired = False

                avail_t = parse_time(don.get("available_until"))

                if now_t is not None and avail_t is not None:
                    minutes_left = minutes_until_expiry(now_t, avail_t)
                    if minutes_left is not None:
                        if minutes_left <= 0:
                            expired = True
                        elif minutes_left <= 60:
                            expires_soon = True

                # Only keep donors that pass all checks
                if (
                        same_city
                        and food_matches
                        and has_food_left
                        and not allergen_conflict
                        and not expired
                ):
                    candidates.append(
                        (don, expires_soon, minutes_left, can_fully_cover)
                    )

            # Step 2: if no valid donors for this request, stop working on it
            if not candidates:
                if made_progress:
                    print(
                        f"\nNo more valid donors found for request: "
                        f"{req['shelter_name']} in {req['city']}.\n"
                        f"Remaining need: {req['needed_servings']} servings.\n"
                    )
                break  # move on to the next request

            # Step 3: show a menu of candidate donors
            print(
                f"\nPossible donors for request '{req['shelter_name']}' "
                f"(still needs {req['needed_servings']} servings) in {req['city']}:"
            )
            for idx, (
                    don,
                    expires_soon,
                    minutes_left,
                    can_fully_cover,
            ) in enumerate(candidates, start=1):
                raw_available = don.get("available_until", "unknown")
                available_display = format_time_for_display(raw_available)

                donor_servings = don["servings"]
                needed = req["needed_servings"]

                if can_fully_cover:
                    coverage_note = (
                        f"FULL: can cover entire remaining need "
                        f"({donor_servings}/{needed} servings)"
                    )
                else:
                    coverage_note = (
                        f"PARTIAL: can provide {donor_servings} of {needed} servings"
                    )

                line = (
                    f"  [{idx}] {don['business_name']} "
                    f"({don['food_category']} - {don['food_description']}, "
                    f"servings available: {donor_servings}, "
                    f"storage: {don.get('storage_type', 'unknown')}, "
                    f"available_until: {available_display}, "
                    f"{coverage_note})"
                )
                print(line)

                if expires_soon and minutes_left is not None:
                    print(
                        f"      [WARNING] Expires in about {minutes_left} minutes "
                        f"({don.get('available_until', 'unknown')})."
                    )

            # Step 4: ask the user to choose a donor or stop matching this request
            choice_raw = input(
                "Choose a donor number for this request "
                "(or 0 to stop matching this request): "
            ).strip()

            try:
                choice = int(choice_raw)
            except ValueError:
                print("Invalid input. Try again for this request.\n")
                continue  # stay on the same request, rebuild menu next loop

            if choice == 0:
                print(
                    f"Stopped matching for this request. "
                    f"Remaining need: {req['needed_servings']} servings.\n"
                )
                break  # move on to the next request

            if not (1 <= choice <= len(candidates)):
                print("Choice out of range. Try again for this request.\n")
                continue  # stay on same request, rebuild menu next loop

            (
                chosen_don,
                chosen_expires_soon,
                chosen_minutes_left,
                chosen_can_fully_cover,
            ) = candidates[choice - 1]

            donor_servings = chosen_don["servings"]
            needed_servings = req["needed_servings"]
            made_progress = True

            # Decide how many servings will actually be allocated
            if donor_servings >= needed_servings:
                # Full match for the remaining need
                allocated = needed_servings
            else:
                # Only partial match is possible
                print(
                    f"\nSelected donor '{chosen_don['business_name']}' "
                    f"only has {donor_servings} servings available, "
                    f"but the request still needs {needed_servings}."
                )
                confirm_partial = input(
                    "Accept this partial match? (y/n): "
                ).strip().lower()

                if confirm_partial not in ("y", "yes"):
                    print(
                        "Partial match declined. "
                        "Request remains unchanged for this donor.\n"
                    )
                    continue  # stay on the same request; maybe choose another donor

                allocated = donor_servings

            # If for some reason allocated is 0 or less, do nothing
            if allocated <= 0:
                print("No servings allocated; try a different donor.\n")
                continue  # stay on the same request

            # Step 5: apply the chosen match (deduct + status + transaction)

            # 1) Update donor and request quantities
            chosen_don["reserved_servings"] = (
                    chosen_don.get("reserved_servings", 0) + allocated
            )

            req["needed_servings"] -= allocated

            # 2) Update request status
            if req["needed_servings"] <= 0:
                req["needed_servings"] = 0
                req["status"] = "matched"
                print(
                    f"\nRequest for '{req['shelter_name']}' "
                    f"is fully reserved. "
                    f'(awaiting confirmation). \n'
                )
            else:
                # Some need remains; the request is still open but partially filled
                req["status"] = "partial"
                print(
                    f"\nReserved {allocated} servings for '{req['shelter_name']}'. "
                    f"Remaining need: {req['needed_servings']} servings. \n"
                )

            # 3) Record this match in the 'matches' list used for the summary printout
            matches.append(
                {
                    "shelter_name": req["shelter_name"],
                    "business_name": chosen_don["business_name"],
                    "city": req["city"],
                    "food_category": chosen_don["food_category"],
                    "food_description": chosen_don["food_description"],
                    "storage_type": chosen_don.get("storage_type", "unknown"),
                    "available_until": chosen_don.get("available_until", "unknown"),
                    "servings_provided": allocated,
                    "expires_soon": chosen_expires_soon,
                    "minutes_left": chosen_minutes_left,
                }
            )

            # 4) Create a transaction log entry for this portion of the request
            matched_at = datetime.now().isoformat(timespec="minutes")
            transactions.append(
                {
                    "id": next_transaction_id,
                    "shelter_name": req["shelter_name"],
                    "business_name": chosen_don["business_name"],
                    "city": req["city"],
                    "servings": allocated,
                    "food_category": chosen_don["food_category"],
                    "food_description": chosen_don["food_description"],
                    "created_at": req.get("created_at"),
                    "matched_at": matched_at,
                    "status": "matched",
                }
            )
            next_transaction_id += 1

            # If the request is completed, break out of the while-loop for this request
            if req["status"] == "completed":
                break

    return matches


def print_matches(matches):
    print("Matches found by Nouri v1:\n")
    if not matches:
        print("No matches were found.")
        return

    # Group matches by city
    matches_by_city = {}
    for m in matches:
        city = m["city"]
        if city not in matches_by_city:
            matches_by_city[city] = []
        matches_by_city[city].append(m)

    # Print grouped by city
    for city, city_matches in matches_by_city.items():
        print(f"City: {city}")
        for m in city_matches:
            raw_available = m.get("available_until", "unknown")
            available_display = format_time_for_display(raw_available)

            line = (
                f' {m["business_name"]} '
                f'({m["food_category"]} - {m["food_description"]}, '
                f'storage: {m.get("storage_type", "unknown")}, '
                f'available_until: {available_display})'
                f' -> {m["shelter_name"]} '
                f'({m["servings_provided"]} servings)'
            )
            print(line)

            # Optional safety warning
            if m.get("expires_soon") and m.get("minutes_left") is not None:
                print(
                    f'  [WARNING] This donation expires soon: '
                    f'about {m["minutes_left"]} minutes until {available_display}.'
                )
        print()  # Blank line after each city


def print_remaining_donations(donations):
    print("\nRemaining donations:\n")

    for d in donations:
        reserved = d.get("reserved_servings", 0)

        available_now = d["servings"] - reserved
        if available_now < 0:
            available_now = 0

        if d["servings"] <= 0 and reserved <= 0:
            continue

        allergens = d.get("allergens", [])
        if allergens:
            allergens_display = ", ".join(allergens)
        else:
            allergens_display = "none"

        storage_type = d.get("storage_type", "unknown")
        raw_available = d.get("available_until", "unknown")
        available_display = format_time_for_display(raw_available)

        print(
            f'{d["business_name"]}: {d["servings"]} total servings '
            f'({available_now} available, {reserved} reserved) '
            f'of {d["food_category"]} '
            f'({d["food_description"]} | storage: {storage_type}, '
            f'available_until: {available_display}, allergens: {allergens_display})'

        )


def add_donation_interactive(donations):
    global next_donation_id
    print("\nAdd a new donation")
    print("(You can type 'back' to go to the previous step, or 'cancel' to stop.)\n")

    temp = {
        "business_name": None,
        "food_category": None,
        "food_description": None,
        "servings": None,
        "city": None,
        "storage_type": None,
        "available_until": None,
        "allergens": None,
    }

    step = 0
    while step < 8:
        # STEP 0: business_name
        if step == 0:
            val = input("Business name: ").strip()
            lower = val.lower()
            if lower == "cancel":
                print("Donation entry canceled.\n")
                return
            if lower == "back":
                print("Already at the first step; cannot go back further.")
                continue
            if not val:
                print("Business name cannot be empty.")
                continue
            temp["business_name"] = val.title()
            step += 1

        # STEP 1: food_category
        elif step == 1:
            val = input("Food category: ").strip()
            lower = val.lower()
            if lower == "cancel":
                print("Donation entry canceled.\n")
                return
            if lower == "back":
                step -= 1
                continue
            if not val:
                print("Food category cannot be empty.")
                continue
            temp["food_category"] = val.lower()
            step += 1

        # STEP 2: food_description
        elif step == 2:
            val = input("Food description (e.g. sourdough bread loaf): ").strip()
            lower = val.lower()
            if lower == "cancel":
                print("Donation entry canceled.\n")
                return
            if lower == "back":
                step -= 1
                continue
            if not val:
                print("Food description cannot be empty.")
                continue
            temp["food_description"] = val.title()
            step += 1

        # STEP 3: servings
        elif step == 3:
            val = input("Number of servings: ").strip()
            lower = val.lower()
            if lower == "cancel":
                print("Donation entry canceled.\n")
                return
            if lower == "back":
                step -= 1
                continue
            try:
                servings = int(val)
                if servings <= 0:
                    print("Servings must be a positive number.")
                    continue
            except ValueError:
                print("Invalid number for servings. Please enter a whole number.")
                continue
            temp["servings"] = servings
            step += 1

        # STEP 4: city
        elif step == 4:
            val = input("City: ").strip()
            lower = val.lower()
            if lower == "cancel":
                print("Donation entry canceled.\n")
                return
            if lower == "back":
                step -= 1
                continue
            if not val:
                print("City cannot be empty.")
                continue
            temp["city"] = val.title()
            step += 1

        # STEP 5: storage_type
        elif step == 5:
            val = input("Storage type (hot/cold/frozen/shelf-stable): ").strip()
            lower = val.lower()
            if lower == "cancel":
                print("Donation entry canceled.\n")
                return
            if lower == "back":
                step -= 1
                continue
            if not val:
                print("Storage type cannot be empty.")
                continue

            # Normalize a couple of common variations
            if lower in ("shelf stable", "shelfstable"):
                lower = "shelf-stable"

            if lower not in ALLOWED_STORAGE_TYPES:
                print(
                    "Invalid storage type. Please choose one of: "
                    + ", ".join(ALLOWED_STORAGE_TYPES)
                )
                continue

            temp["storage_type"] = lower
            step += 1

        # STEP 6: available_until
        elif step == 6:
            val = input("Available until (pickup/use-by time, e.g. 19:00): ").strip()
            lower = val.lower()
            if lower == "cancel":
                print("Donation entry canceled.\n")
                return
            if lower == "back":
                step -= 1
                continue
            # We'll allow blank and weird input; parse_time will handle validation later.
            temp["available_until"] = val
            step += 1

        # STEP 7: allergens
        elif step == 7:
            val = input(
                "Allergens (comma-separated, e.g. nuts, dairy) or leave blank if none: "
            ).strip()
            lower = val.lower()
            if lower == "cancel":
                print("Donation entry canceled.\n")
                return
            if lower == "back":
                step -= 1
                continue

            if val == "":
                allergens = []
            else:
                raw_items = val.split(",")
                allergens = [
                    item.strip().lower()
                    for item in raw_items
                    if item.strip() != ""
                ]
            temp["allergens"] = allergens
            step += 1

    # Once we exit the loop, we have a complete donation
    donation = {
        "id": next_donation_id,
        "business_name": temp["business_name"],
        "food_category": temp["food_category"],
        "food_description": temp["food_description"],
        "servings": temp["servings"],
        "reserved_servings": 0,
        "city": temp["city"],
        "storage_type": temp["storage_type"],
        "available_until": temp["available_until"],
        "allergens": temp["allergens"],
    }

    next_donation_id += 1

    donations.append(donation)
    print("Donation added.\n")


def add_request_interactive(requests):
    global next_request_id
    print("\nAdd a new request")
    print("(You can type 'back' to go to the previous step, or 'cancel' to stop.)\n")

    temp = {
        "shelter_name": None,
        "needed_servings": None,
        "city": None,
        "preferred_food_category": None,
        "avoid_allergens": None,
    }

    step = 0
    while step < 5:
        # STEP 0: shelter_name
        if step == 0:
            val = input("Shelter name: ").strip()
            lower = val.lower()
            if lower == "cancel":
                print("Request entry canceled.\n")
                return
            if lower == "back":
                print("Already at the first step; cannot go back further.")
                continue
            if not val:
                print("Shelter name cannot be empty.")
                continue
            temp["shelter_name"] = val.title()
            step += 1

        # STEP 1: needed_servings
        elif step == 1:
            val = input("Needed servings: ").strip()
            lower = val.lower()
            if lower == "cancel":
                print("Request entry canceled.\n")
                return
            if lower == "back":
                step -= 1
                continue
            try:
                needed = int(val)
                if needed <= 0:
                    print("Needed servings must be a positive number.")
                    continue
            except ValueError:
                print("Invalid number for needed servings. Please enter a whole number.")
                continue
            temp["needed_servings"] = needed
            step += 1

        # STEP 2: city
        elif step == 2:
            val = input("City: ").strip()
            lower = val.lower()
            if lower == "cancel":
                print("Request entry canceled.\n")
                return
            if lower == "back":
                step -= 1
                continue
            if not val:
                print("City cannot be empty.")
                continue
            temp["city"] = val.title()
            step += 1

        # STEP 3: preferred_food_category
        elif step == 3:
            val = input(
                "Preferred food category (or leave blank for any): "
            ).strip()
            lower = val.lower()
            if lower == "cancel":
                print("Request entry canceled.\n")
                return
            if lower == "back":
                step -= 1
                continue

            if val == "":
                temp["preferred_food_category"] = None
            else:
                temp["preferred_food_category"] = val.lower()
            step += 1

        # STEP 4: avoid_allergens
        elif step == 4:
            val = input(
                "Allergens to avoid (comma-separated, e.g. nuts, dairy) or leave blank if none: "
            ).strip()
            lower = val.lower()
            if lower == "cancel":
                print("Request entry canceled.\n")
                return
            if lower == "back":
                step -= 1
                continue

            if val == "":
                avoid_allergens = []
            else:
                raw_items = val.split(",")
                avoid_allergens = [
                    item.strip().lower()
                    for item in raw_items
                    if item.strip() != ""
                ]
            temp["avoid_allergens"] = avoid_allergens
            step += 1

    # Once we exit the loop, we have a complete request
    request = {
        "id": next_request_id,
        "shelter_name": temp["shelter_name"],
        "needed_servings": temp["needed_servings"],
        "city": temp["city"],
        "preferred_food_category": temp["preferred_food_category"],
        "avoid_allergens": temp["avoid_allergens"],
        "status": "pending",
        "created_at": datetime.now().isoformat(timespec="minutes"),
    }

    next_request_id += 1

    requests.append(request)
    print("Request added.\n")


def remove_zero_servings(donations):
    """Remove donations that have zero or negative servings from the list."""
    donations[:] = [
        d for d in donations
        if d.get("servings", 0) > 0 or d.get("reserved_servings", 0) > 0
    ]


def print_transaction_history(transactions):
    print("\nTransaction history:\n")
    if not transactions:
        print("No transactions yet.")
        return

    print("View history by:")
    print("1. All transactions")
    print("2. By business")
    print("3. By shelter")
    print("4. By date (YYYY-MM-DD)")  # keep this as YYYY-MM-DD for filtering
    mode = input("Choose an option (1-4): ").strip()

    filtered = transactions
    label = "All transactions"

    if mode == "2":
        name = input("Enter business name (exact or partial): ").strip().lower()
        filtered = [
            tx for tx in transactions
            if name in tx["business_name"].lower()
        ]
        label = f'Transactions for business containing "{name}"'
    elif mode == "3":
        name = input("Enter shelter name (exact or partial): ").strip().lower()
        filtered = [
            tx for tx in transactions
            if name in tx["shelter_name"].lower()
        ]
        label = f'Transactions for shelter containing "{name}"'
    elif mode == "4":
        date_str = input("Enter date (YYYY-MM-DD): ").strip()
        filtered = [
            tx for tx in transactions
            if (tx.get("completed_at") or "").startswith(date_str)
        ]
        label = f'Transactions on {date_str}'
    else:
        label = "All transactions"

    print(f"\n{label}:\n")
    if not filtered:
        print("No matching transactions.")
        return

    for tx in filtered:
        status = tx.get("status", "unknown")

        # Pick the right timestamp field based on status
        if status == "completed":
            raw_time = tx.get("completed_at", "")
            label_time = "completed"
        elif status == "matched":
            raw_time = tx.get("matched_at", "")
            label_time = "matched"
        elif status == "in_transit":
            raw_time = tx.get("in_transit_at", "")
            label_time = "in transit"
        else:
            raw_time = tx.get("matched_at", "") or tx.get("completed_at", "") or ""
            label_time = status

        display_time = raw_time

        # Try to parse ISO timestamp and reformat to MM-DD-YYYY HH:MM AM/PM
        try:
            if raw_time:
                dt = datetime.fromisoformat(raw_time)
                display_time = dt.strftime("%m-%d-%Y %I:%M %p")
        except ValueError:
            pass

        print(
            f'#{tx["id"]}: {tx["business_name"]} -> {tx["shelter_name"]} '
            f'({tx["servings"]} servings of {tx["food_category"]} in {tx["city"]}) '
            f'status: {status} | {label_time} at {display_time}'
        )


def manage_confirmations(donations, requests, transactions):
    print("\n=== Manage Confirmations ===")

    pending = [tx for tx in transactions if tx.get("status") == "matched"]
    if not pending:
        print("No matched transactions waiting for confirmation.")
        return

    for tx in pending:
        print(
            f'#{tx["id"]}: {tx["business_name"]} -> {tx["shelter_name"]} '
            f'({tx["servings"]} servings) status={tx["status"]}'
        )

    raw = input("Enter transaction ID to confirm delivery (or 0 to exit): ").strip()
    try:
        tx_id = int(raw)
    except ValueError:
        print("Invalid Input")
        return

    if tx_id == 0:
        return

    tx = next((t for t in transactions if t.get("id") == tx_id), None)
    if not tx:
        print("Transaction not found.")
        return

    if tx.get("status") != "matched":
        print("That transaction is not in 'matched' status.")
        return

    # Find donation by business+city as fall back since we are not storing donation_id yet
    don = None
    for d in donations:
        if d.get("business_name") == tx.get("business_name") and d.get("city") == tx.get("city"):
            don = d
            break

    if not don:
        print("Could not find the donation record to finalize this transaction.")
        return

    # Finalize: reserved -> deducted
    reserved = don.get("reserved_servings", 0)
    don["reserved_servings"] = max(0, reserved - tx["servings"])
    don["servings"] = max(0, don.get("servings", 0) - tx["servings"])

    tx["status"] = "completed"
    tx["completed_at"] = datetime.now().isoformat(timespec="minutes")

    # Find the donation involved
    don = find_donation_by_id(donations, tx.get("donation_id"))
    if don is None:
        print("Could not find donation for this transaction. No inventory updated.")
    else:
        allocated = tx.get("servings", 0)

        don["reserved_servings"] = max(0, don.get("reserved_servings", 0) - allocated)
        don["servings"] = max(0, don.get("servings", 0) - allocated)

    print("Transaction confirmed and completed.")


if __name__ == "__main__":
    while True:
        print("\n=== Nouri v1 Menu ===")
        print("1. Add a donation")
        print("2. Add a request")
        print("3. Run matching")
        print("4. Show current donations")
        print("5. Show current requests")
        print("6. View transaction history")
        print("7. Manage Confirmations")
        print("8. Quit")

        choice = input("Choose an option (1-8): ")

        if choice == "1":
            add_donation_interactive(donations)
        elif choice == "2":
            add_request_interactive(requests)
        elif choice == "3":
            city_filter = input(
                "Enter city to match (leave blank for all cities): "
            ).strip()

            if city_filter:
                city_lower = city_filter.lower()

                # Filter donations and requests to this city only (case-insensitive)
                city_donations = [
                    d for d in donations
                    if d["city"].strip().lower() == city_lower
                ]
                city_requests = [
                    r for r in requests
                    if r["city"].strip().lower() == city_lower
                ]

                if not city_donations and not city_requests:
                    print(f"\nNo donations or requests found for city: {city_filter}")
                    continue
            else:
                # No filter: use everything
                city_donations = donations
                city_requests = requests

            # Use automatic current time for safety checks
            matches = match_donations_to_requests(
                city_donations,
                city_requests,
                current_time_str=None,  # auto-uses datetime.now().time()
            )
            print_matches(matches)

            # Remove donors that have no servings left
            remove_zero_servings(donations)

            print_remaining_donations(donations)

        elif choice == "4":
            print_remaining_donations(donations)

        elif choice == "5":
            print("\nCurrent requests:\n")

            # Group requests by city
            requests_by_city = {}
            for r in requests:
                city = r["city"]
                if city not in requests_by_city:
                    requests_by_city[city] = []
                requests_by_city[city].append(r)

            # Print grouped by city
            for city, city_requests in requests_by_city.items():
                open_requests = [
                    r for r in city_requests
                    if r.get("status") != "completed"
                ]

                print(f"City: {city}")
                if not open_requests:
                    print("  (No open requests in this city)")
                    print()
                    continue

                for r in open_requests:
                    if r["preferred_food_category"] is None:
                        food_pref_display = "any food category"
                    else:
                        food_pref_display = r["preferred_food_category"]

                    avoid_allergens = r.get("avoid_allergens", [])
                    if avoid_allergens:
                        avoid_display = ", ".join(avoid_allergens)
                    else:
                        avoid_display = "none"

                    status = r.get("status", "pending")

                    print(
                        f'  {r["shelter_name"]}: needs {r["needed_servings"]} servings '
                        f'of {food_pref_display} | avoid allergens: {avoid_display} | status: {status}'
                    )
                print()  # Blank line after each city

        elif choice == "6":
            print_transaction_history(transactions)

        elif choice == "7":
            manage_confirmations(donations, requests, transactions)

        elif choice == "8":
            print("Goodbye from Nouri v1.")
            break

        else:
            print("Invalid choice. Please enter a number from 1 to 7.")
