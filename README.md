# Movie Magic - Smart Movie Ticket Booking System

A cloud-based movie ticket booking platform built with Flask and AWS services.

## Features
- User registration and authentication
- Real-time movie booking with seat selection
- Email notifications via AWS SNS
- Secure password hashing
- Digital ticket generation with QR codes
- Responsive design

## Tech Stack
- **Backend**: Flask (Python)
- **Database**: AWS DynamoDB
- **Notifications**: AWS SNS
- **Hosting**: AWS EC2
- **Security**: IAM roles, Werkzeug password hashing

## Quick Start

### 1. Install Dependencies
```bash
pip install -r requirements.txt
```

### 2. Configure Environment
Copy `.env.production` to `.env` and update with your AWS credentials:
```bash
cp .env.production .env
```

### 3. AWS Setup
- Create DynamoDB tables: `MovieMagic_Users`, `MovieMagic_Bookings`
- Set up SNS topic and email subscription
- Configure IAM permissions

### 4. Run Application
```bash
python app.py
```

## Database Schema

### MovieMagic_Users
- Email (PK), Password, FirstName, LastName, PhoneNumber, RegistrationDate, LoginCount

### MovieMagic_Bookings
- Booking_id (PK), Email (SK), MovieName, ShowDate, ShowTime, SeatNumbers, TotalPrice, BookingDate, NotificationStatus, TheaterLocation

## Production Deployment

### Environment Variables
Ensure all required environment variables are set:
- `AWS_REGION`, `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`
- `SNS_TOPIC_ARN`
- `SECRET_KEY` (use strong random key)
- `DYNAMODB_USERS_TABLE`, `DYNAMODB_BOOKINGS_TABLE`

### Security
- Passwords are hashed with Werkzeug
- CSRF protection enabled
- Security headers configured
- AWS IAM roles for service access

## License
MIT License