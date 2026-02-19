from flask import Flask, request, jsonify
from flask_jwt_extended import (
    JWTManager, create_access_token,
    jwt_required, get_jwt_identity
)
from flask_bcrypt import Bcrypt

app = Flask(__name__)

app.config["JWT_SECRET_KEY"] = "super-secret-key"  # Change in production!
jwt = JWTManager(app)
bcrypt = Bcrypt(app)

# Fake user database
users = {}

# Register route
@app.route("/register", methods=["POST"])
def register():
    data = request.get_json()
    username = data["username"]
    password = bcrypt.generate_password_hash(data["password"]).decode("utf-8")
    
    users[username] = password
    return jsonify(msg="User created"), 201

# Login route
@app.route("/login", methods=["POST"])
def login():
    data = request.get_json()
    username = data["username"]
    password = data["password"]

    if username in users and bcrypt.check_password_hash(users[username], password):
        access_token = create_access_token(identity=username)
        return jsonify(access_token=access_token)

    return jsonify(msg="Bad username or password"), 401

# Protected route
@app.route("/protected", methods=["GET"])
@jwt_required()
def protected():
    current_user = get_jwt_identity()
    return jsonify(logged_in_as=current_user)

if __name__ == "__main__":
    app.run(debug=True)
