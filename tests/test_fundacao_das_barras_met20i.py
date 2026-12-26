"""MET.20i: a fundação da barra «Pilar» e do montante de fechamento (D-3430), as reações dos nós na planta de cargas (D-3431), o erro com o nome
das barras e a tabela de nós.

Oráculos: o equilíbrio feito à mão (peso pela área da seção × 77 kN/m³, carga do nó, força horizontal vezes a altura).
"""
import copy
import math
from dataclasses import replace

import pytest

from estructo import planta as pl
from estructo.aco.secoes import secao
from estructo.aplicacao import catalogo as cat
from estructo.aplicacoes import pilares_do_modelo as pdm
from estructo.fundacoes import planta_cargas as pc
from estructo.fundacoes.blocos import processamento as bp
from estructo.fundacoes.sapatas import processamento as sp
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import comandos as cm
from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo import consistencia_planta as cp
from estructo.modelo import nos_metalicos as nm
from estructo.modelo import validar
from tests.test_macros_metalicas_met20e import LATERAL, OITAO, _com_tercas, _por
from tests.test_nos_e_barras_met20g import _b, _no, _vazio

W = "W 310 × 52,0"


def _peso(*barras):
    return sum(secao(b.perfil).area * 77.0 * b.comprimento for b in barras)


def _poste(altura=5.0, partido=False, **no):
    """Poste de prumo em (2; 3) com 10 kN em X no topo."""
    p, e = _vazio()
    meio = (2.0, 3.0, 2.0)
    pe, topo = (2.0, 3.0, 0.0), (2.0, 3.0, altura)
    barras = [_b(e, a, b, perfil=W, funcao=bm.PILAR) for a, b in (((pe, meio), (meio, topo)) if partido else ((pe, topo),))]
    _no(e, topo, cargas=[dict(fx=10.0)])
    if no:
        _no(e, pe, **no)
    return p, e, barras


def _sapata(e, ids, lado=200.0):
    fund = e.pavimentos[0]
    cm.aplicar(e, cat.criar_sapata(e, fund.id, ids, b=lado, l=lado))
    fund.sapatas[-1].tensao_admissivel = 200.0
    return fund.sapatas[-1]


def _erros(p):
    return [x.mensagem for x in validar(p) if x.severidade == "erro" and "sobrescrita" not in x.mensagem]


# --- a barra «Pilar» ------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("partido", [False, True])
def test_reacao_da_barra_pilar_a_mao(partido):
    p, e, barras = _poste(partido=partido)
    (q,) = cj.pilares_da_fundacao(e)
    assert (q.id, q.nome, q.x, q.y) == (barras[0].id, barras[0].nome, 2.0, 3.0)
    s = secao(W)
    assert (q.lances[0].b, q.lances[0].h) == pytest.approx((min(s.b, s.h), max(s.b, s.h)), abs=1e-6)
    f = _sapata(e, [q.id])
    assert f.origem == pytest.approx((2.0, 3.0)) and not _erros(p)
    port = pdm.portico_resolvido(p, e)
    assert not [d for d in port[0].diagnosticos if d.codigo in ("K2-BASE-DA-BARRA", "K2-BASE-DO-NO")]
    a = sp.acoes_do_portico(p, e, port)
    r = a.acoes["CAR1"][q.id]
    assert r.N == pytest.approx(_peso(*barras), rel=2e-3)
    assert (r.Vx, r.My) == pytest.approx((10.0, 50.0), rel=1e-6) and abs(r.Mx) < 1e-6
    assert sp.processar(p, e, acoes=a).sapatas[f.id].resultado is not None


def test_vinculo_dado_no_pe_tambem_vai_a_sapata():
    """Base articulada no nó: o topo é seguro por outro nó. A sapata recebe 5 kN (metade da força no meio) e nenhum momento."""
    p, e = _vazio()
    pe, topo = (0.0, 0.0, 0.0), (0.0, 0.0, 5.0)
    _b(e, pe, topo, perfil=W, funcao=bm.PILAR)
    _no(e, pe, nm.ARTICULADO)
    _no(e, topo, nm.OUTRO, restricoes=(True, True, False, False, False, True))
    _no(e, (0.0, 0.0, 2.5), cargas=[dict(fx=10.0)])
    f = _sapata(e, [cj.pilares_da_fundacao(e)[0].id])
    port = pdm.portico_resolvido(p, e)
    assert "K2-BASE-DO-NO" in {d.codigo for d in port[0].diagnosticos}                       # o topo segue sem fundação
    r = sp.acoes_do_portico(p, e, port).acoes["CAR1"][f.pilares[0]]
    assert (r.Vx, r.My) == pytest.approx((5.0, 0.0), abs=1e-6)


