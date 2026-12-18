"""ChannelAdapter: the owner's chat channel (mock in-app chat, Twilio WhatsApp, WhatsApp Cloud API)."""

from __future__ import annotations

import base64
import hashlib
import hmac
import logging
from abc import ABC, abstractmethod
from dataclasses import dataclass, field

import httpx

from app.credentials import ResolvedCredential

log = logging.getLogger("dukaan.channels")


@dataclass
class InboundMessage:
    from_phone: str
    text: str | None
    media_url: str | None = None
    media_mime: str | None = None
    provider_message_id: str | None = None
    extra: dict = field(default_factory=dict)


class ChannelAdapter(ABC):
    name = "base"

    @abstractmethod
    async def send(self, to_phone: str, text: str, media_url: str | None = None) -> str | None:
        """Deliver a message; returns provider message id. Mock returns None (message is stored in the DB only)."""


class MockChatAdapter(ChannelAdapter):
    """The in-app WhatsApp-style chat. Outbound messages are just ChannelMessage rows the UI polls."""

    name = "mock"

    async def send(self, to_phone, text, media_url=None):
        return None


class TwilioWhatsAppAdapter(ChannelAdapter):  # pragma: no cover - network
    name = "twilio"

    def __init__(self, cred: ResolvedCredential):
        self.sid = cred.extra.get("account_sid", "")
        self.token = cred.api_key or ""
        self.sender = cred.extra.get("whatsapp_from", "")

    async def send(self, to_phone, text, media_url=None):
        data = {"From": self.sender, "To": f"whatsapp:{to_phone}", "Body": text}
        if media_url:
            data["MediaUrl"] = media_url
        async with httpx.AsyncClient(timeout=15, auth=(self.sid, self.token)) as client:
            r = await client.post(f"https://api.twilio.com/2010-04-01/Accounts/{self.sid}/Messages.json", data=data)
            r.raise_for_status()
            return r.json().get("sid")

    @staticmethod
    def verify_signature(auth_token: str, url: str, params: dict[str, str], signature: str) -> bool:
        payload = url + "".join(k + params[k] for k in sorted(params))
        digest = hmac.new(auth_token.encode(), payload.encode(), hashlib.sha1).digest()
        return hmac.compare_digest(base64.b64encode(digest).decode(), signature or "")

    @staticmethod
    def parse(form: dict[str, str]) -> InboundMessage:
        return InboundMessage(
            from_phone=form.get("From", "").removeprefix("whatsapp:"),
            text=form.get("Body"),
            media_url=form.get("MediaUrl0"),
            media_mime=form.get("MediaContentType0"),
            provider_message_id=form.get("MessageSid"),
        )


class WhatsAppCloudAdapter(ChannelAdapter):  # pragma: no cover - network
    name = "whatsapp_cloud"
    GRAPH = "https://graph.facebook.com/v21.0"

    def __init__(self, cred: ResolvedCredential):
        self.token = cred.api_key or ""
        self.phone_number_id = cred.extra.get("phone_number_id", "")

    async def send(self, to_phone, text, media_url=None):
        body: dict = {"messaging_product": "whatsapp", "to": to_phone.lstrip("+")}
        if media_url:
            body |= {"type": "image", "image": {"link": media_url, "caption": text}}
        else:
            body |= {"type": "text", "text": {"body": text, "preview_url": True}}
        async with httpx.AsyncClient(timeout=15) as client:
            r = await client.post(
                f"{self.GRAPH}/{self.phone_number_id}/messages",
                headers={"Authorization": f"Bearer {self.token}"}, json=body,
            )
            r.raise_for_status()
            return (r.json().get("messages") or [{}])[0].get("id")

    @staticmethod
    def verify_signature(app_secret: str, raw_body: bytes, signature_header: str) -> bool:
        expected = "sha256=" + hmac.new(app_secret.encode(), raw_body, hashlib.sha256).hexdigest()
        return hmac.compare_digest(expected, signature_header or "")

    @staticmethod
    def parse(payload: dict) -> list[InboundMessage]:
        out = []
        for entry in payload.get("entry", []):
            for change in entry.get("changes", []):
                for m in change.get("value", {}).get("messages", []):
                    text = (m.get("text") or {}).get("body") or (m.get("image") or {}).get("caption")
                    media_id = (m.get("image") or m.get("audio") or {}).get("id")
                    out.append(InboundMessage(
                        from_phone="+" + m.get("from", ""), text=text, provider_message_id=m.get("id"),
                        extra={"media_id": media_id, "type": m.get("type")},
                    ))
        return out

    async def download_media(self, media_id: str) -> tuple[bytes, str]:
        async with httpx.AsyncClient(timeout=30, headers={"Authorization": f"Bearer {self.token}"}) as client:
            meta = (await client.get(f"{self.GRAPH}/{media_id}")).json()
            r = await client.get(meta["url"])
            return r.content, meta.get("mime_type", "application/octet-stream")


def channel_adapter(cred: ResolvedCredential) -> ChannelAdapter:
    if cred.is_mock:
        return MockChatAdapter()
    if cred.provider == "twilio":
        return TwilioWhatsAppAdapter(cred)
    return WhatsAppCloudAdapter(cred)
