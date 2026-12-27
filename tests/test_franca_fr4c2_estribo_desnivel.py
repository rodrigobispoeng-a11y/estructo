"""FR.4c2 (procedimento França 9504, D-1167): na viga de desnível entre duas lajes, o negativo da laje passa de um topo
ao outro pela alma; a armadura dessa flexão («As(bw)») vai num ramo do estribo, somada à da cortante sem a mínima e à
da torção: As,ramo = As(bw) + Asw,ramo + AsT, nunca abaixo da cortante com a mínima.

Oráculo à mão (`acao_local.calcular_desnivel`): m_d = 5 kN·m/m, faixa de 100 cm × bw = 20 cm, c = 2,5 cm, φt = 5 mm,
C25, CA-50 (NBR 6118:2023, 17.2.2: λ = 0,8, αc = 0,85 para fck ≤ 50 MPa; γc = 1,4, γs = 1,15).
- d = 20 − 2,5 − 0,25 = 17,25 cm; Md = 500 kN·cm; fcd = 2,5/1,4 = 1,7857 kN/cm²; fyd = 50/1,15 = 43,478 kN/cm²;
- equilíbrio: 0,68·ξ − 0,272·ξ² = Md/(b·d²·fcd) = 500/(100 · 297,5625 · 1,7857) = 0,0094098
  → ξ = (0,68 − √(0,68² − 4 · 0,272 · 0,0094098))/(2 · 0,272) = 0,013915;
- z = d·(1 − 0,4·ξ) = 17,25 · 0,994434 = 17,154 cm; As = Md/(z·fyd) = 500/(17,154 · 43,478) = 0,6704 cm²/m.
"""
import copy
import math
from dataclasses import replace

import pytest

from estructo.vigas import acao_local as al


def test_area_do_negativo_na_alma_a_mao():
    d = 20 - 2.5 - 0.25
    fcd, fyd = 2.5 / 1.4, 50 / 1.15
    kmd = 500 / (100 * d ** 2 * fcd)
    xi = (0.68 - math.sqrt(0.68 ** 2 - 4 * 0.272 * kmd)) / (2 * 0.272)
    as_mao = 500 / (d * (1 - 0.4 * xi) * fyd)
    assert as_mao == pytest.approx(0.6704, abs=1e-3)
    r = al.calcular_desnivel(5.0, 0.20, 0.025, 5.0, 25.0, com_minima=False)
    assert r.d == pytest.approx(0.1725)
    assert r.as_calc == pytest.approx(as_mao, rel=5e-3)
    assert r.area == r.as_calc and r.area < r.as_min           # só a calculada (critério desligado)
    assert r.por_cm == pytest.approx(r.area / 100)
    assert "D-1167" in al.texto(r) and "só a calculada" in al.texto(r)


def test_com_a_minima_a_mao():
    """Critério ligado (hipótese conservadora original da D-1167; padrão desligado desde a D-1733): a mínima da 17.3.5.2.1 na faixa 100 × 20 (seção retangular, C25,
    CA-50: ρmin = 0,150 %): 0,0015 · 100 · 20 = 3,00 cm²/m."""
    r = al.calcular_desnivel(5.0, 0.20, 0.025, 5.0, 25.0, com_minima=True)
    assert r.as_min == pytest.approx(3.00, abs=0.01)
    assert r.area == r.as_min and "com a mínima" in al.texto(r)


def test_alma_estreita_demais_avisa():
    r = al.calcular_desnivel(60.0, 0.12, 0.025, 5.0, 25.0)
    assert any("aumentar bw" in a for a in r.avisos)


# --- no processamento das vigas (edifício-exemplo, Térreo: L1 com L2 na V2 e com L3 na V5) ------------------------
@pytest.fixture(scope="module")
def _exemplo():
    from estructo.modelo import arquivo
    return arquivo.abrir("exemplos/Edificio-exemplo-completo" + arquivo.EXTENSAO)


def _processar(p, rebaixo, criterios=()):
    from estructo.modelo import Criterio
    from estructo.vigas import processamento as vp
    p = copy.deepcopy(p)
    e = p.edificios[0]
    ter = next(x for x in e.pavimentos if x.nome == "Térreo")
    next(x for x in ter.lajes if x.nome == "L1").rebaixo = rebaixo
    for chave, valor in () if criterios is None else (("vigas_desnivel_laje_estribo", True), *criterios):          # ligado: o padrão é desligado (D-3376)
        p.criterios.append(Criterio(chave, valor, "edifício", e.id))
    proc = vp.processar_pavimento(p, e, ter.id, servico=False)
    return p, e, ter, proc, {v.nome: v for v in proc.vigas.values()}


