"""IU.2 (28/11/2026): textos de tela sem códigos internos do desenvolvimento.

O levantamento de interface achou 44 textos de tela com «Fase C», «(G02)», «gate G10B», «item Q.5j», «ADR-0008» e
«D-468» (prompts, dicas, avisos e painel de propriedades). Esses códigos ficam no código e nos documentos; a tela
cita só a norma. Exceção: as telas de resultado e memória que marcam uma hipótese de cálculo com a dúvida que a
registra (CLAUDE.md: hipótese conservadora marcada como tal na memória de cálculo)."""
from __future__ import annotations

import ast
import re
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1] / "estructo_ui"

ETAPA = re.compile(r"\(G\d\d[A-Z]?\)|\bG\d\d[A-Z]?\b(?!T')|\bgate\b|\bFase [A-Z]\b|\bitem [A-Z]\.\d|\bADR-\d"
                   r"|\b[PQUSVKJ]\.\d+[a-z]\d*\b|\bDUVIDAS\b")
DUVIDA = re.compile(r"\bD-\d{2,3}\b")
# telas de resultado e memória: a dúvida marca a hipótese de cálculo
MEMORIA = {"janelas/calculadora_pilar.py", "janelas/diagramas_viga.py", "janelas/resultados_blocos.py",
           "janelas/secao_obliqua.py", "pilares/analise_abas.py", "blocos/visualizador.py",
           "janelas/estabilidade_global.py"}
# chaves de código que não aparecem como texto (funcionalidade; prefixo dos nós da explicação da estabilidade)
CHAVES_DE_FUNCIONALIDADE = {"G04T", "G06-"}


def _textos(arquivo: Path):
    arvore = ast.parse(arquivo.read_text(encoding="utf-8"))
    docs = set()
    for no in ast.walk(arvore):
        corpo = getattr(no, "body", None)
        if (isinstance(no, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and corpo
                and isinstance(corpo[0], ast.Expr) and isinstance(corpo[0].value, ast.Constant)):
            docs.add(id(corpo[0].value))
    for no in ast.walk(arvore):
        if isinstance(no, ast.Constant) and isinstance(no.value, str) and id(no) not in docs:
            yield no.lineno, no.value


def test_textos_de_tela_sem_codigos_internos():
    achados = []
    for arquivo in sorted(RAIZ.rglob("*.py")):
        rel = arquivo.relative_to(RAIZ).as_posix()
        for linha, texto in _textos(arquivo):
            if texto in CHAVES_DE_FUNCIONALIDADE or texto.lstrip().startswith(("J.1h:",)):
                continue
            if ETAPA.search(texto) or (rel not in MEMORIA and DUVIDA.search(texto)):
                achados.append(f"{rel}:{linha}: {texto[:80]!r}")
    assert not achados, "códigos internos em texto de tela:\n" + "\n".join(achados)
