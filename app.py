from flask import Flask, render_template, request, redirect, url_for, session
from werkzeug.security import generate_password_hash, check_password_hash
import mysql.connector
from datetime import datetime
import os
from dotenv import load_dotenv

load_dotenv()


app = Flask(__name__)
app.secret_key = os.getenv("FLASK_SECRET_KEY")


# MySQL connection
def get_db_connection():
    return mysql.connector.connect(
        host=os.getenv("DB_HOST"),
        user=os.getenv("DB_USER"),
        password=os.getenv("DB_PASSWORD"),
        database=os.getenv("DB_NAME")
    )


# Home page
@app.route("/")
def home():
    if not session.get("user_id"):
        return redirect(url_for("login"))

    return render_template("index.html")





# Flight search results
@app.route("/flights")
def flights():
    if not session.get("user_id"):
        return redirect(url_for("login"))
    
    from_city = request.args.get("from")
    to_city = request.args.get("to")
    travel_date = request.args.get("date")
    passengers = int(request.args.get("passengers", 1))

    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)

    query = """
        SELECT
            f.flight_id,
            f.flight_number,
            f.source,
            f.destination,
            f.date,
            f.departure_time,
            f.arrival_time,
            f.price,
            COUNT(s.seat_id) AS available_seats
        FROM flight f
        LEFT JOIN seat s
            ON f.flight_id = s.flight_id
            AND s.status = 'Available'
        WHERE f.source = %s
          AND f.destination = %s
          AND f.date = %s
        GROUP BY
            f.flight_id,
            f.flight_number,
            f.source,
            f.destination,
            f.date,
            f.departure_time,
            f.arrival_time,
            f.price
        ORDER BY f.departure_time
    """

    cursor.execute(query, (from_city, to_city, travel_date))
    rows = cursor.fetchall()

    cursor.close()
    connection.close()

    flights_data = []

    for row in rows:
        departure = datetime.strptime(
            str(row["departure_time"]), "%H:%M:%S"
        )
        arrival = datetime.strptime(
            str(row["arrival_time"]), "%H:%M:%S"
        )

        duration_minutes = int((arrival - departure).total_seconds() / 60)
        hours, minutes = divmod(duration_minutes, 60)

        flights_data.append({
            "flight_id": row["flight_id"],
            "flight_number": row["flight_number"],
            "from": row["source"],
            "to": row["destination"],
            "departure": str(row["departure_time"])[:5],
            "arrival": str(row["arrival_time"])[:5],
            "duration": f"{hours}h {minutes:02d}m",
            "price": float(row["price"]),
            "available_seats": row["available_seats"]
        })

    return render_template(
        "flights.html",
        flights=flights_data,
        from_city=from_city,
        to_city=to_city,
        travel_date=travel_date,
        passengers=passengers
    )


@app.route("/seats")
def seats():


    # Require login before accessing seats
    if not session.get("user_id"):
        return redirect(url_for("login"))

    

    flight_id = request.args.get("flight_id")
    passengers = int(request.args.get("passengers", 1))

    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)


    # Get selected flight
    cursor.execute(
        "SELECT * FROM flight WHERE flight_id = %s",
        (flight_id,)
    )
    flight = cursor.fetchone()

    # Get seats belonging to that flight
    cursor.execute(
        """
        SELECT seat_id, seat_number, seat_type, status
        FROM seat
        WHERE flight_id = %s
        ORDER BY seat_number
        """,
        (flight_id,)
    )
    seats_data = cursor.fetchall()

    cursor.close()
    connection.close()

    return render_template(
        "seats.html",
        flight=flight,
        seats=seats_data,
        passengers=passengers
    )


@app.route("/passenger-details")
def passenger_details():
    if not session.get("user_id"):
        return redirect(url_for("login"))

    # Keep your existing code below this line


    flight_id = request.args.get("flight_id")
    passengers = int(request.args.get("passengers", 1))
    selected_seats = request.args.get("selected_seats", "")

    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)

    cursor.execute(
        "SELECT * FROM flight WHERE flight_id = %s",
        (flight_id,)
    )

    flight = cursor.fetchone()

    cursor.close()
    connection.close()

    return render_template(
        "passenger-details.html",
        flight=flight,
        passengers=passengers,
        selected_seats=selected_seats.split(",")
    )


