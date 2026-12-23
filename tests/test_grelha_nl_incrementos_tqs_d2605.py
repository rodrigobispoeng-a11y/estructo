"""VI.11d3c14 (D-2605, regra da D-2240: análise com o padrão do TQS): a grelha não linear por incrementos como a do TQS.

Oráculos:
- a rigidez de barras do TQS V26 (EST-OP-CARGAS-16B, Tipo 1, grelha não linear completa de 23/12/2026, 12 incrementos),
  tirada do binário FOR0005N.R02 pela rotação relativa das pontas em cada incremento (EI = ΔM·L/Δθ) e dividida pela do
  primeiro incremento; tolerância de 0,001 declarada antes (ruído da leitura);
- a mesma seção à mão, passo a passo, no próprio teste;
- a soma dos incrementos numa viga biapoiada, em que os momentos são os da estática: trabalhos virtuais barra a barra.
"""
from __future__ import annotations

import pytest

from estructo import criterios as cr
from estructo.analitico import els_grelha as eg
from estructo.modelo import Criterio, Edificio, Obra, Projeto
from estructo.vigas import flexao as fx
from estructo.vigas import processamento as vp

from test_fatia_laje import caso

FCT = 2.89647                       # MPa: fct,m do C30 (GRELHANL.DAT: FCTK 289,647 tf/m², 1 tf = 10 kN)
AE = 21000000.0 / 2683840.532       # EACO/ECON do GRELHANL.DAT


def test_viga_t_do_tqs():
    """Barra 5468 (V 15 × 50, mesa 104,2 × 12, As′ 16,10 cm² em cima, As 6,03 cm² embaixo, d′ = 4 cm), momento positivo.
    À mão: concreto A = 1820,4 cm², y = 13,82 cm do topo, Ic = 328 300 cm⁴; com 6,825·As a 46 cm e 6,825·As′ a 4 cm,
    A = 1971,5, y = 13,97 e I = 381 400 cm⁴ (I/Ic = 1,162, lido no TQS 1,1621);
    Mr = 1,2·0,2896·381 400/36,03 = 3680 kN·cm (36,8 kN·m)."""
    sec = fx.Secao(15.0, 50.0, 104.2, 12.0)
    i1, mr, i2 = eg.propriedades_tqs(sec, True, AE, 6.03186, 16.10066, 4.0, FCT)
    assert i1 == pytest.approx(381400.0, rel=1e-3)
    assert i1 / sec.inercia == pytest.approx(1.1621, abs=1e-3)
    assert mr == pytest.approx(3680.0, rel=1e-3)
    # razão da rigidez à do primeiro incremento em cada incremento do TQS (barra vizinha 5469, a mesma seção e aço), pelo
    # maior momento das pontas no fim do incremento anterior (tf·m do TQS, 1 tf = 10 kN nas propriedades dele)
    for m, tqs in ((3.506, 1.0), (4.007, 0.774), (4.486, 0.572), (4.925, 0.462), (5.330, 0.396)):
        assert eg.rigidez_tqs(i1, mr, i2, m * 1000.0) / i1 == pytest.approx(tqs, abs=1e-3)


def test_laje_do_tqs():
    """Barra 181 (faixa de 35 cm, h = 12 cm, As sup 1,224 e inf 0,8999 cm², d′ = 2,5 cm), momento negativo: Mr = 0,3789
    tf·m e as razões lidas no TQS."""
    sec = fx.Secao(35.0, 12.0, 35.0, 0.0)
    i1, mr, i2 = eg.propriedades_tqs(sec, False, AE, 1.224, 0.89989, 2.5, FCT)
    assert mr == pytest.approx(378.9, rel=1e-3)
    for m, tqs in ((0.361, 1.0), (0.4011, 0.8214), (0.4375, 0.6161)):
        assert eg.rigidez_tqs(i1, mr, i2, m * 1000.0) / i1 == pytest.approx(tqs, abs=1e-3)


def test_padrao_e_o_do_tqs():
    ed = Edificio("E")
    proj = Projeto(obra=Obra("X"), edificios=[ed])
    assert eg.como_o_tqs(proj, ed)
    assert eg.incrementos_do_criterio(proj, ed) == eg.IncrementosTQS(12, 5, 5, 0.04, 0.025)
    assert cr.valor_efetivo("grelha_nl_metodo", proj.criterios, ed.norma, edificio=ed.id).valor == eg.TQS


@pytest.fixture(scope="module")
def pav():
    proj, ed, ter, laje = caso(lx=4.0, ly=16.0, hv=3.0, h=0.10, carga=4.0, peso_vigas=False)
    proc = vp.resolver_grelha(proj, ed, ter.id)
    return proj, ed, proc, next(c for c in proc.combinacoes if c.nome == "QP1")


def _maximo(r) -> float:
    return max(-d[2] for d in r.deslocamentos.values())


