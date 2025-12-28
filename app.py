from flask import Flask, render_template, request, redirect, session, flash, jsonify
from flask_wtf.csrf import CSRFProtect
from werkzeug.security import generate_password_hash, check_password_hash
import boto3
from decimal import Decimal
from datetime import datetime
import uuid
import os
from dotenv import load_dotenv

load_dotenv()

app = Flask(__name__)
app.secret_key = os.getenv('SECRET_KEY', 'movie-magic-secret-key-2024')
csrf = CSRFProtect(app)

@app.after_request
def add_security_headers(response):
    response.headers['X-Content-Type-Options'] = 'nosniff'
    response.headers['X-Frame-Options'] = 'SAMEORIGIN'
    response.headers['X-XSS-Protection'] = '1; mode=block'
    response.headers['Strict-Transport-Security'] = 'max-age=31536000; includeSubDomains'
    return response

AWS_REGION = os.getenv('AWS_REGION')
AWS_ACCESS_KEY = os.getenv('AWS_ACCESS_KEY_ID')
AWS_SECRET_KEY = os.getenv('AWS_SECRET_ACCESS_KEY')
SNS_TOPIC_ARN = os.getenv('SNS_TOPIC_ARN')

dynamodb = boto3.resource('dynamodb', region_name=AWS_REGION, aws_access_key_id=AWS_ACCESS_KEY, aws_secret_access_key=AWS_SECRET_KEY)
sns = boto3.client('sns', region_name=AWS_REGION, aws_access_key_id=AWS_ACCESS_KEY, aws_secret_access_key=AWS_SECRET_KEY)

