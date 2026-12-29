"""PRE.23l (26/12/2026, D-4105 e D-4106): o vento na laje de painéis sem capa e na laje em pedaços. Oráculos: contas à mão."""
import math
from types import SimpleNamespace

import pytest
from test_diafragma_pre23i import galpao

from estructo import relatorio_pecas as rp
from estructo.aplicacoes import diafragma_desenho as dgd
from estructo.lajes import diafragma_pre as dg
from estructo.lajes import junta_pi as jp
from estructo.modelo import alveolares as al
from estructo.modelo import comandos as cm
from estructo.modelo import elementos as el
from estructo.modelo import pavimento_tipo as pt

LARGURA = 30.40                      # m, da fachada, com meio pilar em cada ponta


def _direcoes(projeto, e, graus):
    return [d for d in dg.verificar(projeto, e) if d.graus == graus]


def _sem_capa(pav):
    for x in pav.lajes:
        x.nervura.capa = 0.0


def _distancia(projeto, valor):
    next(c for c in projeto.criterios if c.chave == "pre_moldados_pi_conector").valor = valor


def _alveolar(projeto, e, pav):
    secao = al.secao_por_medidas("LA20", 1.20, 0.20, 6, 0.15, 0.15)
    cm.Historico(projeto).executar(al.distribuir_nas_lajes(e, [x.id for x in pav.lajes], secao, 0.05, 90.0, al.CriteriosPaineis()))
    _sem_capa(pav)                                       # como o arquivo que chega assim; o lançamento sem capa está em test_painel_sem_capa_pre23n


# --- sem capa ------------------------------------------------------------------------------------------------------------
def test_junta_grauteada():
    """Painel de 20 cm: 0,10 MPa em 20 − 3,5 = 16,5 cm dão 16,5 kN/m. O 0,15·fctd só manda abaixo de 0,667 MPa: com fck 8, fctd = 0,7 · 0,3 · 8^(2/3)/1,4
    = 0,60 e 0,15 · 0,60 · 165 = 14,85 kN/m."""
    assert dg.no_graute(25.0, 0.20) == pytest.approx(16.5) and dg.no_graute(8.0, 0.20) == pytest.approx(14.85)


def test_conector_com_a_vertical_e_a_do_plano():
    """A cada 1 m, com 2 kN/m na vertical e 5 kN de resistência: 0,40 fica para a carga e sobram 0,60 · 20 = 12 kN por metro ao longo da junta.
    Para 20 kN/m: 1/(0,4 + 20/20) = 0,714 m de junta no conector da ponta, 2 · (0,714 − 0,40) = 0,628, arredondado para 0,60 m. Para 40 kN/m, 1/2,4 = 0,417 e
    2 · 0,017 = 0,03 m: não serve. O conector fora do lugar, com 1,5 m de junta: (1 − 0,60) · 20/1,5 = 5,33."""
    x = jp.Conector(1.0, 2.0, 5.0, 20.0, 0.35)
    t = dg.nos_conectores([(x, None)])
    assert t.dispensa == t.limite == pytest.approx(12.0)
    assert t.passo(20.0) == pytest.approx(0.60) and t.passo(40.0) == 0.0
    fora = dg.nos_conectores([(x, None), (x, 1.5)])
    assert fora.dispensa == pytest.approx(5.333, abs=1e-3) and fora.deslocado and not t.deslocado
    d = dg._na_junta(dg.Diafragma("Piso", 1, "0°"), fora, 60.0, 10.0)
    assert not d.ok and "reduza a distância" in dg.situacao(d)
    assert dg.nos_conectores([(x, None), (None, None)]) is None
    assert dg.nos_conectores([(jp.Conector(0.0, 9.0, 5.0, 20.0, 0.35), None)]) is None


def test_laje_pi_sem_capa_pede_conector_mais_perto():
    """Com a distância que o relatório pede, atende; e o esforço no plano não muda, porque o piso rígido é o mesmo."""
    projeto, e, pav = galpao()
    com_capa = _direcoes(projeto, e, 90)[0]
    _sem_capa(pav)
    d = _direcoes(projeto, e, 90)[0]
    assert d.sem_capa == dg.CONECTORES and not d.ok and d.tela == 0.0 and d.onde_tela == ()
    assert d.junta == pytest.approx(com_capa.junta, rel=1e-6) and d.borda == pytest.approx(com_capa.borda, rel=1e-6)
    pedido = min(x.passo for x in dg.verificar(projeto, e))
    assert f"limite a {d.passo:.2f} m".replace(".", ",") in dg.situacao(d)
    _distancia(projeto, pedido)
    assert [dg.situacao(x) for x in dg.verificar(projeto, e)] == ["atende, pelos conectores das mesas"] * 2
    _distancia(projeto, pedido + 0.05)
    assert not all(x.ok for x in dg.verificar(projeto, e))