def test_sem_fissura_incrementos_iguais_da_carga_toda(pav):
    """Carga a 20 %, sem fissura nem aço: linear. O α vale por incremento da carga TODA, 5 com 1,5, 5 com 1,3 e 2 sem
    (não pela parcela de cada caso): w∞/w = (5·2,5 + 5·2,3 + 2)/12 = 26/12, o que o TQS dá nos incrementos íntegros
    (1,2755 mm por incremento nos 5 primeiros e 1,1734 nos 5 seguintes, razão 2,3/2,5)."""
    proj, ed, proc, qp = pav
    leve = type(qp)(qp.nome, qp.finalidade, tuple((c, 0.2 * f) for c, f in qp.parcelas), qp.regra)
    est = eg.resolver_incrementos_tqs(proc.snapshot, leve, proj, ed, {})
    longo = vp.LongoPorParcelas(est, (1.5, 1.3, 0.0), "")
    w = _maximo(est[2].resultado)
    assert _maximo(est[0].resultado) == pytest.approx(5.0 / 12.0 * w, rel=1e-9)
    assert _maximo(est[1].resultado) == pytest.approx(10.0 / 12.0 * w, rel=1e-9)
    assert _maximo(eg.combinar_resultados([(c, r.resultado) for c, r in longo.coeficientes()])) == pytest.approx(
        26.0 / 12.0 * w, rel=1e-9)


def test_borda_da_laje_com_a_inercia_cheia(pav):
    """A barra «plastificada» da borda da maciça (I/40 na grelha elástica) entra na não linear com a seção cheia: no TQS a
    rigidez dela no 1.º incremento é a das outras (139,6 contra 136,2 tf·m²; na elástica, 3,4)."""
    proj, ed, proc, qp = pav
    conj = proc.snapshot.casos[0].conjunto_id
    borda = {b.id for b in proc.snapshot.barras if b.tipo == "grelha_laje" and dict(b.modificadores)[conj][1] == 1.0 / 40.0}
    assert len(borda) == 112
    leve = type(qp)(qp.nome, qp.finalidade, tuple((c, 0.05 * f) for c, f in qp.parcelas), qp.regra)
    final = eg.resolver_incrementos_tqs(proc.snapshot, leve, proj, ed, {})[-1]
    assert all(dict(b.modificadores)[conj][1] == pytest.approx(1.0) for b in final.snapshot.barras if b.id in borda)


def test_soma_dos_incrementos_a_mao(pav):
    """Com fissura (QP inteira, taxa mínima): os esforços acumulados do último incremento equilibram a carga toda, e em cada
    barra a curvatura é a soma de ΔM/EI com a EI dos momentos do incremento anterior. Refeito aqui à mão a partir só dos
    históricos: 3 incrementos, o 3.º com a rigidez de `rigidez_tqs` nos momentos do 2.º."""
    proj, ed, proc, qp = pav
    inc = eg.IncrementosTQS(3, 1, 1)
    s1, s2, s3 = eg.resolver_incrementos_tqs(proc.snapshot, qp, proj, ed, {}, inc)
    fissuradas = [b for b, f in s3.fatores.items() if f < 0.999]
    assert fissuradas
    total = sum(r[2] for r in s3.resultado.reacoes.values())
    um = sum(r[2] for r in s1.resultado.reacoes.values())
    assert total == pytest.approx(3.0 * um, rel=1e-6)
    bid = min(fissuradas, key=lambda b: s3.fatores[b])
    b = next(x for x in s3.snapshot.barras if x.id == bid)
    f = s2.resultado.esforcos[bid]
    my = max(-f[4], f[10], key=abs)
    sec, _esc = eg._secao_fx(next(s for s in s3.snapshot.secoes if s.id == b.secao_id))
    # à mão, laje retangular sem aço informado: Ic bruta, Mr = 1,5·fct·b·h²/6, III com As = 0,1 % a 2,5 cm da face
    bw, h = sec.bw, sec.h
    ic, mr = bw * h ** 3 / 12.0, 1.5 * FCT / 10.0 * bw * h * h / 6.0
    n, ast, d = AE, 0.001 * bw * h, h - 2.5
    x = (-n * ast + ((n * ast) ** 2 + 2.0 * bw * n * ast * d) ** 0.5) / bw
    i2 = bw * x ** 3 / 3.0 + n * ast * (d - x) ** 2
    ma = abs(my) * 100.0
    assert ma > mr
    esperado = ((mr / ma) ** 4 * ic + (1.0 - (mr / ma) ** 4) * i2) / ic
    assert s3.fatores[bid] == pytest.approx(esperado, rel=2e-3)


