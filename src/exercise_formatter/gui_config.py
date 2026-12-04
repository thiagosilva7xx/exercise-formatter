from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import threading
import uuid
from dataclasses import dataclass
from pathlib import Path

SCHEMA = 1
APP_DIR_NAME = "ExerciseFormatter"
CONFIG_NAME = "config.json"
LIBRARY_NAME = "modelos"
MAX_RECENTS = 10
MODEL_SUFFIXES = (".docx", ".dotx")
_FORBIDDEN_NAME = re.compile(r'[\\/:*?"<>|\x00-\x1f]')


def default_app_dir() -> Path:
    appdata = os.environ.get("APPDATA")
    if appdata:
        return Path(appdata) / APP_DIR_NAME
    return Path.home() / f".{APP_DIR_NAME.lower()}"


def file_hash(path: str | Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _defaults() -> dict:
    return {"schema": SCHEMA, "recents": [], "prefs": {}, "models": {}}


class ConfigStore:
    """A configuração do usuário."""

    def __init__(self, directory: str | Path | None = None) -> None:
        self.directory = Path(directory) if directory is not None else default_app_dir()
        self.path = self.directory / CONFIG_NAME
        self.data = _defaults()
        self.problem: str | None = None
        self.writable = True
        self._lock = threading.Lock()


    def load(self) -> None:
        self.data, self.problem = _defaults(), None
        try:
            text = self.path.read_text(encoding="utf-8")
        except FileNotFoundError:
            return
        except OSError as error:
            self.problem = f"não foi possível ler a configuração ({error.strerror or error})"
            return
        except ValueError:
            self.problem = "a configuração estava corrompida e foi reiniciada"
            return
        try:
            loaded = json.loads(text)
        except ValueError:
            self.problem = "a configuração estava corrompida e foi reiniciada"
            return
        if not isinstance(loaded, dict) or loaded.get("schema") != SCHEMA:
            self.problem = "a configuração é de outra versão do programa e foi reiniciada"
            return
        for key, expected in (("recents", list), ("prefs", dict), ("models", dict)):
            value = loaded.get(key)
            if isinstance(value, expected):
                self.data[key] = value
        self.data["recents"] = [item for item in self.data["recents"] if isinstance(item, str)]

    def save(self) -> bool:
        with self._lock:
            temporary = self.path.with_name(f"{self.path.name}.{uuid.uuid4().hex}.tmp")
            try:
                self.directory.mkdir(parents=True, exist_ok=True)
                temporary.write_text(json.dumps(self.data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
                os.replace(temporary, self.path)
            except OSError:
                self.writable = False
                return False
            finally:
                temporary.unlink(missing_ok=True)
            self.writable = True
            return True


    @property
    def recents(self) -> list[str]:
        return list(self.data["recents"])

    def add_recent(self, path: str | Path) -> None:
        text = str(path)
        key = os.path.normcase(os.path.abspath(text))
        kept = [item for item in self.data["recents"] if os.path.normcase(os.path.abspath(item)) != key]
        self.data["recents"] = [text, *kept][:MAX_RECENTS]

    def forget_recent(self, path: str | Path) -> None:
        key = os.path.normcase(os.path.abspath(str(path)))
        self.data["recents"] = [i for i in self.data["recents"] if os.path.normcase(os.path.abspath(i)) != key]


    def pref(self, name: str, default=None):
        return self.data["prefs"].get(name, default)

    def set_pref(self, name: str, value) -> None:
        self.data["prefs"][name] = value


    def model_entry(self, key: str) -> dict:
        entry = self.data["models"].get(key)
        return entry if isinstance(entry, dict) else {}

    def set_model_entry(self, key: str, **values) -> None:
        entry = dict(self.model_entry(key))
        for name, value in values.items():
            if value is None:
                entry.pop(name, None)
            else:
                entry[name] = value
        self.data["models"][key] = entry


class LibraryError(ValueError):
    """Falha de uso da biblioteca de modelos, com a mensagem pronta, em português."""


@dataclass(frozen=True)
class LibraryModel:
    """Um modelo de prova guardado na biblioteca do usuário: nome amigável e caminho."""
    name: str
    path: Path


class ModelLibrary:
    """A pasta ``modelos`` do usuário."""

    def __init__(self, directory: str | Path | None = None) -> None:
        self.directory = Path(directory) if directory is not None else default_app_dir() / LIBRARY_NAME

    def list(self) -> list[LibraryModel]:
        try:
            entries = sorted(self.directory.iterdir(), key=lambda p: p.name.casefold())
        except OSError:
            return []
        return [LibraryModel(p.stem, p) for p in entries if p.is_file() and p.suffix.lower() in MODEL_SUFFIXES]

    def find(self, name: str) -> LibraryModel | None:
        return next((model for model in self.list() if model.name.casefold() == name.strip().casefold()), None)

    @staticmethod
    def clean_name(name: str) -> str:
        cleaned = " ".join(_FORBIDDEN_NAME.sub(" ", name).split()).strip(" .")
        if not cleaned:
            raise LibraryError("dê um nome ao modelo (sem os caracteres \\ / : * ? \" < > |)")
        return cleaned

    def add(self, source: str | Path, name: str) -> LibraryModel:
        source = Path(source)
        if source.suffix.lower() not in MODEL_SUFFIXES:
            raise LibraryError("só modelos .docx ou .dotx entram na biblioteca")
        if not source.is_file():
            raise LibraryError(f"o arquivo do modelo não foi encontrado: {source}")
        cleaned = self.clean_name(name)
        if self.find(cleaned) is not None:
            raise LibraryError(f"já existe um modelo chamado {cleaned!r} na biblioteca: escolha outro nome")
        try:
            self.directory.mkdir(parents=True, exist_ok=True)
            target = self.directory / (cleaned + source.suffix.lower())
            shutil.copy2(source, target)
        except OSError as error:
            raise LibraryError(
                f"não foi possível guardar o modelo na biblioteca ({error.strerror or error}); "
                "o arquivo original continua onde estava e pode ser usado com Escolher arquivo…"
            ) from error
        return LibraryModel(cleaned, target)

    def remove(self, name: str) -> None:
        model = self.find(name)
        if model is None:
            raise LibraryError(f"o modelo {name!r} não está na biblioteca")
        if model.path.parent.resolve() != self.directory.resolve():
            raise LibraryError("só as cópias da biblioteca podem ser removidas")
        try:
            model.path.unlink()
        except OSError as error:
            raise LibraryError(f"não foi possível remover o modelo da biblioteca ({error.strerror or error})") from error
