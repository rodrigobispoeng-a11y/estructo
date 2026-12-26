"""AS.9u3: a torção que as peças do contorno do vão causam na terça e no barrote que as apoiam (D-4041).

Oráculos à mão com Ue 200 × 75 × 25 × 2,65 e a cantoneira de `test_ligacao_requadro_as9u` (80 mm entre parafusos, 30 de borda, 140 × 4,75 mm, gramil de 40 mm), a
posição do centro de torção pela fórmula do U enrijecido da NBR 6355 e a barra com empenamento pela solução fechada de Vlasov."""
import math

import numpy as np
import pytest

from estructo.aco import ligacao_requadro as lr
from estructo.aco import ligacoes_do_requadro as lq
from estructo.aco import torcao_do_requadro as td
from estructo.aco import verificacao_edificio as ve
from estructo.aco.materiais import E, G
from estructo.aco.secoes import secao
from estructo.criterios.catalogo.metalicas import SEM_PARAFUSO
from estructo.modelo import Criterio
from estructo.modelo import conjuntos_metalicos as cj
from tests.test_aberturas_cobertura_as9d import VAO, _com_vao, _das
from tests.test_ligacao_requadro_as9u import BORDA, CF26, D, UE, _cantoneira, _verificador

FAIXA = 2.65 ** 2 / 4 * 260 / 1.1 / 1000                          # kN·mm por mm de alma: 0,41496
PLANA = 189.4                                                    # mm de alma plana


def _conta(v=0.0, torcao=0.0, segura=0.0):
    return lr.verificar(_cantoneira(), secao(UE), CF26, secao(UE), CF26, D, "ASTM A307", BORDA, [0.0], [0.0], [v], ["ELU1"], [torcao], [segura])


# --- a conta --------------------------------------------------------------------------------------------------------
def test_o_braco_vai_do_centro_de_torcao_a_face_da_alma():
    """Linhas médias h = 197,35, b = 72,35 e c = 23,675 mm: o centro fica a 34,74 mm do meio da alma; mais ou menos meia espessura até a face."""
    h, b, c = 197.35, 72.35, 23.675
    m = b * (3 * h * h * b + c * (6 * h * h - 8 * c * c)) / (h ** 3 + 6 * h * h * b + c * (8 * c * c - 12 * h * c + 6 * h * h))
    assert 1000 * td.braco(secao(UE), True) == pytest.approx(m + 1.325, rel=5e-3) and 1000 * td.braco(secao(UE), False) == pytest.approx(m - 1.325, rel=5e-3)


def test_a_ligacao_que_segura_o_giro_a_mao():
    """V = 1,3 kN e 0,05 kN·m em volta do eixo do apoio: ±0,625 kN nos parafusos do apoio, a 80 mm, que o efeito alavanca (70/30) leva a 1,458 kN."""
    r = _conta(v=1.3, segura=0.05)
    assert r[lr.ABA_DA_PECA].aproveitamento == pytest.approx((1.3 * 0.12235 + 0.05) / 2.71611, rel=1e-3)
    assert r[lr.ABA_DO_APOIO].aproveitamento == pytest.approx(1.3 * 0.040 / 2.71611 + 2 * 0.625 * 0.040 / 0.137939, rel=1e-3)
    # alma do apoio com um parafuso puxando e o outro empurrando: reações 1,458 × 80/189,4 nas mesas, e o momento a 54,7 mm delas numa faixa de 122,1 mm
    momento = 1.4583 * 80 / PLANA * 54.7
    assert r[lr.ALMA].aproveitamento == pytest.approx(momento / (122.1 * FAIXA), rel=1e-3)
    ft, fv = 0.75 * 126.677 * 415 / 1350, 0.4 * 126.677 * 415 / 1350
    assert r[lr.NO_APOIO].aproveitamento == pytest.approx((math.hypot(0.65, 0.65) / fv) ** 2 + (1.4583 / ft) ** 2, rel=1e-3)
    assert r[lr.NA_PECA].aproveitamento == pytest.approx((math.hypot(0.65, (1.3 * 122.35 + 50) / 80) / fv) ** 2, rel=1e-3)


def test_a_torcao_do_barrote_na_ponta_dele_a_mao():
    """0,05 kN·m em volta do eixo da peça: ±0,625 kN que puxam a alma dela e cortam os parafusos do apoio. A faixa da alma da peça acaba na ponta, a 40 mm do parafuso."""
    r = _conta(v=1.3, torcao=0.05)
    assert r[lr.ALMA_DA_PECA].aproveitamento == pytest.approx(0.625 * 80 / PLANA * 54.7 / ((54.7 + 40 + 12.7) * FAIXA), rel=1e-3)
    assert r[lr.FURO_DO_APOIO].solicitante == pytest.approx(math.hypot(0.65, 1.3 * 40 / 80 + 0.625), rel=1e-4)
    trd = 140 * 4.75 ** 2 / 3 * 0.6 * 250 / 1.1 / 1e6                                         # 0,1436 kN·m
    assert r[lr.ABA_DA_PECA].aproveitamento == pytest.approx(1.3 * 0.12235 / 2.71611 + 0.05 / trd, rel=1e-3)
    assert r[lr.ABA_DO_APOIO].aproveitamento == pytest.approx((1.3 * 0.040 + 0.05) / 2.71611, rel=1e-3)


