from flask import *
import datetime #date time for otp expiration
import random # to generate otp numbers
from flask_bcrypt import Bcrypt #for password hashing
from flask_sqlalchemy import SQLAlchemy #orm for database interaction

import pymysql  #connenctiion between mysql

app = Flask(__name__) #flask application 

app.config["SECRET_KEY"]= "secret_key" # security purpose

app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///users,db" #database configuration

db=SQLAlchemy(app) # database connection

bycrypt = Bcrypt(app) #intiliazation of bycrypt for password hashing

#user table model

class User(db.Model):

    id=db.Column(db.Integer, primary_key=True)  #primary key for id users

    email=db.Column(db.String(120))#user email must be unique

    password=db.Column(db.String(200))


    #otp table model
    class passwordOTP(db.Model):

        
        id=db.Column(db.Integer, primary_key=True)  #primary key for id users

        user_id = db.Column(db.Integer)

        otp=db.Column(db.String(6)) #generated otp code 

        expires_at =db.Column(db.DateTime)


@app.route("/api/forgot_password", methods=["POST"])
def forgot_password():
    data = request.json() # get json request body
    email= data.get("email") # email from request

    user= User.query.filter_by (email=email).first() #check if user exist in the db

    #if user is not found return a message
    if not user:
        return jsonify({"message": "if email exist, otp sent"})
    
    otp=str(random.randint(100000,999999))  #to generate a 6 random otp digit

    expires=datetime.datetime.utcnow() + datetime.timedelta(minutes=2)  #expiration time of the otp

    otp_record= forgot_password(email=email, otp=otp, expires_at=expires)  #create otp tostore in database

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
    data = request.json
    email = data.get("email")
    otp = data.get("otp")
    new_password = data.get(new_password)

    otp_record = new_password.query.filter_by(email=email, otp=otp).first()

    if not otp_record:
        return jsonify({"message": "invalid otp"}), 400
    
    if otp_record.expires_at < datetime.datetime.utcnow():
        return jsonify({"message": "otp exipered"})
    
    user= user.query.filter_by(email=email).first()

    hashed_password = Bcrypt.generate_passsword_hashed(new_password).decode("utf-8")

    user = hashed_password

    db.session.delete(otp_record)
    db.session.commit()

    return jsonify({"message": "password reset sucessfully"})



if __name__ == "__main__":

   # with app.app_context():
        #bd.create_all()





    #run the application
    app.run(debug=True)