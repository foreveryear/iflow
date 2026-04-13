import mysql.connector
from datetime import datetime

def log_action(operator_id, operator_name, operator_role, operate_type, operate_content, operate_result):
    conn = mysql.connector.connect(
        host='localhost',
        user='root',
        password='123456',
        database='ecommerce_review'
    )
    cursor = conn.cursor()
    cursor.execute('''INSERT INTO system_log (operator_id, operator_name, operator_role, operate_time, operate_type, operate_content, operate_result)
                     VALUES (%s, %s, %s, %s, %s, %s, %s)''',
                   (operator_id, operator_name, operator_role, datetime.now(), operate_type, operate_content, operate_result))
    conn.commit()
    conn.close()
