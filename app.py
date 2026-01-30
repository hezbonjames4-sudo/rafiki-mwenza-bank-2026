from flask import Flask, render_template, request, redirect, session, url_for
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime, timedelta

app = Flask(__name__)
app.secret_key = "rafiki_secret_advanced"

app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///bank.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
db = SQLAlchemy(app)

# ================= MODELS =================
class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100))
    email = db.Column(db.String(100), unique=True)
    password = db.Column(db.String(200))
    balance = db.Column(db.Float, default=0)
    is_admin = db.Column(db.Boolean, default=False)

class Transaction(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer)
    type = db.Column(db.String(50))
    amount = db.Column(db.Float)
    date = db.Column(db.DateTime, default=datetime.utcnow)

class Loan(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer)
    amount = db.Column(db.Float)
    interest_rate = db.Column(db.Float)
    remaining = db.Column(db.Float)
    status = db.Column(db.String(20))  # Pending / Approved / Repaid / Rejected
    term_months = db.Column(db.Integer)
    applied_on = db.Column(db.DateTime, default=datetime.utcnow)
    due_date = db.Column(db.DateTime)

# ================= ROUTES =================
@app.route("/", methods=["GET","POST"])
def login():
    if request.method == "POST":
        user = User.query.filter_by(email=request.form["email"]).first()
        if user and check_password_hash(user.password, request.form["password"]):
            session["user_id"] = user.id
            if user.is_admin:
                return redirect("/admin")
            return redirect("/dashboard")
    return render_template("login.html")

@app.route("/register", methods=["GET","POST"])
def register():
    if request.method == "POST":
        hashed = generate_password_hash(request.form["password"])
        user = User(
            name=request.form["name"],
            email=request.form["email"],
            password=hashed
        )
        db.session.add(user)
        db.session.commit()
        return redirect("/")
    return render_template("register.html")

# ---------------- DASHBOARD ----------------
@app.route("/dashboard")
def dashboard():
    user = User.query.get(session["user_id"])
    transactions = Transaction.query.filter_by(user_id=user.id).all()
    loan = Loan.query.filter_by(user_id=user.id, status="Approved").first()
    return render_template("dashboard.html", user=user, transactions=transactions, loan=loan)

@app.route("/deposit", methods=["POST"])
def deposit():
    user = User.query.get(session["user_id"])
    amount = float(request.form["amount"])
    user.balance += amount
    db.session.add(Transaction(user_id=user.id, type="Deposit", amount=amount))
    db.session.commit()
    return redirect("/dashboard")

@app.route("/withdraw", methods=["POST"])
def withdraw():
    user = User.query.get(session["user_id"])
    amount = float(request.form["amount"])
    if user.balance >= amount:
        user.balance -= amount
        db.session.add(Transaction(user_id=user.id, type="Withdraw", amount=amount))
        db.session.commit()
    return redirect("/dashboard")

# ---------------- LOAN APPLICATION ----------------
@app.route("/apply_loan", methods=["POST"])
def apply_loan():
    user = User.query.get(session["user_id"])
    principal = float(request.form["amount"])
    term = int(request.form["term"])
    interest = 0.05  # 5% interest rate, could later make dynamic

    # realistic loan limit: 2x balance
    if principal <= user.balance * 2:
        total_loan = principal * (1 + interest)
        loan = Loan(
            user_id=user.id,
            amount=principal,
            interest_rate=interest,
            remaining=total_loan,
            status="Approved",
            term_months=term,
            due_date=datetime.utcnow() + timedelta(days=30*term)
        )
        user.balance += principal
        db.session.add(Transaction(user_id=user.id, type="Loan Approved", amount=principal))
        db.session.add(loan)
        db.session.commit()
    else:
        loan = Loan(
            user_id=user.id,
            amount=principal,
            interest_rate=interest,
            remaining=0,
            status="Rejected",
            term_months=term
        )
        db.session.add(loan)
        db.session.commit()
    return redirect("/dashboard")

# ---------------- LOAN REPAYMENT ----------------
@app.route("/repay_loan", methods=["POST"])
def repay_loan():
    user = User.query.get(session["user_id"])
    loan = Loan.query.filter_by(user_id=user.id, status="Approved").first()
    amount = float(request.form["amount"])

    if loan and user.balance >= amount:
        user.balance -= amount
        loan.remaining -= amount
        db.session.add(Transaction(user_id=user.id, type="Loan Repayment", amount=amount))
        if loan.remaining <= 0:
            loan.status = "Repaid"
            loan.remaining = 0
        db.session.commit()
    return redirect("/dashboard")

# ---------------- ADMIN PANEL ----------------
@app.route("/admin")
def admin_panel():
    admin = User.query.get(session["user_id"])
    if not admin.is_admin:
        return redirect("/")
    users = User.query.all()
    loans = Loan.query.all()
    return render_template("admin.html", users=users, loans=loans)

@app.route("/logout")
def logout():
    session.clear()
    return redirect("/")

# ================= RUN =================
if __name__ == "__main__":
    with app.app_context():
        db.create_all()
        # create default admin if not exists
        if not User.query.filter_by(email="admin@bank.com").first():
            admin = User(
                name="Admin",
                email="admin@bank.com",
                password=generate_password_hash("admin123"),
                is_admin=True
            )
            db.session.add(admin)
            db.session.commit()
    app.run(host="0.0.0.0", port=5000)