@app.route("/payment", methods=["POST"])
def payment():


    if not session.get("user_id"):
        return redirect(url_for("login"))
    
    flight_id = request.form.get("flight_id")
    passengers = int(request.form.get("passengers", 1))
    selected_seats = request.form.get("selected_seats", "")

    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)

    cursor.execute(
        """
        SELECT
            flight_id,
            flight_number,
            source,
            destination,
            date,
            departure_time,
            arrival_time,
            price
        FROM flight
        WHERE flight_id = %s
        """,
        (flight_id,)
    )

    flight = cursor.fetchone()

    cursor.close()
    connection.close()

    if flight is None:
        return "Flight not found", 404

    total_amount = float(flight["price"]) * passengers

    passenger_data = []

    for i in range(passengers):
        passenger_data.append({
            "name": request.form.get(f"name_{i}"),
            "age": request.form.get(f"age_{i}"),
            "gender": request.form.get(f"gender_{i}"),
            "passport": request.form.get(f"passport_{i}"),
            "seat": selected_seats.split(",")[i]
        })

    return render_template(
        "payment.html",
        flight=flight,
        passengers=passengers,
        selected_seats=selected_seats.split(","),
        passenger_data=passenger_data,
        total_amount=total_amount
    )


@app.route("/process-payment", methods=["POST"])
def process_payment():

    flight_id = request.form.get("flight_id")
    passengers = int(request.form.get("passengers", 1))
    selected_seats = request.form.get("selected_seats", "").split(",")
    total_amount = float(request.form.get("total_amount", 0))
    payment_method = request.form.get("payment_method")

    # Logged-in user
    user_id = session.get("user_id")

    if not user_id:
        return redirect(url_for("login"))

    connection = get_db_connection()

    try:
        connection.start_transaction()

        cursor = connection.cursor(dictionary=True)

        # 1. Check that the flight exists
        cursor.execute(
            "SELECT * FROM flight WHERE flight_id = %s",
            (flight_id,)
        )

        flight = cursor.fetchone()

        if flight is None:
            connection.rollback()
            return "Flight not found", 404

        # 2. Check number of selected seats
        if len(selected_seats) != passengers:
            connection.rollback()
            return "Wrong number of seats selected", 400

        # 3. Make sure selected seats are actually available
        for seat_number in selected_seats:

            cursor.execute(
                """
                SELECT *
                FROM seat
                WHERE flight_id = %s
                  AND seat_number = %s
                  AND status = 'Available'
                FOR UPDATE
                """,
                (flight_id, seat_number)
            )

            seat = cursor.fetchone()

            if seat is None:
                connection.rollback()
                return f"Seat {seat_number} is not available", 400

        # 4. Create booking
        cursor.execute(
            """
            INSERT INTO booking
            (user_id, flight_id, booking_date, status, total_amount)
            VALUES (%s, %s, NOW(), %s, %s)
            """,
            (user_id, flight_id, "Confirmed", total_amount)
        )

        booking_id = cursor.lastrowid

        # 5. Save passenger details
        for i in range(passengers):

            name = request.form.get(f"name_{i}")
            age = request.form.get(f"age_{i}")
            gender = request.form.get(f"gender_{i}")
            passport = request.form.get(f"passport_{i}")
            seat_number = selected_seats[i]

            cursor.execute(
                """
                INSERT INTO passenger
                (booking_id, name, age, gender, passport_no, seat_number)
                VALUES (%s, %s, %s, %s, %s, %s)
                """,
                (
                    booking_id,
                    name,
                    age,
                    gender,
                    passport,
                    seat_number
                )
            )

        # 6. Mark seats as booked
        for seat_number in selected_seats:

            cursor.execute(
                """
                UPDATE seat
                SET status = 'Booked'
                WHERE flight_id = %s
                  AND seat_number = %s
                """,
                (flight_id, seat_number)
            )

        # 7. Save payment
        cursor.execute(
            """
            INSERT INTO payment
            (booking_id, amount, payment_date, status, payment_method)
            VALUES (%s, %s, NOW(), %s, %s)
            """,
            (
                booking_id,
                total_amount,
                "Success",
                payment_method
            )
        )

        # 8. Save notification
        message = (
            f"Booking confirmed for flight {flight['flight_number']}. "
            f"Booking ID: {booking_id}"
        )

        cursor.execute(
            """
            INSERT INTO notification
            (booking_id, message, type, status, sent_at)
            VALUES (%s, %s, %s, %s, NOW())
            """,
            (
                booking_id,
                message,
                "Booking Confirmation",
                "Sent"
            )
        )

        connection.commit()

        cursor.close()
        connection.close()

        # 9. Show confirmation page
        return render_template(
            "confirmation.html",
            booking_id=booking_id,
            flight=flight,
            selected_seats=selected_seats,
            total_amount=total_amount,
            payment_method=payment_method
        )

    except Exception as error:

        connection.rollback()
        connection.close()

        return f"Booking failed: {error}", 500


