# Interactive Stream Server
Сервер интерактивного нейрострима: принимает предложения из Discord и Telegram, генерирует активности, передаёт их Unity через Socket.IO и отправляет записи показа в Telegram.

## Как запустить
```powershell
python.exe -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe .\tools\update_chromedriver.py
Copy-Item .env.example .env
```

Заполните корневой `.env` и создайте файл `.env` для выбранного оверлея с токенами ботов. <br>
Перед запуском подготовьте PostgreSQL, модель [ruBERT](https://huggingface.co/seara/rubert-base-cased-ru-go-emotions), [Applio RVC](https://github.com/IAHispano/Applio), Chrome и ChromeDriver, FFmpeg и FFprobe, патченную версию UVR, OBS WebSocket и настройки Telegram/Discord/DonatePay для нужных функций. Для `RAMDISK` потребуется [ImDisk](https://sourceforge.net/projects/imdisk-toolkit). <br> 
Сценарии сейчас генерирует Selenium-скрейпер через веб-интерфейс ChatGPT (для его работы нужны Chrome и доступ к сервису), иначе используйте ProxyAPI. <br>

Описание параметров находится в [переменных окружения](docs/environ.md).

Запускайте из корня репозитория:
```powershell
.\.venv\Scripts\python.exe .\launcher.py
```

Launcher последовательно запускает Socket.IO-сервер, REST API и ботов. Он не запускает PostgreSQL, OBS, UVR или Applio.

## Документация
- [Устройство проекта и поток обработки](docs/architecture.md)
- [HTTP-маршруты и события Socket.IO](docs/endpoints.md)
- [Переменные окружения](docs/environ.md)
- [Оверлеи](docs/overlays.md)
- [Патч UVR](docs/uvr_patch.md)
