"""PRE.14: a janela da calculadora de cálice e os ferros em 3D. Oráculos: as medidas digitadas (cotas do 3D), as contagens da tabela de
ferros e as medidas do detalhe, contadas à mão."""
import math

import ezdxf
import pytest

from estructo import unidades as un
from estructo.aplicacoes import calice_desenho as cd
from estructo.colisao import barra3d as b3
from estructo.colisao import calice_3d as c3
from estructo.colisao import ocorrencias as oc
from estructo.colisao import realista
from estructo.concreto import calice as ca
from estructo.desenho import dxf_documento as dx
from estructo_ui.janelas.calculadora_calice import CalculadoraCalice
from estructo_ui.janelas.esquema_3d import Esquema3D, Linha3D

CASOS = [{}, {"interface": ca.RUGOSA}, {"hy": 0.60, "lemb": 1.20, "altura": 1.00}, {"interface": ca.CHAVES, "colarinho": 0.0, "altura": 1.20},
         {"cargas": (ca.Carga(1500.0, 500.0, 60.0),), "lemb": 1.20, "altura": 1.20}, {"lado_x": 1.00, "lado_y": 1.00}]


@pytest.fixture
def janela(qtbot) -> CalculadoraCalice:
    j = CalculadoraCalice()
    qtbot.addWidget(j)
    return j


def test_botao_abre_a_calculadora(qtbot):
    from estructo_ui.janela_principal import JanelaPrincipal
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    assert j.registro.implementado("calculadora.calice")
    j.registro.executar("calculadora.calice")
    qtbot.waitUntil(lambda: j._calculadora_calice.resultado is not None, timeout=60000)
    qtbot.addWidget(j._calculadora_calice)
    assert j._calculadora_calice.resultado.ok


def test_dados_da_tela_nas_unidades_internas(janela):
    j = janela
    padrao, d = ca.DadosCalice(), j.dados()
    assert (d.hx, d.lemb, d.colarinho, d.altura, d.interface, d.hc) == (padrao.hx, padrao.lemb, padrao.colarinho, padrao.altura, ca.LISA, 0.20)
    # duas casas em tf e tf·m: até 0,05 kN de arredondamento
    c = d.cargas[0]
    assert (c.n, c.mx, c.vx, c.my, c.vy) == pytest.approx((600.0, 120.0, 30.0, 60.0, 15.0), abs=0.05)
    assert d.cargas[1].n == pytest.approx(300.0, abs=0.05)
    j.n.setValue(un.de_interna(1000.0, "forca", j.u_forca))
    assert j.estado.estado == "desatualizado" and j.croqui.resultado is None and j.abrir_3d() is None
    assert j.calcular() and j.resultado.dados.cargas[0].n == pytest.approx(1000.0, abs=0.05)
    assert j.ind_canto.valor.text() == j.resultado.descricao[2] and j.tabela.rowCount() == len(j.resultado.verificacoes)


def test_estacas_do_bloco(janela):
    j = janela
    assert not j.s_estacas.isEnabled() and j.dados().estacas == ()
    j.base.definir_valor(True)
    j.estacas_x.setValue(3)
    j.s_estacas.setValue(90)
    assert j.s_estacas.isEnabled() and sorted(j.dados().estacas) == [(pytest.approx(x), pytest.approx(y)) for x in (-0.9, 0.0, 0.9)
                                                                    for y in (-0.45, 0.45)]
    j.interface.definir_valor(ca.CHAVES)
    j.interface.escolhaAlterada.emit(ca.CHAVES)     # o clique avisa a janela; `definir_valor`, não
    assert not j.alfa.isEnabled()


def test_recusa_com_o_motivo(janela):
    j = janela
    j.n_min.setValue(-10)                           # tração com a interface lisa
    assert not j.calcular() and "⚠" in j.erro.text() and j.tabela.rowCount() == 0 and j.documentos_do_detalhe() == []


def test_esquema_3d_cota_as_medidas_digitadas(janela):
    j = janela
    for campo, valor in ((j.hx, 45), (j.hy, 50), (j.lemb, 95), (j.altura, 75), (j.colarinho, 55), (j.lado_x, 210), (j.lado_y, 190), (j.parede, 24)):
        campo.setValue(valor)
    q = j.findChild(Esquema3D)
    q.resize(460, 330)
    assert not q.grab().isNull() and not j.croqui.grab().isNull()
    assert {c.texto: round(math.dist(c.a, c.b), 6) for c in q.montar().cotas} == {
        "pilar 45": 45, "50": 50, "embut. 95": 95, "210": 210, "190": 190, "75": 75, "parede 24": 24, "55": 55}
    from estructo_ui.janelas.cenas_calculadoras import ACO
    assert not [p for p in q.montar().pecas if isinstance(p, Linha3D) and p.cor == ACO]
    assert j.calcular()
    assert len([p for p in q.montar().pecas if isinstance(p, Linha3D) and p.cor == ACO]) == 2 * (j.resultado.n_h + j.resultado.n_h2)
    j.lemb.setValue(140)                            # o furo atravessa a base: figura vazia, sem quebrar
    assert q.montar() is None and not j.croqui.grab().isNull()