@app.route("/register", methods=["GET", "POST"])
def register():

    if request.method == "POST":

        name = request.form.get("name")
        email = request.form.get("email")
        password = request.form.get("password")

        password_hash = generate_password_hash(password)

        connection = get_db_connection()
        cursor = connection.cursor()

        # Check whether email already exists
        cursor.execute(
            "SELECT user_id FROM users WHERE email = %s",
            (email,)
        )

        existing_user = cursor.fetchone()

        if existing_user:
            cursor.close()
            connection.close()
            return render_template(
           "register.html",
            error="Email already registered. Please use another email."
)

        # Create new user
        cursor.execute(
            """
            INSERT INTO users (name, email, password)
            VALUES (%s, %s, %s)
            """,
            (name, email, password_hash)
        )

        connection.commit()

        cursor.close()
        connection.close()

        return redirect(url_for("login"))

    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():

    if request.method == "POST":

        email = request.form.get("email")
        password = request.form.get("password")

        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        cursor.execute(
            "SELECT * FROM users WHERE email = %s",
            (email,)
        )

        user = cursor.fetchone()

        cursor.close()
        connection.close()

        if user and check_password_hash(user["password"], password):

            session["user_id"] = user["user_id"]
            session["user_name"] = user["name"]

            return redirect(url_for("home"))

        return render_template(
       "login.html",
        error="Invalid email or password"
      )      

    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))

@app.route("/admin/login", methods=["GET", "POST"])
def admin_login():

    if request.method == "POST":

        email = request.form.get("email")
        password = request.form.get("password")

        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        cursor.execute(
            "SELECT * FROM admin WHERE email = %s",
            (email,)
        )

        admin = cursor.fetchone()

        cursor.close()
        connection.close()

        if admin and check_password_hash(admin["password"], password):

            session["admin_id"] = admin["admin_id"]
            session["admin_name"] = admin["name"]

            return redirect(url_for("admin_dashboard"))

        return "Invalid admin email or password"

    return render_template("admin-login.html")



@app.route("/admin/dashboard")
def admin_dashboard():

    if not session.get("admin_id"):
        return redirect(url_for("admin_login"))

    return render_template(
        "admin-dashboard.html",
        admin_name=session["admin_name"]
    )


