"""P.4e3d2 (frente «Detalhe de armadura em 3D», 23/11/2026): a armação da viga no lugar real, pelo detalhe 2D.

Oráculos à mão no próprio teste: quantidades da armação (cada barra, cada estribo), posição das barras na seção pela
regra do arranjo (c + øt + ø/2 das faces), ganchos dos estribos em cima à esquerda (Manual de boas práticas, cap. 7),
pernas dos ganchos das barras pelo comprimento externo, engarrafamento das barras que se sobrepõem no mesmo
alinhamento e ausência de interpenetração (C1) e de espaço livre insuficiente (C2) nos casos do escritório.
"""
import math
from collections import Counter

import pytest

from estructo.aplicacoes import viga_desenho as vd
from estructo.colisao import barra3d as b3
from estructo.colisao import colocacao as co
from estructo.colisao import ocorrencias as oc
from estructo.colisao import viga_3d
from estructo.vigas import armacao as am
from estructo.vigas import dimensionamento as dm
from estructo.vigas.esforcos import DIGITADO, EsforcoViga
from tests.test_vigas_v6_armacao import _biapoiada, _dois_vaos, _par, _viga


def _biap(**k):
    res = dm.dimensionar_viga(_viga([0.0, 5.0]), EsforcoViga("V1", DIGITADO, (_biapoiada(24.0, 5.0),)), _par())
    return res, am.armar_viga(res, am.ParametrosArmacao(**k))


def _colocacao(res, arm):
    doc = vd.documento(res, arm, "V1")
    return doc, co.do_documento(doc)


def _graves(c):
    itens = oc.verificar(c.barras, c.hospedeiros, contatos=c.contatos)
    return [i for i in itens if i.classe in ("C1", "C2") or i.severidade == "grave"]


def test_modelo_guardado_no_documento_e_quantidades():
    res, arm = _biap()
    doc, c = _colocacao(res, arm)
    m = doc.aplicacao[vd.MODELO_3D]
    assert m["versao"] == viga_3d.VERSAO and not m["avisos"]
    # uma peça por barra da armação e uma por estribo (2 ramos: 1 por posição)
    longas = sum(b.qtd for b in arm.barras)
    estribos = sum(e.posicoes * max(1, e.por_posicao) for e in arm.estribos)
    assert len([b for b in c.barras if b.papel == "longitudinal"]) == longas
    assert len([b for b in c.barras if b.papel == "estribo"]) == estribos
    assert c.origem == "viga" and not c.editavel
    # ligação 2D: cada barra aponta os objetos do desenho com a mesma marca
    assert all(c.grupos[b.id] for b in c.barras)


def test_barras_na_secao_e_ganchos_dos_estribos_em_cima():
    """20/50, c = 2,5 cm, øt = 5 mm: o canto inferior esquerdo de uma barra ø (sem assento, ø ≥ pino) fica a
    c + øt + ø/2 das faces. O estribo normal abre no canto de cima à esquerda (croqui do desenho; ganchos em cima)."""
    res, arm = _biap()
    _doc, c = _colocacao(res, arm)
    inf = [b for b in c.barras if b.papel == "longitudinal" and b.id.split(":")[1] == "inferior"]
    phi = max(b.bitola for b in inf)
    ys = sorted(min(p[1] for p in b.pontos) for b in inf)
    a = 0.025 + 0.005 + phi / 2000.0
    assert ys[0] >= a - 1e-9 and ys[0] <= a + 0.002            # assento na dobra: até k ≈ 1 mm para dentro
    for e in (b for b in c.barras if b.papel == "estribo"):
        ponta1, ponta2 = e.pontos[0], e.pontos[-1]
        assert ponta1[2] > 0.40 and ponta2[2] > 0.40              # as duas pontas no alto da seção
        assert ponta1[1] < 0.10 and ponta2[1] < 0.10              # junto da face esquerda
        assert abs(ponta1[0] - ponta2[0]) == pytest.approx(1.15 * 0.005, abs=1e-9)   # defasagem de um envolvente


def test_pernas_dos_ganchos_das_barras():
    """Ponta com gancho a 90°: perna para dentro da viga com o comprimento externo da peça; o eixo da perna a ø/2 da
    ponta externa do trecho reto. X medido a partir do início da viga (s_inicio)."""
    res, arm = _biap()
    doc, c = _colocacao(res, arm)
    x0 = doc.aplicacao[vd.MODELO_3D]["origem_s"] / 100.0     # o 3D começa no início da viga (mesmo zero da protensão)
    com = [(b, p) for p in arm.barras if p.gancho_e for b in c.barras
           if b.papel == "longitudinal" and b.marca == arm.marca(p)]
    assert com
    b, p = com[0]
    perna, canto = b.pontos[0], b.pontos[1]
    assert perna[0] == pytest.approx(canto[0]) == pytest.approx(p.s0 - x0 + p.phi / 2000.0)
    assert abs(perna[2] - canto[2]) == pytest.approx((p.gancho_e - p.phi / 20.0) / 100.0)