def test_o_que_nao_e_pilar_da_fundacao():
    _p, e = _vazio()
    _b(e, (0.0, 0.0, 1.0), (0.0, 0.0, 5.0), perfil=W, funcao=bm.PILAR)                        # não chega ao nível mais baixo
    _b(e, (5.0, 0.0, 0.0), (6.0, 0.0, 5.0), perfil=W, funcao=bm.PILAR)                        # inclinada
    _b(e, (9.0, 0.0, 0.0), (9.0, 0.0, 5.0), perfil=W)                                         # barra comum
    assert cj.pilares_da_fundacao(e) is e.pilares


def test_bloco_com_a_secao_real_e_sem_arranques():
    from estructo.aplicacoes import do_modelo as dm
    from estructo.aplicacoes import sapata as sa
    p, e, (b,) = _poste()
    fund = e.pavimentos[0]
    cm.aplicar(e, cat.criar_bloco(e, fund.id, [b.id], estacas=4, diametro=40.0, espacamento=4.5))
    (item,) = bp.processar(p, e, acoes=bp.acoes_do_portico(p, e, pdm.portico_resolvido(p, e))).blocos.values()
    assert item.pilares_de_aco and item.combinacoes
    fund.blocos.clear()
    d = dm.dados_da_sapata(e, fund.id, _sapata(e, [b.id]), sa.dados_iniciais())
    (perfis,) = d.perfis.values()
    assert abs(_area(perfis[0])) == pytest.approx(secao(W).area, rel=0.06)


def _area(c):
    return sum(a[0] * q[1] - q[0] * a[1] for a, q in zip(c, c[1:] + c[:1])) / 2


def test_mover_copiar_duplicar_e_apagar_com_a_fundacao():
    _p, e, (b,) = _poste()
    f = _sapata(e, [b.id])
    fund = e.pavimentos[0]
    cm.aplicar(e, nm.mover_no(e, (2.0, 3.0, 0.0), (2.5, 3.0, 0.0)))
    cm.aplicar(e, nm.mover_no(e, (2.0, 3.0, 5.0), (2.5, 3.0, 5.0)))
    assert fund.sapatas[0].origem == pytest.approx((2.5, 3.0)) and fund.sapatas[0].pilares == [b.id]
    cm.aplicar(e, cm.copiar(e, [b.id, f.id], 4.0, 0.0))
    nova = e.barras_metalicas[-1]
    assert [x.pilares for x in fund.sapatas] == [[b.id], [nova.id]]
    outro = copy.deepcopy(e)
    from estructo.modelo.elementos import religar_elementos
    religar_elementos(outro, {x.id: x.id for x in outro.pavimentos})
    assert outro.barras_metalicas[0].id != b.id
    assert [x.pilares for x in outro.pavimentos[0].sapatas] == [[x.id] for x in outro.barras_metalicas]
    dif = nm.apagar_nos(e, [(2.5, 3.0, 0.0)])
    cm.aplicar(e, dif)
    assert [x.pilares for x in fund.sapatas] == [[], [nova.id]]
    cm.reverter(e, dif)
    assert [x.pilares for x in e.pavimentos[0].sapatas] == [[b.id], [nova.id]]


def test_fundacao_de_dois_pilares_nao_anda_com_um():
    _p, e, (b,) = _poste()
    outra = _b(e, (4.0, 3.0, 0.0), (4.0, 3.0, 5.0), perfil=W, funcao=bm.PILAR)
    cm.aplicar(e, cat.criar_sapata(e, e.pavimentos[0].id, [b.id, outra.id], tipo="Associada", aba=50.0))
    with pytest.raises(cm.ComandoRecusado, match="outro pilar"):
        nm.mover_no(e, (2.0, 3.0, 0.0), (2.5, 3.0, 0.0))


def test_planta_viga_e_grelha_contam_com_a_barra_pilar():
    from estructo import execucao_global as eg
    from estructo.modelo.elementos import Viga
    p, e, barras = _poste(altura=7.0)
    _b(e, (7.0, 3.0, 0.0), (7.0, 3.0, 7.0), perfil=W, funcao=bm.PILAR)
    e.nos_metalicos.clear()
    fund, cob = e.pavimentos[0], e.pavimentos[-1]
    figuras = [f for f in pl.figuras_da_planta(e, fund.id) if f.elemento_id == barras[0].id]
    assert len(figuras) == 1 and figuras[0].dimensao == W
    cob.vigas.append(Viga("V1", b=0.165, h=0.31, pontos=[(2.0, 3.0), (7.0, 3.0)], perfil="W 310 × 38,7"))
    assert cp.vigas_soltas(e, cob) == []
    r = eg.executar(p, e, ("grelhas", "portico"), detalhar=False)
    assert not r.erros


