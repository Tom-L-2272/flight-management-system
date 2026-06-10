import os
import sqlite3
from datetime import datetime

DB_NAME = "flights.db"
TIME_FORMAT = "%Y-%m-%d %H:%M"
STATUSES = ("Scheduled", "Boarding", "Departed", "Delayed", "Cancelled", "Landed")

MENU = """
===== FLIGHT MANAGEMENT SYSTEM =====
1. Add a new flight
2. View flights by criteria
3. Update flight information
4. Assign pilot to flight
5. View pilot schedule
6. View destination information
7. Update destination information
8. Summary reports
9. Delete a flight
0. Exit"""


def connect_db():
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def show_table(headers, rows):
    # pad each column to its widest value
    rows = [[("" if v is None else str(v)) for v in row] for row in rows]
    widths = [len(h) for h in headers]
    for row in rows:
        for i, value in enumerate(row):
            widths[i] = max(widths[i], len(value))
    print(" | ".join(h.ljust(widths[i]) for i, h in enumerate(headers)))
    print("-" * (sum(widths) + 3 * (len(widths) - 1)))
    for row in rows:
        print(" | ".join(row[i].ljust(widths[i]) for i in range(len(headers))))


def print_flights(rows):
    # one short block per flight
    if not rows:
        print("No flights found.")
        return
    print(f"Found {len(rows)} flight(s):")
    for r in rows:
        print(f"\n{r['flight_number']} (ID {r['flight_id']})  "
              f"{r['origin']} -> {r['destination']}")
        print(f"   departs {r['departure_time']}, arrives {r['arrival_time']}, "
              f"status: {r['status']}")
        if r["crew"]:
            print(f"   crew: {r['crew']}")


def get_int(prompt):
    while True:
        value = input(prompt).strip()
        if value.isdigit():
            return int(value)
        print("Please enter a number.")


def get_datetime(prompt, allow_blank=False):
    while True:
        value = input(prompt).strip()
        if allow_blank and value == "":
            return None
        try:
            datetime.strptime(value, TIME_FORMAT)
            return value
        except ValueError:
            print("Invalid format, use YYYY-MM-DD HH:MM (e.g. 2026-06-15 09:30).")


def get_status(prompt, allow_blank=False):
    while True:
        value = input(prompt).strip().title()
        if allow_blank and value == "":
            return None
        if value in STATUSES:
            return value
        print("Pick one of: " + ", ".join(STATUSES))


def list_destinations(conn):
    rows = conn.execute(
        "SELECT destination_id, airport_code, city, country, timezone "
        "FROM destinations ORDER BY destination_id").fetchall()
    show_table(["ID", "Code", "City", "Country", "Timezone"], rows)


def list_pilots(conn):
    rows = conn.execute(
        "SELECT pilot_id, first_name, last_name, licence_number, hire_date "
        "FROM pilots ORDER BY pilot_id").fetchall()
    show_table(["ID", "First name", "Last name", "Licence", "Hired"], rows)


def add_flight(conn):
    print("\nAdd a new flight")
    list_destinations(conn)

    number = input("Flight number (e.g. FM200): ").strip().upper()
    if not number:
        print("Flight number cannot be empty.")
        return

    origin = get_int("Origin ID: ")
    dest = get_int("Destination ID: ")

    # check both airports exist before trying to insert
    if conn.execute("SELECT 1 FROM destinations WHERE destination_id = ?",
                    (origin,)).fetchone() is None:
        print(f"No destination with ID {origin} exists.")
        return
    if conn.execute("SELECT 1 FROM destinations WHERE destination_id = ?",
                    (dest,)).fetchone() is None:
        print(f"No destination with ID {dest} exists.")
        return
    if origin == dest:
        print("Origin and destination must be different.")
        return

    departure = get_datetime("Departure time (YYYY-MM-DD HH:MM): ")
    arrival = get_datetime("Arrival time (YYYY-MM-DD HH:MM): ")
    status = get_status("Status: ")

    try:
        cur = conn.execute(
            "INSERT INTO flights (flight_number, origin_id, destination_id, "
            "departure_time, arrival_time, status) VALUES (?, ?, ?, ?, ?, ?)",
            (number, origin, dest, departure, arrival, status))
        conn.commit()
        print(f"Flight {number} added (flight ID {cur.lastrowid}).")
    except sqlite3.IntegrityError as error:
        print(f"Could not add flight: {error}")


