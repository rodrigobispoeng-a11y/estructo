"""AS.9z4: calha, rufo e cumeeira criados à mão, escolhendo uma ou duas águas da telha (pedido do Eng. Rodrigo de 29/12/2026).

Oráculos: a calha lançada à mão numa água tem de ser igual à que a macro da telha põe com os mesmos valores (AS.9m a AS.9q, com as contas à mão nos testes delas), e não mexe
nas outras águas. Comprimentos à mão: terças de 15 m e telha passando 10 cm de cada ponta, 15,20 m; a peça é 7850 kg/m³ × 0,5 mm × o desenvolvimento.
"""
from __future__ import annotations

import copy

import pytest

from estructo.modelo import arremates_da_agua as ada
from estructo.modelo import arremates_fechamento as ar
from estructo.modelo import cargas_da_calha as cc
from estructo.modelo import comandos as cm
from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo import fechamentos as fc
from estructo.modelo.arquivo_provisorio import de_dicionario, para_dicionario
from tests.test_arremates_as9c import _telhado
from tests.test_calha_entre_aguas_as9o import naves
from tests.test_macros_metalicas_met20d import _por


def telhado(**v):
    p, e, _tercas, telha = _telhado(**v)
    return p, e, telha


def por(e, tipo, *quais, **v):
    aguas = ada.aguas(e)
    return _por(e, tipo, base=sorted(i for k in quais for i in aguas[k].tercas), **v)


def dos_tipos(e, telha, *tipos) -> list:
    return [x for x in fc.paginar(e, telha).pecas if x.tipo in tipos]


def medidas(pecas) -> list:
    return sorted((x.tipo, x.face, round(x.comprimento, 6), round(x.massa, 6)) for x in pecas)


# --- calha ------------------------------------------------------------------------------------------------------------
def test_a_calha_de_uma_agua_e_a_mesma_da_macro_da_telha():
    _p, inteira, tl = telhado(calha=cj.RETANGULAR)
    _p, e, telha = telhado()
    por(e, cj.CALHAR, 0)
    todas, so_uma = dos_tipos(inteira, tl, *ar.DA_CALHA), dos_tipos(e, telha, *ar.DA_CALHA)
    assert so_uma and {x.face for x in so_uma} == {0} and {x.face for x in todas} == {0, 1}
    assert medidas(so_uma) == medidas([x for x in todas if x.face == 0])
    # a telha da água 1 entra na calha; a da 2 fica como estava
    com, sem, da_macro = (fc.paginar(x, t).faces for x, t in ((e, telha), telhado()[1:], (inteira, tl)))
    assert com[0].regiao.bounds == pytest.approx(da_macro[0].regiao.bounds) and com[1].regiao.bounds == pytest.approx(sem[1].regiao.bounds)


def test_duas_aguas_num_clique_so_e_o_peso_nas_tercas():
    _p, inteira, _tl = telhado(calha=cj.RETANGULAR, calha_b=0.30)
    _p, e, _telha = telhado()
    por(e, cj.CALHAR, 0, 1, calha_b=0.30)
    a, b = (sorted((round(x.permanente, 6), round(x.variavel, 6), tuple(round(q, 6) for q in x.ponto)) for x in cc.do_edificio(q)[0]) for q in (inteira, e))
    assert a == b and len(a) > 20 and sum(x[1] for x in b) == pytest.approx(2 * 15.2 * 10 * 0.30 * 0.15, rel=1e-3)


def test_calha_entre_as_duas_aguas_do_meio():
    """Largura de 40 cm sem nada digitado, a da macro da telha; vale escolher as duas águas ou só uma delas."""
    _p, inteira, _tr, tl = naves()
    esperado = medidas(dos_tipos(inteira, tl, *ar.DA_CALHA))
    for quais in ((1, 2), (1,), (2,)):
        _p, e, _tr, tl = naves(telha={"rincao": cj.SEM_CALHA})
        por(e, cj.CALHAR, *quais)
        assert medidas(dos_tipos(e, tl, *ar.DA_CALHA)) == esperado
        (r,) = [f.rincao for f in fc.paginar(e, tl).faces if f.rincao]
        assert r.v["calha_b"] == pytest.approx(0.40)


def test_sem_uma_terca_de_cada_lado_a_calha_e_recusada():
    _p, e, _tr, _tl = naves(tercas={"calha": cj.UMA}, telha={"rincao": cj.SEM_CALHA})
    with pytest.raises(cm.ComandoRecusado, match="uma terça de cada lado"):
        por(e, cj.CALHAR, 1, 2)
    assert not [c for c in e.conjuntos_metalicos if c.tipo == cj.CALHAR]


