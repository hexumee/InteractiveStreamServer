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
        self._mashup_task: asyncio.Task | None = None

    async def start(self):
        if self._tasks:
            return

        restored_ready_ids = await self._database.restore_before_crash_state()
        await asyncio.to_thread(DEPENDENCY_PROVIDER.provide_scraper().launch)

        self._tasks.extend([
            asyncio.create_task(self._worker()),
            asyncio.create_task(self._timeout_worker()),
            asyncio.create_task(self._rerun_skipped_tasks()),
            asyncio.create_task(self._restore_ready_activities(restored_ready_ids)),
        ])

    async def stop(self):
        tasks = list(self._tasks)
        if self._mashup_task is not None:
            tasks.append(self._mashup_task)

        for task in tasks:
            task.cancel()

        await asyncio.gather(*tasks, return_exceptions=True)

        self._tasks.clear()
        self._mashup_task = None

        await asyncio.to_thread(DEPENDENCY_PROVIDER.provide_scraper().destroy)

    async def add_timeout(self, user_id: str | int, task_type: ActivityVariantType, incomplete_tasks_count: int) -> int:
        task_group = "heavy" if task_type == ActivityVariantType.MASHUP else "general"

        if task_type == ActivityVariantType.MASHUP:
            new_timeout = 600
        else:
            """
            incomplete_tasks_count | new_timeout
            ---------------------- | -----------
            [0; 3)                 | 180
            [3; 6)                 | 270
            [6; 9)                 | 360
            [9; 12)                | 450
            [12; 15)               | 540
            [15; +inf)             | 600
            """
            new_timeout = min(600, 180 + 90 * (incomplete_tasks_count // 3))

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

    def is_mashup_running(self) -> bool:
        return self._mashup_task is not None and not self._mashup_task.done()

    def can_use_rvc(self) -> bool:
        return not self.is_mashup_running()

    def pause(self):
        self._queue_paused.clear()

    def resume(self):
        self._queue_paused.set()

    async def _rerun_skipped_tasks(self):
        while True:
            await asyncio.sleep(60)
            print("Going to re-run skipped tasks!")
            await self._database.rerun_skipped_tasks()

    async def _restore_ready_activities(self, activity_ids: list[int]):
        if not activity_ids:
            return

        await asyncio.sleep(30)

        print("Going to restore ready tasks!")
        await self._database.restore_ready_activities(activity_ids)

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

            mashup_running = self.is_mashup_running()
            current_task_info = await self._database.get_next_available_task(mashup_running=mashup_running)

            if current_task_info is None:
                if not mashup_running:
                    await self._client.emit("queue_is_empty")

                await asyncio.sleep(1)
                continue

            if current_task_info.payload_type == ActivityVariantType.MASHUP:
                await self._database.update_activity_status(current_task_info.row_id, StatusType.DETACHED)
                self._mashup_task = asyncio.create_task(self._run_activity(current_task_info))
            else:
                await self._run_activity(current_task_info)

    async def _run_activity(self, task_info: ActivityInfo):
        try:
            status = await self._handle_activity(task_info)

            if status == StatusType.READY:
                self._fails_counter.pop(task_info.row_id, None)
        except Exception:
            print(traceback.format_exc())

            await self._database.update_activity_status(task_info.row_id, StatusType.SKIPPED)
            self._fails_counter[task_info.row_id] = self._fails_counter.get(task_info.row_id, 0) + 1

            if self._fails_counter[task_info.row_id] > 3:
                print(f"Task #{task_info.row_id} has failed more than 3 times.")
                del self._fails_counter[task_info.row_id]
                await self._database.update_activity_status(task_info.row_id, StatusType.FAILED)

    async def _handle_activity(self, func_args: ActivityInfo) -> StatusType:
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
            await self._database.update_activity_status(row_id, StatusType.IN_PROGRESS)
            text = regex.sub(r"#search", "", text, flags=regex.IGNORECASE).strip()

            if payload_type == ActivityVariantType.TOPIC:
                payload_obj = Topic(row_id, payload_service, payload_type, additional_info={"from": user, "topic": text})
            elif payload_type == ActivityVariantType.STANDUP:
                payload_obj = Standup(row_id, payload_service, payload_type, additional_info={"from": user, "topic": text, "preferred_character": preference})
            elif payload_type == ActivityVariantType.CHAT:
                payload_obj = Chat(row_id, payload_service, payload_type, additional_info={"from": user, "topic": text})

            if not payload_obj.has_cached_response():
                # response = await asyncio.to_thread(self._llm.make_request_deepseek, payload_obj.generate_prompt(use_alternative_prompt=True))
                response = await asyncio.to_thread(self._scraper.get_response, payload_obj.generate_prompt(use_alternative_prompt=not False), provider="openai")

                await self._client.emit("log_scenario", {"row_id": row_id, "source": payload_service.value, "message": response.replace("\n\n", "\n")})
                payload_obj.set_cached_response(response)

        status = await payload_obj.generate_payload(can_use_rvc=self.can_use_rvc)
        if status == StatusType.DETACHED:
            return status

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

        return StatusType.READY