def view_flights(conn):
    print("\nSearch flights (leave a filter blank to skip it)")
    city = input("Destination city or airport code: ").strip()
    status = get_status("Status: ", allow_blank=True)
    date = input("Departure date (YYYY-MM-DD): ").strip()

    # destinations is joined twice, once for each end of the route
    query = """
        SELECT f.flight_id, f.flight_number,
               o.airport_code || ' ' || o.city AS origin,
               d.airport_code || ' ' || d.city AS destination,
               f.departure_time, f.arrival_time, f.status,
               GROUP_CONCAT(p.first_name || ' ' || p.last_name
                            || ' (' || fp.role || ')', ', ') AS crew
        FROM flights f
        JOIN destinations o ON f.origin_id = o.destination_id
        JOIN destinations d ON f.destination_id = d.destination_id
        LEFT JOIN flight_pilots fp ON f.flight_id = fp.flight_id
        LEFT JOIN pilots p ON fp.pilot_id = p.pilot_id
        WHERE 1 = 1
    """
    params = []
    # add a condition for each filter the user actually typed in
    if city:
        query += " AND (d.city LIKE ? OR d.airport_code LIKE ?)"
        params.extend([f"%{city}%", f"%{city}%"])
    if status:
        query += " AND f.status = ?"
        params.append(status)
    if date:
        query += " AND DATE(f.departure_time) = ?"
        params.append(date)
    query += " GROUP BY f.flight_id ORDER BY f.departure_time"

    print_flights(conn.execute(query, params).fetchall())


def update_flight(conn):
    print("\nUpdate flight information")
    flight_id = get_int("Flight ID to update: ")
    flight = conn.execute(
        "SELECT flight_number, departure_time, arrival_time, status "
        "FROM flights WHERE flight_id = ?", (flight_id,)).fetchone()
    if flight is None:
        print(f"No flight with ID {flight_id} exists.")
        return

    print(f"{flight['flight_number']} currently departs "
          f"{flight['departure_time']}, arrives {flight['arrival_time']}, "
          f"status {flight['status']}.")
    print("Press Enter to keep the current value.")

    departure = get_datetime("New departure time: ", allow_blank=True)
    arrival = get_datetime("New arrival time: ", allow_blank=True)
    status = get_status("New status: ", allow_blank=True)

    # only update the fields the user filled in
    updates = []
    params = []
    if departure:
        updates.append("departure_time = ?")
        params.append(departure)
    if arrival:
        updates.append("arrival_time = ?")
        params.append(arrival)
    if status:
        updates.append("status = ?")
        params.append(status)
    if not updates:
        print("Nothing to update.")
        return

    params.append(flight_id)
    conn.execute("UPDATE flights SET " + ", ".join(updates) +
                 " WHERE flight_id = ?", params)
    conn.commit()
    print(f"{flight['flight_number']} updated.")


def assign_pilot(conn):
    print("\nAssign pilot to flight")
    list_pilots(conn)
    pilot_id = get_int("Pilot ID: ")
    flight_id = get_int("Flight ID: ")

    if conn.execute("SELECT 1 FROM pilots WHERE pilot_id = ?",
                    (pilot_id,)).fetchone() is None:
        print(f"No pilot with ID {pilot_id} exists.")
        return
    if conn.execute("SELECT 1 FROM flights WHERE flight_id = ?",
                    (flight_id,)).fetchone() is None:
        print(f"No flight with ID {flight_id} exists.")
        return

    while True:
        role = input("Role (Captain / First Officer): ").strip().title()
        if role in ("Captain", "First Officer"):
            break
        print("Role must be Captain or First Officer.")

    # the composite primary key rejects the same pilot twice on one flight
    try:
        conn.execute(
            "INSERT INTO flight_pilots (flight_id, pilot_id, role) VALUES (?, ?, ?)",
            (flight_id, pilot_id, role))
        conn.commit()
        print(f"Pilot {pilot_id} assigned to flight {flight_id} as {role}.")
    except sqlite3.IntegrityError:
        print("That pilot is already assigned to that flight.")


def pilot_schedule(conn):
    print("\nView pilot schedule")
    list_pilots(conn)
    pilot_id = get_int("Pilot ID: ")
    pilot = conn.execute(
        "SELECT first_name, last_name FROM pilots WHERE pilot_id = ?",
        (pilot_id,)).fetchone()
    if pilot is None:
        print(f"No pilot with ID {pilot_id} exists.")
        return

    rows = conn.execute("""
        SELECT f.flight_number, fp.role,
               o.airport_code || ' ' || o.city AS origin,
               d.airport_code || ' ' || d.city AS destination,
               f.departure_time, f.status
        FROM flight_pilots fp
        JOIN flights f      ON fp.flight_id = f.flight_id
        JOIN destinations o ON f.origin_id = o.destination_id
        JOIN destinations d ON f.destination_id = d.destination_id
        WHERE fp.pilot_id = ?
        ORDER BY f.departure_time
        """, (pilot_id,)).fetchall()

    print(f"\nSchedule for {pilot['first_name']} {pilot['last_name']}:")
    if not rows:
        print("No flights assigned.")
        return
    for r in rows:
        print(f"\n{r['flight_number']} ({r['role']})  "
              f"{r['origin']} -> {r['destination']}")
        print(f"   departs {r['departure_time']}, status: {r['status']}")


