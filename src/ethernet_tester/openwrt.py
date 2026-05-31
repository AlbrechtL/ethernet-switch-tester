from __future__ import annotations

import shlex
from dataclasses import dataclass
from typing import Callable


CommandRunner = Callable[[str], str]


@dataclass
class UciHelper:
    run_command: CommandRunner

    def get(self, path: str) -> str:
        return self.run_command(f"uci get {self._quote_path(path)}")

    def set(self, path: str, value: str, commit: bool = True) -> str:
        output = self.run_command(
            f"uci set {self._quote_path(path)}={shlex.quote(value)}"
        )
        if commit:
            self.commit(self._package_name(path))
        return output

    def delete(self, path: str, commit: bool = True) -> str:
        output = self.run_command(f"uci delete {self._quote_path(path)}")
        if commit:
            self.commit(self._package_name(path))
        return output

    def commit(self, package: str) -> str:
        return self.run_command(f"uci commit {self._quote_path(package)}")

    def revert(self, package: str) -> str:
        return self.run_command(f"uci revert {self._quote_path(package)}")

    @staticmethod
    def _package_name(path: str) -> str:
        package = path.split(".", 1)[0].strip()
        if not package:
            raise ValueError("UCI path must include a package name")
        return package

    @staticmethod
    def _quote_path(path: str) -> str:
        if not isinstance(path, str) or not path.strip() or any(ch.isspace() for ch in path):
            raise ValueError("UCI path must be a non-empty dotted identifier without spaces")
        return shlex.quote(path)