@pytest.mark.parametrize("campos", CASOS)
def test_barras_em_3d_iguais_as_da_tabela(campos):
    r = ca.calcular(ca.DadosCalice(**campos))
    barras, hospedeiros, contatos = c3.barras_calice(r)
    itens = cd.itens(r)
    assert {n: sum(b.marca == n for b in barras) for n in {b.marca for b in barras}} == {n: i.n for n, i in enumerate(itens, 1)}
    # o concreto do 3D é o da fundação e do colarinho menos o furo
    d = r.dados
    volume = sum((max(x for x, _ in p.contorno) - min(x for x, _ in p.contorno)) * (max(y for _, y in p.contorno) - min(y for _, y in p.contorno))
                 * p.comprimento for p in hospedeiros)
    assert volume == pytest.approx(d.lado_x * d.lado_y * d.altura + d.ext_x * d.ext_y * d.colarinho - d.furo_x * d.furo_y * d.furo)
    graves = [o.mensagem for o in oc.verificar(barras, hospedeiros, tuple(contatos)) if o.severidade != "leve"]
    assert not graves


@pytest.mark.parametrize("campos", CASOS)
def test_lacos_abertos_com_ganchos_e_defasagem(campos):
    """Rodrigo, 26/12/2026: nenhum laço é um anel fechado; as pontas distam na altura a bitola com as nervuras, e nada cruza nem perde cobrimento."""
    barras, hospedeiros, contatos = c3.barras_calice(ca.calcular(ca.DadosCalice(**campos)))
    lacos = {b.id for b in barras if b.fechada}
    abertos = realista.da_peca(barras, hospedeiros, contatos)
    assert lacos and not any(b.fechada for b in abertos)
    for b in abertos:
        if b.id in lacos:
            assert abs(b.pontos[-1][2] - b.pontos[0][2]) == pytest.approx(b.diametro(True) / 1000.0, abs=1e-6)
    assert not [o.mensagem for o in oc.verificar(abertos, hospedeiros, tuple(contatos)) if o.severidade != "leve"]


def test_suspensao_contorna_o_canto_do_furo():
    """ø20 (pino 8ø, eixo a 9 cm do centro da dobra) e laço de ø12,5: perna a 2 + 1,25 + 1 = 4,25 cm da face do furo; centro da dobra a 4,75 cm
    para dentro; do canto do furo ao eixo, 2 + 1 = 3 cm: a base desce 9 − √(6² − 4,75²) = 5,33 cm."""
    r = ca.calcular(ca.DadosCalice(cargas=(ca.Carga(1500.0, 500.0, 60.0),), lemb=1.20, altura=1.20))
    assert (r.phi_susp, max(r.phi_h, r.phi_h2)) == (20.0, 12.5)
    assert 100 * cd.suspensao_abaixo(r) == pytest.approx(5.334, abs=0.001)


def test_dobra_do_canto_para_dentro_na_base_estreita():
    assert not cd.pe_para_dentro(ca.calcular(ca.DadosCalice()))
    r = ca.calcular(ca.DadosCalice(lado_x=1.00, lado_y=1.00))
    assert cd.pe_para_dentro(r)
    pontas = [b.pontos[0] for b in c3.barras_calice(r)[0] if "canto" in b.id]
    assert len(pontas) == 16 and max(abs(x) for x, _y, _z in pontas) < 0.40


def test_ferros_em_3d_e_detalhe(janela, tmp_path):
    j = janela
    j.botao_3d.click()
    v = j.janela_3d
    assert {b.id for b in v.sessao.barras} == {b.id for b in c3.barras_calice(j.resultado)[0]}
    assert "calice:pilar" in {p.id for p in v.vista.cena.prismas()} and "TQS" not in j.botao_3d.toolTip()
    v.close()
    (doc,) = j.documentos_do_detalhe()
    dx.exportar(doc, str(tmp_path / "c.dxf"))
    assert len(ezdxf.readfile(tmp_path / "c.dxf").modelspace()) > 0
    assert b3.raio_dobra(b3.Barra3D("x", ((0, 0, 0), (1, 0, 0)), bitola=20.0)) == pytest.approx(0.09)
