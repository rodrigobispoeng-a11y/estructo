"""SE.3d: na fundação discretizada, as estacas dos outros blocos do edifício e a média das sondagens.

Areia uniforme, estacas ø40 C30 de 8,5 m, cabeça a 1,5 m da boca. Blocos de uma estaca, para a conta fechar com a de duas estacas soltas."""
import math

import pytest

from estructo.analitico import molas_blocos as mbl
from estructo.analitico import portico
from estructo.fundacoes.blocos.contrato import Estaca
from estructo.fundacoes.estacas.fundacalc import parametros as pm
from estructo.fundacoes.interacao import capacidade, padrao, profundas
from estructo.fundacoes.interacao.fonte import Fonte
from estructo.fundacoes.interacao.perfis import Perfil
from estructo.fundacoes.estacas.calculadora import CamadaSolo as Camada
from estructo.modelo import Criterio
from estructo.modelo import elementos as el
from estructo.modelo.sondagens import CamadaSolo, Sondagem
from tests.test_portico_bloco_no_unico_d1964 import _pilar
from tests.test_portico_molas_dos_blocos_p12e6 import _avisos, _edificio

NO = (0.0, 0.0, 0.0)
TIPO = pm.HELICE


def furo(nome, x, n, boca=0.90):
    return Sondagem(nome, x=x, y=0.0, cota_boca=boca, nspt=[(float(z), float(n)) for z in range(1, 21)],
                    camadas=[CamadaSolo(0.0, 20.0, "Areia", "Areia")])


def perfil(n):
    return Perfil("F", (Camada(0.0, 20.0, "Areia"),), tuple((float(z), float(n)) for z in range(1, 21)), cota_boca=0.90)


def edificio(furos, afastamento=None, estacas=None):
    """O bloco B1 na origem e, a `afastamento` m, o B2, os dois de uma estaca."""
    ed, _p, projeto = _edificio([(0.0, 0.0)], modelo=3, sondagem=False)
    fund = ed.pavimentos[0]
    fund.sondagens += furos
    if afastamento:
        p = _pilar(ed, "P2", afastamento, fund)
        fund.blocos.append(el.BlocoEstacas("B2", origem=(afastamento, 0.0), altura=0.60, contorno=list(fund.blocos[0].contorno),
                                           estacas=estacas or [Estaca("E", 0.0, 0.0, 0.40, comprimento=8.5)], pilares=[p.id]))
    return ed, projeto


def kz(ed, projeto, i=0):
    fund = ed.pavimentos[0]
    return mbl.discretizada(projeto, ed, fund, fund.blocos[i], NO).subestrutura.k[2, 2]


def carga(n):
    return capacidade.estaca(perfil(n), TIPO, 0.40, 1.5, 8.5, par=padrao.parametros(0.40)).solo


def test_vizinho_amolece_a_mola():
    """A mola da estaca é P/(w + w da vizinha): a flexibilidade cresce do recalque que a carga da outra causa, f12·P2/P1, com P2 = P1. A
    carga admissível (metade da ruptura, aqui igual à lateral) fica no atrito, então a mola não muda com a carga."""
    so = kz(*edificio([furo("SP-01", 3.0, 10)]))
    ed, projeto = edificio([furo("SP-01", 3.0, 10)], 2.0)
    f = Fonte(perfil(10), TIPO, 0.40, 1.5, 8.5)
    assert carga(10) <= f.lateral * (1.0 + 1e-9)
    f12 = f.recalques([2.0])[0][0]
    assert 1.0 / kz(ed, projeto) == pytest.approx(1.0 / so + f12, rel=1e-6)
    assert kz(ed, projeto) == pytest.approx(kz(ed, projeto, 1), rel=1e-9)            # simétrico
    ed.pavimentos[0].blocos[1].pilares.clear()                                       # sem pilar não tem carga
    assert kz(ed, projeto) == pytest.approx(so, rel=1e-9)


def test_igual_ao_calculo_direto_com_solo_de_cada_bloco():
    """Dois furos, um em cada bloco: a vizinha entra com o solo do furo dela e a carga admissível dela."""
    ed, projeto = edificio([furo("SP-01", 0.0, 10), furo("SP-02", 3.0, 20)], 3.0)
    outra = Fonte(perfil(20), TIPO, 0.40, 1.5, 8.5)
    [g] = profundas.estacas_do_grupo(perfil(10), TIPO, 0.40, 1.5, 8.5, [(0.0, 0.0)], carga(10), vizinhas=[(3.0, 0.0, carga(20), outra)])
    assert kz(ed, projeto) == pytest.approx(profundas.rigidez_axial(g.fuste), rel=1e-6)


def test_sondagens_do_criterio():
    """Furos a 1 m (N = 10), 3 m (N = 20) e 6 m (N = 12). As duas mais próximas: pesos 0,75 e 0,25; todas: 1, 1/3 e 1/6 sobre 1,5. O
    atrito da areia é proporcional ao N, e a carga admissível também."""
    furos = [furo("SP-01", 1.0, 10), furo("SP-02", -3.0, 20), furo("SP-03", 6.0, 12)]
    for opcao, n in ((0, 12.5), (1, (10 + 20 / 3 + 12 / 6) / 1.5), (2, 14.0), (3, 10.0)):
        ed, projeto = edificio(furos)
        projeto.criterios.append(Criterio("portico_molas_sondagens", float(opcao), "edifício", ed.id))
        fund = ed.pavimentos[0]
        e = mbl._estacas(projeto, ed, fund, fund.blocos[0])
        assert (e.fonte.lateral, e.carga) == pytest.approx((Fonte(perfil(n), TIPO, 0.40, 1.5, 8.5).lateral, carga(n))), opcao
    ed, projeto = edificio(furos)                                                    # sem o critério, as duas mais próximas
    assert "SP-01 e SP-02, a 1,0 m" in _avisos(portico.gerar(projeto, ed))[0]