# --- o montante de fechamento ---------------------------------------------------------------------------------------
def test_sapata_do_montante_de_fechamento():
    """O pé articulado leva à sapata o peso do montante e o que as longarinas trazem, sem momento; e o montante não apoia viga nem laje."""
    p, e, *_ = _com_tercas()
    f = _por(e, cj.FECHAMENTO, **OITAO, encosto=cj.NO_EIXO)
    m = next(b for b in e.barras_metalicas if b.id == f.barras["M1"])
    quem = next(q for q in cj.pilares_da_fundacao(e) if q.id == m.id)
    assert quem.nome == m.nome and m.id not in {q.id for q in cj.pilares_da_fundacao(e, True)}
    s = _sapata(e, [m.id], 120.0)
    assert not _erros(p)
    port = pdm.portico_resolvido(p, e)
    assert not any(m.nome in d.mensagem for d in port[0].diagnosticos if d.codigo == "K2-BASE-DA-BARRA")
    a = sp.acoes_do_portico(p, e, port)
    r = a.acoes["CAR1"][m.id]
    assert r.N > _peso(m) and max(abs(r.Mx), abs(r.My)) < 1e-6
    assert sp.processar(p, e, acoes=a).sapatas[s.id].resultado is not None
    # sem montantes na macro, a sapata fica sem pilar; o desfazer religa
    dif = cj.lancar(e, replace(f, parametros={**f.parametros, "vao_maximo": 20.0}))
    cm.aplicar(e, dif)
    assert e.pavimentos[0].sapatas[0].pilares == []
    cm.reverter(e, dif)
    assert e.pavimentos[0].sapatas[0].pilares == [m.id]


def test_montante_na_face_dos_pilares_leva_a_excentricidade_a_sapata():
    """D-3585: com a longarina por fora, o montante encosta a face na dos pilares e sai do centro da sapata. À mão: M = N × (0,123 − 0,201 / 2)."""
    p, e, *_ = _com_tercas()
    f = _por(e, cj.FECHAMENTO, **OITAO)
    m = next(b for b in e.barras_metalicas if b.id == f.barras["M1"])
    fora = math.hypot(*bm.deslocamento(m))
    assert fora == pytest.approx(0.0225, abs=1e-6)
    _sapata(e, [m.id], 120.0)
    r = sp.acoes_do_portico(p, e, pdm.portico_resolvido(p, e)).acoes["CAR1"][m.id]
    assert r.N > _peso(m) and abs(r.Mx) == pytest.approx(r.N * fora, rel=1e-6) and abs(r.My) < 1e-6


# --- as reações dos nós na planta de cargas --------------------------------------------------------------------------
@pytest.mark.parametrize("modelo", ["geral", "nbr6122"])
def test_apoio_do_no_na_planta_de_cargas(modelo):
    """Viga de 6 m entre um poste (com sapata) e um nó apoiado no alto: 12 kN no meio dão 6 kN e meia viga para cada lado."""
    from estructo.unidades import KN_POR_TF
    p, e = _vazio()
    poste = _b(e, (0.0, 0.0, 0.0), (0.0, 0.0, 5.0), perfil=W, funcao=bm.PILAR)
    viga = _b(e, (0.0, 0.0, 5.0), (6.0, 0.0, 5.0), perfil=W, articulada_inicio=True, articulada_fim=True)
    _no(e, (6.0, 0.0, 5.0), nm.ENGASTADO).nome = "NA"
    _no(e, (3.0, 0.0, 5.0), cargas=[dict(fz=12.0)])
    s = _sapata(e, [poste.id])
    port = pdm.portico_resolvido(p, e)
    opcoes = pc.OpcoesPlantaCargas(modelo=modelo, valores="caracteristico", selecao={"PERM": ["FZ"], "PP": ["FZ"]})
    casos, escolhidos, linhas, _avisos = pc.processar(p, e, port, opcoes)
    por = {x.elemento: x.valores for x in linhas}
    assert set(por) == {s.nome, "NA"}
    if modelo == "geral":
        fz = {(n, c): v[c][2] * KN_POR_TF for n, v in por.items() for c in v}
        # PERM é a carga do nó; PP, os pesos
        assert (fz[(s.nome, "PERM")], fz[("NA", "PERM")]) == pytest.approx((6.0, 6.0), rel=1e-6)
        assert fz[("NA", "PP")] == pytest.approx(_peso(viga) / 2, rel=2e-3)
        assert fz[(s.nome, "PP")] == pytest.approx(_peso(viga) / 2 + _peso(poste), rel=2e-3)