@pytest.mark.parametrize("k", [{}, {"estribo_aberto": True}, {"estribo_em_c": True}])
def test_biapoiada_sem_colisao(k):
    res, arm = _biap(**k)
    _doc, c = _colocacao(res, arm)
    for b in c.barras:
        b3.curva(b)                                              # todas as dobras cabem
    assert not _graves(c), [i.mensagem for i in _graves(c)][:5]


def test_estribo_em_c_duas_pecas_por_posicao():
    res, arm = _biap(estribo_em_c=True)
    _doc, c = _colocacao(res, arm)
    (e,) = arm.estribos
    assert len([b for b in c.barras if b.papel == "estribo"]) == 2 * e.posicoes


def test_continua_engarrafa_as_barras_alinhadas_sem_colisao():
    """Dois vãos: as barras de baixo de cada vão se sobrepõem sobre o apoio central no mesmo alinhamento. A de bitola
    menor (empate: a que começa depois) corre encostada na outra, com os eixos a (øenv1 + øenv2)/2, e o par entra como
    contato esperado (emenda por contato)."""
    res = dm.dimensionar_viga(_viga([0.0, 5.0, 10.0]), EsforcoViga("V1", DIGITADO, (_dois_vaos(24.0, 5.0),)),
                              _par())
    arm = am.armar_viga(res)
    _doc, c = _colocacao(res, arm)
    assert not _graves(c), [i.mensagem for i in _graves(c)][:5]
    por_id = {b.id: b for b in c.barras}
    assert c.contatos
    for par_ in c.contatos:
        a, b = (por_id[i] for i in par_)
        if a.papel != "longitudinal" or b.papel != "longitudinal":
            continue
        desviada = a if len(a.pontos) > len(b.pontos) else b
        outra = b if desviada is a else a
        soma = (a.diametro(True) + b.diametro(True)) / 2000.0
        # no trecho comum, a distância entre os eixos é a soma dos raios envolventes
        caps = [(ca, cb) for ca in b3.capsulas(desviada, envolvente=False) for cb in b3.capsulas(outra, envolvente=False)]
        from estructo.colisao import distancia as dist
        dmin = min(dist.segmentos(ca.a, ca.b, cb.a, cb.b)[0] for ca, cb in caps)
        # as dobras do desvio entram como cordas com flecha até ERRO_CORDA (0,5 mm, P.4a)
        assert soma - b3.ERRO_CORDA - 1e-9 <= dmin <= soma + 1e-9


@pytest.mark.parametrize("q", [40.0, 120.0])
def test_4_e_6_ramos_barra_em_cada_vertice_sem_colisao(q):
    """D-406/D-412: 4 ramos = 2 estribos iguais entrelaçados; 6 ramos = externo + 2 internos. Os ramos internos
    encostam por fora nas barras dos vértices; as peças da mesma camada ficam lado a lado em X."""
    from tests.test_vigas_ramos_estribos import _caso
    res, arm = _caso(q)
    _doc, c = _colocacao(res, arm)
    pecas = Counter(round(b.pontos[2][0], 3) for b in c.barras if b.papel == "estribo")
    assert pecas
    assert not _graves(c), [i.mensagem for i in _graves(c)][:5]


def test_torcao_lado_de_cima_sobreposto_sem_colisao():
    from tests.test_vigas_torcao_detalhe import _caso
    res, arm = _caso()
    _doc, c = _colocacao(res, arm)
    assert not _graves(c), [i.mensagem for i in _graves(c)][:5]
    (e,) = arm.estribos
    est = next(b for b in c.barras if b.papel == "estribo")
    # à mão: o desenvolvido do fechado passa o do normal em ~ b (o lado de cima a mais)
    _r, normal = _caso(estribo_fechado_torcao=False)
    _d, c2 = _colocacao(_r, normal)
    est2 = next(b for b in c2.barras if b.papel == "estribo")
    b_eixo = (e.b - e.phi / 10.0) / 100.0
    assert b3.comprimento_desenvolvido(est) - b3.comprimento_desenvolvido(est2) == pytest.approx(b_eixo, abs=0.01)


def test_detalhe_antigo_sem_modelo_fica_no_plano():
    res, arm = _biap()
    doc = vd.documento(res, arm, "V1")
    del doc.aplicacao[vd.MODELO_3D]
    c = co.do_documento(doc)
    assert c.origem == "plano"


def test_pino_do_estribo_abraca_a_maior_barra():
    """D-550: pino = máx(3øt da Tabela 9.2 para ø ≤ 10 em CA-60/50; ø da maior longitudinal)."""
    assert viga_3d.pino_estribo(5.0, "60A", 16.0) == pytest.approx(16.0)
    assert viga_3d.pino_estribo(5.0, "60A", 10.0) == pytest.approx(15.0)
    assert math.isclose(viga_3d.pino_estribo(8.0, "50A", 0.0), 24.0)
