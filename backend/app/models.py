from datetime import datetime, timedelta
import hashlib
import secrets

from flask import current_app
from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash

from app import db, login_manager

ROLES = ("admin", "reporter")
RISK_LEVELS = ("low", "medium", "high")
NEED_TYPES = ("food", "shelter", "medical", "missing_person", "other")
REPORT_STATUS = ("pending", "resolved")
ASSISTANCE_STATUS = ("planned", "in_progress", "delivered")
ALERT_LEVELS = ("watch", "warning", "danger")
ALERT_SOURCES = ("auto", "manual")
NOTIFY_CHANNELS = ("in_app", "email")
CAMPAIGN_STATUS = ("active", "closed")
DONATION_STATUS = ("initiated", "completed", "failed")
PAYMENT_METHODS = ("esewa", "khalti", "test")


class Village(db.Model):
    __tablename__ = "villages"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    district = db.Column(db.String(100), nullable=False)
    latitude = db.Column(db.Float, nullable=False)
    longitude = db.Column(db.Float, nullable=False)
    current_risk = db.Column(db.String(10), default="low", nullable=False)
    last_checked = db.Column(db.DateTime)

    users = db.relationship("User", backref="village", lazy=True)
    readings = db.relationship("RainfallReading", backref="village", lazy=True, cascade="all, delete-orphan")
    reports = db.relationship("ReliefReport", backref="village", lazy=True)
    alerts = db.relationship("Alert", backref="village", lazy=True)
    campaigns = db.relationship("Campaign", backref="village", lazy=True)

    def to_dict(self):
        return {"id": self.id, "name": self.name, "district": self.district,
                "latitude": self.latitude, "longitude": self.longitude,
                "current_risk": self.current_risk}


