"""AS.7e na tela: a distribuição do grupo nas propriedades e a ferramenta «Furos e parafusos» no 3D, pelos cliques."""
from __future__ import annotations

import math

import pytest
from test_ajuste_na_tela_met34 import achar, clicar, j  # noqa: F401
from test_chapas_na_tela_as7 import k  # noqa: F401
from test_furos_e_padroes_na_tela_as7d import escolher, visiveis
from test_macros_de_ligacao_met28 import g  # noqa: F401

from estructo.aplicacoes import lancar_pecas as lp
from estructo.modelo import pecas_soldadas as ps
from estructo.propriedades import VALOR_MISTO, valores_comuns
from estructo_ui.janelas import elementos as el
from estructo_ui.vista_trabalho import quadro as qd


def grupo(k, x=0.35, y=0.2, **valores):  # noqa: F811
    """Um grupo de furos na chapa, sem passar pela tela."""
    v = lp.ValoresDosParafusos(objeto=lp.FUROS, furo=18.0, **valores)
    from estructo.modelo import vistas_trabalho as vt
    feito = lp.parafusos(k.edificio, vt.VistaTrabalho("", (22.0, 5.0, 10.0), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0)), [(x, y)], v)
    assert k.executor(feito.diferenca)
    return feito.ids[0]


def atributos(k, *ids):  # noqa: F811
    return [el.AtributosParafusosMetalicos(achar(k, i), k.edificio) for i in ids]


def chaves(objetos):
    return [p.chave for p in el.descricao_parafusos_metalicos(objetos).propriedades if p.grupo == "Distribuição"]


def mudar(k, ids, **alteracoes):  # noqa: F811
    return k.executor(el.AtributosParafusosMetalicos.comando(k.edificio, atributos(k, *ids), {f"dist_{c}": v for c, v in alteracoes.items()}))


def lugares(k, ident):  # noqa: F811
    return sorted((round(1000 * (x - 22.0), 1), round(1000 * (y - 5.0), 1)) for x, y, _z in achar(k, ident).lugares)


# --- nas propriedades ---------------------------------------------------------------------------------------------------
def test_propriedades_mudam_as_medidas_e_o_arranjo(k):  # noqa: F811
    i = grupo(k, linhas=2, colunas=2, passo_v=0.1, passo_h=0.1)
    a = atributos(k, i)
    assert chaves(a) == ["dist_arranjo", "dist_linhas", "dist_colunas", "dist_passo_v", "dist_passo_h"]
    assert [a[0].get(c) for c in chaves(a)] == [lp.RETANGULAR, 2, 2, 100.0, 100.0]
    assert mudar(k, [i], linhas=1.0, passo_h=200.0) and lugares(k, i) == [(250, 200), (450, 200)]
    assert mudar(k, [i], arranjo=lp.CIRCULAR)
    a = atributos(k, i)
    assert chaves(a) == ["dist_arranjo", "dist_quantidade", "dist_circulo", "dist_inicio", "dist_abertura"] and a[0].get("dist_circulo") == 200.0
    assert mudar(k, [i], inicio=math.pi / 2) and lugares(k, i) == [(350, 100), (350, 300)]
    assert atributos(k, i)[0].get("dist_inicio") == pytest.approx(math.pi / 2)


def test_selecao_de_varios_grupos(k):  # noqa: F811
    a, b = grupo(k, 0.25), grupo(k, 0.45, linhas=1)
    d = el.descricao_parafusos_metalicos(objetos := atributos(k, a, b))
    assert "dist_passo_v" in chaves(objetos) and valores_comuns(d, objetos)["dist_linhas"] is VALOR_MISTO
    assert mudar(k, [a, b], linhas=3.0) and [len(achar(k, i).lugares) for i in (a, b)] == [6, 6]
    c = grupo(k, 0.35, 0.33, arranjo=lp.CIRCULAR, circulo=0.06, quantidade=3)
    assert chaves(atributos(k, a, c)) == ["dist_arranjo"]


def test_livres_avisam_e_fora_da_peca_se_conta(k):  # noqa: F811
    i = grupo(k, linhas=1, colunas=2, passo_h=0.1)
    assert mudar(k, [i], colunas=3.0, passo_h=300.0)                  # 50, 350 e 650, este fora da chapa de 600
    a, = atributos(k, i)
    assert a.get("presas") == "C1; 1 fora das peças"
    p = achar(k, i)
    p.lugares = [*p.lugares[:2], (22.5, 5.31, 10.0)]
    a = atributos(k, i)
    assert chaves(a) == ["dist_arranjo"] and a[0].get("dist_arranjo") == el.LIVRE
    assert mudar(k, [i], arranjo=lp.RETANGULAR) and len(achar(k, i).lugares) == 4


def test_diametro_e_distribuicao_de_uma_vez(k):  # noqa: F811
    i = grupo(k, linhas=1, colunas=2, passo_h=0.06)
    dif = el.AtributosParafusosMetalicos.comando(k.edificio, atributos(k, i), {"largura_do_furo": 80.0, "dist_passo_h": 200.0, "nome": "Do berço"})
    assert k.executor(dif) and achar(k, i).furo == 80.0 and achar(k, i).nome == "Do berço" and lugares(k, i) == [(250, 200), (450, 200)]


def test_o_grupo_da_ligacao_so_mostra(k):  # noqa: F811
    i = grupo(k)
    from estructo.modelo import ligacoes_modelo as lgm
    x = lgm.LigacaoMetalica("L1", criadas={"parafusos": i})
    k.edificio.ligacoes_metalicas.append(x)
    [p] = [p for p in el.descricao_parafusos_metalicos(atributos(k, i)).propriedades if p.grupo == "Distribuição"]
    assert not p.editavel and "L1" in p.calcular(atributos(k, i)[0])
