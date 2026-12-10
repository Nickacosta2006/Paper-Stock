import os

import mysql.connector
from dotenv import load_dotenv

load_dotenv()


def conectar():
    parametros = {
        "host": os.getenv("DB_HOST", "localhost"),
        "port": int(os.getenv("DB_PORT", "3306")),
        "user": os.getenv("DB_USER", "root"),
        "password": os.getenv("DB_PASSWORD", ""),
        "database": os.getenv("DB_NAME", "paperstock"),
        "connection_timeout": 15,
    }

    if os.getenv("DB_SSL", "").lower() == "true":
        parametros["ssl_ca"] = os.getenv(
            "DB_SSL_CA", "/etc/ssl/certs/ca-certificates.crt"
        )
        parametros["ssl_verify_cert"] = True

    con = mysql.connector.connect(**parametros)

    cursor = con.cursor()
    cursor.execute("SET time_zone = '-05:00'")
    cursor.close()

    return con