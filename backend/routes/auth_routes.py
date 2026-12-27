"""Authentication, API key management, usage metering, and billing endpoints."""

import json
from flask import Blueprint, jsonify, request

from config import STRIPE_SECRET_KEY, STRIPE_WEBHOOK_SECRET
from services.auth_service import (
    PLANS,
    create_api_key,
    delete_api_key,
    get_monthly_usage,
    list_api_keys,
    login_user,
    register_user,
    resolve_request_user,
    upgrade_user_plan,
)

auth_bp = Blueprint("auth", __name__)


@auth_bp.route("/auth/register", methods=["POST"])
def register():
    data = request.get_json(silent=True) or {}
    try:
        user, token = register_user(
            email=data.get("email", ""),
            password=data.get("password", ""),
            name=data.get("name", ""),
        )
        return jsonify({"success": True, "user": user, "token": token}), 201
    except ValueError as exc:
        return jsonify({"success": False, "message": str(exc)}), 400


@auth_bp.route("/auth/login", methods=["POST"])
def login():
    data = request.get_json(silent=True) or {}
    try:
        user, token = login_user(
            email=data.get("email", ""),
            password=data.get("password", ""),
        )
        return jsonify({"success": True, "user": user, "token": token}), 200
    except ValueError as exc:
        return jsonify({"success": False, "message": str(exc)}), 401


@auth_bp.route("/auth/me", methods=["GET"])
def me():
    user = resolve_request_user()
    if not user:
        return jsonify({"success": False, "message": "Unauthorized"}), 401
    usage = get_monthly_usage(user["id"])
    return jsonify({"success": True, "user": user, "usage": usage}), 200


@auth_bp.route("/auth/api-keys", methods=["GET"])
def get_keys():
    user = resolve_request_user()
    if not user:
        return jsonify({"success": False, "message": "Unauthorized"}), 401
    return jsonify({"success": True, "api_keys": list_api_keys(user["id"])}), 200


@auth_bp.route("/auth/api-keys", methods=["POST"])
def add_key():
    user = resolve_request_user()
    if not user:
        return jsonify({"success": False, "message": "Unauthorized"}), 401
    data = request.get_json(silent=True) or {}
    try:
        created = create_api_key(user["id"], name=data.get("name", "CI / CLI Key"))
        return jsonify({"success": True, "api_key": created}), 201
    except ValueError as exc:
        return jsonify({"success": False, "message": str(exc)}), 400


@auth_bp.route("/auth/api-keys/<key_id>", methods=["DELETE"])
def remove_key(key_id):
    user = resolve_request_user()
    if not user:
        return jsonify({"success": False, "message": "Unauthorized"}), 401
    deleted = delete_api_key(user["id"], key_id)
    if not deleted:
        return jsonify({"success": False, "message": "API key not found"}), 404
    return jsonify({"success": True}), 200


@auth_bp.route("/billing/plans", methods=["GET"])
def billing_plans():
    return jsonify(
        {
            "success": True,
            "plans": list(PLANS.values()),
            "stripe_configured": bool(STRIPE_SECRET_KEY),
        }
    ), 200


@auth_bp.route("/billing/checkout", methods=["POST"])
def billing_checkout():
    user = resolve_request_user()
    if not user:
        return jsonify({"success": False, "message": "Please sign in to upgrade your plan."}), 401

    data = request.get_json(silent=True) or {}
    plan_id = (data.get("plan") or "").strip().lower()
    if plan_id not in PLANS:
        return jsonify({"success": False, "message": "Invalid plan selected."}), 400

    # If Stripe is configured, create a real Stripe Checkout session; otherwise run instant sandbox upgrade
    if STRIPE_SECRET_KEY and plan_id != "free":
        try:
            import stripe

            stripe.api_key = STRIPE_SECRET_KEY
            origin = request.headers.get("Origin") or "http://127.0.0.1:5173"
            session = stripe.checkout.Session.create(
                mode="subscription",
                customer_email=user["email"],
                line_items=[
                    {
                        "price_data": {
                            "currency": "usd",
                            "product_data": {"name": f"Bugsniff {PLANS[plan_id]['name']}"},
                            "unit_amount": PLANS[plan_id]["price_monthly_usd"] * 100,
                            "recurring": {"interval": "month"},
                        },
                        "quantity": 1,
                    }
                ],
                metadata={"user_id": user["id"], "plan_id": plan_id},
                success_url=f"{origin}/pricing?upgraded={plan_id}",
                cancel_url=f"{origin}/pricing?canceled=1",
            )
            return jsonify({"success": True, "checkout_url": session.url, "mode": "stripe"}), 200
        except Exception as exc:
            return jsonify({"success": False, "message": f"Stripe checkout error: {exc}"}), 502

    updated = upgrade_user_plan(user["id"], plan_id)
    usage = get_monthly_usage(user["id"])
    return jsonify(
        {
            "success": True,
            "mode": "sandbox",
            "user": updated,
            "usage": usage,
            "message": f"Upgraded to {updated['plan_details']['name']} plan.",
        }
    ), 200


@auth_bp.route("/billing/webhook", methods=["POST"])
def billing_webhook():
    payload = request.get_data(as_text=True)
    sig_header = request.headers.get("Stripe-Signature", "")
    event = None

    if STRIPE_WEBHOOK_SECRET and STRIPE_SECRET_KEY:
        try:
            import stripe

            stripe.api_key = STRIPE_SECRET_KEY
            event = stripe.Webhook.construct_event(payload, sig_header, STRIPE_WEBHOOK_SECRET)
        except Exception as exc:
            return jsonify({"success": False, "message": f"Invalid webhook signature: {exc}"}), 400
    else:
        try:
            event = json.loads(payload or "{}")
        except json.JSONDecodeError:
            return jsonify({"success": False, "message": "Invalid JSON payload"}), 400

    if event.get("type") == "checkout.session.completed":
        obj = event.get("data", {}).get("object", {})
        meta = obj.get("metadata", {})
        user_id = meta.get("user_id")
        plan_id = meta.get("plan_id")
        if user_id and plan_id in PLANS:
            upgrade_user_plan(user_id, plan_id, stripe_customer_id=obj.get("customer"))

    return jsonify({"received": True}), 200
