"""Build a reproducible, dependency-free Python zipapp and its checksum."""

from hashlib import sha256
from pathlib import Path
import runpy
from zipfile import ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "dist"
START = """Retestbook

Python 3.10+ with SQLite  /  Python 3.10+ com SQLite
Extract the ZIP, then open a terminal in this folder.
Extraia o ZIP e abra um terminal nesta pasta.

    python retestbook.pyz demo

Tab   Compare rounds     Comparar rodadas
/     Search             Buscar
:     Commands           Comandos
?     Keyboard help      Atalhos
q     Quit               Sair

Demo changes disappear on exit. Exported files remain on disk.
Ao sair, as mudanças na demonstração são descartadas. Os relatórios exportados ficam salvos.

The notebook is unencrypted. Review reports before sharing.
O banco local fica sem criptografia. Revise os relatórios antes de compartilhá-los.

https://github.com/Atract0n/retestbook
https://github.com/Atract0n/retestbook/blob/main/README.pt-BR.md
"""


def put(archive, name, content):
    entry = ZipInfo(name)
    entry.create_system = 3
    entry.external_attr = 0o100644 << 16
    archive.writestr(entry, content)


def build():
    OUT.mkdir(exist_ok=True)
    path = OUT / "retestbook.pyz"
    sources = sorted((ROOT / "retestbook").glob("*.py")) + [ROOT / "LICENSE"]
    with ZipFile(path, "w") as archive:
        put(archive, "__main__.py", "from retestbook.cli import main\nraise SystemExit(main())\n")
        for source in sources:
            name = source.relative_to(ROOT).as_posix()
            put(archive, name, source.read_bytes().replace(b"\r\n", b"\n"))
    checksum = sha256(path.read_bytes()).hexdigest()
    sums = f"{checksum}  {path.name}\n"
    (OUT / "SHA256SUMS").write_bytes(sums.encode())
    version = runpy.run_path(str(ROOT / "retestbook" / "__init__.py"))["__version__"]
    bundle = OUT / f"retestbook-{version}.zip"
    with ZipFile(bundle, "w") as archive:
        put(archive, path.name, path.read_bytes())
        put(archive, "START.txt", START)
        put(archive, "SHA256SUMS", sums)
        put(archive, "LICENSE", (ROOT / "LICENSE").read_bytes().replace(b"\r\n", b"\n"))
    print(sums, end="")
    print(f"{sha256(bundle.read_bytes()).hexdigest()}  {bundle.name}")


if __name__ == "__main__":
    build()
