"""AS.7d na tela: a ferramenta «Furos e parafusos» da vista de trabalho, pelos cliques, e as propriedades do grupo."""
from __future__ import annotations

import math

import pytest
from test_ajuste_na_tela_met34 import achar, j  # noqa: F401
from test_chapas_na_tela_as7 import k  # noqa: F401
from test_macros_de_ligacao_met28 import g  # noqa: F401

from estructo.aplicacoes import lancar_pecas as lp
from estructo.geometria import pecas_de_aco as pa
from estructo.modelo import pecas_soldadas as ps
from estructo.modelo import vistas_trabalho as vt
from estructo_ui.vista_trabalho import quadro as qd


@pytest.fixture
def cima(k):  # noqa: F811
    """A chapa de 600 × 400 vista de cima, com o canto dela na origem, e a ferramenta aberta."""
    k.abrir_vista(vt.VistaTrabalho("Cima", (22.0, 5.0, 10.0), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0)))
    k.usar(qd.PARAFUSOS)
    return k


def escolher(k, **valores):  # noqa: F811
    p = k.painel_pecas
    for chave, valor in valores.items():
        campo = p.parafusos[chave]
        campo.setValue(valor) if hasattr(campo, "setValue") else campo.definir_valor(valor)
    p._ao_mudar()  # noqa: SLF001
    return p


def clicar(k, *pontos):  # noqa: F811
    for x, y in pontos:
        k.quadro.marcar((22.0 + x, 5.0 + y, 10.0))


def visiveis(p):
    forma = p.formas["parafusos"].layout()
    return {c for c, campo in p.parafusos.items() if forma.isRowVisible(campo)}


def test_o_painel_mostra_so_o_que_se_usa(cima):
    p = escolher(cima, objeto=lp.FUROS)
    assert visiveis(p) == {"objeto", "furo", "pecas", "arranjo", "linhas", "colunas", "passo_v", "passo_h", "onde"}
    escolher(cima, objeto=lp.CHUMBADORES, arranjo=lp.NO_RETANGULO)
    assert visiveis(p) == {"objeto", "diametro", "classe", "tipo", "embutimento", "graute", "furo_maior", "inverter", "arranjo", "linhas", "colunas", "medida",
                           "borda_v", "borda_h", "onde"}
    assert p.parafusos["classe"].valor() == "ASTM A36" and "dois cantos opostos" in p.como.text() and "dois cantos opostos" in cima.rotulo_instrucao.text()
    escolher(cima, objeto=lp.PARAFUSOS, arranjo=lp.CIRCULAR)
    assert {"quantidade", "medir", "circulo", "inicio", "abertura"} <= visiveis(p) and not {"linhas", "borda_v", "embutimento"} & visiveis(p)
    assert p.parafusos["classe"].valor() == "ASTM A325" and cima.quadro.pontos_do_grupo == 1


def test_furos_no_retangulo_por_dois_cliques(cima):
    escolher(cima, objeto=lp.FUROS, arranjo=lp.NO_RETANGULO, furo=0.018, linhas=2, colunas=3, borda_v=0.05, borda_h=0.05)
    antes = len(cima.edificio.parafusos_metalicos)
    clicar(cima, (0.2, 0.1))
    assert len(cima.edificio.parafusos_metalicos) == antes and len(cima.quadro.marcados) == 1
    # a prévia com o cursor no outro canto: 3 × 2, a 50 dos lados
    lugares, raio = cima._grade_de_parafusos([(0.2, 0.1), (0.5, 0.35)])  # noqa: SLF001
    assert len(lugares) == 6 and raio == pytest.approx(0.009) and lugares[0] == pytest.approx((0.25, 0.15)) and lugares[-1] == pytest.approx((0.45, 0.30))
    assert cima._grade_de_parafusos([(0.2, 0.1)]) == ([], 0.0) == cima._grade_de_parafusos([(0.2, 0.1), (0.25, 0.12)])  # noqa: SLF001
    clicar(cima, (0.5, 0.35))
    novo = cima.edificio.parafusos_metalicos[-1]
    assert len(cima.edificio.parafusos_metalicos) == antes + 1 and novo.so_furo and cima.quadro.marcados == []
    assert len(pa.furos_da_chapa(cima.edificio, achar(cima, cima.c))) == 2 + 6 and "6 furos de 18 mm em C1" in cima.statusBar().currentMessage()


def test_polar_com_o_raio_no_segundo_clique(cima):
    from estructo_ui.vista_trabalho import pecas as pn
    escolher(cima, arranjo=lp.CIRCULAR, medir=pn.PELO_RAIO, quantidade=4)
    assert cima.quadro.pontos_do_grupo == 2 and cima.quadro.grupo_em_circulo
    clicar(cima, (0.35, 0.2), (0.35, 0.3))
    novo = cima.edificio.parafusos_metalicos[-1]
    assert [tuple(round(c, 3) for c in q) for q in novo.lugares] == [(22.35, 5.3, 10.0), (22.25, 5.2, 10.0), (22.35, 5.1, 10.0), (22.45, 5.2, 10.0)]
    # um clique, e a troca de distribuição larga o ponto que faltava
    clicar(cima, (0.35, 0.2))
    escolher(cima, medir=pn.PELO_DIAMETRO)
    assert cima.quadro.marcados == []


def test_o_que_o_painel_nao_deixa(cima):
    p = escolher(cima, objeto=lp.FUROS)
    p.parafusos["furo"].editor.setText("")
    p.parafusos["furo"]._ao_editar("")  # noqa: SLF001
    p._ao_mudar()  # noqa: SLF001
    antes = len(cima.edificio.parafusos_metalicos)
    clicar(cima, (0.3, 0.2))
    assert not p.valido() and len(cima.edificio.parafusos_metalicos) == antes and "Corrija" in cima.statusBar().currentMessage()


def test_propriedades_mudam_o_tipo_e_o_furo(cima):
    from estructo_ui.janelas import elementos as el
    escolher(cima, objeto=lp.FUROS, furo=0.022)
    clicar(cima, (0.35, 0.2))
    ident = cima.edificio.parafusos_metalicos[-1].id

    def atributos():
        return el.AtributosParafusosMetalicos(achar(cima, ident), cima.edificio)
    a = atributos()
    d = el.descricao_parafusos_metalicos([a])
    assert d.tipo == "Furos" and [p.chave for p in d.propriedades] == ["nome", "objeto", "largura_do_furo", "quantidade", "presas", "oblongos",
                                                                             "dist_arranjo", "dist_linhas", "dist_colunas", "dist_passo_v", "dist_passo_h",
                                                                             "dist_entre_eles"]
    assert a["objeto"] == ps.FURO and a["presas"] == "C1" and a["largura_do_furo"] == 22.0
    assert cima.executor(el.AtributosParafusosMetalicos.comando(cima.edificio, [a], {"objeto": ps.PARAFUSO}))
    a = atributos()
    assert (a.obj.tipo, a.obj.diametro, a.obj.furo) == (ps.PARAFUSO, '3/4"', 22.0)          # o de 7/8" pede 24
    assert el.descricao_parafusos_metalicos([a]).tipo == "Parafusos"
    assert cima.executor(el.AtributosParafusosMetalicos.comando(cima.edificio, [a], {"largura_do_furo": 25.0}))
    assert atributos().obj.furo == 25.0 and math.isclose(max(f[2] for f in pa.furos_da_chapa(cima.edificio, achar(cima, cima.c))), 25.0)
