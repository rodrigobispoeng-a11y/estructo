"""G15.3: o que o instalador pode levar e o que a cópia instalada precisa para rodar (sem gerar o executável; isso é do
workflow «instalador», num Windows limpo)."""
from __future__ import annotations

import ast
import json
import re
from pathlib import Path

from estructo_ui import autoteste

RAIZ = Path(__file__).resolve().parents[1]


def test_processo_de_trabalho_nao_abre_outra_janela():
    """`freeze_support` é a primeira chamada do `main`: antes dela nada do Qt pode rodar no processo filho."""
    main = next(n for n in ast.parse((RAIZ / "app.py").read_text(encoding="utf-8")).body
                if isinstance(n, ast.FunctionDef) and n.name == "main")
    chamadas = [n.value for n in main.body if isinstance(n, ast.Expr) and isinstance(n.value, ast.Call)]
    assert ast.unparse(chamadas[0]) == "multiprocessing.freeze_support()"


def test_biblioteca_do_escritorio_so_entra_quando_pedida():
    """Todo arquivo de biblioteca-padrao/ no spec passa pelo `_particular`, desligado sem ESTRUCTO_COM_BIBLIOTECA."""
    spec = (RAIZ / "instalador" / "estructo.spec").read_text(encoding="utf-8")
    linhas = spec.splitlines()
    levados = [i for i, linha in enumerate(linhas) if re.search(r'dados \+= \[\("\.\./biblioteca-padrao/', linha)]
    assert len(levados) == 5 + 1
    for i in levados:
        nome = re.search(r'biblioteca-padrao/([^"]+)"', linhas[i])[1]
        assert linhas[i - 1].startswith(f'if _particular("{nome}"):')
    assert 'COM_BIBLIOTECA = _os.environ.get("ESTRUCTO_COM_BIBLIOTECA") == "1"' in spec


def test_autoteste_relata_cada_etapa_mesmo_com_erro(tmp_path, monkeypatch):
    monkeypatch.setattr(autoteste, "_bibliotecas", lambda: {"conferidas": 1})
    monkeypatch.setattr(autoteste, "_render", dict)
    monkeypatch.setattr(autoteste, "_janela", lambda projeto, captura: {})

    def quebrado():
        raise ImportError("faltou no pacote")
    monkeypatch.setattr(autoteste, "_nucleo", quebrado)
    saida = tmp_path / "r.json"
    assert autoteste.rodar(str(saida)) == 1
    etapas = json.loads(saida.read_text(encoding="utf-8"))["etapas"]
    assert "faltou no pacote" in etapas["nucleo"]["erro"]
    assert etapas["janela"]["ok"] and "calculo" not in etapas
