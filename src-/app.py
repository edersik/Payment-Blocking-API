from flask import Flask, request, jsonify
import cx_Oracle
from dotenv import load_dotenv
import os

load_dotenv()

app = Flask(__name__)

DATABASE_CONFIG = {
    "user": "dashka_user",
    "password": "password123",
    "dsn": "localhost/XEPDB1"  
}

def get_db_connection():
    dsn = os.getenv('DB_DSN', DATABASE_CONFIG['dsn'])
    user = os.getenv('DB_USER', DATABASE_CONFIG['user'])
    password = os.getenv('DB_PASSWORD', DATABASE_CONFIG['password'])
    connection = cx_Oracle.connect(user=user, password=password, dsn=dsn)
    return connection

# Главная страница
@app.route('/')
def home():
    return "Welcome to the Payment Blocking API! Available endpoints: /block, /unblock, /status/<client_id>"

# Блокировка клиента
@app.route('/block', methods=['POST'])
def block_client():
    try:
        data = request.json
        client_id = data.get("client_id")
        block_type = data.get("block_type")

        if not client_id or not block_type:
            return jsonify({"error": "Missing required fields: client_id or block_type"}), 400

        connection = get_db_connection()
        cursor = connection.cursor()

        query = """
        INSERT INTO client_block (client_id, block_type, is_blocked)
        VALUES (:client_id, :block_type, 'Y')
        """
        cursor.execute(query, {"client_id": client_id, "block_type": block_type})
        connection.commit()

        cursor.close()
        connection.close()

        return jsonify({"message": "Client blocked successfully"}), 200

    except cx_Oracle.IntegrityError:
        return jsonify({"error": "Client ID already exists"}), 400

    except cx_Oracle.DatabaseError as e:
        error, = e.args
        return jsonify({"error": error.message}), 500

    except Exception as e:
        return jsonify({"error": str(e)}), 500

# Разблокировка клиента
@app.route('/unblock', methods=['POST'])
def unblock_client():
    data = request.json
    client_id = data.get('client_id')

    if not client_id:
        return jsonify({"error": "client_id is required"}), 400

    try:
        conn = get_db_connection()
        cursor = conn.cursor()

        # Проверка о существовании клиента и типа блокировки
        cursor.execute("""
            SELECT block_type 
            FROM client_block 
            WHERE client_id = :client_id
        """, {"client_id": client_id})
        result = cursor.fetchone()

        if not result:
            return jsonify({"error": f"Client with ID {client_id} does not exist"}), 404

        block_type = result[0]
        if block_type == "fraud":
            return jsonify({"error": "Cannot unblock a client flagged for fraud."}), 403

        # Разблокировка клиента
        cursor.execute("""
            UPDATE client_block
            SET is_blocked = 'N'
            WHERE client_id = :client_id
        """, {"client_id": client_id})
        conn.commit()

        return jsonify({"message": "Client unblocked successfully"})

    except cx_Oracle.DatabaseError as e:
        error, = e.args
        return jsonify({"error": error.message}), 500

    finally:
        if 'cursor' in locals():
            cursor.close()
        if 'conn' in locals():
            conn.close()

# Проверка статуса клиента
@app.route('/status/<client_id>', methods=['GET'])
def check_status(client_id):
    try:
        connection = get_db_connection()
        cursor = connection.cursor()

        query = """
        SELECT is_blocked, block_type 
        FROM client_block 
        WHERE client_id = :client_id
        """
        cursor.execute(query, {"client_id": client_id})
        result = cursor.fetchone()

        cursor.close()
        connection.close()

        if result:
            is_blocked, block_type = result
            response = {
                "client_id": client_id,
                "is_blocked": is_blocked == 'Y', 
                "block_type": block_type
            }
            if block_type == "fraud":
                response["alert"] = "Client is blocked due to suspected fraud."
            elif block_type == "regular":
                response["info"] = "Client is a regular customer."
            elif block_type == "incorrect_details":
                response["info"] = "Client is blocked due to incorrect details."

            return jsonify(response), 200
        else:
            return jsonify({"error": "Client not found"}), 404

    except cx_Oracle.DatabaseError as e:
        error, = e.args
        return jsonify({"error": error.message}), 500

if __name__ == '__main__':
    app.run(debug=True)