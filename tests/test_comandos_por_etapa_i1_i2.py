"""I1 + I2 (revisão do código, 10/12/2026): comandos, botões e dicas registrados por etapa, para as frentes não colidirem
em `janela_principal._ligar_comandos`, na tabela única do `ribbon.py` e no `dicas_botoes.py`.

Regras conferidas (sem lista copiada à mão):
- cada arquivo de `ribbon_etapas/` declara a etapa do seu número, e `ribbon.ETAPAS` é a sequência 1, 2, ... sem buraco;
- cada arquivo de `principal/acoes_etapas/` só liga comandos da sua etapa (o `geral`, só os que não estão em etapa
  nenhuma), cada comando uma vez só em todos os arquivos, e todo comando existe no registro;
- nenhuma dica repetida entre os arquivos de `dicas_etapas/` (o `DICAS_BOTOES` junta sem perder nenhuma).
"""
from __future__ import annotations

import importlib
import pkgutil
import re

import pytest

from estructo_ui import ribbon_etapas
from estructo_ui.principal import acoes_etapas
from estructo_ui.ribbon import ETAPAS


def _modulos(pacote):
    return [importlib.import_module(f"{pacote.__name__}.{m.name}") for m in pkgutil.iter_modules(pacote.__path__)]


def _ids_da_etapa(etapa) -> set[str]:
    return {it.id for a in etapa.abas for g in a.grupos for it in g.itens}


def test_ribbon_um_arquivo_por_etapa_na_ordem():
    assert [e.numero for e in ETAPAS] == list(range(1, len(ETAPAS) + 1))
    for m in _modulos(ribbon_etapas):
        numero = int(re.match(r".*\.e(\d\d)_", m.__name__).group(1))
        assert m.ETAPA.numero == numero and ETAPAS[numero - 1] is m.ETAPA


def test_acoes_por_etapa_sem_repetir_e_na_etapa_certa():
    from estructo_ui.comandos import APELIDOS
    por_etapa = {e.numero: _ids_da_etapa(e) for e in ETAPAS}
    todos_da_ribbon = set().union(*por_etapa.values())
    vistos: list[str] = []
    for m in acoes_etapas.MODULOS:
        ids = [APELIDOS.get(i, i) for i, _alvo in m.ACOES]
        vistos += ids
        nome = m.__name__.rsplit(".", 1)[1]
        if nome == "geral":
            assert not set(ids) & todos_da_ribbon, nome
        else:
            numero = int(nome[1:3])
            assert set(ids) <= por_etapa[numero], (nome, set(ids) - por_etapa[numero])
    assert len(vistos) == len(set(vistos))
    assert set(acoes_etapas.MODULOS) == {m for m in _modulos(acoes_etapas)}


def test_todo_comando_das_acoes_existe_no_registro(qtbot):
    from estructo_ui.janela_principal import JanelaPrincipal
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    for ident, alvo in acoes_etapas.acoes():
        assert j.registro.implementado(ident), ident
        if isinstance(alvo, str):
            assert callable(getattr(j, alvo)), alvo


def test_dicas_sem_repetir_entre_arquivos():
    from estructo_ui import dicas_etapas
    from estructo_ui.dicas_botoes import DICAS_BOTOES
    chaves: list[str] = []
    for m in _modulos(dicas_etapas):
        chaves += list(getattr(m, "DICAS", {}))
    assert len(chaves) == len(set(chaves)) == len(DICAS_BOTOES)


@pytest.mark.parametrize("mod", ["estructo_ui.ribbon_dados", *[f"estructo_ui.ribbon_etapas.{m.name}"
                                                                 for m in pkgutil.iter_modules(ribbon_etapas.__path__)]])
def test_declaracao_da_ribbon_sem_qt(mod):
    import ast
    import inspect
    fonte = inspect.getsource(importlib.import_module(mod))
    for n in ast.walk(ast.parse(fonte)):
        if isinstance(n, (ast.Import, ast.ImportFrom)):
            nome = n.module if isinstance(n, ast.ImportFrom) else n.names[0].name
            assert not (nome or "").startswith("PySide6"), mod