def test_laje_pi_sem_capa_e_sem_conector():
    projeto, e, pav = galpao()
    _sem_capa(pav)
    _distancia(projeto, 0.0)
    assert {d.motivo for d in dg.verificar(projeto, e)} == {dg.SEM_CONECTOR}


def test_painel_sem_vizinho_e_junta_com_a_faixa():
    """Um painel só em cada vão não tem conector: a junta dele com a viga não passa a força. Nem a do painel com a faixa concretada no local."""
    projeto, e, pav = galpao(xs=(0.0, 2.4, 4.8, 7.2))
    _sem_capa(pav)
    assert {d.motivo for d in dg.verificar(projeto, e)} == {dg.SEM_CONECTOR}
    projeto, e, pav = galpao()
    _sem_capa(pav)
    pav.lajes[0].nervura.faixas_moldadas = [[(9.6, 0.2), (9.8, 0.2), (9.8, 7.8), (9.6, 7.8)]]
    assert {d.motivo for d in dg.verificar(projeto, e)} == {dg.SEM_CONECTOR}


def test_uma_laje_sem_capa_entre_as_que_tem():
    """As outras duas passam mais da dispensa, mas a tela as resolve; a do meio não atende, e é a que sai."""
    projeto, e, pav = galpao()
    pav.lajes[1].nervura.capa = 0.0
    e.vento.v0 *= 2.0
    d = _direcoes(projeto, e, 90)[0]
    assert d.sem_capa == dg.CONECTORES and d.tem_sem_capa and not d.ok and d.tela > 0.0
    (arm,) = dgd.da.do_edificio(projeto, e, [d])              # PRE.23w: a planta sai, com o aviso
    assert arm.mista and any("não levam a força do vento" in a for a in arm.avisos)


def test_laje_alveolar_sem_capa():
    projeto, e, pav = galpao()
    _alveolar(projeto, e, pav)
    d = _direcoes(projeto, e, 90)[0]
    assert d.sem_capa == dg.GRAUTE and d.dispensa == d.biela == pytest.approx(16.5) and dg.situacao(d) == "atende, pelo graute das juntas"
    e.vento.v0 *= math.sqrt(3.5)
    d = _direcoes(projeto, e, 90)[0]
    assert d.junta > 16.5 and dg.situacao(d) == "não atende: o graute das juntas não leva a força; preveja a capa"


def test_piso_que_mistura_com_e_sem_capa_vai_a_prancha():
    """Desde a PRE.23w (D-4214); antes, só o aviso."""
    projeto, e, pav = galpao()
    _alveolar(projeto, e, pav)
    lista = dg.verificar(projeto, e)
    pav.lajes[0].nervura.capa = 0.05
    docs, avisos = dgd.documentos(projeto, e, lista)
    assert len(docs) == 1 and not any("com capa e sem capa" in a for a in avisos)
    pagina = rp.pagina(SimpleNamespace(edificio=e, projeto=projeto, resultado=SimpleNamespace(lajes={}, diafragmas=lista)))
    assert "Atende, pelo graute das juntas" in pagina and "Sem capa, o graute" in pagina and "ali não entra" not in pagina


# --- em pedaços ----------------------------------------------------------------------------------------------------------
def test_vao_do_meio_sem_laje():
    """Cada pedaço tem duas linhas de pilares iguais e metade do vento F. A fachada dá 5,20/15,20 à de fora e 10/15,20 à de dentro; o pedaço rígido quer
    meio a meio. A diferença, F/2 · (10 − 5,20)/15,20/2 em 10 m, vira um binário nas duas vigas, a 8 m uma da outra: elas são muito mais rígidas que os pilares."""
    projeto, e, pav = galpao()
    inteira = _direcoes(projeto, e, 90)[0]
    del pav.lajes[1]
    a, b = _direcoes(projeto, e, 90)
    assert (a.nome, b.nome) == ("Cobertura, pedaço 1", "Cobertura, pedaço 2")
    metade = inteira.forca / 2.0
    n = 1.4 * metade * (10.0 - 5.20) / 15.20 / 2.0 * 10.0 / 8.0
    for d in (a, b):
        assert not d.motivo and d.forca == pytest.approx(metade, rel=1e-3)
        assert d.viga_kn == pytest.approx(n, rel=0.01) and d.viga in ("V1", "V2")
        assert f"{d.viga} liga o pedaço ao resto do piso" in dg.avisos([d])[0]
    assert a.borda == pytest.approx(b.borda, rel=1e-3) and a.junta == pytest.approx(b.junta, rel=1e-3)
    assert {k for k, _f in a.por_pilar}.isdisjoint(k for k, _f in b.por_pilar)
    assert len(a.por_pilar) == len(b.por_pilar) == 4
    pagina = rp.pagina(SimpleNamespace(edificio=e, projeto=projeto, resultado=SimpleNamespace(lajes={}, diafragmas=[a, b])))
    assert pagina.count("ao resto do piso com") == 2


