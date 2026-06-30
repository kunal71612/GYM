"""
FORGE FITNESS — Premium Luxury Gym
Flask Backend Application

Handles:
  - Serving the frontend via Jinja2 templates
  - Contact form submission via Formspree
  - Newsletter subscription via Formspree
  - Membership inquiry API
  - Free trial booking API
  - Admin dashboard for submissions

Uses Formspree as the form backend/database.
"""

import os
import json
import logging
from datetime import datetime
from functools import wraps

import requests
from flask import (
    Flask,
    render_template,
    request,
    jsonify,
    redirect,
    url_for,
    flash,
    session,
)

# ─────────────────────────────────────────────────────────
# Configuration
# ─────────────────────────────────────────────────────────

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "forge-fitness-secret-key-change-in-production")

# Formspree Configuration
# Replace these with your actual Formspree form IDs
# Create forms at https://formspree.io — one for each type
FORMSPREE_CONTACT_ID = os.environ.get("FORMSPREE_CONTACT_ID", "xnjkbwjw")
FORMSPREE_NEWSLETTER_ID = os.environ.get("FORMSPREE_NEWSLETTER_ID", "YOUR_NEWSLETTER_FORM_ID")
FORMSPREE_MEMBERSHIP_ID = os.environ.get("FORMSPREE_MEMBERSHIP_ID", "YOUR_MEMBERSHIP_FORM_ID")
FORMSPREE_TRIAL_ID = os.environ.get("FORMSPREE_TRIAL_ID", "YOUR_TRIAL_FORM_ID")

FORMSPREE_BASE_URL = "https://formspree.io/f"

# Logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
)
logger = logging.getLogger(__name__)


# ─────────────────────────────────────────────────────────
# Helpers
# ─────────────────────────────────────────────────────────

def submit_to_formspree(form_id: str, data: dict) -> dict:
    """
    Submit form data to Formspree.

    Args:
        form_id: The Formspree form endpoint ID.
        data: Dictionary of form fields to submit.

    Returns:
        dict with 'success' (bool) and 'message' (str).
    """
    url = f"{FORMSPREE_BASE_URL}/{form_id}"
    headers = {
        "Accept": "application/json",
        "Content-Type": "application/json",
    }

    # Add metadata
    data["_submitted_at"] = datetime.now().isoformat()

    try:
        response = requests.post(url, json=data, headers=headers, timeout=10)

        if response.status_code in (200, 201, 202):
            logger.info(f"Formspree submission successful to form {form_id}")
            return {"success": True, "message": "Submission successful!"}
        else:
            error_msg = response.json().get("error", "Unknown error")
            logger.error(f"Formspree error ({response.status_code}): {error_msg}")
            return {"success": False, "message": f"Submission failed: {error_msg}"}

    except requests.exceptions.Timeout:
        logger.error("Formspree request timed out")
        return {"success": False, "message": "Request timed out. Please try again."}
    except requests.exceptions.ConnectionError:
        logger.error("Could not connect to Formspree")
        return {"success": False, "message": "Connection error. Please try again."}
    except Exception as e:
        logger.error(f"Unexpected error: {str(e)}")
        return {"success": False, "message": "An unexpected error occurred."}


def validate_email(email: str) -> bool:
    """Basic email validation."""
    import re
    pattern = r"^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$"
    return bool(re.match(pattern, email))


def validate_phone(phone: str) -> bool:
    """Basic phone validation — allows digits, spaces, dashes, parens, plus."""
    import re
    if not phone:
        return True  # Phone is optional
    pattern = r"^[\d\s\-\+\(\)]{7,20}$"
    return bool(re.match(pattern, phone))


# ─────────────────────────────────────────────────────────
# Routes — Pages
# ─────────────────────────────────────────────────────────

@app.route("/")
def home():
    """Serve the main landing page."""
    return render_template("index.html")


@app.route("/thank-you")
def thank_you():
    """Thank-you page after form submission."""
    return render_template("thank_you.html")


# ─────────────────────────────────────────────────────────
# Routes — API Endpoints
# ─────────────────────────────────────────────────────────

@app.route("/api/contact", methods=["POST"])
def api_contact():
    """
    Handle contact form submissions.
    Validates input and forwards to Formspree.
    """
    data = request.get_json() if request.is_json else request.form.to_dict()

    # Validation
    errors = []
    if not data.get("firstName", "").strip():
        errors.append("First name is required.")
    if not data.get("lastName", "").strip():
        errors.append("Last name is required.")
    if not data.get("email", "").strip():
        errors.append("Email is required.")
    elif not validate_email(data["email"]):
        errors.append("Please enter a valid email address.")
    if data.get("phone") and not validate_phone(data["phone"]):
        errors.append("Please enter a valid phone number.")

    if errors:
        return jsonify({"success": False, "errors": errors}), 400

    # Build submission payload
    payload = {
        "_subject": f"New Contact from {data['firstName']} {data['lastName']}",
        "First Name": data["firstName"].strip(),
        "Last Name": data["lastName"].strip(),
        "Email": data["email"].strip(),
        "Phone": data.get("phone", "").strip() or "Not provided",
        "Interest": data.get("interest", "").strip() or "General inquiry",
        "Message": data.get("message", "").strip() or "No message provided",
        "_source": "Forge Fitness Website — Contact Form",
    }

    result = submit_to_formspree(FORMSPREE_CONTACT_ID, payload)

    status_code = 200 if result["success"] else 500
    return jsonify(result), status_code