def test_criterio_volta_ao_incremental(pav):
    proj, ed, proc, qp = pav
    antes = proj.criterios
    try:
        proj.criterios = [Criterio("grelha_nl_metodo", eg.INCREMENTAL, "edifício", ed.id)]
        a = eg.resolver_pelo_criterio(proc.snapshot, qp, proj, ed, {})
        b = eg.resolver_incremental(proc.snapshot, qp, proj, ed, {}, etapas=1)
        assert a.fatores == b.fatores
    finally:
        proj.criterios = antes


def test_incrementos_invalidos(pav):
    proj, ed, proc, qp = pav
    with pytest.raises(ValueError, match="incrementos"):
        eg.resolver_incrementos_tqs(proc.snapshot, qp, proj, ed, {}, eg.IncrementosTQS(8, 5, 5))


def test_sem_incremento_livre_de_alfa(pav):
    """10 incrementos, 5 + 5: não sobra nenhum sem α e o último acumulado ainda é a combinação inteira. Sem fissura,
    w∞/w = (5·2,5 + 5·2,3)/10 = 2,4. A parcela com 0 incrementos sai None."""
    proj, ed, proc, qp = pav
    leve = type(qp)(qp.nome, qp.finalidade, tuple((c, 0.2 * f) for c, f in qp.parcelas), qp.regra)
    est = eg.resolver_incrementos_tqs(proc.snapshot, leve, proj, ed, {}, eg.IncrementosTQS(10, 5, 5))
    longo = vp.LongoPorParcelas(est, (1.5, 1.3, 0.0), "")
    assert _maximo(longo.resultado) == pytest.approx(2.4 * _maximo(est[-1].resultado), rel=1e-9)
    est = eg.resolver_incrementos_tqs(proc.snapshot, leve, proj, ed, {}, eg.IncrementosTQS(3, 0, 0))
    assert est[0] is None and est[1] is None and est[2].combinacao == leve


def test_borda_reduzida_fora_do_caso_conferido(pav):
    """Laje com capitel ou pavimento com RPU: sem caso conferido no TQS, a borda fica com o I/40 da grelha elástica."""
    proj, ed, proc, qp = pav
    conj = proc.snapshot.casos[0].conjunto_id
    borda = {b.id for b in proc.snapshot.barras if b.tipo == "grelha_laje" and dict(b.modificadores)[conj][1] == 1.0 / 40.0}
    leve = type(qp)(qp.nome, qp.finalidade, tuple((c, 0.05 * f) for c, f in qp.parcelas), qp.regra)
    lajes = [x for p in ed.pavimentos for x in p.lajes]
    andar = next(p for p in ed.pavimentos if p.lajes)

    def reduzidas():
        final = eg.resolver_incrementos_tqs(proc.snapshot, leve, proj, ed, {}, eg.IncrementosTQS(1, 0, 0))[-1]
        return sum(dict(b.modificadores)[conj][1] < 0.03 for b in final.snapshot.barras if b.id in borda)
    assert reduzidas() == 0
    try:
        lajes[0].capiteis_macica = [[(1.0, 1.0), (2.0, 1.0), (2.0, 2.0), (1.0, 2.0)]]
        assert reduzidas() == len(borda)
        lajes[0].capiteis_macica = []
        andar.rpus.append(object())
        assert reduzidas() == len(borda)
    finally:
        lajes[0].capiteis_macica = []
        andar.rpus.clear()


def test_aviso_sem_armadura_na_face_tracionada(pav):
    proj, ed, proc, qp = pav
    nula = {b.id: eg.ArmaduraBarra(0.0, 0.0, 0.025, 0.025) for b in proc.snapshot.barras if b.tipo == "grelha_laje"}
    final = eg.resolver_incrementos_tqs(proc.snapshot, qp, proj, ed, nula, eg.IncrementosTQS(3, 1, 1))[-1]
    assert any(a.startswith("S4C-SEM-ARMADURA-TRACIONADA") for a in final.avisos)


def test_alvenaria_desconta_o_peso_proprio_so_dele():
    """A flecha das alvenarias desconta a do peso próprio quando ele age sozinho. À mão (faixa biapoiada de 4 m, h = 10 cm,
    C30, Ecs = 26 838 MPa, sem fissura: M = 5 kN·m/m < Mr = 1,5·2896·0,1²/6 = 7,2): 5·(2,5·1,0197)·4⁴/(384·2236,5) =
    3,80 mm, mais a flecha das vigas de apoio (tolerância de 10 %). Com a rigidez do fim da quase permanente daria 9,58 mm,
    contra a segurança."""
    from estructo.analitico import flechas_grelha as fg
    proj, ed, ter, _laje = caso(lx=4.0, ly=16.0, hv=3.0, h=0.10, carga=4.0, peso_vigas=False)
    f = fg.calcular(proj, ed, ter.id)
    visual, alv = f.verificacoes["visual"].w, f.verificacoes["alvenaria"].w
    no = max(visual, key=visual.get)
    assert 3.80 <= (visual[no] - alv[no]) * 1000.0 <= 3.80 * 1.10
