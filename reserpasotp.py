from flask import *
import datetime #date time for otp expiration
import random # to generate otp numbers
from flask_bcrypt import Bcrypt #for password hashing
from flask_sqlalchemy import SQLAlchemy #orm for database interaction

import pymysql  #connenctiion between mysql

app = Flask(__name__) #flask application 

app.config["SECRET_KEY"]= "secret_key" # security purpose

#database configuration
app.config["SQLALCHEMY_DATABASE_URI"] = "mysql+pymysql://root:@localhost/sokogardenonline"

app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

db=SQLAlchemy(app) # database connection

bcrypt = Bcrypt(app) #intiliazation of bycrypt for password hashing


#user table model
class User(db.Model):

    id=db.Column(db.Integer, primary_key=True)  #primary key for id users

    email=db.Column(db.String(120), unique=True)#user email must be unique

    password=db.Column(db.String(200))


#otp table model
class PasswordOTP(db.Model):

    id=db.Column(db.Integer, primary_key=True)  #primary key for id users

    user_id = db.Column(db.Integer)

    otp=db.Column(db.String(6)) #generated otp code 

    expires_at =db.Column(db.DateTime)



@app.route("/api/forgot_password", methods=["POST"])
def forgot_password():

    data = request.get_json() # get json request body

    email= data.get("email") # email from request

    user= User.query.filter_by(email=email).first() #check if user exist in the db

    #if user is not found return a message
    if not user:
        return jsonify({"message": "email not found"}),404
    
    otp=str(random.randint(100000,999999))  #to generate a 6 random otp digit

    expires=datetime.datetime.utcnow() + datetime.timedelta(minutes=2)  #expiration time of the otp

    #create otp to store in database
    otp_record= PasswordOTP(user_id=user.id, otp=otp, expires_at=expires)

    db.session.add(otp_record)  #otp record to the database session

    db.session.commit()

    #establish a connection btwn flask and mysql
    connection = pymysql.connect(host="localhost", user="root", password="", database="sokogardenonline")

    #create a tuple tha will hold the data from the form
    data = (email)

    #commit the changes to the database
    connection.commit()

    print("otp:", otp) # send otp via email{prints in console}

    return jsonify({"message": "otp sent to email"})




#reset password by otp
@app.route("/api/reset_password", methods=["POST"])
def reset_password():

    data = request.get_json()

    email = data.get("email")

    otp = data.get("otp")

    new_password = data.get("new_password")

    user= User.query.filter_by(email=email).first()

    if not user:
        return jsonify({"message": "user not found"}),404

    otp_record = PasswordOTP.query.filter_by(user_id=user.id, otp=otp).first()

    if not otp_record:
        return jsonify({"message": "invalid otp"}), 400
    
    if otp_record.expires_at < datetime.datetime.utcnow():
        return jsonify({"message": "otp exipered"})
    
    hashed_password = bcrypt.generate_password_hash(new_password).decode("utf-8")

    user.password = hashed_password

    db.session.delete(otp_record)

    db.session.commit()

    return jsonify({"message": "password reset sucessfully"})



if __name__ == "__main__":

    with app.app_context():
        db.create_all()

    #run the application
    app.run(debug=True)