@app.route("/api/newsletter", methods=["POST"])
def api_newsletter():
    """
    Handle newsletter subscriptions.
    Validates email and forwards to Formspree.
    """
    data = request.get_json() if request.is_json else request.form.to_dict()

    email = data.get("newsletter_email", "").strip() or data.get("email", "").strip()

    if not email:
        return jsonify({"success": False, "errors": ["Email is required."]}), 400
    if not validate_email(email):
        return jsonify({"success": False, "errors": ["Please enter a valid email."]}), 400

    payload = {
        "_subject": "New Newsletter Subscription",
        "Email": email,
        "Subscribed At": datetime.now().strftime("%B %d, %Y at %I:%M %p"),
        "_source": "Forge Fitness Website — Newsletter",
    }

    result = submit_to_formspree(FORMSPREE_NEWSLETTER_ID, payload)

    status_code = 200 if result["success"] else 500
    return jsonify(result), status_code


@app.route("/api/membership", methods=["POST"])
def api_membership():
    """
    Handle membership inquiry submissions.
    """
    data = request.get_json() if request.is_json else request.form.to_dict()

    errors = []
    if not data.get("name", "").strip():
        errors.append("Name is required.")
    if not data.get("email", "").strip():
        errors.append("Email is required.")
    elif not validate_email(data["email"]):
        errors.append("Please enter a valid email address.")
    if not data.get("plan", "").strip():
        errors.append("Please select a membership plan.")

    if errors:
        return jsonify({"success": False, "errors": errors}), 400

    payload = {
        "_subject": f"Membership Inquiry — {data['plan']} Plan",
        "Name": data["name"].strip(),
        "Email": data["email"].strip(),
        "Phone": data.get("phone", "").strip() or "Not provided",
        "Plan": data["plan"].strip(),
        "Message": data.get("message", "").strip() or "No additional message",
        "_source": "Forge Fitness Website — Membership Inquiry",
    }

    result = submit_to_formspree(FORMSPREE_MEMBERSHIP_ID, payload)

    status_code = 200 if result["success"] else 500
    return jsonify(result), status_code


@app.route("/api/free-trial", methods=["POST"])
def api_free_trial():
    """
    Handle free trial booking requests.
    """
    data = request.get_json() if request.is_json else request.form.to_dict()

    errors = []
    if not data.get("name", "").strip():
        errors.append("Name is required.")
    if not data.get("email", "").strip():
        errors.append("Email is required.")
    elif not validate_email(data["email"]):
        errors.append("Please enter a valid email address.")

    if errors:
        return jsonify({"success": False, "errors": errors}), 400

    payload = {
        "_subject": f"Free Trial Request from {data['name']}",
        "Name": data["name"].strip(),
        "Email": data["email"].strip(),
        "Phone": data.get("phone", "").strip() or "Not provided",
        "Preferred Date": data.get("date", "").strip() or "Flexible",
        "Preferred Time": data.get("time", "").strip() or "Flexible",
        "Fitness Goals": data.get("goals", "").strip() or "Not specified",
        "_source": "Forge Fitness Website — Free Trial Booking",
    }

    result = submit_to_formspree(FORMSPREE_TRIAL_ID, payload)

    status_code = 200 if result["success"] else 500
    return jsonify(result), status_code


# ─────────────────────────────────────────────────────────
# Routes — Health Check
# ─────────────────────────────────────────────────────────

@app.route("/api/health")
def health_check():
    """Health check endpoint for monitoring."""
    return jsonify({
        "status": "healthy",
        "service": "Forge Fitness API",
        "timestamp": datetime.now().isoformat(),
        "version": "1.0.0",
    })


# ─────────────────────────────────────────────────────────
# Error Handlers
# ─────────────────────────────────────────────────────────

@app.errorhandler(404)
def not_found(e):
    """Handle 404 errors — serve the main page."""
    if request.path.startswith("/api/"):
        return jsonify({"error": "Endpoint not found"}), 404
    return render_template("index.html"), 404


@app.errorhandler(500)
def server_error(e):
    """Handle 500 errors."""
    logger.error(f"Internal server error: {str(e)}")
    if request.path.startswith("/api/"):
        return jsonify({"error": "Internal server error"}), 500
    return render_template("index.html"), 500


# ─────────────────────────────────────────────────────────
# Run
# ─────────────────────────────────────────────────────────

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    debug = os.environ.get("FLASK_DEBUG", "true").lower() == "true"

    logger.info(f"🏋️ Forge Fitness server starting on http://localhost:{port}")
    logger.info(f"   Debug mode: {debug}")
    logger.info(f"   Formspree Contact ID: {FORMSPREE_CONTACT_ID}")
    logger.info(f"   Formspree Newsletter ID: {FORMSPREE_NEWSLETTER_ID}")

    app.run(host="0.0.0.0", port=port, debug=debug)
