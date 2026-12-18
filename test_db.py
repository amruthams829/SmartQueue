import mysql.connector

try:
    db = mysql.connector.connect(
        host="localhost",
        port=3306,
        user="root",
        password="SmartQueue@123",
        database="smartqueue"
    )

    print("MariaDB connected successfully!")

    cursor = db.cursor()

    cursor.execute("SELECT DATABASE()")
    print("Database:", cursor.fetchone()[0])

    cursor.execute("SELECT VERSION()")
    print("Version:", cursor.fetchone()[0])

    cursor.close()
    db.close()

except mysql.connector.Error as error:
    print("Connection failed!")
    print("Error:", error)