def test_apoio_automatico_de_barra_comum_leva_o_nome_do_no():
    p, e = _vazio()
    _b(e, (0.0, 0.0, 0.0), (3.0, 0.0, 5.0), perfil=W)
    port = pdm.portico_resolvido(p, e)
    (x,) = pc.pontos_de_carga(e, port[0])
    assert x.nome == nm.no_em(e, (0.0, 0.0, 0.0)).nome and (x.x, x.y) == (0.0, 0.0)
    assert pc.processar(p, e, port, pc.OpcoesPlantaCargas(selecao={"PP": ["FZ"]}))[2][0].elemento == x.nome


# --- o apoio que falta ----------------------------------------------------------------------------------------------
def _sem(e, *nomes):
    cm.aplicar(e, cm.apagar(e, [b.id for b in e.barras_metalicas if b.nome in nomes], propagar=True))


def _erro_do_portico(p, e) -> str:
    from estructo import execucao_global as eg
    return eg.executar(p, e, ("portico",), detalhar=False).erros["portico"]


def test_erro_diz_o_nome_da_corrente_sem_a_terca():
    p, e, _t, tr = _com_tercas()
    c = _por(e, cj.CORRENTES, base=tr.barras.values())
    _sem(e, "TR1-3.2")
    texto = _erro_do_portico(p, e)
    soltas = {b.nome for b in e.barras_metalicas if b.id in c.barras.values() and b.nome in texto}
    assert soltas and "falta apoio em" in texto and "UX" not in texto
    assert not any(b.id in texto for b in e.barras_metalicas)


def test_erro_diz_o_nome_da_terca_sem_a_tesoura():
    p, e, t, _tr = _com_tercas()
    cm.aplicar(e, cm.apagar(e, list(t.barras.values()), propagar=True))
    texto = _erro_do_portico(p, e)
    assert "TR1-" in texto and "Diagnostico" not in texto


def test_recusa_diz_qual_macro_perde_o_apoio():
    """Com um pórtico só, as terças não têm onde se apoiar: a recusa diz qual macro impede a mudança."""
    _p, e, t, _tr = _com_tercas()
    with pytest.raises(cm.ComandoRecusado, match="^TR1: "):
        cj.lancar(e, replace(t, parametros={**t.parametros, "quantidade": 1}))


# --- a tabela de nós ------------------------------------------------------------------------------------------------
def _linhas(e, **trocas):
    """A tabela como está, com `trocas` {nome: (ponto ou None, vínculo ou None)}."""
    saida = []
    for n in nm.nos(e):
        ponto, vinculo = trocas.get(n.nome, (None, None))
        saida.append(nm.LinhaDaTabela(ponto or n.ponto, vinculo or (n.guardado.vinculo if n.guardado else nm.AUTOMATICO), n.nome, n.ponto))
    return saida


@pytest.mark.parametrize("texto, celulas", [
    ("0\t0\t6,5\r\n6\t0\t6,5\r\n", [["0", "0", "6,5"], ["6", "0", "6,5"]]),
    ("N1; 1,5; 2; 3\n\nN2;4;5;6", [["N1", "1,5", "2", "3"], ["N2", "4", "5", "6"]]),
    ("0 0 6.5\n6 0 6.5", [["0", "0", "6.5"], ["6", "0", "6.5"]])])
def test_ler_o_que_foi_colado(texto, celulas):
    assert nm.ler_colado(texto) == celulas


def test_numero_da_planilha():
    assert [nm.numero(t) for t in ("6,5", "6.5", "1.234,5", "1,234.5", "-3", "X (m)", "")] == [6.5, 6.5, 1234.5, 1234.5, -3.0, None, None]