@pytest.fixture(scope="module")
def _rebaixada(_exemplo):
    return _processar(_exemplo, 0.10)


def test_l1_rebaixada_estribo_de_v2_e_v5(_rebaixada):
    _p, _e, _t, _proc, vigas = _rebaixada
    com = {nome: [t.vao for t in v.dimensionamento.cortante if t.desnivel is not None]
           for nome, v in vigas.items() if v.ok}
    assert com["V2"] == [1] and com["V5"] == [1]               # só o vão junto da L1
    assert all(not vaos for nome, vaos in com.items() if nome not in ("V2", "V5"))
    for nome in ("V2", "V5"):
        v = vigas[nome]
        t = next(t for t in v.dimensionamento.cortante if t.desnivel is not None)
        e = t.estribos
        a90 = t.torcao.a90 if t.torcao else 0.0
        # As,ramo = As(bw) + Asw,ramo (sem a mínima) + AsT, nunca abaixo da cortante com a mínima mais a torção
        assert e.por_ramo == pytest.approx(max(t.cortante.asw / e.ramos + a90,
                                               t.cortante.asw_calc / e.ramos + a90 + t.desnivel.por_cm))
        assert any("D-1167" in a for a in v.avisos)
        estribos = [x for x in v.armacao.estribos if x.vao == t.vao]
        assert estribos and all(x.fechado for x in estribos)


def test_momento_igual_ao_das_lajes(_rebaixada):
    """O m_d da viga é o negativo das lajes junto dela pela mesma regra de `lajes.esforcos` (D-440)."""
    from estructo.lajes import processamento as lpr
    p, e, ter, proc, vigas = _rebaixada
    lajes = {lp.nome: lp for lp in lpr.processar_pavimento(p, e, ter.id, proc=proc).lajes.values()}
    v2 = max(m for _s, m in vigas["V2"].entrada.desnivel_laje)
    v5 = max(m for _s, m in vigas["V5"].entrada.desnivel_laje)
    assert v2 == pytest.approx(max(lajes["L1"].momentos.negativo["y1"], lajes["L2"].momentos.negativo["y0"]))
    assert v5 == pytest.approx(max(lajes["L1"].momentos.negativo["x1"], lajes["L3"].momentos.negativo["x0"]))


@pytest.mark.parametrize("rebaixo, criterios", [(0.0, ()),
                                                (0.10, None),
                                                (0.10, (("vigas_desnivel_laje_minimo", 0.15),))])
def test_sem_desnivel_ou_desligado(_exemplo, rebaixo, criterios):
    *_r, vigas = _processar(_exemplo, rebaixo, criterios)                 # None: sem ligar o critério, o padrão
    assert all(not v.entrada.desnivel_laje for v in vigas.values() if v.entrada is not None)
    assert all(t.desnivel is None for v in vigas.values() if v.ok for t in v.dimensionamento.cortante)


def test_negativo_grande_aperta_os_estribos(_rebaixada):
    """Com um m_d maior que o da grelha, a área do ramo passa a mandar e o espaçamento sai dela (18.3.3.2)."""
    from estructo.vigas import dimensionamento as dm
    v = _rebaixada[4]["V2"]
    ent = replace(v.entrada, desnivel_laje=((1.0, 25.0),))
    res = dm.dimensionar_viga(ent, v.esforco, v.dimensionamento.parametros)
    t = res.cortante[0]
    e = t.estribos
    assert t.desnivel.md == 25.0
    a90 = t.torcao.a90 if t.torcao else 0.0
    por_ramo = t.cortante.asw_calc / e.ramos + a90 + t.desnivel.por_cm
    assert por_ramo > t.cortante.asw / e.ramos + a90                      # o desnível manda
    assert e.por_ramo == pytest.approx(por_ramo)
    s_mao = math.floor(min(e.area_ramo / por_ramo, e.ramos * e.area_ramo / e.total_min, e.s_max) * 2 + 1e-9) / 2
    assert e.s == pytest.approx(s_mao)
    base = v.dimensionamento.cortante[0].estribos
    assert e.por_ramo > base.por_ramo and e.area_ramo / e.s > base.area_ramo / base.s     # mais aço no ramo