@app.route("/admin/add-flight", methods=["GET", "POST"])
def admin_add_flight():

    if not session.get("admin_id"):
        return redirect(url_for("admin_login"))

    if request.method == "POST":

        flight_number = request.form.get("flight_number")
        source = request.form.get("source")
        destination = request.form.get("destination")
        date = request.form.get("date")
        departure_time = request.form.get("departure_time")
        arrival_time = request.form.get("arrival_time")
        price = request.form.get("price")

        connection = get_db_connection()
        cursor = connection.cursor()

        cursor.execute(
            """
            INSERT INTO flight
            (flight_number, source, destination, date,
             departure_time, arrival_time, price)
            VALUES (%s, %s, %s, %s, %s, %s, %s)
            """,
            (
                flight_number,
                source,
                destination,
                date,
                departure_time,
                arrival_time,
                price
            )
        )

        flight_id = cursor.lastrowid

        # Create 24 seats for the new flight
        seat_data = []

        for row in ["A", "B", "C", "D"]:
            for number in range(1, 7):
                seat_data.append(
                    (
                        flight_id,
                        f"{row}{number}",
                        "Economy",
                        "Available"
                    )
                )

        cursor.executemany(
            """
            INSERT INTO seat
            (flight_id, seat_number, seat_type, status)
            VALUES (%s, %s, %s, %s)
            """,
            seat_data
        )

        connection.commit()

        cursor.close()
        connection.close()

        return redirect(url_for("admin_dashboard"))

    return render_template("admin-add-flight.html")



# @app.route("/admin/update-flight")
# def admin_update_flight():

#     if not session.get("admin_id"):
#         return redirect(url_for("admin_login"))

#     search_flight_number = request.args.get(
#         "flight_number", ""
#     ).strip().upper()
#     flights = cursor.fetchall()
#     connection = get_db_connection()
#     cursor = connection.cursor(dictionary=True)

      

#     cursor.execute("""
#         SELECT flight_id, flight_number, source, destination, date
#         FROM flight
#         ORDER BY flight_id DESC
#     """)

#     flights = cursor.fetchall()
#     if search_flight_number:
#       flights = [
#         flight for flight in flights
#         if str(flight["flight_number"]).strip().upper()
#         == search_flight_number
#     ]    
     
#     cursor.close()
#     connection.close()

#     return render_template(
#     "admin-update-flight.html",
#     flights=flights,
#     search_flight_number=search_flight_number
# )

@app.route("/admin/update-flight")
def admin_update_flight():
    if not session.get("admin_id"):
        return redirect(url_for("admin_login"))

    search_flight_number = request.args.get(
        "flight_number", ""
    ).strip().upper()

    # 1. Connect to the database first
    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)

    try:
        # 2. Search for one flight, or retrieve all flights
        if search_flight_number:
            cursor.execute(
                """
                SELECT flight_id, flight_number, source,
                       destination, date
                FROM flight
                WHERE UPPER(flight_number) = %s
                ORDER BY flight_id DESC
                """,
                (search_flight_number,)
            )
        else:
            cursor.execute(
                """
                SELECT flight_id, flight_number, source,
                       destination, date
                FROM flight
                ORDER BY flight_id DESC
                """
            )

        # 3. Fetch results only after executing the query
        flights = cursor.fetchall()

    finally:
        # 4. Close database resources
        cursor.close()
        connection.close()

    # 5. Display the results
    return render_template(
        "admin-update-flight.html",
        flights=flights,
        search_flight_number=search_flight_number
    )




@app.route("/admin/edit-flight/<int:flight_id>", methods=["GET", "POST"])
def admin_edit_flight(flight_id):

    if not session.get("admin_id"):
        return redirect(url_for("admin_login"))

    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)

    if request.method == "POST":

        flight_number = request.form.get("flight_number")
        source = request.form.get("source")
        destination = request.form.get("destination")
        date = request.form.get("date")
        departure_time = request.form.get("departure_time")
        arrival_time = request.form.get("arrival_time")
        price = request.form.get("price")

        cursor.execute("""
            UPDATE flight
            SET flight_number = %s,
                source = %s,
                destination = %s,
                date = %s,
                departure_time = %s,
                arrival_time = %s,
                price = %s
            WHERE flight_id = %s
        """, (
            flight_number,
            source,
            destination,
            date,
            departure_time,
            arrival_time,
            price,
            flight_id
        ))

        connection.commit()

        cursor.close()
        connection.close()

        return redirect(url_for("admin_update_flight"))

    cursor.execute("""
        SELECT *
        FROM flight
        WHERE flight_id = %s
    """, (flight_id,))


    flight = cursor.fetchone()

    if flight:
        flight["date"] = str(flight["date"])

        for column in ("departure_time", "arrival_time"):
            value = flight[column]

            if value is None:
                flight[column] = ""
            elif hasattr(value, "total_seconds"):
                seconds = int(value.total_seconds()) % 86400
                hours, remainder = divmod(seconds, 3600)
                minutes = remainder // 60
                flight[column] = f"{hours:02d}:{minutes:02d}"
            elif hasattr(value, "strftime"):
                flight[column] = value.strftime("%H:%M")
            else:
                parts = str(value).split(":")
                flight[column] = (
                    f"{int(parts[0]):02d}:{int(parts[1]):02d}"
                    if len(parts) >= 2 else ""
                )

    cursor.close()
    connection.close()

    return render_template(
        "admin-edit-flight.html",
        flight=flight
    )



