import psycopg2
from psycopg2.extras import DictCursor
import requests

from core.types import ActivitySourceType, ActivityVariantType, StatusType, ActivityInfo, TaskInfo


class PostgresDB:
    def __init__(self, host: str, db_name: str, user: str, password: str) -> None:
        self.connection = psycopg2.connect(host=host, database=db_name, user=user, password=password)
        print("Connected to PostgreSQL database!")

    def add_activity(self, element: ActivityInfo) -> TaskInfo:
        task: TaskInfo = TaskInfo(-1, -1, -1, -1)
        task.incomplete_tasks = self.get_previous_tasks_count_for_user(element.user)
        task.tasks_before, task.waiting_time = self.get_tasks_info_before_new_task(element.payload_type)

        with self.connection.cursor(cursor_factory=DictCursor) as cursor:
            cursor.execute('INSERT INTO public."Payloads" (type, service, "user", status, text, link, preference, voice_model, video_name) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s) RETURNING id',
                           (element.payload_type.value, element.payload_service.value, element.user, element.status.value, element.text, element.link, element.preference, element.voice_model, element.video_name, ))

            self.connection.commit()
            task.id = cursor.fetchone()[0]

        return task

    def update_activity_status(self, element_id: int, status: StatusType) -> None:
        with self.connection.cursor(cursor_factory=DictCursor) as cursor:
            cursor.execute('UPDATE public."Payloads" SET status = %s WHERE id = %s', (status.value, element_id,))

        self.connection.commit()

    def update_activity_video_name(self, element_id: int, name: str) -> None:
        with self.connection.cursor(cursor_factory=DictCursor) as cursor:
            cursor.execute('UPDATE public."Payloads" SET video_name = %s WHERE id = %s', (name, element_id,))

        self.connection.commit()

    def restore_before_crash_state(self) -> None:
        with self.connection.cursor(cursor_factory=DictCursor) as cursor:
            cursor.execute('UPDATE public."Payloads" SET status = %s WHERE status = %s', ('READY', 'PRESENTING',))
            cursor.execute('UPDATE public."Payloads" SET status = %s WHERE status = %s', ('PENDING', 'IN_PROGRESS',))
            cursor.execute('UPDATE public."Payloads" SET status = %s WHERE status = %s', ('PENDING', 'DELAYED',))
            cursor.execute('UPDATE public."Payloads" SET status = %s WHERE status = %s', ('PENDING', 'SKIPPED',))

        self.connection.commit()

        with self.connection.cursor(cursor_factory=DictCursor) as cursor:
            self.restore_characters()

            cursor.execute('SELECT * FROM public."Payloads" WHERE status = %s ORDER BY status DESC, id', ('READY',))
            for row in cursor:
                if row["status"] == StatusType.READY.value:
                    url = f"http://localhost:8000/restore_ready_payload?row_id={row['id']}&payload_type={row['type']}&payload_service={row['service']}"
                    requests.get(url)

    def restore_characters(self) -> None:
        with self.connection.cursor(cursor_factory=DictCursor) as cursor:
            cursor.execute(f'SELECT * FROM (SELECT * FROM public."Payloads" WHERE type = ' + "'NAMED_DUMMY'" + ' ORDER BY id DESC LIMIT 10) subquery ORDER BY id ASC')
            for row in cursor:
                url = f"http://localhost:8000/restore_character?row_id={row['id']}&user={row['user']}&preference={row['preference']}"
                requests.get(url)

    def get_ready_tasks(self) -> list[str]:
        ready_tasks = []

        with self.connection.cursor(cursor_factory=DictCursor) as cursor:
            cursor.execute('SELECT * FROM public."Payloads" WHERE type in %s and status = %s and service IN %s ORDER BY id',(('TOPIC', 'MASHUP', 'STANDUP', 'CHAT'), 'READY', ('Discord', 'Telegram'),))
            for row in cursor:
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

    def get_running_tasks(self) -> list[str]:
        running_tasks = []

        with self.connection.cursor(cursor_factory=DictCursor) as cursor:
            cursor.execute('SELECT * FROM public."Payloads" WHERE type in %s and status = %s and service IN %s ORDER BY id', (('TOPIC', 'MASHUP', 'STANDUP', 'CHAT'), 'IN_PROGRESS', ('Discord', 'Telegram'),))
            for row in cursor:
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

    def get_pending_tasks(self) -> list[str]:
        pending_tasks = []

        with self.connection.cursor(cursor_factory=DictCursor) as cursor:
            cursor.execute('SELECT * FROM public."Payloads" WHERE type in %s and status = %s and service IN %s ORDER BY id', (('TOPIC', 'MASHUP', 'STANDUP', 'CHAT'), 'PENDING', ('Discord', 'Telegram'),))
            for row in cursor:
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

    def restore_delayed_tasks(self) -> None:
        with self.connection.cursor(cursor_factory=DictCursor) as cursor:
            cursor.execute('UPDATE public."Payloads" SET status = %s WHERE status = %s', ('PENDING', 'DELAYED',))

        self.connection.commit()

    def get_next_pending_task(self) -> ActivityInfo | None:
        with self.connection.cursor(cursor_factory=DictCursor) as cursor:
            cursor.execute('SELECT * FROM public."Payloads" WHERE type in %s and status = %s ORDER BY id', (('TOPIC', 'MASHUP', 'STANDUP', 'CHAT'), 'PENDING',))
            response = cursor.fetchone()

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

    def rerun_skipped_tasks(self) -> None:
        with self.connection.cursor(cursor_factory=DictCursor) as cursor:
            cursor.execute('UPDATE public."Payloads" SET status = %s WHERE status = %s', ('PENDING', 'SKIPPED',))

        self.connection.commit()

    def restore_lost_tasks(self, existing_tasks: list[int]) -> None:
        with self.connection.cursor(cursor_factory=DictCursor) as cursor:
            cursor.execute('SELECT * FROM public."Payloads" WHERE status = %s ORDER BY id', ('READY',))

            for row in cursor:
                if row['id'] not in existing_tasks:
                    requests.get(fr'http://localhost:8000/push_ready_payload?payload_id={row["id"]}&payload_type={row["type"]}&payload_service={row["service"]}')

    def get_previous_tasks_count_for_user(self, user: str) -> int:
        with self.connection.cursor(cursor_factory=DictCursor) as cursor:
            cursor.execute('SELECT COUNT(*) FROM public."Payloads" WHERE "user" = %s and status in %s GROUP BY "user"', (user, ('READY', 'IN_PROGRESS', 'PENDING', 'DELAYED'),))
            response = cursor.fetchone()

            return response['count'] if response is not None else 0

    def get_tasks_info_before_new_task(self, new_payload_type: ActivityVariantType) -> tuple[int, int]:
        with self.connection.cursor(cursor_factory=DictCursor) as cursor:
            cursor.execute("""SELECT type::text AS type_val, COUNT(*) AS count 
                                    FROM public."Payloads" 
                                    WHERE status in %s 
                                    GROUP BY type
                                    
                                    UNION ALL
                                    
                                    SELECT 'Total' AS type_val, COUNT(*) AS count 
                                    FROM public."Payloads" 
                                    WHERE status in %s 
                                    ORDER BY type_val
                                    """, (('READY', 'IN_PROGRESS', 'PENDING'), ('READY', 'IN_PROGRESS', 'PENDING'),))
            response = cursor.fetchall()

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
                if row[0] == ActivityVariantType.TOPIC.value:
                    current_waiting_time += 4 * row[1]
                if row[0] == ActivityVariantType.MASHUP.value:
                    current_waiting_time += 6 * row[1]
                if row[0] == ActivityVariantType.STANDUP.value:
                    current_waiting_time += 4 * row[1]
                if row[0] == ActivityVariantType.CHAT.value:
                    current_waiting_time += 4 * row[1]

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

            return response[-1][1], current_waiting_time
