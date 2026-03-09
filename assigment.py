from flask import *

import os   #import of img from local storage

import pymysql   #connection of flask and mysql DB

app = Flask(__name__)    # flask application

app.config["UPLOAD_FOLDER"] = "images/img"  #where img is to be stored

@app.route("/api/supplements", methods = ["POST"])
def supplements():
    if request.method == "POST":
        name=request.form["name"]
        brand=request.form["brand"]
        dosage=request.form["dosage"]
        ingredients=request.form["ingredients"]
        expiry=request.form["expiry"]
        price=request.form["price"]
        stock=request.form["stock"]
        photo=request.files["photo"]  # photo from files

        filename=photo.filename   #file of the photo

        photo_path=os.path.join(app.config["UPLOAD_FOLDER"], filename)  #file path of the img

        photo.save(photo_path)   #save photo in our location


        connection = pymysql.connect(host = "localhost", user="root", database="online")   #connection of mysql

        cursor = connection.cursor()   #cursor tuple

        sql = "INSERT INTO supplements(name, brand, dosage, ingredients, expiry, price, stock, photo) VALUES (%s, %s, %s, %s,  %s,  %s,  %s,  %s)"  #creating mysql query

        data = (name, brand, dosage, ingredients, expiry, price, stock, filename) #creaating tuple data to recall from form

        cursor.execute(sql,data)   #cursor to excute sql 

        connection.commit()    # commit data to sql




        return jsonify({"message" : "supplements added successfuly"})   #return a msg



app.run(debug=True) #run application