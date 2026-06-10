import sqlite3

conn = sqlite3.connect("flights.db")
conn.execute("PRAGMA foreign_keys = ON")
cur = conn.cursor()

# start from scratch each time, junction table first
cur.execute("DROP TABLE IF EXISTS flight_pilots")
cur.execute("DROP TABLE IF EXISTS flights")
cur.execute("DROP TABLE IF EXISTS pilots")
cur.execute("DROP TABLE IF EXISTS destinations")

cur.execute("""
    CREATE TABLE destinations (
        destination_id INTEGER PRIMARY KEY AUTOINCREMENT,
        airport_code   CHAR(3)     NOT NULL UNIQUE,
        city           VARCHAR(50) NOT NULL,
        country        VARCHAR(50) NOT NULL,
        timezone       VARCHAR(30) NOT NULL
    )
""")

cur.execute("""
    CREATE TABLE pilots (
        pilot_id       INTEGER PRIMARY KEY AUTOINCREMENT,
        first_name     VARCHAR(30) NOT NULL,
        last_name      VARCHAR(30) NOT NULL,
        licence_number VARCHAR(15) NOT NULL UNIQUE,
        hire_date      DATE        NOT NULL
    )
""")

# a flight links to destinations twice
cur.execute("""
    CREATE TABLE flights (
        flight_id      INTEGER PRIMARY KEY AUTOINCREMENT,
        flight_number  VARCHAR(10) NOT NULL,
        origin_id      INTEGER     NOT NULL,
        destination_id INTEGER     NOT NULL,
        departure_time DATETIME    NOT NULL,
        arrival_time   DATETIME    NOT NULL,
        status         VARCHAR(15) NOT NULL DEFAULT 'Scheduled'
                       CHECK (status IN ('Scheduled', 'Boarding', 'Departed',
                                         'Delayed', 'Cancelled', 'Landed')),
        CHECK (origin_id <> destination_id),
        FOREIGN KEY (origin_id)      REFERENCES destinations (destination_id),
        FOREIGN KEY (destination_id) REFERENCES destinations (destination_id)
    )
""")

# pilots to flights is many-to-many
cur.execute("""
    CREATE TABLE flight_pilots (
        flight_id INTEGER NOT NULL,
        pilot_id  INTEGER NOT NULL,
        role      VARCHAR(15) NOT NULL CHECK (role IN ('Captain', 'First Officer')),
        PRIMARY KEY (flight_id, pilot_id),
        FOREIGN KEY (flight_id) REFERENCES flights (flight_id) ON DELETE CASCADE,
        FOREIGN KEY (pilot_id)  REFERENCES pilots (pilot_id)  ON DELETE CASCADE
    )
""")

destinations = [
    ("LHR", "London", "United Kingdom", "Europe/London"),
    ("EDI", "Edinburgh", "United Kingdom", "Europe/London"),
    ("JFK", "New York", "United States", "America/New_York"),
    ("CDG", "Paris", "France", "Europe/Paris"),
    ("AMS", "Amsterdam", "Netherlands", "Europe/Amsterdam"),
    ("MAD", "Madrid", "Spain", "Europe/Madrid"),
    ("FCO", "Rome", "Italy", "Europe/Rome"),
    ("DXB", "Dubai", "United Arab Emirates", "Asia/Dubai"),
    ("SIN", "Singapore", "Singapore", "Asia/Singapore"),
    ("HND", "Tokyo", "Japan", "Asia/Tokyo"),
    ("SYD", "Sydney", "Australia", "Australia/Sydney"),
    ("DUB", "Dublin", "Ireland", "Europe/Dublin"),
]
cur.executemany(
    "INSERT INTO destinations (airport_code, city, country, timezone) VALUES (?, ?, ?, ?)",
    destinations)

