# Flight Booking System

An academic flight-booking web app built with Python, Flask, MySQL, HTML, CSS, and JavaScript. Users can register, search for flights by route and date, choose a seat, enter passenger details, simulate a payment, and view or cancel a booking. An admin can manage flights and view bookings.

## Run locally

You need Python 3.12 and MySQL 8.0. Run these commands from the repository root. The commands use Windows PowerShell.

1. In MySQL Workbench or the MySQL client, create an empty database and a dedicated local user. Replace the example password with a password of your choice.

   ```sql
   CREATE DATABASE flight_booking_demo CHARACTER SET utf8mb4;
   CREATE USER 'flight_booking_demo'@'127.0.0.1' IDENTIFIED BY 'replace-this-password';
   GRANT SELECT, INSERT, UPDATE, DELETE ON flight_booking_demo.* TO 'flight_booking_demo'@'127.0.0.1';
   ```

2. As your MySQL administrator, select the new schema and run `schema.sql`, followed by `seed.sql`. Run the seed once on an empty database. In MySQL Workbench, set `flight_booking_demo` as the default schema before executing the scripts.
3. Install dependencies and make a local configuration file.

   ```powershell
   py -3.12 -m venv .venv
   .\.venv\Scripts\python.exe -m pip install -r requirements.txt
   Copy-Item .env.example .env
   .\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_hex(32))"
   ```

4. Edit `.env`. Set `DB_PASSWORD` to the database user's password and `FLASK_SECRET_KEY` to the generated value. Start the app.

   ```powershell
   .\.venv\Scripts\python.exe app.py
   ```

5. Open [the local app](http://127.0.0.1:5000). Register a demo account. Search for **Delhi** to **Mumbai** using the date returned by `SELECT date FROM flight WHERE flight_number = 'DEMO101';`. Choose a seat and use fictional passenger details. The payment screen simulates payment and does not charge a card.

## Admin access

The demo data creates no admin account. To try the admin screens, generate a Werkzeug password hash locally and add a row to the `admin` table using your MySQL administrator. Use the same email and password at `/admin/login`.

```powershell
.\.venv\Scripts\python.exe -c "from getpass import getpass; from werkzeug.security import generate_password_hash; print(generate_password_hash(getpass('Demo admin password: ')))"
```

```sql
INSERT INTO admin (name, email, password)
VALUES ('Demo Admin', 'admin@example.test', 'paste-the-generated-hash');
```

The app is a local academic demo. Use fictional data.
