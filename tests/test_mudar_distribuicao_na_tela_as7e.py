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
    return [p.chave for p in el.descricao_parafusos_metalicos(objetos).propriedades if p.grupo == "Distribuição" and p.chave != "dist_entre_eles"]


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


def test_menor_distancia_avisa(k):  # noqa: F811
    i = grupo(k, linhas=1, colunas=2, passo_h=0.045)
    assert atributos(k, i)[0].get("dist_entre_eles") == "45 mm"
    achar(k, i).tipo = ps.PARAFUSO                                   # 3/4": 2,7 × 19,05 = 51 mm
    assert atributos(k, i)[0].get("dist_entre_eles") == "45 mm, menos que 2,7 diâmetros (51 mm)"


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


# --- no 3D --------------------------------------------------------------------------------------------------------------
@pytest.fixture
def tres(k):  # noqa: F811
    """A chapa de 600 × 400 vista de cima no 3D, com a ferramenta aberta."""
    k.usar(qd.PARAFUSOS)
    c = k.quadro_3d._camera()  # noqa: SLF001
    c.giro, c.altura, c.alvo, c.escala = math.radians(90.0), math.radians(90.0), (22.3, 5.2, 10.0), 900.0
    return k


def test_a_ferramenta_fica_no_3d(tres):
    p = tres.painel_pecas
    assert tres.em_3d and tres.quadro.ferramenta == qd.PARAFUSOS and p.isVisible() and tres.painel_nos.isHidden()
    escolher(tres, objeto=lp.FUROS)
    assert "onde" not in visiveis(p) and "Aponte a face" in p.como.text() and "Aponte a face" in tres.rotulo_instrucao.text()
    assert "na face" in tres.coordenada.placeholderText()
    tres.usar(qd.CHAPA)                                              # a chapa ainda se lança no plano
    assert not tres.em_3d or tres.vista is None
    tres.usar(qd.SELECIONAR)
    tres.abrir_3d()
    assert p.isHidden() and tres.painel_nos.isVisible() and "dz" in tres.coordenada.placeholderText()


def test_um_clique_no_centro_da_chapa(tres):
    escolher(tres, objeto=lp.FUROS, furo=0.018, linhas=1, colunas=2, passo_h=0.2)
    clicar(tres, (22.3, 5.2, 10.0))
    novo = tres.edificio.parafusos_metalicos[-1]
    assert lugares(tres, novo.id) == [(200, 200), (400, 200)] and novo.lugares[0][2] == pytest.approx(10.004)
    assert novo.direcao == pytest.approx((0.0, 0.0, -1.0)) and "2 furos de 18 mm em C1" in tres.statusBar().currentMessage()
    assert tres.em_3d and tres.quadro.ferramenta == qd.PARAFUSOS and tres.quadro.marcados == []
    n = len(tres.edificio.parafusos_metalicos)
    clicar(tres, (22.3, 5.52, 10.0))                                 # fora da chapa não há face
    assert len(tres.edificio.parafusos_metalicos) == n and tres.quadro_3d.apontado is None


def test_retangulo_em_dois_cliques_e_pela_coordenada(tres):
    escolher(tres, objeto=lp.FUROS, arranjo=lp.NO_RETANGULO, furo=0.018, linhas=2, colunas=2, borda_v=0.05, borda_h=0.05)
    clicar(tres, (22.2, 5.1, 10.0))
    assert len(tres.quadro.marcados) == 1
    clicar(tres, (22.5, 5.35, 10.0))
    certo = [(250, 150), (250, 300), (450, 150), (450, 300)]
    assert lugares(tres, tres.edificio.parafusos_metalicos[-1].id) == certo
    # os mesmos, digitados a partir do canto da face que se apontou
    n = len(tres.edificio.parafusos_metalicos)
    clicar(tres, (22.3, 5.55, 10.0))                                 # o cursor passa pelo vazio a caminho do campo, e a face fica
    assert tres.quadro_3d.apontado is None and tres.quadro_3d.face is not None
    for texto in ("0,2;0,1", "@0,3;0,25"):
        tres.coordenada.setText(texto)
        tres._ponto_digitado()  # noqa: SLF001
    assert len(tres.edificio.parafusos_metalicos) == n + 1 and lugares(tres, tres.edificio.parafusos_metalicos[-1].id) == certo


