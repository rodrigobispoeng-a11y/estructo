"""AS.10h: a opção «Fixada» da escada marinheiro depois que a calha (AS.9q) usou o mesmo nome de constante para outro texto."""
from __future__ import annotations

import ast
import json
from collections import Counter
from pathlib import Path

import pytest

from estructo.aco import marinheiro as am
from estructo.aco import verificacao_edificio as ve
from estructo.aplicacoes import catalogo_ligacoes as ct
from estructo.aplicacoes import padroes_de_ligacao as pl
from estructo.aplicacoes import pilares_do_modelo as pdm
from estructo.modelo import arquivo_provisorio as arq
from estructo.modelo import conjuntos_metalicos as cj
from tests.test_calha_na_parede_as9q import _com_parede
from tests.test_escada_marinheiro_as10 import _escada
from tests.test_macros_metalicas_met20d import _galpao

GRAVADOS = ("Na parede", "Na terça e na parede")             # antes da troca e durante ela


def _aberto(p, tmp_path, tipo: str, chave: str, texto: str):
    """O projeto lido de um arquivo em que a macro foi gravada com este texto."""
    arq.salvar(p, tmp_path / "x.json")
    dados = json.loads((tmp_path / "x.json").read_text(encoding="utf-8"))
    for c in dados["projeto"]["edificios"][0]["conjuntos_metalicos"]:
        if c["tipo"] == tipo:
            c["parametros"][chave] = texto
    (tmp_path / "y.json").write_text(json.dumps(dados), encoding="utf-8")
    q = arq.abrir(tmp_path / "y.json")
    return q, next(c for c in q.edificios[0].conjuntos_metalicos if c.tipo == tipo)


def test_as_opcoes_de_cada_macro():
    da = {(t, p.chave): p.opcoes for t in (cj.MARINHEIRO, cj.COBRIR) for p in cj.PARAMETROS[t]}
    assert da[cj.MARINHEIRO, "fixacao"] == ("Na parede", "No perfil")
    assert da[cj.COBRIR, "apoio"] == ("Só na terça", "Na terça e na parede")


@pytest.mark.parametrize("texto", GRAVADOS)
def test_a_escada_gravada_abre_presa_na_parede(tmp_path, texto):
    p, e = _galpao(2)
    _escada(e)
    q, c = _aberto(p, tmp_path, cj.MARINHEIRO, "fixacao", texto)
    assert c.parametros["fixacao"] == "Na parede"
    v = cj.conferir(cj.MARINHEIRO, c.parametros)
    assert {"parede", "fck", "t_parede"} <= cj.valendo(cj.MARINHEIRO, v)
    r = ve.verificar(q, q.edificios[0], pdm.portico_resolvido(q, q.edificios[0]))
    nomes = {k.nome for x in r.perfis if x.tipo == am.TIPO for k in x.verificacoes}
    assert "Chumbadores da fixação: arrancamento" in nomes


def test_a_presa_no_perfil_fica_como_estava(tmp_path):
    p, e = _galpao(2)
    _escada(e)
    assert _aberto(p, tmp_path, cj.MARINHEIRO, "fixacao", "No perfil")[1].parametros["fixacao"] == "No perfil"


@pytest.mark.parametrize("texto", GRAVADOS)
def test_o_padrao_do_usuario_continua_na_biblioteca(tmp_path, texto):
    caminho, m = tmp_path / "padroes.json", ct.POR_ID["marinheiro-parede"]
    pl.guardar(caminho, pl.do_painel(m, {**m.parametros(), "largura": 0.50}, "Da obra", "U1001"))
    dados = json.loads(caminho.read_text(encoding="utf-8"))
    dados["padroes"][0]["valores"]["fixacao"] = texto
    caminho.write_text(json.dumps(dados, indent=2), encoding="utf-8")
    do_usuario = pl.como_modelo(pl.abrir(caminho)[0])
    assert do_usuario is not None and do_usuario.parametros()["fixacao"] == "Na parede" and do_usuario.parametros()["largura"] == 0.50


def test_a_calha_presa_na_parede_continua(tmp_path):
    p, _e, _telha = _com_parede()
    assert _aberto(p, tmp_path, cj.COBRIR, "apoio", "Na terça e na parede")[1].parametros["apoio"] == cj.NA_TERCA_E_NA_PAREDE


def test_nome_de_constante_nao_se_repete():
    """Com o mesmo nome em duas linhas do módulo, a de baixo troca o texto que a de cima gravou nos arquivos."""
    modulo = ast.parse(Path(cj.__file__).read_text(encoding="utf-8"))
    nomes = Counter(x.id for n in modulo.body if isinstance(n, ast.Assign) for alvo in n.targets for x in ast.walk(alvo)
                    if isinstance(x, ast.Name) and isinstance(x.ctx, ast.Store))
    assert not [n for n, k in nomes.items() if k > 1]
