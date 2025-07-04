from flask import Flask, render_template, request, redirect, session, flash, url_for
from flask_mail import Mail, Message
import mysql.connector
import random
import os
from werkzeug.utils import secure_filename  # ✅ Important for file uploads
from models import db, Service
import requests
import qrcode
from io import BytesIO
import base64
import traceback
import requests 
from livereload import Server
from werkzeug.security import generate_password_hash

app = Flask(__name__)
app.secret_key = 'your_secret_key'

# --- MySQL Config ---
db = mysql.connector.connect(
    host="localhost",
    user="root",
    password="iop890890",
    database="servicestore"
)
cursor = db.cursor(dictionary=True)

# --- Email Config ---
app.config['MAIL_SERVER'] = 'smtp.gmail.com'
app.config['MAIL_PORT'] = 587
app.config['MAIL_USE_TLS'] = True
app.config['MAIL_USERNAME'] = 'bsal000777@gmail.com'
app.config['MAIL_PASSWORD'] = 'pgnjxikfhbaxshse'
mail = Mail(app)

# --- File Upload Config ---
app.config['UPLOAD_FOLDER'] = 'static/uploads'

@app.route('/')
def home():
    return render_template('home.html')
@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        email = request.form['email']
        password = request.form['password']
        role = request.form['role']

        try:
            cursor.execute("SELECT * FROM users WHERE email = %s", (email,))
            existing = cursor.fetchone()

            if existing:
                flash('Email already registered.')
                return redirect('/register')

            otp = str(random.randint(100000, 999999))
            cursor.execute(
                "INSERT INTO users (email, password, role, otp, is_verified) VALUES (%s, %s, %s, %s, %s)",
                (email, password, role, otp, False)
            )
            db.commit()

            msg = Message('Your Verification Code', sender=app.config['MAIL_USERNAME'], recipients=[email])
            msg.body = f'Your OTP is {otp}'
            mail.send(msg)

            session['email'] = email
            return redirect('/verify')
        
        except Exception as e:
            db.rollback()
            print(f"Registration Error: {e}")
            flash('An error occurred during registration. Please try again.', 'danger')
            return redirect('/register')

    return render_template('register.html')

@app.route('/verify', methods=['GET', 'POST'])
def verify():
    email = session.get('email')
    if not email:
        return redirect('/register')

    if request.method == 'POST':
        input_otp = request.form['otp']
        cursor.execute("SELECT otp FROM users WHERE email = %s", (email,))
        user = cursor.fetchone()

        if user and user['otp'] == input_otp:
            cursor.execute("UPDATE users SET is_verified = %s WHERE email = %s", (True, email))
            db.commit()
            flash('Email verified successfully! You can now login.')
            return redirect('/login')
        else:
            flash('Incorrect OTP. Try again.')

    return render_template('verify.html')


@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form.get('email').strip()
        password = request.form.get('password').strip()

        print("LOGIN DEBUG - Email:", repr(email))
        print("LOGIN DEBUG - Password:", repr(password))

        # ✅ Hardcoded admin login
        if email == "mainadmin@gmail.com" and password == "admin123":
            session['email'] = email
            session['role'] = 'Admin'
            session['user_id'] = -1  # Dummy ID for admin
            session['profile_complete'] = True
            return redirect('/admin/dashboard')

        # ✅ Otherwise check in DB
        cursor = db.cursor(dictionary=True)
        cursor.execute("SELECT * FROM users WHERE email = %s AND password = %s", (email, password))
        user = cursor.fetchone()
        cursor.close()

        print("LOGIN DEBUG - Fetched user:", user)

        if user:
            if user['is_verified']:
                session['email'] = email
                session['user_id'] = user['id']
                session['role'] = user['role']
                session['profile_complete'] = bool(user.get('name') and user.get('dob') and user.get('address'))
                return redirect('/dashboard')
            else:
                flash('Please verify your email first.')
                return redirect('/verify')
        else:
            flash('Invalid login details.')
            return redirect('/login')

    return render_template('login.html')