# --- rufo e cumeeira ----------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("quais", [(0,), (1,), (0, 1)])
def test_cumeeira_no_encontro_das_duas_aguas(quais):
    """Aba de 40 cm de cada lado: 15,20 m × 0,80 m × 3,925 kg/m²."""
    _p, e, telha = telhado(aba=0.0)
    assert not dos_tipos(e, telha, ar.CUMEEIRA)
    por(e, cj.RUFAR, *quais, aba=0.40)
    (x,) = dos_tipos(e, telha, ar.CUMEEIRA)
    assert (x.comprimento, x.desenvolvimento) == pytest.approx((15.2, 0.80)) and x.massa == pytest.approx(15.2 * 0.80 * 3.925, rel=1e-3)


def test_sem_digitar_a_aba_valem_30_cm_e_os_rufos_dos_lados_nao_mudam():
    _p, e, telha = telhado(aba=0.0)
    lados = medidas(dos_tipos(e, telha, ar.LATERAIS))
    por(e, cj.RUFAR, 0)
    assert dos_tipos(e, telha, ar.CUMEEIRA)[0].desenvolvimento == pytest.approx(0.60) and medidas(dos_tipos(e, telha, ar.LATERAIS)) == lados


def test_apagar_devolve_o_que_a_telha_tem():
    _p, e, telha = telhado(aba=0.20)
    c = por(e, cj.RUFAR, 0, aba=0.40)
    assert dos_tipos(e, telha, ar.CUMEEIRA)[0].desenvolvimento == pytest.approx(0.80)
    cm.aplicar(e, cm.apagar(e, [c.id], propagar=True))
    assert dos_tipos(e, telha, ar.CUMEEIRA)[0].desenvolvimento == pytest.approx(0.40)


# --- a macro ------------------------------------------------------------------------------------------------------------
def test_a_mesma_borda_nao_recebe_duas():
    _p, e, _telha = telhado()
    c = por(e, cj.RUFAR, 0)
    with pytest.raises(cm.ComandoRecusado, match=f"{c.nome} já está nesta borda"):
        por(e, cj.RUFAR, 1)
    por(e, cj.CALHAR, 0)
    with pytest.raises(cm.ComandoRecusado, match="já está nesta borda"):
        por(e, cj.CALHAR, 0, 1)
    por(e, cj.CALHAR, 1)


def test_mudar_os_valores_e_reabrir_o_arquivo():
    p, e, telha = telhado()
    c = copy.deepcopy(por(e, cj.CALHAR, 0))
    c.parametros["calha_b"] = 0.35
    cm.aplicar(e, cj.lancar(e, c))
    lido = de_dicionario(para_dicionario(p)).edificios[0]
    (calha,) = [f.calha for f in fc.paginar(lido, telha).faces if f.calha]
    assert calha.v["calha_b"] == pytest.approx(0.35)


def mudar(e, tipo, **v):
    c = copy.deepcopy(next(c for c in e.conjuntos_metalicos if c.tipo == tipo))
    c.parametros.update(v)
    dif = cj.lancar(e, c)
    cm.aplicar(e, dif)
    return dif


def soma_por_x(e) -> dict:
    """{x da calha, m: o peso dela, kN}"""
    saida: dict = {}
    for c in cc.do_edificio(e)[0]:
        x = round(c.ponto[0], 1)
        saida[x] = saida.get(x, 0.0) + c.permanente + c.variavel
    return {x: pytest.approx(q, rel=1e-3) for x, q in sorted(saida.items())}


@pytest.mark.parametrize("painel", [1.0, 3.0])
@pytest.mark.parametrize("agua", [0, 1])
def test_a_calha_fica_na_agua_dela_com_outro_numero_de_tercas(painel, agua):
    """O id da terça é o do lugar dela na macro: mudado o painel da tesoura, o mesmo id cai na outra água."""
    _p, e, telha = telhado()
    por(e, cj.CALHAR, agua)
    antes, n = soma_por_x(e), sum(b.funcao == "Terça" for b in e.barras_metalicas)
    assert len(antes) == 1
    dif = mudar(e, cj.TESOURA, painel=painel)
    assert sum(b.funcao == "Terça" for b in e.barras_metalicas) != n
    assert soma_por_x(e) == antes and {x.face for x in dos_tipos(e, telha, ar.CALHA)} == {agua} and not ada.sem_lugar(e)
    cm.reverter(e, dif)
    assert soma_por_x(e) == antes


