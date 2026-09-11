import os


class DependencyProvider:
    def __init__(self):
        self._bert = None
        self._database = None
        self._llm = None
        self._repository = None
        self._rvc = None
        self._scraper = None
        self._uvr = None
        self._obs = None
        self._sio = None
        self._queue_worker = None

    def provide_bert(self):
        # Синглтон модели ruBERT
        if self._bert is None:
            from core.bert import Bert
            self._bert = Bert(os.environ["BERT_MODEL_PATH"])

        return self._bert

    def provide_database(self):
        # Синглтон базы данных на основе установленного оверлея
        if self._database is None:
            from core.database import PostgresDB
            from core.types import OverlayVariantType

            match OverlayVariantType(os.environ["OVERLAY_MODE"]):
                case OverlayVariantType.GENSHIN:
                    self._database = PostgresDB(os.environ["DATABASE_HOST"], "NeuroGenshin", os.environ["DATABASE_USER"], os.environ["DATABASE_PASSWORD"])
                case OverlayVariantType.STARRAIL:
                    self._database = PostgresDB(os.environ["DATABASE_HOST"], "NeuroStarRail", os.environ["DATABASE_USER"], os.environ["DATABASE_PASSWORD"])

        return self._database

    def provide_llm(self):
        # Синглтон API языковых моделей
        if self._llm is None:
            from core.llm import Llm
            self._llm = Llm()

        return self._llm

    def provide_repository(self):
        # Синглтон репозитория активностей
        if self._repository is None:
            from core.repositories import PersistentRepository, RamdiskRepository
            from core.types import RepositoryVariantType

            match RepositoryVariantType(os.environ["REPOSITORY_MODE"]):
                case RepositoryVariantType.PERSISTENT:
                    self._repository = PersistentRepository(os.environ["REPOSITORY_PERSISTENT_MOUNT_POINT"])
                case RepositoryVariantType.RAMDISK:
                    self._repository = RamdiskRepository(os.environ["REPOSITORY_RAMDISK_MOUNT_POINT"], int(os.environ["REPOSITORY_RAMDISK_SIZE"]))

        return self._repository

    def provide_rvc(self):
        # Синглтон API Applio RVC (Gradio)
        if self._rvc is None:
            from core.rvc import Rvc
            self._rvc = Rvc(os.environ["RVC_API_URL"])

        return self._rvc

    def provide_scraper(self):
        # Синглтон драйвера Selenium
        if self._scraper is None:
            from core.scraper import Scraper
            self._scraper = Scraper()

        return self._scraper

    def provide_uvr(self):
        # Синглтон API UVR
        if self._uvr is None:
            from core.uvr import Uvr
            self._uvr = Uvr(os.environ["UVR_API_URL"])

        return self._uvr

    def provide_obs(self):
        # Синглтон API OBS
        if self._obs is None:
            from core.obs import Obs
            self._obs = Obs(os.environ["OBS_API_HOST"], int(os.environ["OBS_API_PORT"]))

        return self._obs

    def provide_sio(self):
        if self._sio is None:
            from socketio import AsyncClient
            self._sio = AsyncClient(engineio_logger=False, logger=False)

        return self._sio

    def provide_queue_worker(self):
        if self._queue_worker is None:
            from core.workers import QueueWorker
            self._queue_worker = QueueWorker()

        return self._queue_worker


DEPENDENCY_PROVIDER = DependencyProvider()