def test_tabela_move_cria_e_vincula_num_comando():
    _p, e = _vazio()
    a = _b(e, (0.0, 0.0, 0.0), (0.0, 0.0, 5.0), perfil=W)
    b = _b(e, (0.0, 0.0, 5.0), (6.0, 0.0, 5.0), perfil=W)
    antes = copy.deepcopy(e)
    nomes = {n.ponto: n.nome for n in nm.nos(e)}
    linhas = _linhas(e, **{nomes[(0.0, 0.0, 5.0)]: ((0.0, 0.0, 6.0), None), nomes[(6.0, 0.0, 5.0)]: (None, nm.ARTICULADO)})
    linhas += [nm.LinhaDaTabela((9.0, 0.0, 0.0), nome="A"), nm.LinhaDaTabela((9.0, 0.0, 5.0)), nm.LinhaDaTabela((9.0, 0.0, 0.0))]
    dif, repetidos = nm.da_tabela(e, linhas)
    cm.aplicar(e, dif)
    assert repetidos == 1 and a.fim == b.inicio == (0.0, 0.0, 6.0)
    guardados = {n.nome: (n.ponto, n.vinculo) for n in e.nos_metalicos}
    assert guardados == {nomes[(6.0, 0.0, 5.0)]: ((6.0, 0.0, 5.0), nm.ARTICULADO), "A": ((9.0, 0.0, 0.0), nm.AUTOMATICO),
                         "N4": ((9.0, 0.0, 5.0), nm.AUTOMATICO)}
    cm.reverter(e, dif)
    assert [(x.inicio, x.fim) for x in e.barras_metalicas] == [(x.inicio, x.fim) for x in antes.barras_metalicas] and not e.nos_metalicos
    with pytest.raises(cm.ComandoRecusado, match="nada mudou"):
        nm.da_tabela(e, _linhas(e))


def test_nos_trocam_de_lugar_ao_mesmo_tempo():
    """Um passo de 6 m em X nos dois: o primeiro cai onde o segundo estava, e as barras não se juntam."""
    _p, e = _vazio()
    a, b = (_b(e, (x, 0.0, 0.0), (x, 0.0, 5.0), perfil=W) for x in (0.0, 6.0))
    cm.aplicar(e, nm.mover_nos(e, [((x, 0.0, z), (x + 6.0, 0.0, z)) for x in (0.0, 6.0) for z in (0.0, 5.0)]))
    assert (a.inicio, a.fim, b.inicio, b.fim) == ((6.0, 0.0, 0.0), (6.0, 0.0, 5.0), (12.0, 0.0, 0.0), (12.0, 0.0, 5.0))


def test_colar_da_planilha_na_tela(qtbot):
    """Pela janela: Tabela de nós, Ctrl+V com cabeçalho e vírgula decimal, Aplicar; mudar uma coordenada leva a barra."""
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QGuiApplication

    from estructo_ui.janela_principal import JanelaPrincipal
    p, e = _vazio()
    b = _b(e, (0.0, 0.0, 0.0), (0.0, 0.0, 5.0), perfil=W)
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.definir_projeto(p)
    w = j.abrir_nos_e_barras()
    d = w.abrir_tabela()
    t = d.tabela
    assert t.rowCount() == 3 and not d.botao_aplicar.isEnabled()
    QGuiApplication.clipboard().setText("Nó\tX\tY\tZ\tVínculo\r\nA\t6\t0\t0\tArticulado\r\nB\t6\t0\t5,25\t\r\n")
    qtbot.keyClick(t, Qt.Key.Key_V, Qt.KeyboardModifier.ControlModifier)
    assert d.aviso.text() == "2 nós novos." and t.rowCount() == 5
    t.item(1, 3).setText("5,5")
    assert d.aviso.text() == "2 nós novos, 1 nó muda de lugar."
    assert d.aplicar(), d.aviso.text()
    assert b.id == e.barras_metalicas[0].id and e.barras_metalicas[0].fim == (0.0, 0.0, 5.5)
    assert {n.nome: (n.ponto, n.vinculo) for n in e.nos_metalicos} == {"A": ((6.0, 0.0, 0.0), nm.ARTICULADO), "B": ((6.0, 0.0, 5.25), nm.AUTOMATICO)}
    t.item(0, 1).setText("abc")
    assert not d.botao_aplicar.isEnabled() and "não é número" in d.aviso.text()
    d.mostrar()
    # três números sem nome caem em X, Y e Z; um número só, na coluna escolhida
    t.setCurrentCell(t.rowCount() - 1, 0)
    assert t.colar("9 0 0\n9 0 5") == 2 and t.linhas()[-1].ponto == (9.0, 0.0, 5.0)
    t.selectRow(0)
    assert t.copiado().split("\t")[:4] == ["N1", "0,000", "0,000", "0,000"]
    d.close()