@pytest.mark.parametrize("espacamento", [0.8, 3.0])
@pytest.mark.parametrize("tipo, agua", [(cj.CALHAR, 0), (cj.CALHAR, 3), (cj.RUFAR, 0), (cj.RUFAR, 3)])
def test_naves_com_as_tercas_por_espacamento(espacamento, tipo, agua):
    por_espaco = next(p for p in cj.PARAMETROS[cj.TERCAS] if p.chave == "posicao").opcoes[1]
    _p, e, _tr, telha = naves(tercas={"posicao": por_espaco, "espacamento": 1.5}, telha={"rincao": cj.SEM_CALHA, "aba": 0.0})
    c = por(e, tipo, agua)

    def onde():
        return [k for k, f in enumerate(fc.aguas_de(e, telha)) if c.id in (*f.de_baixo, *f.de_cima)]
    antes = onde()
    assert agua in antes
    mudar(e, cj.TERCAS, espacamento=espacamento)
    assert onde() == antes


def test_perdida_a_borda_ha_aviso():
    """Uma terça só no meio: a calha entre as águas não tem mais lugar, não vai para o beiral e se diz isso ao mudar, na telha e na análise."""
    _p, e, _tr, telha = naves(telha={"rincao": cj.SEM_CALHA})
    c = por(e, cj.CALHAR, 1, 2)
    dif = mudar(e, cj.TERCAS, calha=cj.UMA)
    assert not dos_tipos(e, telha, *ar.DA_CALHA) and any(c.nome in t and "não tem mais lugar" in t for t in dif.avisos)
    assert any(c.nome in t for t in fc.paginar(e, telha).avisos)
    cargas, falhas = cc.do_edificio(e)
    assert not cargas and [i for i, _t in falhas] == [c.id]
    mudar(e, cj.TERCAS, calha=cj.DUAS)                         # volta a ter lugar
    assert dos_tipos(e, telha, ar.CALHA) and not ada.sem_lugar(e)


@pytest.mark.parametrize("tipo, valor", [(cj.CALHAR, "calha_b"), (cj.RUFAR, "aba")])
def test_duas_na_mesma_borda_depois_da_copia_ha_aviso(tipo, valor):
    _p, e, telha = telhado()
    c = por(e, tipo, 0, **{valor: 0.25})
    cm.aplicar(e, cm.copiar(e, [c.id], 0.0, 3.0))
    outra = next(x for x in e.conjuntos_metalicos if x.tipo == tipo and x.id != c.id)
    assert list(ada.sem_lugar(e)) == [outra.id] and any("mesma borda" in t for t in fc.paginar(e, telha).avisos)
    assert [i for i, _t in cc.do_edificio(e)[1]] == ([outra.id] if tipo == cj.CALHAR else [])


def test_duas_calhas_que_a_tesoura_junta_na_mesma_borda():
    """Nave 2 de banzos paralelos, com calha nos dois beirais; passa a uma água caindo para o meio, e as duas ficam na mesma calha entre águas."""
    contornos = next(p for p in cj.PARAMETROS[cj.TESOURA] if p.chave == "contorno").opcoes
    _p, e, _tr, _tl = naves(telha={"rincao": cj.SEM_CALHA, "aba": 0.0})

    def nave_2(contorno):
        t = copy.deepcopy([c for c in e.conjuntos_metalicos if c.tipo == cj.TESOURA][1])
        t.parametros["contorno"] = contorno
        dif = cj.lancar(e, t)
        cm.aplicar(e, dif)
        return dif
    nave_2(contornos[2])
    por(e, cj.CALHAR, 0, calha_b=0.25)
    b = por(e, cj.CALHAR, 1, calha_b=0.60)
    assert not ada.sem_lugar(e)
    assert any(b.nome in t and "mesma borda" in t for t in nave_2(contornos[1]).avisos)


