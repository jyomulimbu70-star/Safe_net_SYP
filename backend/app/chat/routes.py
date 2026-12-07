from flask import Blueprint, jsonify
from flask_login import current_user, login_required

from app import db
from app.chatbot import reply
from app.models import ChatMessage
from app.serializers import iso
from app.validators import json_body, text

chat_bp = Blueprint("chat", __name__)


def _dict(m):
    return {"id": m.id, "sender": m.sender, "message": m.message, "created_at": iso(m.created_at)}


@chat_bp.route("")
@login_required
def history():
    rows = (ChatMessage.query.filter_by(user_id=current_user.id)
            .order_by(ChatMessage.id.desc()).limit(50).all())
    return jsonify(messages=[_dict(m) for m in reversed(rows)])


@chat_bp.route("", methods=["POST"])
@login_required
def send():
    message = text(json_body(), "message").strip()
    if not 1 <= len(message) <= 500:
        return jsonify(error="Type a message of 1 to 500 characters."), 422
    answer = reply(message, current_user)
    user_msg = ChatMessage(user_id=current_user.id, sender="user", message=message)
    bot_msg = ChatMessage(user_id=current_user.id, sender="assistant", message=answer)
    db.session.add_all([user_msg, bot_msg])
    db.session.commit()
    return jsonify(messages=[_dict(user_msg), _dict(bot_msg)])


@chat_bp.route("/clear", methods=["POST"])
@login_required
def clear():
    ChatMessage.query.filter_by(user_id=current_user.id).delete()
    db.session.commit()
    return jsonify(message="Chat cleared.")
