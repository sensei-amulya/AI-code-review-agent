from flask import Blueprint, g, jsonify, request

from services.history_service import (
    get_all_history,
    get_history,
    delete_history,
    clear_history
)

history_bp = Blueprint("history", __name__)

@history_bp.route("/history", methods=["GET"])
def history():
    user = getattr(g, "current_user", None)
    all_items = get_all_history(user_id=user["id"] if user else None)
    total = len(all_items)

    limit_raw = request.args.get("limit")
    offset_raw = request.args.get("offset", "0")
    try:
        offset = max(0, int(offset_raw))
    except ValueError:
        offset = 0

    if limit_raw is not None:
        try:
            limit = max(1, min(100, int(limit_raw)))
            items = all_items[offset : offset + limit]
        except ValueError:
            items = all_items[offset:]
    else:
        items = all_items[offset:] if offset else all_items

    return jsonify({
        "success": True,
        "total": total,
        "history": items
    })

@history_bp.route("/history/<history_id>", methods=["GET"])
def single_history(history_id):

    history = get_history(history_id)

    if history is None:

        return jsonify({
            "success": False,
            "message": "History not found"
        }),404

    return jsonify({
        "success": True,
        "history": history
    })

@history_bp.route("/history/<history_id>", methods=["DELETE"])
def remove_history(history_id):

    if delete_history(history_id):

        return jsonify({
            "success": True,
            "message": "Deleted"
        })

    return jsonify({
        "success": False,
        "message": "History not found"
    }),404


@history_bp.route("/history", methods=["DELETE"])
def remove_all():

    clear_history()

    return jsonify({
        "success": True,
        "message": "History cleared"
    })