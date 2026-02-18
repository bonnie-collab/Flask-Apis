#import flask framework
from flask import *

#below we create a web server base application
app = Flask(__name__)

#below we create the home route
#this is mapping / conncecting different resources to different function .// we do this by the help of a decorate

@app.route("/api/home")
def home():
    return jsonify({"message" :  "Home Route accessed" })

#below is a product route
@app.route("/api/products")
def products():
    return jsonify({"message" : "welcome to the products route"})


#below is a route for doing for addition
@app.route("/api/calc", methods=["POST"])
def calculator():
    if request.method == "POST":
        number1= request.form["number1"]
        number2 = request.form["number2"]
        sum = int(number1) + int(number2)

        return jsonify({"the answer is": sum })
    
#below is an Api to calculate principal interest # create a route that is able to calculate the simple interest given the pricipal as 20000, rate as 7% and time as 8 years.
@app.route("/api/si")
def simple_interest():
    p = 2000
    r = 7
    t = 8
    simple_interest = (p * r * t) / 100

    return jsonify({"the principal is": simple_interest})


@app.route("/api/simple_interest", methods=["POST"])
def simple_interest():
    if request.method == "POST":
        p= request.form["p"]
        r= request.method["r"]
        t= request.method["t"]
        simple_interest = float(p) * float(r) * float(t) / 100

        return jsonify(,{"the simple interest is:" simple_interest})












#below we run the application
app.run(debug=True)

  