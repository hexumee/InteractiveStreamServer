import os


class DependencyProvider:
    def __init__(self):
        self.bert = None
        self.database = None
        self.llm = None
        self.repository = None
        self.rvc = None
        self.scraper = None
        self.uvr = None

    def provide_bert(self):
        # Синглтон модели ruBERT
        if self.bert is None:
            from core.bert import Bert
            self.bert = Bert(os.environ["BERT_MODEL_PATH"])

        return self.bert

    def provide_database(self):
        # Синглтон базы данных на основе установленного оверлея
        if self.database is None:
            from core.database import PostgresDB
            from core.types import OverlayVariantType

            match OverlayVariantType(os.environ["OVERLAY_MODE"]):
                case OverlayVariantType.GENSHIN:
                    self.database = PostgresDB(os.environ["DATABASE_HOST"], "NeuroGenshin", os.environ["DATABASE_USER"], os.environ["DATABASE_PASSWORD"])
                case OverlayVariantType.STARRAIL:
                    self.database = PostgresDB(os.environ["DATABASE_HOST"], "NeuroStarRail", os.environ["DATABASE_USER"], os.environ["DATABASE_PASSWORD"])

        return self.database

    def provide_llm(self):
        # Синглтон API языковых моделей
        if self.llm is None:
            from core.llm import Llm
            self.llm = Llm()

        return self.llm

    def provide_repository(self):
        # Синглтон репозитория активностей
        if self.repository is None:
            from core.repositories import PersistentRepository, RamdiskRepository
            from core.types import RepositoryVariantType

            match RepositoryVariantType(os.environ["REPOSITORY_MODE"]):
                case RepositoryVariantType.PERSISTENT:
                    self.repository = PersistentRepository(os.environ["REPOSITORY_PERSISTENT_MOUNT_POINT"])
                case RepositoryVariantType.RAMDISK:
                    self.repository = RamdiskRepository(os.environ["REPOSITORY_RAMDISK_MOUNT_POINT"], int(os.environ["REPOSITORY_RAMDISK_SIZE"]))

        return self.repository

    def provide_rvc(self):
        # Синглтон API Applio RVC (Gradio)
        if self.rvc is None:
            from core.rvc import Rvc
            self.rvc = Rvc(os.environ["RVC_API_URL"])

        return self.rvc

    def provide_scraper(self):
        # Синглтон драйвера Selenium
        if self.scraper is None:
            from core.scraper import Scraper
            self.scraper = Scraper()

        return self.scraper

    def provide_uvr(self):
        # Синглтон API UVR
        if self.uvr is None:
            from core.uvr import Uvr
            self.uvr = Uvr(os.environ["UVR_API_URL"])

        return self.uvr


DEPENDENCY_PROVIDER = DependencyProvider()