def test_a_calha_de_varias_aguas_que_perde_uma_borda_avisa():
    """Uma calha só, entre as águas 2 e 3 e no beiral da 4: com uma terça só no meio, fica o beiral e se avisa do resto."""
    _p, e, _tr, telha = naves(telha={"rincao": cj.SEM_CALHA})
    c = por(e, cj.CALHAR, 1, 2, 3)
    assert not ada.sem_lugar(e) and len(soma_por_x(e)) > 1
    dif = mudar(e, cj.TERCAS, calha=cj.UMA)
    assert {x.face for x in dos_tipos(e, telha, ar.CALHA)} == {3}
    assert any(c.nome in t and "numa das águas" in t for t in dif.avisos) and [i for i, _t in cc.do_edificio(e)[1]] == [c.id]


def test_na_previa_da_telha_nova_nao_ha_aviso():
    _p, e, telha = telhado()
    por(e, cj.CALHAR, 0)
    cm.aplicar(e, cm.apagar(e, [telha.id]))
    assert not any("não tem mais lugar" in t for t in fc.paginar(e, telha).avisos)


def test_apagada_a_telha_ha_aviso_e_a_nova_encontra_a_mesma_agua():
    _p, e, telha = telhado()
    por(e, cj.CALHAR, 1)
    antes = soma_por_x(e)
    cm.aplicar(e, cm.apagar(e, [telha.id]))
    assert len(cc.do_edificio(e)[1]) == 1
    mudar(e, cj.TESOURA, painel=1.0)                          # sem telha, também segue a água
    tercas = next(c for c in e.conjuntos_metalicos if c.tipo == cj.TERCAS)
    _por(e, cj.COBRIR, base=list(tercas.barras.values()))
    assert list(soma_por_x(e)) == list(antes)


def test_a_prancha_le_os_valores_da_calha_lancada():
    from tests.test_prancha_telhamento_as9b import _docs, _textos
    v = dict(calha=cj.RETANGULAR, calha_b=0.30, condutor_d=0.15, suportes=0.70)
    p, _e, _telha = telhado(**v)
    q, e, _telha = telhado()
    por(e, cj.CALHAR, 0, 1, **v)
    a, b = ({n: sorted(_textos(d)) for n, d in _docs(x, x.edificios[0]).items()} for x in (p, q))
    assert a == b and any("A CADA 700 mm" in t for x in b.values() for t in x) and any("Ø150" in t for x in b.values() for t in x)


def test_sem_telha_ou_sem_agua():
    _p, e, telha = telhado()
    base = sorted(ada.aguas(e)[0].tercas)
    cm.aplicar(e, cm.apagar(e, [telha.id]))
    with pytest.raises(cm.ComandoRecusado, match="coberta por telha"):
        _por(e, cj.CALHAR, base=base)


# --- a tela -------------------------------------------------------------------------------------------------------------
def test_clicar_nas_aguas(qtbot):
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest

    from estructo_ui.janela_principal import JanelaPrincipal
    janela = JanelaPrincipal()
    qtbot.addWidget(janela)
    janela.show()
    p, e, telha = telhado(aba=0.0)
    janela.definir_projeto(p)
    w = janela.abrir_macro_metalica(cj.RUFAR)
    qtbot.waitExposed(w)
    QTest.qWait(200)                                         # o primeiro desenho enquadra a vista
    assert not w.vista.vertical and len(w.quadro.areas) == 2 and not w.painel.botao_aplicar.isEnabled()

    def clicar(x, y):
        QTest.mouseClick(w.quadro, Qt.MouseButton.LeftButton, pos=w.quadro.na_tela(w.vista.no_plano((x, y, 0.0))[:2]).toPoint())
        QTest.qWait(30)
    clicar(3.0, 7.0)
    assert [q[2] for q in w.quadro.areas].count(True) == 1 and w.painel.botao_aplicar.isEnabled() and "Cumeeira: 15,2 m" in w.painel.resumo.text()
    clicar(9.0, 7.0)
    assert all(q[2] for q in w.quadro.areas)
    clicar(3.0, 7.0)                                          # de novo: sai
    assert [q[2] for q in w.quadro.areas].count(True) == 1
    assert w.aplicar_macro() and w.macro.tipo == cj.RUFAR and not w.quadro.areas
    assert len(dos_tipos(e, telha, ar.CUMEEIRA)) == 1
    w.usar(cj.CALHAR)
    clicar(30.0, 30.0)
    assert not w._das_aguas and "coberta por telha" in w.statusBar().currentMessage()
    clicar(3.0, 7.0)
    assert w.aplicar_macro() and w.macro.tipo == cj.CALHAR
    w.apagar_macro()
    assert [c.tipo for c in e.conjuntos_metalicos if c.tipo in cj.DE_AGUA] == [cj.RUFAR]