@app.route("/my-bookings")
def my_bookings():

    # Check whether user is logged in
    user_id = session.get("user_id")

    if not user_id:
        return redirect(url_for("login"))

    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)

    # Get bookings of the logged-in user
    cursor.execute(
        """
        SELECT
            b.booking_id,
            b.booking_date,
            b.status,
            b.total_amount,
            f.flight_number,
            f.source,
            f.destination,
            f.date,
            f.departure_time,
            f.arrival_time
        FROM booking b
        JOIN flight f
            ON b.flight_id = f.flight_id
        WHERE b.user_id = %s
        ORDER BY b.booking_id DESC
        """,
        (user_id,)
    )

    bookings = cursor.fetchall()

    # Get passengers and seats for each booking
    for booking in bookings:

        cursor.execute(
            """
            SELECT name, seat_number
            FROM passenger
            WHERE booking_id = %s
            ORDER BY passenger_id
            """,
            (booking["booking_id"],)
        )

        booking["passengers"] = cursor.fetchall()

    cursor.close()
    connection.close()

    return render_template(
        "my-bookings.html",
        bookings=bookings
    )



@app.route("/admin/bookings")
def admin_view_bookings():
    # Only logged-in admins can view all bookings
    if not session.get("admin_id"):
        return redirect(url_for("admin_login"))

    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)

    cursor.execute("""
        SELECT
            b.booking_id,
            b.booking_date,
            b.status,
            b.total_amount,
            f.flight_number,
            f.source,
            f.destination,
            f.date,
            f.departure_time,
            f.arrival_time
        FROM booking b
        JOIN flight f ON b.flight_id = f.flight_id
        ORDER BY b.booking_id DESC
    """)

    bookings = cursor.fetchall()

    # Get passenger names and seats for each booking
    for booking in bookings:
        cursor.execute("""
            SELECT name, seat_number
            FROM passenger
            WHERE booking_id = %s
            ORDER BY passenger_id
        """, (booking["booking_id"],))

        booking["passengers"] = cursor.fetchall()

    cursor.close()
    connection.close()

    return render_template(
        "admin-bookings.html",
        bookings=bookings
    )



@app.route("/cancel-booking/<int:booking_id>", methods=["POST"])
def cancel_booking(booking_id):

    # Check logged-in user
    user_id = session.get("user_id")

    if not user_id:
        return redirect(url_for("login"))

    connection = get_db_connection()

    try:
        connection.start_transaction()

        cursor = connection.cursor(dictionary=True)

        # 1. Find booking and make sure it belongs to this user
        cursor.execute(
            """
            SELECT *
            FROM booking
            WHERE booking_id = %s
              AND user_id = %s
            FOR UPDATE
            """,
            (booking_id, user_id)
        )

        booking = cursor.fetchone()

        if booking is None:
            connection.rollback()
            cursor.close()
            connection.close()
            return "Booking not found", 404

        # 2. Already cancelled?
        if booking["status"] == "Cancelled":
            connection.rollback()
            cursor.close()
            connection.close()
            return "Booking is already cancelled"

        # 3. Get seats belonging to this booking
        cursor.execute(
            """
            SELECT seat_number
            FROM passenger
            WHERE booking_id = %s
            """,
            (booking_id,)
        )

        passengers_data = cursor.fetchall()

        # 4. Change booking status
        cursor.execute(
            """
            UPDATE booking
            SET status = 'Cancelled'
            WHERE booking_id = %s
            """,
            (booking_id,)
        )

        # 5. Make the seats available again
        for passenger in passengers_data:

            cursor.execute(
                """
                UPDATE seat
                SET status = 'Available'
                WHERE flight_id = %s
                  AND seat_number = %s
                """,
                (
                    booking["flight_id"],
                    passenger["seat_number"]
                )
            )

        # 6. Save cancellation notification
        message = (
            f"Booking {booking_id} has been cancelled."
        )

        cursor.execute(
            """
            INSERT INTO notification
            (booking_id, message, type, status, sent_at)
            VALUES (%s, %s, %s, %s, NOW())
            """,
            (
                booking_id,
                message,
                "Booking Cancellation",
                "Sent"
            )
        )

        connection.commit()

        cursor.close()
        connection.close()

        return redirect(url_for("my_bookings"))

    except Exception as error:

        connection.rollback()
        connection.close()

        return f"Cancellation failed: {error}", 500




