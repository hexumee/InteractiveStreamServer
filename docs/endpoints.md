# Список конечных точек
Здесь описаны HTTP-маршруты FastAPI и события Socket.IO, используемые сервисами проекта и клиентом Unity.

## Socket.IO
Socket.IO-сервер запускается на `0.0.0.0:5000`. <br>
Остальные приложения подключаются к нему по WebSocket; в заголовке `identity` они передают имя сервиса. <br>

### Активности
| Событие                    | Отправитель → получатель                   | Данные или результат                                                                                                                                                                                           |
|----------------------------|--------------------------------------------|----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| `get_pinned_activities`    | Unity → Socket.IO → Unity                  | Без данных, cервер отправляет каждую подходящую закреплённую активность как `activity_is_ready` (сейчас включены `TOPIC` и `CHAT`)                                                                             |
| `queue_is_empty`           | Queue Worker → Unity                       | Без данных, очередь генерации пуста                                                                                                                                                                            |
| `activity_is_in_progress`  | Queue Worker → Unity                       | `{ "type": "...", "from": "..." }` (тип и автор генерируемой активности)                                                                                                                                       |
| `activity_is_ready`        | Queue Worker или REST API → Unity          | `{ "priority": ..., "id": ..., "payload_type": "...", "payload_service": "...", "from": "...", "topic": "...", "link": "...", "region": "...", "payload": [...] }` (содержит готовую активность и её манифест) |
| `activity_is_presenting`   | Unity → Socket.IO → база данных            | `{ "id": ... }` (переводит активность в состояние `PRESENTING`)                                                                                                                                                |
| `activity_is_done`         | Unity → Socket.IO → база данных            | `{ "id": ... }` (переводит активность в состояние `DONE`)                                                                                                                                                      |
| `start_recording_activity` | Unity → Socket.IO → OBS                    | Без данных, начинает запись в OBS                                                                                                                                                                              |
| `stop_recording_activity`  | Unity → Socket.IO → OBS и Archive Uploader | `{ "id": ..., "type": "...", "source": "..." }` (останавливает запись, сохраняет видео и ставит его в очередь загрузки)                                                                                        |
| `add_to_uploader_queue`    | Socket.IO → Archive Uploader               | `{ "video_path": "...", "manifest_path": "..." }` (пути к записи и манифесту, генерируется после `stop_recording_activity`)                                                                                    |

У `activity_is_ready` поля `payload_type` – тип активности, `payload_service` – источник (`Discord`, `Telegram`, `DonatePay` или `Pinned`), `payload` – полезная нагрузка активности (актор, текст реплики, пути к аудиофайлам). <br>
Состав элементов массива зависит от типа активности.

### Управление сценами и приёмом активностей
| Событие                  | Отправитель → получатель                           | Данные или результат                                                                                         |
|--------------------------|----------------------------------------------------|--------------------------------------------------------------------------------------------------------------|
| `skip_current_scene`     | REST API → Unity                                   | Без данных, пропустить текущую сцену                                                                         |
| `skip_future_scene`      | REST API → Unity                                   | `{ "activity_id": ... }` (пропустить сцену с указанным ID активности)                                        |
| `bot_is_delaying_tasks`  | REST API управляет Queue Worker; Socket.IO → Unity | Без данных, новые активности получают статус `DELAYED` и Unity уведомляется о паузе                          |
| `bot_is_accepting_tasks` | REST API управляет Queue Worker; Socket.IO → Unity | Без данных (очередь возобновляется, отложенные задачи восстанавливаются, Unity уведомляется о возобновлении) |

### Уведомления и болванчики
| Событие                | Отправитель → получатель        | Данные или результат                                                                                                                                         |
|------------------------|---------------------------------|--------------------------------------------------------------------------------------------------------------------------------------------------------------|
| `send_ping_message`    | Unity → Socket.IO → Discord Bot | `{ "source": "...", "from": "..." }` (уведомление о начале показа активности)                                                                                |
| `delete_ping_message`  | Unity → Socket.IO → Discord Bot | Без данных, удаляет предыдущее уведомление                                                                                                                   |
| `log_scenario`         | Queue Worker → Discord Bot      | `{ "row_id": ..., "source": "...", "message": "..." }` (отправляет сценарий в журнал)                                                                        |
| `log_mashup`           | REST API → Discord Bot          | `{ "row_id": ..., "source": "...", "link": "..." }` (сообщает о поступившей заявке на мэшап)                                                                 |
| `log_donation`         | REST API → Discord Bot          | `{ "row_id": ..., "activity_type": "...", "from": "..." }` (сообщает о донате)                                                                               |
| `show_overlay_message` | DonatePay Listener → Unity      | `{ "message": "...", "being_repeated": ..., "is_pinned": ... }` (показывает сообщение в оверлее)                                                             |
| `put_dummy`            | REST API или Socket.IO → Unity  | `{ "character_id": ..., "from": "...", "preference": "..." }` (создаёт болванчика, при подключении Unity сервер повторно отправляет сохранённых болванчиков) |
| `remove_dummy_by_id`   | REST API → Unity                | `{ "dummy_id": ... }` (удаляет болванчика)                                                                                                                   |

