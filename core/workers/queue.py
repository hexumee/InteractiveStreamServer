import asyncio
import json
import math
import regex
import time
import traceback

from core.activities import Topic, Mashup, Standup, Chat
from core.providers import DEPENDENCY_PROVIDER
from core.types import ActivityInfo, ActivitySourceType, ActivityVariantType, StatusType


class QueueWorker:
    def __init__(self):
        self._fails_counter = {}

        self._queue_paused = asyncio.Event()
        self._queue_paused.set()

        self._timeouts = {}
        self._lock = asyncio.Lock()

        self._database = DEPENDENCY_PROVIDER.provide_database()
        self._client = DEPENDENCY_PROVIDER.provide_sio()
        self._repository = DEPENDENCY_PROVIDER.provide_repository()
        self._scraper = DEPENDENCY_PROVIDER.provide_scraper()
        self._llm = DEPENDENCY_PROVIDER.provide_llm()

        self._tasks = []

    async def start(self):
        if self._tasks:
            return

        await asyncio.to_thread(DEPENDENCY_PROVIDER.provide_scraper().launch)

        self._tasks.extend([
            asyncio.create_task(self._worker()),
            asyncio.create_task(self._timeout_worker()),
            asyncio.create_task(self._rerun_skipped_tasks()),
            asyncio.create_task(self._restore_from_database()),
        ])

    async def stop(self):
        for task in self._tasks:
            task.cancel()

        await asyncio.gather(*self._tasks, return_exceptions=True)
        self._tasks.clear()

        await asyncio.to_thread(DEPENDENCY_PROVIDER.provide_scraper().destroy)

    async def add_timeout(self, user_id: str | int, task_type: ActivityVariantType, incomplete_tasks_count: int) -> int:
        task_group = "heavy" if task_type == ActivityVariantType.MASHUP else "general"

        new_timeout = 60
        if task_type == ActivityVariantType.MASHUP:
            new_timeout = 600
        else:
            if incomplete_tasks_count <= 5:
                new_timeout = 60
            elif 5 < incomplete_tasks_count <= 7:
                new_timeout = 120
            elif 7 < incomplete_tasks_count <= 10:
                new_timeout = 180
            elif 10 < incomplete_tasks_count <= 15:
                new_timeout = 300
            elif incomplete_tasks_count > 15:
                new_timeout = 600

        async with self._lock:
            self._timeouts.setdefault(user_id, {})
            self._timeouts[user_id][task_group] = time.monotonic() + new_timeout

        return new_timeout

    async def has_timeout(self, user_id: str | int, is_task_heavy: bool) -> bool:
        task_group = "heavy" if is_task_heavy else "general"

        async with self._lock:
            expires = self._timeouts.get(user_id, {}).get(task_group)

        return expires is not None and expires > time.monotonic()

    async def get_timeout(self, user_id: str | int, is_task_heavy: bool) -> int:
        task_group = "heavy" if is_task_heavy else "general"

        async with self._lock:
            expires = self._timeouts.get(user_id, {}).get(task_group)

        return max(0, math.ceil(expires - time.monotonic())) if expires is not None else 0

    def is_active(self):
        return self._queue_paused.is_set()

    def pause(self):
        self._queue_paused.clear()

    def resume(self):
        self._queue_paused.set()

    async def _rerun_skipped_tasks(self):
        while True:
            await asyncio.sleep(60)
            print("Going to re-run skipped tasks!")
            await self._database.rerun_skipped_tasks()

    async def _restore_from_database(self):
        await asyncio.sleep(30)
        print("Going to restore ready and incomplete tasks!")
        await self._database.restore_before_crash_state()

    async def _timeout_worker(self):
        while True:
            now = time.monotonic()

            async with self._lock:
                for user_id in list(self._timeouts):
                    user_timeouts = self._timeouts[user_id]

                    for group in list(user_timeouts):
                        if user_timeouts[group] <= now:
                            del user_timeouts[group]

                    if not user_timeouts:
                        del self._timeouts[user_id]

            await asyncio.sleep(1)

    async def _worker(self):
        while True:
            await self._queue_paused.wait()

            current_task_info = await self._database.get_next_pending_task()

            if current_task_info is None:
                await self._client.emit("queue_is_empty")
                await asyncio.sleep(1)
                continue

            try:
                await self._handle_activity(current_task_info)
            except (RuntimeError, Exception) as _:
                print(traceback.format_exc())

                await self._database.update_activity_status(current_task_info.row_id, StatusType.SKIPPED)
                self._fails_counter[current_task_info.row_id] = self._fails_counter.get(current_task_info.row_id, 0) + 1

                if self._fails_counter[current_task_info.row_id] > 3:
                    print(f"Task #{current_task_info.row_id} has failed more than 3 times.")
                    del self._fails_counter[current_task_info.row_id]
                    await self._database.update_activity_status(current_task_info.row_id, StatusType.FAILED)

    async def _handle_activity(self, func_args: ActivityInfo):
        row_id: int = func_args.row_id
        payload_type: ActivityVariantType = func_args.payload_type
        payload_service: ActivitySourceType = func_args.payload_service
        user: str = func_args.user
        text: str | None = func_args.text
        link: str | None = func_args.link
        preference: str | None = func_args.preference
        voice_model: str | None = func_args.voice_model

        contents = text if text is not None and text.strip() != "" else link
        print(f'\nStarted generating {payload_type.value} from {payload_service.value} "{contents}" - ID {row_id}')
        await self._client.emit("activity_is_in_progress", {"type": payload_type.value, "from": user})

        payload_obj = None
        if payload_type == ActivityVariantType.MASHUP:
            payload_obj = Mashup(row_id, payload_service, payload_type, additional_info={"from": user, "link": link, "preferred_character": preference, "voice_model": voice_model})
        elif payload_type in (ActivityVariantType.TOPIC, ActivityVariantType.STANDUP, ActivityVariantType.CHAT):
            text = regex.sub(r"#search", "", text, flags=regex.IGNORECASE).strip()

            if payload_type == ActivityVariantType.TOPIC:
                payload_obj = Topic(row_id, payload_service, payload_type, additional_info={"from": user, "topic": text})
            elif payload_type == ActivityVariantType.STANDUP:
                payload_obj = Standup(row_id, payload_service, payload_type, additional_info={"from": user, "topic": text, "preferred_character": preference})
            elif payload_type == ActivityVariantType.CHAT:
                payload_obj = Chat(row_id, payload_service, payload_type, additional_info={"from": user, "topic": text})

            if not payload_obj.has_cached_response():
                if row_id not in self._fails_counter:
                    # response = self._scraper.get_response(payload_obj.generate_prompt(True), provider="openai")
                    response = await asyncio.to_thread(self._scraper.get_response, payload_obj.generate_prompt(False), provider="gemini")
                elif row_id in self._fails_counter and self._fails_counter[row_id] == 1:
                    # response = self._scraper.get_response(payload_obj.generate_prompt(True), provider="openai")
                    response = await asyncio.to_thread(self._scraper.get_response, payload_obj.generate_prompt(False), provider="gemini")
                else:
                    # response = self._llm.make_prompt_gpt(payload_obj.generate_prompt(True))
                    response = await asyncio.to_thread(self._scraper.get_response, payload_obj.generate_prompt(False), provider="gemini")

                await self._client.emit("log_scenario", {"row_id": row_id, "source": payload_service.value, "message": response.replace("\n\n", "\n")})
                payload_obj.set_cached_response(response)

        await payload_obj.generate_payload()

        payload_manifest = json.loads(self._repository.read(payload_obj.payload_path, "manifest.json"))
        await self._client.emit("activity_is_ready", {"priority": row_id,
                                                      "id": row_id,
                                                      "payload_type": payload_type.value,
                                                      "payload_service": payload_service.value,
                                                      "from": user,
                                                      "topic": text,
                                                      "link": link,
                                                      "region": payload_manifest["region"],
                                                      "payload": payload_manifest["payload"]})