# Database connection test
@app.route("/db-test")
def db_test():
    connection = get_db_connection()
    cursor = connection.cursor()

    cursor.execute("SELECT COUNT(*) FROM flight")
    count = cursor.fetchone()[0]

    cursor.close()
    connection.close()

    return f"Database connected! Total flights: {count}"





@app.route("/admin/delete-flight", methods=["GET", "POST"])
def admin_delete_flight():
    if not session.get("admin_id"):
        return redirect(url_for("admin_login"))

    message = ""
    search_term = request.args.get("q", "").strip()

    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)

    try:
        # Delete the selected flight
        if (
            request.method == "POST"
            and request.form.get("action") == "delete"
        ):
            flight_id = request.form.get("flight_id")

            cursor.execute(
                "SELECT flight_number FROM flight WHERE flight_id = %s",
                (flight_id,)
            )
            flight = cursor.fetchone()

            if not flight:
                message = "Flight not found."

            else:
                cursor.execute(
                    "SELECT COUNT(*) AS total FROM booking "
                    "WHERE flight_id = %s",
                    (flight_id,)
                )
                result = cursor.fetchone()

                if result["total"] > 0:
                    message = (
                        "This flight has bookings and cannot be deleted."
                    )
                else:
                    cursor.execute(
                        "DELETE FROM seat WHERE flight_id = %s",
                        (flight_id,)
                    )
                    cursor.execute(
                        "DELETE FROM flight WHERE flight_id = %s",
                        (flight_id,)
                    )
                    connection.commit()

                    message = (
                        f"Flight {flight['flight_number']} deleted successfully."
                    )

        # Search flights instead of loading the whole database
        if search_term:
            pattern = f"%{search_term}%"

             
            cursor.execute(
                """
                SELECT
                    f.flight_id,
                    f.flight_number,
                    f.source,
                    f.destination,
                    f.date,
                    f.departure_time,
                    f.arrival_time,
                    f.price,
                    (
                        SELECT COUNT(*)
                        FROM booking b
                        WHERE b.flight_id = f.flight_id
                    ) AS total_bookings
                FROM flight f
                WHERE f.flight_number LIKE %s
                   OR f.source LIKE %s
                   OR f.destination LIKE %s
                ORDER BY f.date, f.departure_time
                LIMIT 25
                """,
                (pattern, pattern, pattern)
            )

            flights = cursor.fetchall()
        else:
            flights = []

        return render_template(
            "admin-delete-flight.html",
            flights=flights,
            search_term=search_term,
            message=message
        )

    except Exception:
        connection.rollback()
        raise

    finally:
        cursor.close()
        connection.close()

 

@app.route("/about")
def about():
    if not session.get("user_id"):
        return redirect(url_for("login"))

    return render_template("about.html")    

if __name__ == "__main__":
    app.run(
        host=os.getenv("FLASK_HOST", "127.0.0.1"),
        port=int(os.getenv("PORT", 5000)),
        debug=False
    )
