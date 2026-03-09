from flask import *
from flask_cors import CORS
import random
import time

app = Flask(__name__)
CORS(app)

# Temporary storage (Use Redis/DB in production)
otp_store = {}

def generate_otp():
    return str(random.randint(100000, 999999))

# Request OTP
@app.route("/request-otp", methods=["POST"]) 
def request_otp():
    data = request.json
    phone = data.get("phone")

    if not phone:
        return jsonify({"message": "Phone number required"}), 400

    otp = generate_otp()

    otp_store[phone] = {
        "otp": otp,
        "expires": time.time() + 120  # 2 minutes expiry
    }

    print(f"OTP for {phone}: {otp}")  # Replace with SMS API

    return jsonify({"message": "OTP sent successfully"}), 200


# Verify OTP
@app.route("/verify-otp", methods=["POST"])
def verify_otp():
    data = request.json
    phone = data.get("phone")
    otp = data.get("otp")

    record = otp_store.get(phone)

    if not record:
        return jsonify({"message": "No OTP requested"}), 400

    if time.time() > record["expires"]:
        return jsonify({"message": "OTP expired"}), 400

    if record["otp"] != otp:
        return jsonify({"message": "Invalid OTP"}), 400

    del otp_store[phone]

    return jsonify({"message": "OTP verified successfully"}), 200


if __name__ == "__main__":
    
    
    app.run(debug=True)