# --- no edifício ----------------------------------------------------------------------------------------------------
def _obra(monkeypatch, vezes=1.0, criterio=None):
    """`vezes`: as forças das ligações multiplicadas."""
    p, e, t, c = _com_vao(VAO)
    if criterio:
        p.criterios[:] = [x for x in p.criterios if x.chave != criterio[0]] + [Criterio(*criterio, "edifício", e.id)]
    if vezes != 1.0:
        original = lq._Leitor._ler

        def ler(self, *args):
            q = original(self, *args)
            q.forcas = q.forcas * vezes
            return q
        monkeypatch.setattr(lq._Leitor, "_ler", ler)
    v = _verificador(p, e)
    return e, t, c, v, v.resultado()


def _torcidas(r):
    return {x.nome: x for x in r.perfis if any(q.nome == "Torção com flexão" for q in x.verificacoes)}


def test_quando_a_ligacao_segura_nao_ha_torcao(monkeypatch):
    e, _t, c, v, r = _obra(monkeypatch)
    assert not _torcidas(r) and all(lq.SEGURA in x.avisos and x.ok for x in r.ligacoes) and len(v.torcao_dos_vaos.seguram) == 10
    # o momento que segura o giro das terças soma-se à flexão do barrote
    b1 = _das(e, c)["B1"].id
    k = next(i for i, p in enumerate(v.pecas) if p.elemento.id == b1)
    pontas = v.torcao_dos_vaos._da_peca[b1]
    a_mais = sum(np.abs(q.forcas[:, 2]) * td.braco(secao(UE), q.aberto) for q in pontas)
    esf = np.abs(v._esforcos(k)[..., 4]).max(axis=1)
    linha = next(q for q in v.peca(k).verificacoes if q.nome == ve.MX)
    assert len(pontas) == 2 and linha.solicitante == pytest.approx((esf + a_mais).max(), rel=1e-3) and a_mais.max() > 0.07


def test_quando_nao_segura_o_apoio_leva_a_torcao(monkeypatch):
    e, _t, c, v, r = _obra(monkeypatch, vezes=1.5)
    torcidas, dos_vaos = _torcidas(r), v.torcao_dos_vaos
    assert not dos_vaos.seguram and all(lq.NAO_SEGURA in x.avisos for x in r.ligacoes)
    assert len(torcidas) == 4 and {"AC1-B1", "AC1-B2"} < set(torcidas)
    assert all(ve.RESOLVE_NO_VAO in x.avisos for n, x in torcidas.items() if n.startswith("TR1"))
    # T1, a terça cortada e T2 chegam ao barrote a 1/6, 1/2 e 5/6 dele: a ponta de baixo leva 5/6, 1/2 e 1/6 de cada torque
    b1 = _das(e, c)["B1"]
    de_baixo = min(dos_vaos._da_peca[b1.id], key=lambda q: q.ponto[0])
    chegam = sorted(dos_vaos._no_apoio[b1.id], key=lambda q: q.ponto[0])
    torques = [np.abs(q.forcas[:, 2]) * td.braco(secao(UE), q.aberto) for q in chegam]
    assert dos_vaos.na_ponta(de_baixo) == pytest.approx(5 / 6 * torques[0] + torques[1] / 2 + torques[2] / 6, rel=1e-3)
    # o bimomento no meio do barrote não fica abaixo do de Vlasov com as pontas livres para empenar, nem passa muito dele
    k = next(i for i, p in enumerate(v.pecas) if p.elemento.id == b1.id)
    x = v._estacoes[k][1]
    s, comp = secao(UE), x[-1]
    w = math.sqrt(G * s.j / (E * s.cw))
    meio = int(np.abs(x - comp / 2).argmin())

    def vlasov(a, onde):
        a, onde = (a, onde) if onde <= a else (comp - a, comp - onde)
        return math.sinh(w * (comp - a)) * math.sinh(w * onde) / (w * math.sinh(w * comp))
    esperado = sum(t.max() * vlasov(f * comp, x[meio]) for t, f in zip(torques, (1 / 6, 1 / 2, 5 / 6)))
    direta, _mx = dos_vaos.na_peca(k, v.pecas[k], x, len(v._nomes_da(k)))[0]
    assert esperado * 0.999 <= direta[0][:, meio].max() <= 1.5 * esperado


def test_sem_parafuso_no_criterio_a_torcao_fica_no_apoio(monkeypatch):
    r = _obra(monkeypatch, criterio=("metalicas_terca_parafuso", SEM_PARAFUSO))[-1]
    assert len(_torcidas(r)) == 4 and r.ligacoes_a_ver


def test_o_que_nao_tem_conta_aparece_na_peca_que_apoia():
    p, e, _t, _c = _com_vao(VAO, pecas=cj.OUTRAS, perfil_barrote="W 200 × 15,0")
    r = _verificador(p, e).resultado()
    com_nota = {x.nome for x in r.perfis if any("não é verificada: " + lq.SO_DOBRADOS in a for a in x.avisos)}
    assert {"AC1-B1", "AC1-B2"} < com_nota and len(com_nota) == 4