@app.route('/dashboard')
def dashboard():
    if 'email' not in session:
        return redirect('/login')

    role = session.get('role')

    if role == 'Service Provider':
        return redirect('/provider/dashboard')
    elif role == 'User':
        return redirect('/user/dashboard')
    elif role == 'Admin':
        return redirect('/admin/dashboard')
    else:
        flash("Invalid role detected.")
        return redirect('/login')

@app.route('/logout')
def logout():
    session.clear()
    return redirect('/login')
# --- Admin Dashboard Route ---
@app.route('/admin/dashboard')
def admin_dashboard():
    if 'email' not in session or session.get('role') != 'Admin':
        flash('Access denied.')
        return redirect('/login')

    cursor = db.cursor(dictionary=True)

    # Total counts
    cursor.execute("SELECT COUNT(*) AS total_users FROM users WHERE role='User'")
    total_users = cursor.fetchone()['total_users']

    cursor.execute("SELECT COUNT(*) AS total_providers FROM users WHERE role='Service Provider'")
    total_providers = cursor.fetchone()['total_providers']

    cursor.execute("SELECT COUNT(*) AS total_services FROM services")
    total_services = cursor.fetchone()['total_services']

    cursor.execute("SELECT COUNT(*) AS total_bookings FROM bookings")
    total_bookings = cursor.fetchone()['total_bookings']

    # Users with phone
    cursor.execute("SELECT id, email, phone FROM users WHERE role='User'")
    users = cursor.fetchall()

    # Providers with phone
    cursor.execute("SELECT id, email, phone FROM users WHERE role='Service Provider'")
    providers = cursor.fetchall()

    # Booking list
    cursor.execute("""
        SELECT 
            b.id AS booking_id, b.status, b.utr, b.user_email, 
            s.title AS service_title,
            u.phone AS user_phone
        FROM bookings b
        JOIN services s ON b.service_id = s.id
        JOIN users u ON b.user_email = u.email
        ORDER BY b.id DESC
    """)
    bookings = cursor.fetchall()

    return render_template("admin_dashboard.html",
                           total_users=total_users,
                           total_providers=total_providers,
                           total_services=total_services,
                           total_bookings=total_bookings,
                           users=users,
                           providers=providers,
                           bookings=bookings)


# --- Delete User ---
# --- Delete User ---


# --- Confirm Booking ---
@app.route('/admin/confirm_booking/<int:booking_id>')
def confirm_booking(booking_id):
    if 'email' not in session or session.get('role') != 'Admin':
        flash('Access denied.')
        return redirect('/login')

    cursor.execute("UPDATE bookings SET status = 'Confirmed' WHERE id = %s", (booking_id,))
    db.commit()
    flash("Booking confirmed.")
    return redirect(url_for('admin_dashboard'))

# --- Reject Booking ---

@app.route('/provider/dashboard')
def provider_dashboard():
    if 'email' not in session or session.get('role') != 'Service Provider':
        flash('Access denied.')
        return redirect('/login')

    email = session['email']
    cursor = db.cursor(dictionary=True)

    # Get provider info including phone 👇
    cursor.execute("SELECT * FROM users WHERE email = %s AND role = %s", (email, 'Service Provider'))
    provider = cursor.fetchone()
    if not provider:
        flash("Provider not found.")
        return redirect('/login')

    # Get provider's services
    cursor.execute("SELECT * FROM services WHERE provider_email = %s", (email,))
    services = cursor.fetchall()

    # Get bookings
    cursor.execute("""
        SELECT b.id, u.name AS user_name, s.title AS service_name, b.status
        FROM bookings b
        JOIN users u ON b.user_email = u.email
        JOIN services s ON b.service_id = s.id
        WHERE s.provider_email = %s
    """, (email,))
    bookings = cursor.fetchall()

    # Get reviews
    cursor.execute("""
        SELECT r.rating, r.comment, u.name AS user_name
        FROM reviews r
        JOIN users u ON r.user_id = u.id
        JOIN services s ON r.service_id = s.id
        WHERE s.provider_email = %s
    """, (email,))
    reviews = cursor.fetchall()

    total_rating = sum([review['rating'] for review in reviews]) if reviews else 0
    avg_rating = round(total_rating / len(reviews), 1) if reviews else 0.0

    return render_template("provider_dashboard.html",
        provider=provider,
        provider_name=provider.get('name'),
        provider_dob=provider.get('dob'),
        provider_address=provider.get('address'),
        provider_phone=provider.get('phone'),  # ✅ Add this line
        provider_image=provider.get('profile_image'),
        total_services=len(services),
        total_bookings=len(bookings),
        avg_rating=avg_rating,
        provider_services=services,
        booking_requests=bookings,
        reviews=reviews,
        show_popup=not session.get('profile_complete', False)
    )
