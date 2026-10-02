import aiohttp
import asyncio
import json
import os
import random
import regex
import requests
import socketio
import websockets

from core.types import ActivityVariantType, ActivitySourceType, CentrifugeEventType, DonationInfo, OverlayVariantType
from common.settings import *


sio = socketio.AsyncClient()


class DonatePayClient:
    def __init__(self, access_token: str, user_id: int):
        self.access_token = access_token
        self.user_id = user_id

        self.ws = None
        self.ttl = DEFAULT_TTL
        self._refresh_task = None
        self._queue = asyncio.Queue()

    async def _get_token(self) -> str:
        async with aiohttp.ClientSession() as session:
            async with session.post(TOKEN_URL, json={"access_token": self.access_token}) as r:
                r.raise_for_status()
                return (await r.json())["token"]

    async def _send(self, payload: dict):
        await self.ws.send(json.dumps(payload))

    async def _connect(self):
        token = await self._get_token()

        self.ws = await websockets.connect(WS_URL)
        await self._send({"id": 1,
                          "method": CentrifugeEventType.CONNECT.value,
                          "params": {"token": token, "name": "python"}})

        reply = json.loads(await self.ws.recv())
        if "error" in reply:
            raise RuntimeError(reply["error"])

        result = reply["result"]
        self.ttl = result.get("ttl", DEFAULT_TTL)

        await self._send({"id": 2,
                          "method": CentrifugeEventType.SUBSCRIBE.value,
                          "params": {"channel": f"notifications#{self.user_id}"}
        })

        reply = json.loads(await self.ws.recv())
        if "error" in reply:
            raise RuntimeError(reply["error"])

        if self._refresh_task:
            self._refresh_task.cancel()

        self._refresh_task = asyncio.create_task(self._refresh())

    async def _refresh(self):
        try:
            await asyncio.sleep(max(self.ttl - 300, 60))

            if self.ws:
                await self.ws.close()

        except asyncio.CancelledError:
            pass

    async def _listen(self):
        while True:
            frame = await self.ws.recv()

            for raw in frame.splitlines():
                msg = json.loads(raw)

                if msg.get("method") == CentrifugeEventType.PING.value:
                    await self._send({"id": msg["id"]})
                    continue

                result = msg.get("result")
                if not result:
                    continue

                if result.get("channel") != f"notifications#{self.user_id}":
                    continue

                notification = result["data"]["data"]["notification"]
                if notification["type"] == "donation":
                    info = json.loads(notification["vars"])

                    await self._queue.put(
                        DonationInfo(user=info.get("name", ""),
                                     comment=info.get("comment", ""),
                                     without_fee=info.get("like", ""))
                    )

    async def run(self):
        delay = 1

        while True:
            try:
                await self._connect()
                delay = 1    # сброс после успешного подключения
                await self._listen()
            except Exception:
                await asyncio.sleep(delay)
                delay = min(delay * 2, 60)

    async def close(self):
        if self._refresh_task:
            self._refresh_task.cancel()

            try:
                await self._refresh_task
            except asyncio.CancelledError:
                pass

        if self.ws:
            await self.ws.close()

    def __aiter__(self):
        if not hasattr(self, "_runner"):
            self._runner = asyncio.create_task(self.run())

        return self

    async def __anext__(self):
        return await self._queue.get()


async def main():
    await sio.connect("http://127.0.0.1:5000", transports="websocket", headers={"identity": "donatepay_listener"})

    client = DonatePayClient(access_token=os.environ["DONATEPAY_TOKEN"], user_id=int(os.environ["DONATEPAY_USER_ID"]))
    print("Listening for DonatePay events!")

    async for donation in client: #type: DonationInfo
        preference = ""
        match OverlayVariantType(os.environ["OVERLAY_MODE"]):
            case OverlayVariantType.GENSHIN:
                preference = random.choice(["Aether", "Lumine"])
            case OverlayVariantType.STARRAIL:
                preference = random.choice(["Caelus", "Stelle"])

        variants = list(CHARACTER_NAME_MATCHER.keys()) + [case.lower() for case in CHARACTER_NAME_MATCHER.keys()]
        variants_pattern = regex.compile("|".join([fr"(\b{variant}\b)" for variant in variants]))

        characters_from_topic = list(set([match.group() for match in regex.finditer(variants_pattern, donation.comment) if match.group() is not None]))
        if len(characters_from_topic) != 0:
            preference = CHARACTER_NAME_MATCHER[characters_from_topic[0]]["actor"]

        print(donation)
        await asyncio.to_thread(requests.post,
            "http://localhost:8000/add_activity",
            json={
                "activity_type": ActivityVariantType.NAMED_DUMMY.value,
                "activity_service": ActivitySourceType.DONATEPAY.value,
                "user": donation.user,
                "text": "",
                "link": "",
                "preference": preference.strip() if "!nodummy" not in donation.comment else "",
                "voice_model": "",
            },
        )

        await sio.emit("show_overlay_message", {"message": f"{'❤️ ' if donation.without_fee else ''}{donation.user}, спасибо за поддержку!", "being_repeated": False, "is_pinned": False})


if __name__ == "__main__":
    match OverlayVariantType(os.environ["OVERLAY_MODE"]):
        case OverlayVariantType.GENSHIN:
            from overlays.genshin import *
        case OverlayVariantType.STARRAIL:
            from overlays.starrail import *

    asyncio.run(main())