def view_destinations(conn):
    print("\nAll destinations:")
    list_destinations(conn)


def update_destination(conn):
    print("\nUpdate destination information")
    list_destinations(conn)
    dest_id = get_int("Destination ID to update: ")
    dest = conn.execute(
        "SELECT airport_code, city, country, timezone "
        "FROM destinations WHERE destination_id = ?", (dest_id,)).fetchone()
    if dest is None:
        print(f"No destination with ID {dest_id} exists.")
        return

    print(f"{dest['airport_code']} is currently {dest['city']}, "
          f"{dest['country']} ({dest['timezone']}).")
    print("Press Enter to keep the current value.")
    city = input("New city: ").strip()
    country = input("New country: ").strip()
    timezone = input("New timezone: ").strip()

    updates = []
    params = []
    if city:
        updates.append("city = ?")
        params.append(city)
    if country:
        updates.append("country = ?")
        params.append(country)
    if timezone:
        updates.append("timezone = ?")
        params.append(timezone)
    if not updates:
        print("Nothing to update.")
        return

    params.append(dest_id)
    conn.execute("UPDATE destinations SET " + ", ".join(updates) +
                 " WHERE destination_id = ?", params)
    conn.commit()
    print(f"{dest['airport_code']} updated.")


def summary_reports(conn):
    print("\nSummary reports")

    print("\nFlights to each destination:")
    rows = conn.execute("""
        SELECT d.airport_code, d.city, COUNT(f.flight_id) AS flights
        FROM destinations d
        LEFT JOIN flights f ON f.destination_id = d.destination_id
        GROUP BY d.destination_id
        ORDER BY flights DESC, d.city
        """).fetchall()
    show_table(["Code", "City", "Flights"], rows)

    print("\nFlights per pilot:")
    rows = conn.execute("""
        SELECT p.first_name || ' ' || p.last_name AS pilot,
               COUNT(fp.flight_id) AS flights
        FROM pilots p
        LEFT JOIN flight_pilots fp ON fp.pilot_id = p.pilot_id
        GROUP BY p.pilot_id
        ORDER BY flights DESC, pilot
        """).fetchall()
    show_table(["Pilot", "Flights"], rows)

    print("\nFlights by status:")
    rows = conn.execute("""
        SELECT status, COUNT(*) AS flights
        FROM flights
        GROUP BY status
        ORDER BY flights DESC
        """).fetchall()
    show_table(["Status", "Flights"], rows)


def delete_flight(conn):
    print("\nDelete a flight")
    flight_id = get_int("Flight ID to delete: ")
    flight = conn.execute(
        "SELECT flight_number, departure_time, status "
        "FROM flights WHERE flight_id = ?", (flight_id,)).fetchone()
    if flight is None:
        print(f"No flight with ID {flight_id} exists.")
        return

    confirm = input(f"Delete flight {flight['flight_number']} departing "
                    f"{flight['departure_time']} ({flight['status']})? "
                    f"Type YES to confirm: ").strip()
    if confirm != "YES":
        print("Deletion cancelled.")
        return

    conn.execute("DELETE FROM flights WHERE flight_id = ?", (flight_id,))
    conn.commit()
    print(f"Flight {flight['flight_number']} deleted "
          f"(its pilot assignments were removed too).")


def main():
    if not os.path.exists(DB_NAME):
        print("flights.db not found, run database_setup.py first.")
        return

    conn = connect_db()
    while True:
        print(MENU)
        choice = input("Choose an option: ").strip()
        try:
            if choice == "1":
                add_flight(conn)
            elif choice == "2":
                view_flights(conn)
            elif choice == "3":
                update_flight(conn)
            elif choice == "4":
                assign_pilot(conn)
            elif choice == "5":
                pilot_schedule(conn)
            elif choice == "6":
                view_destinations(conn)
            elif choice == "7":
                update_destination(conn)
            elif choice == "8":
                summary_reports(conn)
            elif choice == "9":
                delete_flight(conn)
            elif choice == "0":
                print("Goodbye.")
                break
            else:
                print("Invalid choice, try again.")
        except sqlite3.Error as error:
            # don't let a database error crash the whole menu
            print(f"Database error: {error}")
    conn.close()


if __name__ == "__main__":
    main()