@app.route('/user/dashboard')
def user_dashboard():
    if 'email' not in session or session.get('role') != 'User':
        return redirect('/login')

    email = session['email']
    cursor = db.cursor(dictionary=True)

    # ✅ Explicitly select all required fields including phone
    cursor.execute("""
        SELECT name, email, dob, address, profile_image, phone
        FROM users
        WHERE email = %s
    """, (email,))
    user = cursor.fetchone()

    if not user:
        flash("User not found.")
        return redirect('/login')

    # ✅ Get all available services
    cursor.execute("SELECT * FROM services")
    services = cursor.fetchall()

    # ✅ Get average rating per service
    cursor.execute("""
        SELECT service_id, ROUND(AVG(rating), 1) as avg_rating 
        FROM reviews 
        GROUP BY service_id
    """)
    rating_data = cursor.fetchall()
    avg_ratings = {r['service_id']: r['avg_rating'] for r in rating_data}

    # ✅ Get reviews per service
    cursor.execute("""
        SELECT r.service_id, r.rating, r.comment, u.name as user_name
        FROM reviews r
        JOIN users u ON r.user_id = u.id
    """)
    all_reviews = cursor.fetchall()
    reviews_by_service = {}
    for review in all_reviews:
        reviews_by_service.setdefault(review['service_id'], []).append(review)

    return render_template('user_dashboard.html',
        user_name=user['name'],
        user_email=user['email'],
        user_image=user['profile_image'],
        user_dob=user['dob'],
        user_address=user['address'],
        user_phone=user['phone'],  # ✅ fixed KeyError by ensuring it's selected
        services=services,
        avg_ratings=avg_ratings,
        reviews_by_service=reviews_by_service
    )
    
    
@app.route('/debug_users')
def debug_users():
    cursor = db.cursor(dictionary=True)
    cursor.execute("SELECT id, email, phone FROM users")
    rows = cursor.fetchall()
    return str(rows)




@app.route('/add_service', methods=['POST'])
def add_service():
    if 'email' not in session:
        return redirect('/login')

    title = request.form['title']
    description = request.form['description']
    category = request.form['category']
    price = request.form['price']
    duration = request.form['duration']
    available_days = request.form['available_days']
    instant_booking = 'instant_booking' in request.form
    image = request.files['service_image']

    filename = None
    if image and image.filename:
        filename = secure_filename(image.filename)
        image.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))

    email = session['email']

    cursor.execute("""
        INSERT INTO services (provider_email, title, description, category, price, duration, days_available, image, instant_booking)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
    """, (email, title, description, category, price, duration, available_days, filename, instant_booking))

    db.commit()
    flash("Service added successfully!")
    return redirect('/provider/dashboard')