def test_memoria_da_viga(_rebaixada):
    from estructo.vigas import memoria_viga as mv
    v = _rebaixada[4]["V2"]
    t = next(t for t in v.dimensionamento.cortante if t.desnivel is not None)
    texto = repr(mv._cortante(t, "Vão 1"))
    # padrão D-1733: só a calculada (a «HIPÓTESE CONSERVADORA» da mínima aparece com o critério ligado)
    assert "As(bw)" in texto and "França 9504" in texto and "só a calculada" in texto


def test_vao_curto_sem_estacao_e_projecao():
    from types import SimpleNamespace

    from estructo.vigas import desnivel_laje as dl
    from estructo.vigas import dimensionamento as dm
    ent = SimpleNamespace(desnivel_laje=((1.00, 4.0), (1.35, 6.0), (3.00, 9.0)))
    assert dm.md_desnivel_no_vao(ent, 0.9, 2.0) == 6.0                 # as de dentro
    assert dm.md_desnivel_no_vao(ent, 2.1, 2.6) == 9.0                 # nenhuma dentro: até 0,50 m das faces
    assert dm.md_desnivel_no_vao(ent, 5.0, 6.0) == 0.0
    assert dm.md_desnivel_no_vao(ent, 1.5, 2.9) == 0.0                 # vão longo sem estação: sem desnível
    # eixo em L: (0,0)→(4,0)→(4,3); ponto (2, 0,3) à esquerda do 1º trecho, (4,3; 1) à direita do 2º
    eixo = [(0.0, 0.0), (4.0, 0.0), (4.0, 3.0)]
    s, d, ang = dl._projecao(eixo, (2.0, 0.3))
    assert (s, d, ang) == pytest.approx((2.0, 0.3, 0.0))
    s, d, ang = dl._projecao(eixo, (4.3, 1.0))
    assert (s, d, ang) == pytest.approx((5.0, -0.3, math.pi / 2))


def test_acao_local_e_desnivel_no_mesmo_ramo(_rebaixada):
    """V2 com gancho de fachada (FR.3a) e o desnível: as duas áreas no mesmo ramo (a favor da segurança)."""
    from estructo.vigas import dimensionamento as dm
    v = _rebaixada[4]["V2"]
    ent = replace(v.entrada, acao_local=("Gancho de fachada", 0.0))
    t = dm.dimensionar_viga(ent, v.esforco, v.dimensionamento.parametros).cortante[0]
    e = t.estribos
    a90 = t.torcao.a90 if t.torcao else 0.0
    assert t.acao_local is not None and t.desnivel is not None
    assert e.por_ramo == pytest.approx(max(t.cortante.asw / e.ramos + a90, t.cortante.asw_calc / e.ramos + a90
                                           + t.acao_local.por_cm + t.desnivel.por_cm))


def test_minima_desligada_pelo_criterio(_exemplo):
    *_r, vigas = _processar(_exemplo, 0.10, (("vigas_desnivel_laje_minima", False),))
    t = next(t for t in vigas["V2"].dimensionamento.cortante if t.desnivel is not None)
    assert t.desnivel.sem_minima and t.desnivel.area == t.desnivel.as_calc
    from estructo.vigas import memoria_viga as mv
    assert "só a calculada" in repr(mv._cortante(t, "Vão 1"))


def test_padrao_so_a_calculada_d1733(_rebaixada):
    """D-1733 (Eng. Rodrigo, 10/12/2026, calibração CAL.1): sem o critério no projeto, o ramo leva só a As calculada."""
    from estructo import criterios as cr
    assert cr.valor_efetivo("vigas_desnivel_laje_minima", (), "NBR 6118:2023").valor is False
    t = next(t for t in _rebaixada[4]["V2"].dimensionamento.cortante if t.desnivel is not None)
    assert t.desnivel.sem_minima and t.desnivel.area == t.desnivel.as_calc


def test_minima_ligada_pelo_criterio(_exemplo):
    *_r, vigas = _processar(_exemplo, 0.10, (("vigas_desnivel_laje_minima", True),))
    t = next(t for t in vigas["V2"].dimensionamento.cortante if t.desnivel is not None)
    assert not t.desnivel.sem_minima and t.desnivel.area >= t.desnivel.as_min - 1e-9
