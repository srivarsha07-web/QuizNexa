


import os
import sqlite3
import secrets
import time
import json
import random
import smtplib
import ssl
from email.message import EmailMessage

from datetime import datetime, timedelta
from functools import wraps

from flask import (
    Flask, render_template, request, redirect,
    url_for, session, flash, abort, jsonify
)

from werkzeug.security import (
    generate_password_hash,
    check_password_hash
)


# --------------------------------------------------
# APPLICATION CONFIGURATION
# --------------------------------------------------

BASE = os.path.dirname(os.path.abspath(__file__))

DB_PATH = os.path.join(BASE, "database", "quiznexa.db")

app = Flask(__name__)

app.secret_key = os.environ.get("QUIZNEXA_SECRET") or secrets.token_hex(32)

app.config["PERMANENT_SESSION_LIFETIME"] = timedelta(hours=4)
app.config["SESSION_COOKIE_HTTPONLY"] = True