def test_o_que_se_digita_com_a_face_apontada_vai_para_o_campo(tres, qtbot):
    q = tres.quadro_3d
    q.apontar(q._t((22.3, 5.2, 10.0)))  # noqa: SLF001
    qtbot.keyClicks(q, "0,2;0,1")
    assert tres.coordenada.text().startswith("0")


def test_a_peca_que_muda_no_meio_larga_o_primeiro_ponto(tres):
    from estructo.modelo import comandos as cm
    escolher(tres, objeto=lp.FUROS, arranjo=lp.NO_RETANGULO)
    clicar(tres, (22.2, 5.1, 10.0))
    grupo(tres)                                                      # outra peça, e a face continua a mesma
    tres.recarregar()
    assert len(tres.quadro.marcados) == 1
    assert tres.executor(cm.alterar(tres.edificio, tres.c, espessura=50.0))
    tres.recarregar()
    assert tres.quadro.marcados == [] and tres.quadro_3d.face is None


def test_coordenada_sem_face_apontada(tres):
    tres.coordenada.setText("0,2;0,1")
    tres._ponto_digitado()  # noqa: SLF001
    assert "Aponte antes a face" in tres.statusBar().currentMessage() and tres.quadro.marcados == []


def test_polar_pelo_raio_e_largar(tres):
    from estructo_ui.vista_trabalho import pecas as pn
    escolher(tres, objeto=lp.PARAFUSOS, arranjo=lp.CIRCULAR, medir=pn.PELO_RAIO, quantidade=4)
    clicar(tres, (22.35, 5.2, 10.0))
    assert len(tres.quadro.marcados) == 1
    tres._esc()  # noqa: SLF001
    assert tres.quadro.marcados == [] and tres.quadro.ferramenta == qd.PARAFUSOS
    clicar(tres, (22.35, 5.2, 10.0))
    clicar(tres, (22.35, 5.3, 10.0))
    novo = tres.edificio.parafusos_metalicos[-1]
    assert novo.tipo == ps.PARAFUSO and lugares(tres, novo.id) == [(250, 200), (350, 100), (350, 300), (450, 200)]
    assert not tres.grab().isNull()


def test_na_alma_da_viga(tres):
    c = tres.quadro_3d._camera()  # noqa: SLF001
    c.altura, c.alvo = 0.0, (24.5, 0.0, 10.0)
    escolher(tres, objeto=lp.PARAFUSOS, linhas=2, colunas=1, passo_v=0.08)
    clicar(tres, (24.5, 0.0, 10.0))
    novo = tres.edificio.parafusos_metalicos[-1]
    assert sorted(round(q[2], 3) for q in novo.lugares) == [9.96, 10.04] and "L1" in tres.statusBar().currentMessage()
    assert tuple(abs(x) for x in novo.direcao) == pytest.approx((0.0, 1.0, 0.0))


# --- no painel Propriedades da janela principal ---------------------------------------------------------------------------
def test_o_painel_acompanha_o_arranjo(k, qtbot, monkeypatch):  # noqa: F811
    import copy

    from estructo_ui.janela_principal import JanelaPrincipal
    i = grupo(k, linhas=2, colunas=2, passo_v=0.1, passo_h=0.1)
    w = JanelaPrincipal()
    qtbot.addWidget(w)
    w.definir_projeto(copy.deepcopy(k.projeto))
    e = w.projeto.edificios[0]
    monkeypatch.setattr(w, "_edificio_de_trabalho", lambda: e)
    w._selecionar_do_3d_agora({i})  # noqa: SLF001
    p = w.inspector
    assert "dist_passo_v" in p.campos
    p.aplicado.emit({"dist_arranjo": lp.CIRCULAR})
    assert "dist_circulo" in w.inspector.campos and "dist_passo_v" not in w.inspector.campos
    p.aplicado.emit({"dist_circulo": 5000.0})                        # nada mais fura a chapa: recusa, com o motivo
    assert "não há peça" in w.statusBar().currentMessage()
    v = w.abrir_vista_de_trabalho()                                  # e na vista de trabalho a recusa aparece nela
    v.propriedades.aplicado.emit({"dist_circulo": 5000.0})
    assert "não há peça" in v.statusBar().currentMessage()
    v.close()
    w.pilha_desfazer.undo()
    assert "dist_passo_v" in w.inspector.campos and len(next(g for g in e.parafusos_metalicos if g.id == i).lugares) == 4
