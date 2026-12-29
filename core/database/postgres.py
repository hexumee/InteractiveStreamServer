import asyncio
import psycopg
from psycopg.rows import dict_row
import requests

from core.types import ActivitySourceType, ActivityVariantType, StatusType, ActivityInfo, DummyInfo, TaskInfo


class PostgresDB:
    def __init__(self, host: str, db_name: str, user: str, password: str) -> None:
        self._connection = None
        self._host = host
        self._db_name = db_name
        self._user = user
        self._password = password

    async def connect(self) -> None:
        self._connection = await psycopg.AsyncConnection.connect(host=self._host, dbname=self._db_name, user=self._user, password=self._password, row_factory=dict_row)
        print("Connected to PostgreSQL database!")

    async def disconnect(self) -> None:
        await self._connection.close()

    async def add_activity(self, element: ActivityInfo) -> TaskInfo:
        task: TaskInfo = TaskInfo(-1, -1, -1, -1)
        task.incomplete_tasks = await self.get_previous_tasks_count_for_user(element.user)
        task.tasks_before, task.waiting_time = await self.get_tasks_info_before_new_task(element.payload_type)

        async with self._connection.cursor() as cursor:
            await cursor.execute('INSERT INTO public."Payloads" (type, service, "user", status, text, link, preference, voice_model, video_name) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s) RETURNING id',
                           (element.payload_type.value, element.payload_service.value, element.user, element.status.value, element.text, element.link, element.preference, element.voice_model, element.video_name, ))

            task.id = (await cursor.fetchone())["id"]

        await self._connection.commit()

        return task

    async def update_activity_status(self, element_id: int, status: StatusType) -> None:
        async with self._connection.cursor() as cursor:
            await cursor.execute('UPDATE public."Payloads" SET status = %s WHERE id = %s', (status.value, element_id,))

        await self._connection.commit()

    async def update_activity_video_name(self, element_id: int, name: str) -> None:
        async with self._connection.cursor() as cursor:
            await cursor.execute('UPDATE public."Payloads" SET video_name = %s WHERE id = %s', (name, element_id,))

        await self._connection.commit()

    async def restore_before_crash_state(self) -> list[int]:
        async with self._connection.cursor() as cursor:
            await cursor.execute('UPDATE public."Payloads" SET status = %s WHERE status = %s', ('READY', 'PRESENTING',))
            await cursor.execute('UPDATE public."Payloads" SET status = %s WHERE status = ANY(%s)', ('PENDING', ['IN_PROGRESS', 'DELAYED', 'SKIPPED', 'DETACHED'],))
            await cursor.execute('SELECT id FROM public."Payloads" WHERE status = %s ORDER BY id', ('READY',))

            ready_ids = [row['id'] for row in await cursor.fetchall()]

        await self._connection.commit()

        return ready_ids

    async def restore_ready_activities(self, activity_ids: list[int]) -> None:
        async with self._connection.cursor() as cursor:
            await cursor.execute('SELECT * FROM public."Payloads" WHERE status = %s AND id = ANY(%s) ORDER BY id', ('READY', activity_ids,))
            ready_tasks = await cursor.fetchall()

        for row in ready_tasks:
            await asyncio.to_thread(
                requests.post,
                "http://localhost:8000/push_ready_activity",
                json={
                    "activity_id": row["id"],
                    "activity_type": row["type"],
                    "activity_service": row["service"],
                },
            )

    async def get_dummies(self) -> list[DummyInfo]:
        dummies = []

        async with self._connection.cursor() as cursor:
            await cursor.execute(f'SELECT * FROM (SELECT * FROM public."Payloads" WHERE type = %s AND preference != %s ORDER BY id DESC LIMIT 10) AS subquery ORDER BY id ASC', ("NAMED_DUMMY", "",))
            async for row in cursor:
                dummies.append(DummyInfo(row['id'], row['user'], row['preference']))

        return dummies

    async def get_ready_tasks(self) -> list[str]:
        ready_tasks = []

        async with self._connection.cursor() as cursor:
            await cursor.execute('SELECT * FROM public."Payloads" WHERE type = ANY(%s) and status = %s and service = ANY(%s) ORDER BY id',(['TOPIC', 'MASHUP', 'STANDUP', 'CHAT'], 'READY', ['Discord', 'Telegram'],))
            async for row in cursor:
                 match (row["type"], row["service"]):
                    case (ActivityVariantType.TOPIC.value, ActivitySourceType.DISCORD.value):
                        ready_tasks.append(f"Тема #{row['id']} из Discord от **{row['user']}**")
                    case (ActivityVariantType.TOPIC.value, ActivitySourceType.TELEGRAM.value):
                        ready_tasks.append(f"Тема #{row['id']} из Telegram от **{row['user']}**")
                    case (ActivityVariantType.MASHUP.value, ActivitySourceType.DISCORD.value):
                        ready_tasks.append(f"Мэшап #{row['id']} из Discord от **{row['user']}**")
                    case (ActivityVariantType.MASHUP.value, ActivitySourceType.TELEGRAM.value):
                        ready_tasks.append(f"Мэшап #{row['id']} из Telegram от **{row['user']}**")
                    case (ActivityVariantType.STANDUP.value, ActivitySourceType.DISCORD.value):
                        ready_tasks.append(f"Стэндап #{row['id']} из Discord от **{row['user']}**")
                    case (ActivityVariantType.STANDUP.value, ActivitySourceType.TELEGRAM.value):
                        ready_tasks.append(f"Стэндап #{row['id']} из Telegram от **{row['user']}**")
                    case (ActivityVariantType.CHAT.value, ActivitySourceType.DISCORD.value):
                        ready_tasks.append(f"Беседа #{row['id']} из Discord от **{row['user']}**")
                    case (ActivityVariantType.CHAT.value, ActivitySourceType.TELEGRAM.value):
                        ready_tasks.append(f"Беседа #{row['id']} из Telegram от **{row['user']}**")

        return ready_tasks

    async def get_running_tasks(self) -> list[str]:
        running_tasks = []

        async with self._connection.cursor() as cursor:
            await cursor.execute('SELECT * FROM public."Payloads" WHERE type = ANY(%s) and status = ANY(%s) and service = ANY(%s) ORDER BY id', (['TOPIC', 'MASHUP', 'STANDUP', 'CHAT'], ['IN_PROGRESS', 'DETACHED'], ['Discord', 'Telegram'],))

            async for row in cursor:
                 match (row["type"], row["service"]):
                    case (ActivityVariantType.TOPIC.value, ActivitySourceType.DISCORD.value):
                        running_tasks.append(f"Тема #{row['id']} из Discord от **{row['user']}**")
                    case (ActivityVariantType.TOPIC.value, ActivitySourceType.TELEGRAM.value):
                        running_tasks.append(f"Тема #{row['id']} из Telegram от **{row['user']}**")
                    case (ActivityVariantType.MASHUP.value, ActivitySourceType.DISCORD.value):
                        running_tasks.append(f"Мэшап #{row['id']} из Discord от **{row['user']}**")
                    case (ActivityVariantType.MASHUP.value, ActivitySourceType.TELEGRAM.value):
                        running_tasks.append(f"Мэшап #{row['id']} из Telegram от **{row['user']}**")
                    case (ActivityVariantType.STANDUP.value, ActivitySourceType.DISCORD.value):
                        running_tasks.append(f"Стэндап #{row['id']} из Discord от **{row['user']}**")
                    case (ActivityVariantType.STANDUP.value, ActivitySourceType.TELEGRAM.value):
                        running_tasks.append(f"Стэндап #{row['id']} из Telegram от **{row['user']}**")
                    case (ActivityVariantType.CHAT.value, ActivitySourceType.DISCORD.value):
                        running_tasks.append(f"Беседа #{row['id']} из Discord от **{row['user']}**")
                    case (ActivityVariantType.CHAT.value, ActivitySourceType.TELEGRAM.value):
                        running_tasks.append(f"Беседа #{row['id']} из Telegram от **{row['user']}**")

        return running_tasks

    async def get_pending_tasks(self) -> list[str]:
        pending_tasks = []

        async with self._connection.cursor() as cursor:
            await cursor.execute('SELECT * FROM public."Payloads" WHERE type = ANY(%s) and status = %s and service = ANY(%s) ORDER BY id', (['TOPIC', 'MASHUP', 'STANDUP', 'CHAT'], 'PENDING', ['Discord', 'Telegram'],))
            async for row in cursor:
                 match (row["type"], row["service"]):
                    case (ActivityVariantType.TOPIC.value, ActivitySourceType.DISCORD.value):
                        pending_tasks.append(f"Тема #{row['id']} из Discord от **{row['user']}**")
                    case (ActivityVariantType.TOPIC.value, ActivitySourceType.TELEGRAM.value):
                        pending_tasks.append(f"Тема #{row['id']} из Telegram от **{row['user']}**")
                    case (ActivityVariantType.MASHUP.value, ActivitySourceType.DISCORD.value):
                        pending_tasks.append(f"Мэшап #{row['id']} из Discord от **{row['user']}**")
                    case (ActivityVariantType.MASHUP.value, ActivitySourceType.TELEGRAM.value):
                        pending_tasks.append(f"Мэшап #{row['id']} из Telegram от **{row['user']}**")
                    case (ActivityVariantType.STANDUP.value, ActivitySourceType.DISCORD.value):
                        pending_tasks.append(f"Стэндап #{row['id']} из Discord от **{row['user']}**")
                    case (ActivityVariantType.STANDUP.value, ActivitySourceType.TELEGRAM.value):
                        pending_tasks.append(f"Стэндап #{row['id']} из Telegram от **{row['user']}**")
                    case (ActivityVariantType.CHAT.value, ActivitySourceType.DISCORD.value):
                        pending_tasks.append(f"Беседа #{row['id']} из Discord от **{row['user']}**")
                    case (ActivityVariantType.CHAT.value, ActivitySourceType.TELEGRAM.value):
                        pending_tasks.append(f"Беседа #{row['id']} из Telegram от **{row['user']}**")

        return pending_tasks

    async def restore_delayed_tasks(self) -> None:
        async with self._connection.cursor() as cursor:
            await cursor.execute('UPDATE public."Payloads" SET status = %s WHERE status = %s', ('PENDING', 'DELAYED',))

        await self._connection.commit()

    async def get_next_available_task(self, mashup_running: bool = False) -> ActivityInfo | None:
        async with self._connection.cursor() as cursor:
            text_types = ['TOPIC', 'STANDUP', 'CHAT']

            if mashup_running:
                await cursor.execute('SELECT * FROM public."Payloads" WHERE type = ANY(%s) AND status = %s ORDER BY id LIMIT 1', (text_types, 'PENDING',))
            else:
                await cursor.execute('''SELECT * FROM public."Payloads"
                                        WHERE (type = ANY(%s) AND status = %s)
                                           OR (type = ANY(%s) AND status = %s)
                                        ORDER BY CASE WHEN status = %s THEN 0 ELSE 1 END, id
                                        LIMIT 1''',
                                     (text_types + ['MASHUP'], 'PENDING', text_types, 'DETACHED', 'DETACHED',))
            response = await cursor.fetchone()

            if response is None:
                return response

            row_id = response['id']
            user = response['user']
            text = response['text']
            link = response['link']
            preference = response['preference']
            voice_model = response['voice_model']
            video_name = response['video_name']

            payload_type = ActivityVariantType(response['type'])
            payload_service = ActivitySourceType(response['service'])
            status = StatusType(response['status'])

            return ActivityInfo(row_id, payload_type, payload_service, user, status, text, link, preference, voice_model, video_name)

    async def rerun_skipped_tasks(self) -> None:
        async with self._connection.cursor() as cursor:
            await cursor.execute('UPDATE public."Payloads" SET status = %s WHERE status = %s', ('PENDING', 'SKIPPED',))

        await self._connection.commit()

    async def restore_lost_tasks(self, existing_tasks: list[int]) -> None:
        async with self._connection.cursor() as cursor:
            await cursor.execute('SELECT * FROM public."Payloads" WHERE status = %s ORDER BY id', ('READY',))

            async for row in cursor:
                if row['id'] not in existing_tasks:
                    await asyncio.to_thread(
                        requests.post,
                        "http://localhost:8000/push_ready_activity",
                        json={
                            "activity_id": row["id"],
                            "activity_type": row["type"],
                            "activity_service": row["service"],
                        },
                    )

    async def get_previous_tasks_count_for_user(self, user: str) -> int:
        async with self._connection.cursor() as cursor:
            await cursor.execute('SELECT COUNT(*) FROM public."Payloads" WHERE "user" = %s and status = ANY(%s) GROUP BY "user"', (user, ['READY', 'IN_PROGRESS', 'PENDING', 'DELAYED', 'DETACHED'],))
            response = await cursor.fetchone()

            return response['count'] if response is not None else 0

    async def get_tasks_info_before_new_task(self, new_payload_type: ActivityVariantType) -> tuple[int, int]:
        async with self._connection.cursor() as cursor:
            await cursor.execute("""SELECT type::text AS type_val, COUNT(*) AS count 
                                    FROM public."Payloads" 
                                    WHERE status = ANY(%s) 
                                    GROUP BY type
                                    
                                    UNION ALL
                                    
                                    SELECT 'Total' AS type_val, COUNT(*) AS count 
                                    FROM public."Payloads" 
                                    WHERE status = ANY(%s) 
                                    ORDER BY type_val
                                    """, (['READY', 'IN_PROGRESS', 'PENDING', 'DETACHED'], ['READY', 'IN_PROGRESS', 'PENDING', 'DETACHED'],))
            response = await cursor.fetchall()

            # ничего раньше нет и учитываем время генерации и показа единственной активности
            if response is None or len(response) == 1:
                match new_payload_type:
                    case ActivityVariantType.TOPIC:
                        return 0, 4
                    case ActivityVariantType.MASHUP:
                        return 0, 6
                    case ActivityVariantType.STANDUP:
                        return 0, 4
                    case ActivityVariantType.CHAT:
                        return 0, 4

            # учитываем время генерации и показа ранних активностей
            current_waiting_time = 0
            for row in response:
                if row["type_val"] == ActivityVariantType.TOPIC.value:
                    current_waiting_time += 4 * row["count"]
                if row["type_val"] == ActivityVariantType.MASHUP.value:
                    current_waiting_time += 6 * row["count"]
                if row["type_val"] == ActivityVariantType.STANDUP.value:
                    current_waiting_time += 4 * row["count"]
                if row["type_val"] == ActivityVariantType.CHAT.value:
                    current_waiting_time += 4 * row["count"]

            # учитываем время генерации этой активности
            match new_payload_type:
                case ActivityVariantType.TOPIC:
                    current_waiting_time += 4
                case ActivityVariantType.MASHUP:
                    current_waiting_time += 6
                case ActivityVariantType.STANDUP:
                    current_waiting_time += 4
                case ActivityVariantType.CHAT:
                    current_waiting_time += 4

            return response[-1]["count"], current_waiting_time
