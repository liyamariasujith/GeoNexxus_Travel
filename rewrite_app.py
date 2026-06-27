import sys

with open('app.py', 'r') as f:
    content = f.read()

# 1. Remove flask_login import
content = content.replace("from flask_login import LoginManager, login_user, logout_user, login_required, current_user\n", "")

# 2. Remove login manager logic
login_mgr_text = """login_manager = LoginManager()
login_manager.login_view = 'login'
login_manager.init_app(app)

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))
"""
content = content.replace(login_mgr_text, "")

# 3. Modify db.create_all() to include dummy user and get_user()
db_setup_text = """# Setup database tables
with app.app_context():
    db.create_all()"""

new_db_setup_text = """# Setup database tables
with app.app_context():
    db.create_all()
    if not User.query.first():
        default_user = User(username='traveler', name='Traveler', bio='Explorer of the world')
        default_user.set_password('password')
        db.session.add(default_user)
        db.session.commit()

def get_user():
    return User.query.first()"""
content = content.replace(db_setup_text, new_db_setup_text)

# 4. Remove all @login_required
content = content.replace("@login_required\n", "")

# 5. Replace current_user.id
content = content.replace("current_user.id", "get_user().id")

# 6. Replace index route and remove auth routes
start_idx = content.find("@app.route('/')")
end_idx = content.find("@app.route('/trips/new', methods=['POST'])")

old_routes = content[start_idx:end_idx]

new_routes = """@app.route('/')
def index():
    trips = Trip.query.filter_by(user_id=get_user().id).all()
    return render_template('dashboard.html', trips=trips)

"""
content = content.replace(old_routes, new_routes)

with open('app.py', 'w') as f:
    f.write(content)
