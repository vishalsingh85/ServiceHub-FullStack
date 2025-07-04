from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()

class Service(db.Model):
    __tablename__ = 'services'

    id = db.Column(db.Integer, primary_key=True)
    provider_email = db.Column(db.String(255))
    name = db.Column(db.String(255))
    description = db.Column(db.Text)
    category = db.Column(db.String(50))
    price = db.Column(db.Integer)
    duration = db.Column(db.Integer)
    available_days = db.Column(db.String(100))
    image = db.Column(db.String(255))
    instant_booking = db.Column(db.Boolean)
    created_at = db.Column(db.DateTime)

    def __repr__(self):
        return f"<Service {self.title}>"
