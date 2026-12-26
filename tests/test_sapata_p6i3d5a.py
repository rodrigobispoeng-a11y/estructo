"""P.6i3d5a: cálculo completo da sapata lançada e os avisos dela na Central.

Caso à mão (o do P.6i3d3, agora vindo do modelo): S1 isolada sob o P1 40 × 40, base 2,00 × 2,00, reta com h = 0,50,
C25, cobrimento 5 cm, Ø 10. ELU com N = 1000 no pilar e γ = 1,4 no peso próprio (2·2·0,5·25·1,4 = 70 kN):
M em S1 = 250·2·0,86²/2 = 184,9 kN·m; As,mín 15 cm² governa (20 Ø10); punção em C: FSd = 1000 − 250·0,16 = 960,
u = 1,6, d = 0,44, τSd = 960/(1,6·0,44) = 1363,6 kPa ≤ τRd2 = 0,27·0,9·25/1,4·1000 = 4339,3 kPa. Flexível
(0,50 < 2/3·0,80): o C′ a 0,88 passa das quatro bordas sem a face tocar nenhuma (recortado).
"""
import pytest

from estructo import avisos as av
from estructo.fundacoes.blocos.contrato import Esforcos
from estructo.fundacoes.sapatas import calculo as sk
from estructo.fundacoes.sapatas import cargas as sc
from estructo.fundacoes.sapatas import central as cs
from tests.test_sapata_p6i3d2 import _caso


def _sapata():
    ed, fund, s = _caso(h0=0.5, h1=0.5)
    s.cobrimento, s.fck = 0.05, 25.0
    return ed, fund, s


ELU = sc.CombinacaoSapata("ELU1", "ELU", {"P1": Esforcos(N=1000.0)}, fator_peso_proprio=1.4)
CAR = sc.CombinacaoSapata("CAR1", "característica", {"P1": Esforcos(N=714.3)})


def test_calculo_completo_da_isolada():
    ed, fund, s = _sapata()
    r = sk.calcular_sapata(ed, fund.id, s, [CAR, ELU], gama_c=25.0, gama_reaterro=18.0)
    assert r.erro is None and len(r.solo) == 2 and len(r.elu) == 1
    (e,) = r.elu
    sx = e.flexao.secoes[0]
    assert sx.M == pytest.approx(250 * 2 * 0.86 ** 2 / 2) and sx.arranjo.n == 20
    assert e.puncao.c.F == pytest.approx(960.0) and e.puncao.c.tau_sd == pytest.approx(960 / (1.6 * 0.44))
    assert e.puncao.c1.modelo == "recortado"
    arr, comb = r.armadura["x"]
    assert comb == "ELU1" and arr.n == 20
    assert r.solo_atende is None          # sem σadm: pressão não verificada
    assert e.puncao.c.tau_rd == pytest.approx(0.27 * 0.9 * 25 / 1.4 * 1000)
    assert r.flexao_atende is True and e.puncao.c.atende is True


def test_avisos_na_central():
    """Sem σadm: SAP-03. Carga alta (N = 5000): a punção em C passa de τRd2 (SAP-07). Sem resultado: SAP-09.
    Associada: SAP-10."""
    ed, fund, s = _sapata()
    r = sk.calcular_sapata(ed, fund.id, s, [CAR, ELU], 25.0, 18.0)
    codigos = {a.codigo for a in cs.avisos_de_sapatas(None, ed, {s.id: r})}
    assert "SAP-03" in codigos and not codigos & {"SAP-01", "SAP-02", "SAP-04", "SAP-07"}
    forte = sc.CombinacaoSapata("ELU2", "ELU", {"P1": Esforcos(N=5000.0)}, fator_peso_proprio=1.4)
    r = sk.calcular_sapata(ed, fund.id, s, [forte], 25.0, 18.0)
    lista = cs.avisos_de_sapatas(None, ed, {s.id: r})
    assert "SAP-07" in {a.codigo for a in lista}
    assert all(a.origem == av.SAPATAS and a.elemento_id == s.id for a in lista)
    assert [a.codigo for a in cs.avisos_de_sapatas(None, ed, {})] == ["SAP-09"]
    s.pilares = ["P1", "P2"]
    r = sk.calcular_sapata(ed, fund.id, s, [ELU], 25.0, 18.0)
    assert r.erro and [a.codigo for a in cs.avisos_de_sapatas(None, ed, {s.id: r})] == ["SAP-10"]


def test_area_e_pressao_nos_avisos():
    """σadm = 150 kPa e Df = 1,50: CAR1 com N = 714,3 dá pressão (714,3 + 50 + (1,50 − 0,50)·(4 − 0,16)·18)/4 = 208,35 kPa > 150 (SAP-02);
    CAR2 com My = 700 tira a área comprimida do mínimo (SAP-01)."""
    ed, fund, s = _sapata()
    s.tensao_admissivel, s.profundidade = 150.0, 1.5
    car2 = sc.CombinacaoSapata("CAR2", "característica", {"P1": Esforcos(N=714.3, My=700.0)})
    r = sk.calcular_sapata(ed, fund.id, s, [CAR, car2], 25.0, 18.0)
    assert r.solo[0].verificacoes[1].valor == pytest.approx((714.3 + 50 + 1.0 * 3.84 * 18) / 4)
    codigos = {a.codigo for a in cs.avisos_de_sapatas(None, ed, {s.id: r})}
    assert {"SAP-01", "SAP-02"} <= codigos


def test_frente_inscrita_na_central():
    """A Central monta a frente das sapatas com `resultados[av.SAPATAS]`."""
    ed, fund, s = _sapata()
    r = sk.calcular_sapata(ed, fund.id, s, [CAR, ELU], 25.0, 18.0)
    central = av.montar_central(None, ed, {av.SAPATAS: {s.id: r}})
    assert any(a.codigo == "SAP-03" for a in central.por_origem.get(av.SAPATAS, []))


def test_sem_elu_e_sem_contato():
    """Só combinações características: SAP-11 (flexão e punção não verificadas). Característica sem contato (tração):
    só o SAP-01, sem o SAP-03 repetindo a mensagem."""
    ed, fund, s = _sapata()
    r = sk.calcular_sapata(ed, fund.id, s, [CAR], 25.0, 18.0)
    assert r.elu == () and "SAP-11" in {a.codigo for a in cs.avisos_de_sapatas(None, ed, {s.id: r})}
    tracao = sc.CombinacaoSapata("CAR3", "característica", {"P1": Esforcos(N=-500.0)})
    r = sk.calcular_sapata(ed, fund.id, s, [tracao], 25.0, 18.0)
    codigos = {a.codigo for a in cs.avisos_de_sapatas(None, ed, {s.id: r})}
    assert "SAP-01" in codigos and "SAP-03" not in codigos