@app.route('/update_profile', methods=['POST'])
def update_profile():
    if 'user_id' not in session:
        return redirect(url_for('login'))

    user_id = session['user_id']
    role = session.get('role')

    name = request.form['name']
    dob = request.form['dob']
    address = request.form['address']
    phone = request.form['phone']
    profile_pic = request.files['profile_pic']

    filename = None
    if profile_pic and profile_pic.filename != '':
        filename = secure_filename(profile_pic.filename)
        profile_pic.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))

    try:
        update_query = """
        UPDATE users SET name=%s, dob=%s, address=%s, phone=%s{image_clause} WHERE id=%s
        """
        params = [name, dob, address, phone]

        image_clause = ""
        if filename:
            image_clause = ", profile_image=%s"
            params.append(filename)

        params.append(user_id)

        cursor.execute(update_query.format(image_clause=image_clause), tuple(params))
        db.commit()

        # Update session for profile popup check
        session['profile_complete'] = True

        if role == 'Service Provider':
            return redirect(url_for('provider_dashboard'))
        else:
            return redirect(url_for('user_dashboard'))

    except Exception as e:
        traceback.print_exc()
        flash("Something went wrong while updating profile.")
        return redirect(url_for('dashboard'))

@app.route('/edit_service', methods=['POST'])
def edit_service():
    if 'email' not in session:
        return redirect('/login')

    service_id = request.form['id']
    title = request.form['title']
    description = request.form['description']
    category = request.form['category']
    price = request.form['price']
    duration = request.form['duration']
    available_days = request.form['available_days']
    instant_booking = 'instant_booking' in request.form

    filename = None
    image = request.files['service_image']
    if image and image.filename:
        filename = secure_filename(image.filename)
        image.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))

    query = """
    UPDATE services SET title=%s, description=%s, category=%s, price=%s, duration=%s,
        days_available=%s, instant_booking=%s {img_clause}
    WHERE id=%s AND provider_email=%s
    """
    values = [title, description, category, price, duration, available_days, instant_booking]
    img_clause = ""
    if filename:
        img_clause = ", image=%s"
        values.append(filename)
    values.append(service_id)
    values.append(session['email'])

    cursor.execute(query.format(img_clause=img_clause), tuple(values))
    db.commit()
    flash("Service updated successfully.")
    return redirect('/provider/dashboard')



@app.route('/delete_service/<int:id>')
def delete_service(id):
    if 'email' not in session or session.get('role') != 'Service Provider':
        flash("Access denied.")
        return redirect('/login')

    cursor.execute("DELETE FROM services WHERE id = %s AND provider_email = %s", (id, session['email']))
    db.commit()

    flash("Service deleted successfully.")
    return redirect('/provider/dashboard')


@app.route('/add_to_cart/<int:service_id>', methods=['POST'])
def add_to_cart(service_id):
    if 'cart' not in session:
        session['cart'] = []
    
    cart = session['cart']
    if service_id not in cart:
        cart.append(service_id)
    
    session['cart'] = cart
    session.modified = True  # 🔥 Required to save session change
    return redirect(url_for('cart'))

@app.route('/cart')
def cart():
    if 'cart' not in session or not session['cart']:
        return render_template('cart.html', services=[])

    cart_ids = session['cart']
    format_strings = ','.join(['%s'] * len(cart_ids))

    query = f"SELECT * FROM services WHERE id IN ({format_strings})"
    cursor.execute(query, tuple(cart_ids))
    services = cursor.fetchall()

    return render_template('cart.html', services=services)


@app.route('/remove_from_cart/<int:service_id>', methods=['POST'])
def remove_from_cart(service_id):
    if 'cart' in session:
        session['cart'] = [sid for sid in session['cart'] if sid != service_id]
    return redirect(url_for('cart'))









@app.route('/checkout', methods=['POST'])
def checkout():
    if 'email' not in session:
        return redirect(url_for('login'))

    cart = session.get('cart', [])
    if not cart:
        flash("Your cart is empty!")
        return redirect(url_for('cart'))

    email = session['email']
    total = 0

    for service_id in cart:
        cursor.execute("SELECT price FROM services WHERE id = %s", (service_id,))
        row = cursor.fetchone()
        if row:
            total += int(row['price'])

    platform_charge = 20
    total_amount = total + platform_charge

    # ✅ Your UPI ID and Name
    upi_id = "vishal.k006@ptaxis"
    upi_name = "Vishal Singh"

    # Generate UPI payment link
    upi_link = f"upi://pay?pa={upi_id}&pn={upi_name.replace(' ', '%20')}&am={total_amount}&cu=INR"

    return render_template("upi_checkout.html", upi_link=upi_link, amount=total_amount)







