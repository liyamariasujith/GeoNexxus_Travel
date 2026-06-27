from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash

db = SQLAlchemy()

class User(db.Model):
    __tablename__ = 'users'
    
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    name = db.Column(db.String(120), nullable=False)
    bio = db.Column(db.Text, nullable=True)

    trips = db.relationship('Trip', backref='user', lazy=True, cascade="all, delete-orphan")

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

class Trip(db.Model):
    __tablename__ = 'trips'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    destination = db.Column(db.String(120), nullable=False)
    budget = db.Column(db.Float, nullable=False)
    duration_days = db.Column(db.Integer, nullable=False)

    country = db.Column(db.String(120), nullable=True)
    currency_code = db.Column(db.String(10), nullable=True)
    currency_notes = db.Column(db.String(250), nullable=True)
    plug_types = db.Column(db.String(50), nullable=True)

    grounding_data = db.relationship('GroundingData', backref='trip', lazy=True, cascade="all, delete-orphan")

class GroundingData(db.Model):
    __tablename__ = 'grounding_data'
    
    id = db.Column(db.Integer, primary_key=True)
    trip_id = db.Column(db.Integer, db.ForeignKey('trips.id'), nullable=False)
    content_title = db.Column(db.String(200), nullable=False)
    raw_text_content = db.Column(db.Text, nullable=False)
    status = db.Column(db.String(50), nullable=False, default='Verified')