pilots = [
    ("James", "MacLeod", "UK-CPL-10231", "2015-03-09"),
    ("Aisha", "Khan", "UK-ATPL-20417", "2012-07-21"),
    ("Robert", "Stewart", "UK-ATPL-11873", "2018-01-15"),
    ("Elena", "Rossi", "IT-ATPL-33420", "2016-11-02"),
    ("Daniel", "O'Connor", "IE-CPL-44012", "2019-05-27"),
    ("Mei", "Tanaka", "JP-ATPL-55981", "2014-09-12"),
    ("Lucas", "Dubois", "FR-ATPL-61234", "2017-04-18"),
    ("Sofia", "Fernandez", "ES-CPL-70988", "2020-08-03"),
    ("Thomas", "Reid", "UK-ATPL-81245", "2011-02-14"),
    ("Priya", "Sharma", "IN-ATPL-90332", "2013-10-30"),
    ("Erik", "Jansen", "NL-CPL-10455", "2021-06-07"),
    ("Grace", "Campbell", "UK-CPL-11098", "2022-01-24"),
]
cur.executemany(
    "INSERT INTO pilots (first_name, last_name, licence_number, hire_date) VALUES (?, ?, ?, ?)",
    pilots)

# origin and destination here are the row numbers from the list above
flights = [
    ("FM101", 1, 3, "2026-06-10 08:30", "2026-06-10 11:25", "Scheduled"),
    ("FM102", 3, 1, "2026-06-10 14:00", "2026-06-11 02:10", "Scheduled"),
    ("FM110", 1, 4, "2026-06-10 07:15", "2026-06-10 09:35", "Boarding"),
    ("FM111", 4, 1, "2026-06-10 10:45", "2026-06-10 11:05", "Scheduled"),
    ("FM120", 2, 5, "2026-06-11 06:50", "2026-06-11 09:20", "Scheduled"),
    ("FM121", 5, 2, "2026-06-11 10:30", "2026-06-11 11:05", "Delayed"),
    ("FM130", 1, 8, "2026-06-11 21:40", "2026-06-12 07:55", "Scheduled"),
    ("FM131", 8, 9, "2026-06-12 09:45", "2026-06-12 21:20", "Scheduled"),
    ("FM140", 9, 10, "2026-06-13 11:25", "2026-06-13 19:10", "Scheduled"),
    ("FM141", 10, 11, "2026-06-14 08:05", "2026-06-14 18:40", "Cancelled"),
    ("FM150", 1, 6, "2026-06-09 12:20", "2026-06-09 15:50", "Departed"),
    ("FM151", 6, 7, "2026-06-09 17:10", "2026-06-09 19:25", "Landed"),
    ("FM160", 2, 12, "2026-06-15 09:00", "2026-06-15 10:20", "Scheduled"),
    ("FM161", 12, 1, "2026-06-15 11:35", "2026-06-15 12:55", "Scheduled"),
    ("FM170", 1, 7, "2026-06-16 13:45", "2026-06-16 16:20", "Scheduled"),
]
cur.executemany(
    "INSERT INTO flights (flight_number, origin_id, destination_id, "
    "departure_time, arrival_time, status) VALUES (?, ?, ?, ?, ?, ?)",
    flights)

assignments = [
    (1, 1, "Captain"),
    (1, 5, "First Officer"),
    (2, 2, "Captain"),
    (3, 3, "Captain"),
    (3, 8, "First Officer"),
    (4, 7, "Captain"),
    (5, 9, "Captain"),
    (6, 11, "First Officer"),
    (7, 2, "Captain"),
    (8, 10, "Captain"),
    (9, 6, "Captain"),
    (11, 1, "Captain"),
    (12, 4, "Captain"),
    (13, 12, "First Officer"),
    (14, 9, "Captain"),
]
cur.executemany(
    "INSERT INTO flight_pilots (flight_id, pilot_id, role) VALUES (?, ?, ?)",
    assignments)

conn.commit()

for table in ("destinations", "pilots", "flights", "flight_pilots"):
    count = cur.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
    print(f"{table}: {count} rows")
print("Database ready.")

conn.close()