## Socket.IO API UVR
Это отдельный Socket.IO-сервер, добавляемый патчем из [uvr_patch.md](uvr_patch.md). <br>
В патче он слушает `localhost:8015` (адрес клиента задаётся через `UVR_API_URL`). Эти события управляют окном UVR и не относятся к Socket.IO-серверу Unity на порту `5000`.

| Событие                     | Направление  | Данные или результат                                                  |
|-----------------------------|--------------|-----------------------------------------------------------------------|
| `uvr_init`                  | Клиент → UVR | Без данных, сохраняет event loop для ответа о завершении обработки    |
| `uvr_set_input_file`        | Клиент → UVR | `{ "path": [...] }` (выбирает входной файл)                           |
| `uvr_set_output_folder`     | Клиент → UVR | `{ "path": "..." }` (задаёт каталог результата)                       |
| `uvr_set_processing_method` | Клиент → UVR | `{ "method": "..." }` (выбирает `MDX`, `VR`, `Demucs` или `Ensemble`) |
| `uvr_select_stems`          | Клиент → UVR | `{ "stems": [...] }` (выбирает дорожки/режим разделения)              |
| `uvr_use_gpu`               | Клиент → UVR | `{ "value": ... }` (переключает использование GPU)                    |
| `uvr_set_mdx_model`         | Клиент → UVR | `{ "model": "..." }` (выбирает модель MDX)                            |
| `uvr_set_vr_model`          | Клиент → UVR | `{ "model": "..." }` (выбирает модель VR)                             |
| `uvr_start_processing`      | Клиент → UVR | Без данных, запускает обработку                                       |
| `uvr_processing_finished`   | UVR → клиент | Без данных, обработка завершена                                       |

## FastAPI
REST API слушает `0.0.0.0:8000`. Параметры, не передаваемые JSON-телом, являются query-параметрами. <br>
FastAPI публикует интерактивную схему по адресу `/docs`.

### Активности и очередь

| Путь                   | Метод | Параметры                                         | Описание и ответ                                                                                                                                                                                                                                    |
|------------------------|-------|---------------------------------------------------|-----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| `/check_user_timeout`  | GET   | `user` – строка; `activity_type` – тип активности | Возвращает `{"status": "HAS_COOLDOWN", "time_left": ...}` или `{"status": "HAS_NO_COOLDOWN"}` (для `MASHUP` устанавливается таймаут 600 секунд, для остальных типов – от 180 до 600 секунд в зависимости от числа незавершённых задач пользователя) |
| `/add_activity`        | POST  | JSON-тело                                         | Создаёт активность в базе данных и ставит её в очередь либо отправляет запрос на создание болванчика                                                                                                                                                |
| `/get_queue_info`      | GET   | –                                                 | Возвращает массивы строк `ready`, `in_progress` и `pending` для отображения очереди                                                                                                                                                                 |
| `/stream_audio`        | GET   | `path` – путь к файлу                             | Возвращает WAV-файл (для пути с `pinned` используется путь напрямую, остальные пути разрешаются относительно репозитория)                                                                                                                           |
| `/push_ready_activity` | POST  | JSON-тело                                         | Повторно отправляет Unity готовую активность из сохранённого `manifest.json`                                                                                                                                                                        |

Пример `/add_activity`:
```json
{
  "activity_type": "TOPIC",
  "activity_service": "Telegram",
  "user": "example",
  "text": "My topic",
  "link": "",
  "preference": "",
  "voice_model": ""
}
```

Допустимые `activity_type`: `NAMED_DUMMY`, `TOPIC`, `MASHUP`, `STANDUP`, `CHAT`, `RANDOM`. <br>
Допустимые `activity_service`: `Discord`, `Telegram`, `DonatePay`. 

Обычная заявка возвращает `ACCEPTED` с `row_id`, `timeout`, `tasks_before` и `waiting_time` либо `DELAYED` с `row_id` и `timeout`, если очередь приостановлена. <br>
Для `NAMED_DUMMY` возвращается `DUMMY_SPAWNED` с `character_name` и `preference` (если предпочтение пустое, болванчик не создаётся).

Пример `/push_ready_activity`:
```json
{
  "activity_id": 12345,
  "activity_type": "TOPIC",
  "activity_service": "Discord"
}
```

### Управление сценой и очередью
| Путь                  | Метод  | Параметры                   | Описание и ответ                                                                                |
|-----------------------|--------|-----------------------------|-------------------------------------------------------------------------------------------------|
| `/skip_current_scene` | PUT    | —                           | Отправляет событие `skip_current_scene` в Unity                                                 |
| `/skip_future_scene`  | PUT    | `activity_id` – целое число | Отправляет `skip_future_scene` в Unity и меняет статус активности на `DECLINED`                 |
| `/toggle_bot_status`  | PUT    | —                           | Приостанавливает или возобновляет Queue Worker, возвращаемый `status` описывает смену состояния |
| `/remove_dummy`       | DELETE | `dummy_id` – целое число    | Отправляет в Unity событие `remove_dummy_by_id`                                                 |

Примеры query-параметров:
```text
GET /check_user_timeout?user=example&activity_type=TOPIC
PUT /skip_future_scene?activity_id=12345
DELETE /remove_dummy?dummy_id=123
```
