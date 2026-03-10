# Run this file to run the app
# Run : "pip install -r requirements.txt" to install dependencies
# python app.py

from flask import Flask, render_template, request, redirect, url_for, flash, session
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash
import datetime
import os
from dotenv import load_dotenv
load_dotenv()

app = Flask(__name__)
app.config['SECRET_KEY'] = os.getenv('SECRET_KEY')
app.config['SQLALCHEMY_DATABASE_URI'] = os.getenv('SQLALCHEMY_DATABASE_URI')
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = os.getenv('SQLALCHEMY_TRACK_MODIFICATIONS')
db = SQLAlchemy(app)

class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password = db.Column(db.String(120), nullable=False)
    is_admin = db.Column(db.Boolean, default=False)

class ParkingLot(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    total_spots = db.Column(db.Integer, nullable=False)
    price_per_hour = db.Column(db.Float, nullable=False)

class ParkingSpot(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    lot_id = db.Column(db.Integer, db.ForeignKey('parking_lot.id'), nullable=False)
    is_occupied = db.Column(db.Boolean, default=False)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=True)
    booking_time = db.Column(db.DateTime, nullable=True)

with app.app_context():
    db.create_all()

    if not User.query.filter_by(username='srivatsan').first():
        admin = User(username='srivatsan', password=generate_password_hash('srivatsan123'), is_admin=True)
        db.session.add(admin)


    if ParkingLot.query.count() == 0:
        Lot = ParkingLot(name="Vatsan Lot", total_spots=50, price_per_hour=20.0)
        SRMLot = ParkingLot(name="Sri Lot", total_spots=75, price_per_hour=25.0)
        db.session.add_all([Lot, SRMLot])
        db.session.commit()
        
        for lot in [Lot, SRMLot]:
            for _ in range(lot.total_spots):
                spot = ParkingSpot(lot_id=lot.id)
                db.session.add(spot)
        db.session.commit()

    db.session.commit()


@app.route('/')
def index():
    return render_template('index.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        if User.query.filter_by(username=username).first():
            flash('Username already exists!')
            return redirect(url_for('register'))
        user = User(username=username, password=generate_password_hash(password))
        db.session.add(user)
        db.session.commit()
        flash('Registration successful! Please login.')
        return redirect(url_for('login'))
    return render_template('register.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        user = User.query.filter_by(username=username).first()
        if user and check_password_hash(user.password, password):
            session['user_id'] = user.id
            session['is_admin'] = user.is_admin
            flash('Login successful!')
            return redirect(url_for('dashboard'))
        flash('Invalid credentials!')
    return render_template('login.html')

@app.route('/logout')
def logout():
    session.pop('user_id', None)
    session.pop('is_admin', None)
    flash('Logged out successfully!')
    return redirect(url_for('index'))

@app.route('/dashboard')
def dashboard():
    if 'user_id' not in session:
        flash('Please login first!')
        return redirect(url_for('login'))

    if session.get('is_admin'):
        lots = ParkingLot.query.all()
        lot_details = []
        for lot in lots:
            spots = ParkingSpot.query.filter_by(lot_id=lot.id).all()
            occupied = sum(1 for spot in spots if spot.is_occupied)
            lot_details.append({
                'id': lot.id,
                'name': lot.name,
                'total_spots': lot.total_spots,
                'occupied': occupied,
                'price': lot.price_per_hour
            })
        return render_template('admin_page.html', lots=lot_details)
    
    else:
        lots = ParkingLot.query.all()
        booked_spots = ParkingSpot.query.filter_by(user_id=session['user_id'], is_occupied=True).all()

        lot_map = {lot.id: lot for lot in lots}

        return render_template(
            'user_page.html',
            lots=lots,
            booked_spots=booked_spots,
            lot_map=lot_map
        )
        
@app.route('/create_parking_lot', methods=['GET', 'POST'])
def create_parking_lot():
    if 'user_id' not in session or not session.get('is_admin'):
        flash('Unauthorized access!')
        return redirect(url_for('login'))
    
    if request.method == 'POST':
        name = request.form['name']
        total_spots = int(request.form['total_spots'])
        price_per_hour = float(request.form['price'])
        
        lot = ParkingLot(name=name, total_spots=total_spots, price_per_hour=price_per_hour)
        db.session.add(lot)
        db.session.commit()
        
        for _ in range(total_spots):
            spot = ParkingSpot(lot_id=lot.id)
            db.session.add(spot)
        db.session.commit()
        
        flash('Parking lot created successfully!')
        return redirect(url_for('dashboard'))
    
    return render_template('create_parking_lot.html')

@app.route('/edit_lot/<int:lot_id>', methods=['GET', 'POST'])
def edit_lot(lot_id):
    if 'user_id' not in session or not session.get('is_admin'):
        flash('Unauthorized access!')
        return redirect(url_for('login'))
    
    lot = ParkingLot.query.get_or_404(lot_id)
    if request.method == 'POST':
        new_spots = int(request.form['total_spots'])
        lot.name = request.form['name']
        lot.price_per_hour = float(request.form['price'])
        
        current_spots = ParkingSpot.query.filter_by(lot_id=lot.id).count()
        if new_spots > current_spots:
            for _ in range(new_spots - current_spots):
                spot = ParkingSpot(lot_id=lot.id)
                db.session.add(spot)
        elif new_spots < current_spots:
            spots_to_remove = ParkingSpot.query.filter_by(lot_id=lot.id, is_occupied=False).limit(current_spots - new_spots).all()
            for spot in spots_to_remove:
                db.session.delete(spot)
        
        lot.total_spots = new_spots
        db.session.commit()
        flash('Parking lot updated successfully!')
        return redirect(url_for('dashboard'))
    
    return render_template('edit_lot.html', lot=lot)

@app.route('/delete_lot/<int:lot_id>')
def delete_lot(lot_id):
    if 'user_id' not in session or not session.get('is_admin'):
        flash('Unauthorized access!')
        return redirect(url_for('login'))
    
    lot = ParkingLot.query.get_or_404(lot_id)
    ParkingSpot.query.filter_by(lot_id=lot.id).delete()
    db.session.delete(lot)
    db.session.commit()
    flash('Parking lot deleted successfully!')
    return redirect(url_for('dashboard'))

@app.route('/book_spot/<int:lot_id>', methods=['POST'])
def book_spot(lot_id):
    if 'user_id' not in session or session.get('is_admin'):
        flash('Unauthorized access!')
        return redirect(url_for('login'))
    
    spot = ParkingSpot.query.filter_by(lot_id=lot_id, is_occupied=False).first()
    if spot:
        spot.is_occupied = True
        spot.user_id = session['user_id']
        spot.booking_time = datetime.datetime.now()
        db.session.commit()
        flash('Parking spot booked successfully!')
    else:
        flash('No available spots in this lot!')
    return redirect(url_for('dashboard'))

@app.route('/release_spot/<int:spot_id>')
def release_spot(spot_id):
    if 'user_id' not in session or session.get('is_admin'):
        flash('Unauthorized access!')
        return redirect(url_for('login'))
    
    spot = ParkingSpot.query.get_or_404(spot_id)
    if spot.user_id == session['user_id']:
        spot.is_occupied = False
        spot.user_id = None
        spot.booking_time = None
        db.session.commit()
        flash('Parking spot released successfully!')
    else:
        flash('You can only release your own bookings!')
    return redirect(url_for('dashboard'))

@app.route('/select_spot/<int:lot_id>', methods=['GET', 'POST'])
def select_spot(lot_id):
    if 'user_id' not in session:
        flash("Please login first.")
        return redirect(url_for('login'))

    lot = ParkingLot.query.get_or_404(lot_id)
    spots = ParkingSpot.query.filter_by(lot_id=lot.id).order_by(ParkingSpot.id).all()

    if request.method == 'POST':
        selected_spot_id = request.form.get('spot_id')
        spot = ParkingSpot.query.get(int(selected_spot_id))

        if not spot or spot.is_occupied:
            flash("Invalid or already booked spot.")
            return redirect(url_for('select_spot', lot_id=lot_id))

        # Book the spot
        spot.is_occupied = True
        spot.user_id = session['user_id']
        spot.booking_time = datetime.datetime.now()
        db.session.commit()

        flash("Spot booked successfully.")
        return redirect(url_for('dashboard'))

    return render_template('select_spot.html', lot=lot, spots=spots)

if __name__ == '__main__':
    app.run(debug=True)