users_table = dynamodb.Table(os.getenv('DYNAMODB_USERS_TABLE'))
bookings_table = dynamodb.Table(os.getenv('DYNAMODB_BOOKINGS_TABLE'))

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        email = request.form['email']
        password = request.form['password']
        first_name = request.form['first_name']
        last_name = request.form['last_name']
        phone = request.form['phone']
        
        hashed_password = generate_password_hash(password)
        
        try:
            users_table.put_item(Item={
                'Email': email,
                'Password': hashed_password,
                'FirstName': first_name,
                'LastName': last_name,
                'PhoneNumber': phone,
                'RegistrationDate': datetime.now().isoformat(),
                'LoginCount': 0
            })
            flash('Registration successful! Please login.', 'success')
            return redirect('/login')
        except Exception as e:
            flash(f'Registration failed: {str(e)}', 'error')
    
    return render_template('register.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form['email']
        password = request.form['password']
        
        try:
            response = users_table.get_item(Key={'Email': email})
            
            if 'Item' in response:
                user = response['Item']
                if check_password_hash(user['Password'], password):
                    users_table.update_item(
                        Key={'Email': email},
                        UpdateExpression='SET LoginCount = LoginCount + :inc',
                        ExpressionAttributeValues={':inc': 1}
                    )
                    session['user_email'] = email
                    session['user_name'] = user['FirstName']
                    return redirect('/dashboard')
                else:
                    flash('Invalid password', 'error')
            else:
                flash('User not found', 'error')
        except Exception as e:
            flash(f'Login failed: {str(e)}', 'error')
    
    return render_template('login.html')

@app.route('/dashboard')
def dashboard():
    if 'user_email' not in session:
        return redirect('/login')
    return render_template('dashboard.html', user_name=session['user_name'])

@app.route('/my-bookings')
def my_bookings():
    if 'user_email' not in session:
        return redirect('/login')
    
    try:
        response = bookings_table.scan(
            FilterExpression='Email = :email',
            ExpressionAttributeValues={':email': session['user_email']}
        )
        bookings = response.get('Items', [])
        return render_template('my_bookings.html', bookings=bookings)
    except Exception:
        return render_template('my_bookings.html', bookings=[])

@app.route('/get-reserved-seats')
def get_reserved_seats():
    movie = request.args.get('movie')
    date = request.args.get('date')
    time = request.args.get('time')
    theater = request.args.get('theater')
    
    if not all([movie, date, time, theater]):
        return {"reserved_seats": []}
    
    try:
        response = bookings_table.scan(
            FilterExpression='MovieName = :m AND ShowDate = :d AND ShowTime = :t AND TheaterLocation = :th',
            ExpressionAttributeValues={
                ':m': movie,
                ':d': date,
                ':t': time,
                ':th': theater
            }
        )
        
        reserved = []
        for item in response.get('Items', []):
            seats = item.get('SeatNumbers', '').split(',')
            reserved.extend([s.strip() for s in seats if s.strip()])
        
        return {"reserved_seats": list(set(reserved))}
    except Exception:
        return {"reserved_seats": []}

@app.route('/book-ticket', methods=['GET', 'POST'])
def book_ticket():
    if 'user_email' not in session:
        return redirect('/login')
    
    if request.method == 'POST':
        try:
            booking_id = str(uuid.uuid4())
            email = session['user_email']
            movie_name = request.form['movie_name']
            show_date = request.form['show_date']
            show_time = request.form['show_time']
            seat_numbers = request.form['seat_numbers']
            total_price = Decimal(str(request.form['total_price']))
            theater_location = request.form['theater_location']
            
            # Backend validation for reserved seats
            reserved_response = get_reserved_seats_logic(movie_name, show_date, show_time, theater_location)
            requested_seats = [s.strip() for s in seat_numbers.split(',') if s.strip()]
            
            for seat in requested_seats:
                if seat in reserved_response:
                    flash(f'Seat {seat} is already reserved. Please choose another.', 'error')
                    return redirect('/book-ticket')

            bookings_table.put_item(Item={
                'Booking_id': booking_id,
                'Email': email,
                'MovieName': movie_name,
                'ShowDate': show_date,
                'ShowTime': show_time,
                'SeatNumbers': seat_numbers,
                'TotalPrice': total_price,
                'BookingDate': datetime.now().isoformat(),
                'TheaterLocation': theater_location,
                'NotificationStatus': 'Pending'
            })
            
            # Send email notification
            user_email = session['user_email']
            user_name = session['user_name']
            
            email_subject = f'Movie Magic - Booking Confirmation #{booking_id[:8].upper()}'
            email_message = f"""Dear {user_name},

Your movie booking has been confirmed!

Booking Details:
- Movie: {movie_name}
- Date: {show_date}
- Time: {show_time}
- Seats: {seat_numbers}
- Total Price: ${total_price}
- Theater: {theater_location}
- Booking ID: {booking_id}

Please present this confirmation at the theater entrance.

Thank you for choosing Movie Magic!

Best regards,
The Movie Magic Team"""
            
            notification_status = 'Failed'
            try:
                if SNS_TOPIC_ARN:
                    sns.publish(
                        TopicArn=SNS_TOPIC_ARN,
                        Subject=email_subject,
                        Message=f"BOOKING FOR: {user_email}\\n\\n{email_message}"
                    )
                    notification_status = 'Sent'
            except Exception:
                notification_status = 'Failed'
            
            try:
                bookings_table.update_item(
                    Key={'Booking_id': booking_id, 'Email': email},
                    UpdateExpression='SET NotificationStatus = :status',
                    ExpressionAttributeValues={':status': notification_status}
                )
            except Exception:
                pass
            
            return redirect(f'/tickets/{booking_id}')
        except Exception as e:
            flash(f'Booking failed: {str(e)}', 'error')
    
    return render_template('booking.html')

def get_reserved_seats_logic(movie, date, time, theater):
    try:
        response = bookings_table.scan(
            FilterExpression='MovieName = :m AND ShowDate = :d AND ShowTime = :t AND TheaterLocation = :th',
            ExpressionAttributeValues={
                ':m': movie, ':d': date, ':t': time, ':th': theater
            }
        )
        reserved = []
        for item in response.get('Items', []):
            seats = item.get('SeatNumbers', '').split(',')
            reserved.extend([s.strip() for s in seats if s.strip()])
        return list(set(reserved))
    except:
        return []

@app.route('/tickets/<booking_id>')
def tickets(booking_id):
    if 'user_email' not in session:
        return redirect('/login')
    
    try:
        response = bookings_table.get_item(
            Key={'Booking_id': booking_id, 'Email': session['user_email']}
        )
        if 'Item' in response:
            booking = response['Item']
            return render_template('tickets.html', booking=booking)
        else:
            flash('Booking not found', 'error')
            return redirect('/dashboard')
    except Exception as e:
        flash(f'Error retrieving booking: {str(e)}', 'error')
        return redirect('/dashboard')

@app.route('/logout')
def logout():
    session.clear()
    return redirect('/')

if __name__ == '__main__':
    app.run(
        host=os.getenv('FLASK_HOST', '0.0.0.0'),
        port=int(os.getenv('FLASK_PORT', 5000)),
        debug=os.getenv('FLASK_DEBUG', 'False').lower() == 'true'
    )