@pytest.mark.parametrize("de, ate", [(14.5, 15.5), (12.31, 12.45)])
def test_vazio_de_fora_a_fora(de, ate):
    projeto, e, pav = galpao()
    pav.aberturas.append(el.Abertura("S1", laje_id=pav.lajes[1].id, contorno=[(de, -1), (ate, -1), (ate, 9), (de, 9)]))
    lista = _direcoes(projeto, e, 90)
    assert [d.pedaco for d in lista] == [1, 2] and not any(d.motivo for d in lista)
    assert sum(d.forca for d in lista) == pytest.approx(_direcoes(*galpao()[:2], 90)[0].forca, rel=1e-6)


def test_pilares_fora_da_laje():
    """O último vão sem laje: o P4 e o P8 ficam com o vento deles, 5,20/30,40 de F, porque as vigas articuladas não o passam de través; a laje, com o resto."""
    projeto, e, pav = galpao()
    inteira = _direcoes(projeto, e, 90)[0]
    del pav.lajes[2]
    d = _direcoes(projeto, e, 90)[0]
    assert not d.motivo and d.pedaco == 0 and d.forca == pytest.approx(inteira.forca * (1.0 - 5.20 / LARGURA), rel=1e-6)
    fora = {q.id for q in e.pilares if q.x == 30.0}
    assert fora.isdisjoint(k for k, _f in d.por_pilar) and len(d.por_pilar) == 6


def test_prancha_dos_pedacos():
    """As barras de borda e as ligações de cada pedaço saem na mesma planta, com o aviso da viga que os liga."""
    projeto, e, pav = galpao()
    del pav.lajes[1]
    lista = dg.verificar(projeto, e)
    arm = dgd.da.do_edificio(projeto, e, lista)[0]
    assert len(arm.ligacoes) == 8
    for b in arm.bordas:
        assert max(b.a[0], b.b[0]) < 10.3 or min(b.a[0], b.b[0]) > 19.7
    assert {min(b.a[0], b.b[0]) > 15.0 for b in arm.bordas} == {False, True}
    assert sum("as vigas que ligam a laje ao resto do piso levam até" in a for a in arm.avisos) == 1


def test_pilar_parede_que_toca_a_laje():
    """P1 de 0,40 × 3,00 com o eixo a 0,80 m da laje e a seção dentro dela: segue preso ao piso, e puxa a força."""
    projeto, e, _pav = galpao()
    q = next(q for q in e.pilares if q.nome == "P1")
    q.y = -1.0
    for lance in q.lances:
        lance.h = 3.0
    d = _direcoes(projeto, e, 90)[0]
    assert not d.motivo and d.pilar == "P1" and d.rd > 60.0 and len(d.por_pilar) == 8 and not d.viga


def test_repeticoes_com_laje_diferente():
    """Duas repetições, a segunda com o vão do meio recortado: a planta é uma só para as duas, e não sai."""
    projeto, e, pav = galpao()
    pav.repeticoes = 2
    lista = dg.verificar(projeto, e)
    assert dgd.documentos(projeto, e, lista)[0]
    pav.lajes[1].excecoes[pt.chave(pav.id, 2)] = {"contorno": [(10, 0), (18, 0), (18, 8), (10, 8)]}
    docs, avisos = dgd.documentos(projeto, e, dg.verificar(projeto, e))
    assert docs == [] and "muda entre as repetições" in avisos[0]


def test_lajes_em_niveis_diferentes():
    """O vão do meio 1 m abaixo: o piso não é um corpo só. Sozinha no nível dela, com um vazio entre, cada laje volta a ser conferida."""
    projeto, e, pav = galpao()
    pav.lajes[1].rebaixo = 1.0
    assert all("níveis diferentes" in d.motivo for d in dg.verificar(projeto, e))
    del pav.lajes[1]
    pav.lajes[1].rebaixo = 1.0
    assert not any(d.motivo for d in dg.verificar(projeto, e))