class User(UserMixin, db.Model):
    __tablename__ = "users"
    id = db.Column(db.Integer, primary_key=True)
    full_name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(20), default="reporter", nullable=False)
    village_id = db.Column(db.Integer, db.ForeignKey("villages.id"), nullable=True)
    is_active = db.Column(db.Boolean, default=True, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    reports = db.relationship("ReliefReport", backref="author", lazy=True)
    reset_tokens = db.relationship("PasswordResetToken", backref="user", lazy=True, cascade="all, delete-orphan")
    notifications = db.relationship("Notification", backref="user", lazy=True, cascade="all, delete-orphan")
    donations = db.relationship("Donation", backref="donor", lazy=True)
    chat_messages = db.relationship("ChatMessage", backref="user", lazy=True, cascade="all, delete-orphan")

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

    @property
    def is_admin(self):
        return self.role == "admin"

    def to_dict(self):
        """Safe to send to the browser: never includes the password hash."""
        return {"id": self.id, "full_name": self.full_name, "email": self.email,
                "role": self.role, "is_active": self.is_active,
                "village_id": self.village_id,
                "village": self.village.name if self.village else None,
                "created_at": self.created_at.isoformat() if self.created_at else None}


class RainfallReading(db.Model):
    __tablename__ = "rainfall_readings"
    id = db.Column(db.Integer, primary_key=True)
    village_id = db.Column(db.Integer, db.ForeignKey("villages.id"), nullable=False)
    rainfall_mm = db.Column(db.Float, nullable=False)
    risk_level = db.Column(db.String(10), nullable=False)
    recorded_at = db.Column(db.DateTime, default=datetime.utcnow)


class ReliefReport(db.Model):
    __tablename__ = "relief_reports"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    village_id = db.Column(db.Integer, db.ForeignKey("villages.id"), nullable=False)
    need_type = db.Column(db.String(20), nullable=False)
    description = db.Column(db.Text, nullable=False)
    urgency = db.Column(db.String(10), nullable=False)
    status = db.Column(db.String(10), default="pending", nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    resolved_at = db.Column(db.DateTime)

    assistance = db.relationship("ReliefAssistance", backref="report", lazy=True, cascade="all, delete-orphan")


class PasswordResetToken(db.Model):
    __tablename__ = "password_reset_tokens"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    token_hash = db.Column(db.String(255), nullable=False, index=True)
    expires_at = db.Column(db.DateTime, nullable=False)
    used = db.Column(db.Boolean, default=False, nullable=False)

    @staticmethod
    def hash_token(raw):
        return hashlib.sha256(raw.encode()).hexdigest()

    @classmethod
    def issue(cls, user):
        """Create a token, store only its hash, and return the raw token."""
        raw = secrets.token_urlsafe(32)
        minutes = current_app.config["RESET_TOKEN_MINUTES"]
        db.session.add(cls(user_id=user.id, token_hash=cls.hash_token(raw),
                           expires_at=datetime.utcnow() + timedelta(minutes=minutes)))
        db.session.commit()
        return raw

    @classmethod
    def find_valid(cls, raw):
        token = cls.query.filter_by(token_hash=cls.hash_token(raw), used=False).first()
        if token and token.expires_at > datetime.utcnow():
            return token
        return None


class ReliefAssistance(db.Model):
    """Help an admin records against a relief report (what was sent, and its progress)."""
    __tablename__ = "relief_assistance"
    id = db.Column(db.Integer, primary_key=True)
    report_id = db.Column(db.Integer, db.ForeignKey("relief_reports.id"), nullable=False)
    admin_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    assistance_type = db.Column(db.String(30), nullable=False)
    notes = db.Column(db.Text)
    status = db.Column(db.String(15), default="planned", nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    admin = db.relationship("User", foreign_keys=[admin_id])


class Alert(db.Model):
    """A flood warning for a village. Created automatically from rainfall risk or manually by an admin."""
    __tablename__ = "alerts"
    id = db.Column(db.Integer, primary_key=True)
    village_id = db.Column(db.Integer, db.ForeignKey("villages.id"), nullable=False)
    created_by = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)  # null = created by the system
    level = db.Column(db.String(10), nullable=False)
    message = db.Column(db.Text, nullable=False)
    source = db.Column(db.String(10), default="auto", nullable=False)
    is_active = db.Column(db.Boolean, default=True, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    notifications = db.relationship("Notification", backref="alert", lazy=True, cascade="all, delete-orphan")


class Notification(db.Model):
    """One delivery of an alert to one user (in the app or by email)."""
    __tablename__ = "notifications"
    id = db.Column(db.Integer, primary_key=True)
    alert_id = db.Column(db.Integer, db.ForeignKey("alerts.id"), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    channel = db.Column(db.String(10), default="in_app", nullable=False)
    is_read = db.Column(db.Boolean, default=False, nullable=False)
    sent_at = db.Column(db.DateTime, default=datetime.utcnow)


class Campaign(db.Model):
    """A fundraising campaign created by an admin (for example, flood relief for one village)."""
    __tablename__ = "campaigns"
    id = db.Column(db.Integer, primary_key=True)
    created_by = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    village_id = db.Column(db.Integer, db.ForeignKey("villages.id"), nullable=True)
    title = db.Column(db.String(150), nullable=False)
    description = db.Column(db.Text)
    goal_amount = db.Column(db.Numeric(10, 2), nullable=False)
    status = db.Column(db.String(10), default="active", nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    donations = db.relationship("Donation", backref="campaign", lazy=True)
    creator = db.relationship("User", foreign_keys=[created_by])


class Donation(db.Model):
    """A donation. Test (sandbox) payments only: no card details are ever stored."""
    __tablename__ = "donations"
    id = db.Column(db.Integer, primary_key=True)
    campaign_id = db.Column(db.Integer, db.ForeignKey("campaigns.id"), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    amount = db.Column(db.Numeric(10, 2), nullable=False)
    payment_method = db.Column(db.String(15), default="test", nullable=False)
    transaction_ref = db.Column(db.String(80))
    status = db.Column(db.String(12), default="initiated", nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class ChatMessage(db.Model):
    """Messages between a user and the AI chatbot."""
    __tablename__ = "chat_messages"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    sender = db.Column(db.String(10), nullable=False)  # "user" or "assistant"
    message = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


@login_manager.user_loader
def load_user(user_id):
    return db.session.get(User, int(user_id))