@app.route('/submit_utr', methods=['POST'])
def submit_utr():
    utr = request.form.get('utr')
    email = session.get('email')
    cart = session.get('cart', [])

    # Save to DB for admin to verify
    for service_id in cart:
        cursor.execute("INSERT INTO bookings (user_email, service_id, status, utr) VALUES (%s, %s, %s, %s)",
                       (email, service_id, "Pending", utr))
    db.commit()
    session['cart'] = []

    return redirect(url_for('payment_confirmation'))


@app.route('/payment_success')
def payment_success():
    payment_status = request.args.get('payment_status')

    if not session.get('email') or not session.get('cart'):
        flash("Session expired or no items in cart.")
        return redirect(url_for('user_dashboard'))

    if payment_status != "Credit":
        flash("Payment was not successful.")
        return redirect(url_for('cart'))

    user_id = session['user_id']  # ✅ Now using user_id

    for service_id in session['cart']:
        cursor.execute(
            "INSERT INTO bookings (user_id, service_id, status) VALUES (%s, %s, %s)",
            (user_id, service_id, "Confirmed")
        )

    db.commit()
    session['cart'] = []

    return render_template('payment_success.html')

@app.route('/verify_utr', methods=['POST'])
def verify_utr():
    utr = request.form.get('utr')
    if not utr:
        flash("UTR is required.")
        return redirect(url_for('cart'))

    # 🟢 Save UTR and mark payment as pending (you can extend this logic)
    for service_id in session.get('cart', []):
        cursor.execute(
            "INSERT INTO bookings (user_email, service_id, status, utr) VALUES (%s, %s, %s, %s)",
            (session['email'], service_id, "Pending Confirmation", utr)
        )
    db.commit()
    session['cart'] = []

    return render_template("payment_success.html")

@app.route('/mybooking')
def mybooking():
    if 'email' not in session:
        flash("Login required")
        return redirect('/login')

    email = session['email']

    cursor.execute("""
        SELECT 
            b.id AS booking_id,
            s.title AS service_name,
            b.status
        FROM bookings b
        JOIN services s ON b.service_id = s.id
        WHERE b.user_email = %s
        ORDER BY b.id DESC
    """, (email,))

    bookings = cursor.fetchall()
    return render_template("user_mybooking.html", bookings=bookings)



def geocode_address(address):
    url = "https://nominatim.openstreetmap.org/search"
    params = {'q': address, 'format': 'json'}
    headers = {'User-Agent': 'ServiceHub App'}
    response = requests.get(url, params=params, headers=headers)
    data = response.json()
    if data:
        return float(data[0]['lat']), float(data[0]['lon'])
    return None, None

@app.route('/order-details/<int:booking_id>')
def order_details(booking_id):
    if 'email' not in session:
        return redirect('/login')

    cursor = db.cursor(dictionary=True)
    cursor.execute("""
    SELECT 
        bookings.id AS booking_id,
        services.title AS service_title,
        services.category,
        services.price,
        services.duration,
        bookings.status,
        bookings.created_at,
        users.name AS provider_name,
        users.email AS provider_email,
        users.address AS provider_address,
        users.phone AS provider_phone
    FROM bookings
    JOIN services ON bookings.service_id = services.id
    JOIN users ON services.provider_email = users.email
    WHERE bookings.id = %s
""", (booking_id,))

    booking = cursor.fetchone()

    if not booking:
        return "Booking not found", 404

    return render_template("user_order_details.html", booking=booking)


