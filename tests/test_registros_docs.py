"""Registros de documentação em arquivos próprios (docs/progresso, docs/duvidas), regra de 12/11/2026.

Cada entrada nova do diário e cada dúvida nova é um arquivo, para que PRs paralelos não entrem em conflito
no topo de PROGRESSO.md e DUVIDAS.md. Estes testes só conferem nomes e numeração; não há cálculo.
"""
import re
from pathlib import Path

DOCS = Path(__file__).resolve().parents[1] / "docs"
NOME_PROGRESSO = re.compile(r"^\d{4}-\d{2}-\d{2}-\d{4}-[a-z0-9][a-z0-9-]*\.md$")
NOME_DUVIDA = re.compile(r"^D-(\d+)\.md$")
TITULO_DUVIDA = re.compile(r"^## D-(\d+)\b", re.MULTILINE)


def _arquivos(pasta):
    return sorted(p for p in (DOCS / pasta).glob("*.md") if p.name != "README.md")


def test_nomes_das_entradas_do_progresso():
    for p in _arquivos("progresso"):
        assert NOME_PROGRESSO.match(p.name), f"{p.name}: use AAAA-MM-DD-HHMM-<item>.md (docs/progresso/README.md)"
        assert p.read_text(encoding="utf-8").lstrip().startswith("## "), f"{p.name}: comece com '## dd/mm/aaaa — item'"


def test_cada_duvida_tem_numero_unico():
    vistos = {}
    for n in TITULO_DUVIDA.findall((DOCS / "DUVIDAS.md").read_text(encoding="utf-8")):
        vistos.setdefault(int(n), "DUVIDAS.md")
    for p in _arquivos("duvidas"):
        m = NOME_DUVIDA.match(p.name)
        assert m, f"{p.name}: use D-<número>.md (docs/duvidas/README.md)"
        n = int(m.group(1))
        titulos = [int(t) for t in TITULO_DUVIDA.findall(p.read_text(encoding="utf-8"))]
        assert titulos == [n], f"{p.name}: o arquivo deve ter um único título '## D-{n} — ...'"
        assert n not in vistos, f"D-{n} já existe em {vistos[n]}"
        vistos[n] = p.name