def test_boca_de_outra_cota():
    """O segundo furo começa 2 m acima, num aterro: na cota da estaca, a areia é a mesma, e a mola também."""
    alto = Sondagem("SP-02", x=3.0, y=0.0, cota_boca=2.90, nspt=[(1.0, 2.0), (2.0, 2.0)] + [(z + 2.0, 10.0) for z in range(1, 21)],
                    camadas=[CamadaSolo(0.0, 22.0, "Areia", "Areia")])
    assert kz(*edificio([furo("SP-01", 1.0, 10), alto])) == pytest.approx(kz(*edificio([furo("SP-01", 1.0, 10)])), rel=1e-6)


def test_rocha_sa_num_furo_so():
    """Rocha sã a 6 m num dos dois furos equidistantes: a estaca para nela, com 4,5 m, e a carga é a metade da resistência média com esse
    comprimento, não com os 8,5 m pedidos."""
    rocha = furo("SP-01", 1.0, 10)
    rocha.camadas = [CamadaSolo(0.0, 6.0, "Areia", "Areia"), CamadaSolo(6.0, 20.0, "Rocha sã", "Rocha sã")]
    ed, projeto = edificio([rocha, furo("SP-02", -1.0, 10)])
    fund = ed.pavimentos[0]
    e = mbl._estacas(projeto, ed, fund, fund.blocos[0])
    assert e.fonte.comprimento == pytest.approx(4.5) and e.carga == pytest.approx(e.fonte.resistencia / 2.0)
    assert e.fonte.lateral == pytest.approx(Fonte(perfil(10), TIPO, 0.40, 1.5, 4.5).lateral)
    assert "param na rocha sã, com 4,50 m" in _avisos(portico.gerar(projeto, ed))[0]


def test_furo_curto_sai_da_media():
    """O segundo furo para a 8 m, antes da ponta: sai, com aviso, e entra o terceiro. Se o curto é o mais próximo, o bloco é recusado."""
    curto = furo("SP-02", 3.0, 30)
    curto.nspt, curto.camadas = curto.nspt[:8], [CamadaSolo(0.0, 8.0, "Areia", "Areia")]
    ed, projeto = edificio([furo("SP-01", 1.0, 10), curto, furo("SP-03", -5.0, 20)])
    [aviso] = _avisos(portico.gerar(projeto, ed))
    assert "SP-01 e SP-03" in aviso and "SP-02 fora da média" in aviso
    assert kz(ed, projeto) == pytest.approx(kz(*edificio([furo("SP-01", 1.0, 10), furo("SP-03", -5.0, 20)])), rel=1e-12)
    curto.x = 0.5
    assert "base pelos critérios" in _avisos(portico.gerar(projeto, ed))[0]


def test_vizinho_girado_de_duas_estacas_em_outra_planta():
    """O B2, a 90°, com estacas a ±0,8 m do eixo dele e na planta de cima com a mesma cota de topo: em planta elas ficam em (4; ±0,8) e cada
    uma causa o recalque de uma estaca solta a √(16 + 0,64) m."""
    so = kz(*edificio([furo("SP-01", 3.0, 10)]))
    ed, projeto = edificio([furo("SP-01", 3.0, 10)], 4.0, [Estaca(f"E{i}", x, 0.0, 0.40, comprimento=8.5) for i, x in enumerate((-0.8, 0.8))])
    fund = ed.pavimentos[0]
    b2 = fund.blocos.pop()
    b2.angulo = math.pi / 2.0
    b2.desnivel_topo = 3.0
    ed.pavimentos[1].blocos.append(b2)
    f12 = Fonte(perfil(10), TIPO, 0.40, 1.5, 8.5).recalques([math.hypot(4.0, 0.8)])[0][0]
    assert 1.0 / kz(ed, projeto) == pytest.approx(1.0 / so + 2.0 * f12, rel=1e-6)


def test_vizinho_que_nao_da_para_calcular_avisa():
    """O bloco de estacas diferentes não entra no recalque do outro, e o aviso diz isso."""
    mistas = [Estaca("E1", -0.6, 0.0, 0.40, comprimento=8.5), Estaca("E2", 0.6, 0.0, 0.50, comprimento=8.5)]
    ed, projeto = edificio([furo("SP-01", 3.0, 10)], 4.0, mistas)
    s = portico.gerar(projeto, ed)
    b1, b2 = sorted(_avisos(s))
    assert "sem o recalque causado pelo bloco B2: estacas de diâmetros ou comprimentos diferentes" in b1 and "base pelos critérios" in b2


def test_esforcos_usam_a_mesma_fundacao_do_portico():
    ed, projeto = edificio([furo("SP-01", 3.0, 10)], 2.0)
    s = portico.gerar(projeto, ed)

    class Resultado:
        deslocamentos = {v.no: (0.0, 0.0, -0.001, 0.0, 0.0, 0.0) for v in s.vinculos}
    esforcos = mbl.esforcos_das_estacas(projeto, ed, s, {"V": Resultado})
    assert len(esforcos) == 2
    for v, [f] in zip(s.vinculos, (e["V"] for e in esforcos.values())):
        assert f.n[0] == pytest.approx(0.001 * dict(v.molas)["UZ"], rel=0.12)        # o 1º trecho, sem a mola do nó da cabeça