@app.route('/submit-review/<int:booking_id>', methods=['POST'])
def submit_booking_review(booking_id):
    if 'email' not in session:
        return redirect('/login')

    user_email = session['email']
    cursor = db.cursor(dictionary=True)

    cursor.execute("SELECT id FROM users WHERE email = %s", (user_email,))
    user = cursor.fetchone()
    if not user:
        return "User not found", 404

    cursor.execute("SELECT * FROM bookings WHERE id = %s", (booking_id,))
    booking = cursor.fetchone()
    if not booking:
        return "Booking not found", 404

    service_id = booking['service_id']
    user_id = user['id']
    rating = int(request.form['rating'])
    comment = request.form['comment']

    cursor.execute("""
        INSERT INTO reviews (service_id, user_id, rating, comment)
        VALUES (%s, %s, %s, %s)
    """, (service_id, user_id, rating, comment))
    db.commit()
    cursor.close()

    flash("Review submitted successfully!")
    return redirect(url_for('order_details', booking_id=booking_id))


@app.route('/submit-review/service/<int:service_id>', methods=['POST'])
def submit_service_review(service_id):
    if 'email' not in session:
        return redirect('/login')

    user_email = session['email']
    cursor = db.cursor(dictionary=True)

    cursor.execute("SELECT id FROM users WHERE email = %s", (user_email,))
    user = cursor.fetchone()
    if not user:
        flash("User not found.")
        return redirect(url_for('user_dashboard'))

    user_id = user['id']

    cursor.execute("""
        SELECT id FROM bookings 
        WHERE user_email = %s AND service_id = %s AND status = 'Confirmed'
    """, (user_email, service_id))
    booking = cursor.fetchone()

    if not booking:
        flash("You can only review services you have booked and confirmed.")
        return redirect(url_for('user_dashboard'))

    rating = int(request.form['rating'])
    comment = request.form['comment']

    cursor.execute("""
        INSERT INTO reviews (service_id, user_id, rating, comment)
        VALUES (%s, %s, %s, %s)
    """, (service_id, user_id, rating, comment))
    db.commit()
    cursor.close()

    flash("Review submitted successfully.")
    return redirect(url_for('user_dashboard'))

@app.route('/admin/reject_booking/<int:booking_id>')
def reject_booking(booking_id):
    if 'email' not in session or session.get('role') != 'Admin':
        flash('Access denied.')
        return redirect('/login')

    cursor.execute("UPDATE bookings SET status = 'Rejected' WHERE id = %s", (booking_id,))
    db.commit()
    flash("Booking rejected.")
    return redirect(url_for('admin_dashboard'))


@app.route('/provider/order_details/<int:booking_id>')
def provider_order_details(booking_id):
    if 'email' not in session or session.get('role') != 'Service Provider':
        flash('Access denied.')
        return redirect('/login')

    cursor = db.cursor(dictionary=True)
    cursor.execute("""
        SELECT 
            b.*, 
            b.created_at,
            u.name as user_name, 
            u.address as user_address, 
            u.dob as user_dob, 
            u.phone as user_phone,
            s.price as service_price
        FROM bookings b
        JOIN users u ON b.user_email = u.email
        JOIN services s ON b.service_id = s.id
        WHERE b.id = %s AND s.provider_email = %s
    """, (booking_id, session['email']))

    booking = cursor.fetchone()

    if not booking:
        flash("Order not found.")
        return redirect('/provider/dashboard')

    return render_template("provider_order_details.html", booking=booking)



@app.route('/admin/delete_user/<int:user_id>', methods=['POST'])
def delete_user(user_id):
    try:
        # Step 1: Get the email of the user
        cursor.execute("SELECT email FROM users WHERE id = %s", (user_id,))
        user = cursor.fetchone()
        if not user:
            flash("User not found.", "danger")
            return redirect(url_for('admin_dashboard'))
        
        email = user['email']

        # Step 2: Delete by email from related tables
        cursor.execute("DELETE FROM reviews WHERE user_email = %s", (email,))
        cursor.execute("DELETE FROM bookings WHERE user_email = %s", (email,))
        cursor.execute("DELETE FROM cart_item WHERE user_email = %s", (email,))

        # Step 3: Delete from users table
        cursor.execute("DELETE FROM users WHERE id = %s", (user_id,))

        db.commit()
        flash("User deleted successfully.", "success")
    except Exception as e:
        db.rollback()
        flash(f"Error deleting user: {str(e)}", "danger")

    return redirect(url_for('admin_dashboard'))

@app.route('/admin/delete_provider/<int:provider_id>', methods=['POST'])
def delete_provider(provider_id):
    try:
        print(f">> Deleting provider with ID: {provider_id}")

        # Get provider email from users table
        cursor.execute("SELECT email FROM users WHERE id = %s AND role = 'provider'", (provider_id,))
        result = cursor.fetchone()

        if not result:
            flash("Provider not found.", "danger")
            return redirect(url_for('admin_dashboard'))

        provider_email = result['email']

        # Get service IDs created by this provider
        cursor.execute("SELECT id FROM services WHERE provider_email = %s", (provider_email,))
        service_ids = [row['id'] for row in cursor.fetchall()]

        if service_ids:
            service_ids_tuple = tuple(service_ids) if len(service_ids) > 1 else f"({service_ids[0]})"

            # Delete reviews for those services
            cursor.execute(f"DELETE FROM reviews WHERE service_id IN {service_ids_tuple}")

            # Delete bookings for those services
            cursor.execute(f"DELETE FROM bookings WHERE service_id IN {service_ids_tuple}")

            # Delete services
            cursor.execute("DELETE FROM services WHERE provider_email = %s", (provider_email,))

        # Finally, delete provider from users table
        cursor.execute("DELETE FROM users WHERE id = %s AND role = 'provider'", (provider_id,))

        db.commit()
        flash("Provider deleted successfully.", "success")

    except Exception as e:
        db.rollback()
        flash(f"Error while deleting provider: {str(e)}", "danger")

    return redirect(url_for('admin_dashboard'))


@app.route('/forgot-password', methods=['GET', 'POST'])
def forgot_password():
    if request.method == 'POST':
        email = request.form['email']

        # Check if user exists
        cursor.execute("SELECT * FROM users WHERE email = %s", (email,))
        user = cursor.fetchone()
        if not user:
            flash("No user found with this email.", "danger")
            return redirect('/forgot-password')

        # Generate OTP
        otp = str(random.randint(100000, 999999))
        session['reset_email'] = email
        session['reset_otp'] = otp

        # Send OTP via email
        msg = Message('Password Reset OTP', sender=app.config['MAIL_USERNAME'], recipients=[email])
        msg.body = f'Your OTP for password reset is: {otp}'
        mail.send(msg)

        flash("OTP sent to your email.", "info")
        return redirect('/verify-reset')

    return render_template('forgot_password.html')


@app.route('/verify-reset', methods=['GET', 'POST'])
def verify_reset():
    if request.method == 'POST':
        user_otp = request.form['otp']
        if user_otp == session.get('reset_otp'):
            return redirect('/reset-password')
        else:
            flash("Invalid OTP.", "danger")
            return redirect('/verify-reset')

    return render_template('verify_reset.html')
@app.route('/reset-password', methods=['GET', 'POST'])
def reset_password():
    if request.method == 'POST':
        new_password = request.form['password']
        email = session.get('reset_email')

        if email:
            cursor.execute("UPDATE users SET password = %s WHERE email = %s", (new_password, email))
            db.commit()
            session.pop('reset_email', None)
            session.pop('reset_otp', None)
            flash("Password reset successful. Please login.", "success")
            return redirect('/login')
        else:
            flash("Session expired. Try again.", "warning")
            return redirect('/forgot-password')

    return render_template('reset_password.html')


if __name__ == '__main__':
    server = Server(app.wsgi_app)
    server.watch('templates/')
    server.watch('static/css/')
    
    app.run(debug=True)
