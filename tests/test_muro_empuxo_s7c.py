"""S.7c: o aterro no muro integrado (empuxo, peso sobre o talão, sobrecarga). Oráculos por cálculo manual (Das,
*Principles of Foundation Engineering*, 7.ª ed., cap. 7), muro prismático de L = 4 m, H = 3,0, h = 0,4 (Hf = 2,6 m),
B = 2,0, a = 0,3, t = 0,2 (talão de 2,0 − 0,5 = 1,5 m), γ = 18, γsat = 20, γw = 10 kN/m³, φ' = 30°, q = 10 kPa:

- Rankine: Ka = tg²(30°) = 1/3. Empuxo E = Ka·γ·Hf²/2·L = (1/3)·18·2,6²/2·4 = 81,12 kN; momento no topo da base
  Ka·γ·Hf³/6·L = (1/3)·18·2,6³/6·4 = 70,304 kN·m (base engastada: a reação do engaste);
- sobrecarga: Ka·q·Hf·L = (1/3)·10·2,6·4 = 34,667 kN na face e q·1,5·L = 60 kN no talão;
- peso do aterro no talão: γ·Hf·1,5·L = 18·2,6·1,5·4 = 280,8 kN;
- NA a 1,4 m do fundo (1,0 m acima do topo da base): σ'v no NA = 18·1,6 = 28,8; E = Ka·[28,8·1,6/2 + 28,8·1,0 +
  (20 − 10)·1,0²/2]·4 + 10·1,0²/2·4 = (1/3)·(23,04 + 28,8 + 5)·4 + 20 = 75,787 + 20 = 95,787 kN; peso no talão
  (18·1,6 + 20·1,0)·1,5·4 = 292,8 kN;
- aterro só até 2,0 m acima da base (etapa): E = (1/3)·18·2,0²/2·4 = 48 kN;
- topo travado pela laje: K0 = 1 − sen 30° = 0,5 (Jaky), E = 0,5·18·2,6²/2·4 = 121,68 kN; critério 0: volta Ka;
- Coulomb com δ = 20°, face vertical (θ = 0): Ka = cos²30°/{cos20°·[1 + √(sen50°·sen30°/cos20°)]²}
  = 0,75/{0,93969·[1 + √(0,76604·0,5/0,93969)]²} = 0,75/(0,93969·1,63843²) = 0,29731; horizontal
  0,29731·cos20° = 0,27938 < 1/3: governa o Rankine (como no MuroCalc, o de maior momento).
"""
from __future__ import annotations

import math

import pytest

from estructo.analitico import cargas, combinacoes, empuxo_muro as em, portico
from estructo.analitico.solver import snapshot as ss
from estructo.modelo import Criterio, Edificio, Pavimento, Projeto
from estructo.modelo import elementos as el
from estructo.modelo import muros as mu
from estructo.modelo.empuxo import Empuxo

L, H, H_BASE, HF, TALAO = 4.0, 3.0, 0.4, 2.6, 1.5
KA = 1.0 / 3.0


def _projeto(engastada=False, laje=False, repouso=None, metodo="Rankine", nivel_agua=None, etapas=(), coesao=0.0):
    ed = Edificio("M", "Residencial", pavimentos=[Pavimento("Subsolo", 0.0, 3.0, "Subsolo")])
    ed.empuxo = Empuxo(metodo=metodo, gama=18.0, gama_sat=20.0, phi=math.radians(30.0), coesao=coesao,
                       delta=math.radians(20.0), sobrecarga=10.0, nivel_agua=nivel_agua)
    pav = ed.pavimentos[0]
    m = mu.Muro(nome="M1", pontos=[(0.0, 0.0), (L, 0.0)], altura=H, altura_base=H_BASE, largura_base=2.0, ponta=0.3,
                espessura_topo=0.2, espessura_base=0.2, integrado=True, drenagem_eficaz=True, tensao_admissivel=200.0,
                lado_aterro="Direito", etapas=list(etapas))
    pav.muros.append(m)
    if laje:
        pav.lajes.append(el.Laje("L1", contorno=[(0.0, 0.0), (L, 0.0), (L, 4.0), (0.0, 4.0)], espessura=0.12))
    proj = Projeto(edificios=[ed])
    if engastada:
        proj.criterios.append(Criterio("muros_base_engastada", 1.0, "edifício", ed.id))
    if repouso is not None:
        proj.criterios.append(Criterio("muros_empuxo_repouso_travado", repouso, "edifício", ed.id))
    return proj, ed, m


def _carregado(proj, ed):
    return cargas.carregar_portico(proj, ed, portico.gerar(proj, ed))


def _cota_fundo(ed):
    return ed.instancias()[0].cota - H


def _area(snap, c):
    x = [snap.no(n) for n in c.nos]
    d1 = [x[2].x - x[0].x, x[2].y - x[0].y, x[2].z - x[0].z]
    d2 = [x[3].x - x[1].x, x[3].y - x[1].y, x[3].z - x[1].z]
    cr = (d1[1] * d2[2] - d1[2] * d2[1], d1[2] * d2[0] - d1[0] * d2[2], d1[0] * d2[1] - d1[1] * d2[0])
    return math.sqrt(sum(v * v for v in cr)) / 2.0


def _resultantes(snap, caso):
    """(força normal ao fuste pela pressão, força vertical para baixo pela q): média dos 4 nós × área, exata para a
    pressão bilinear em retângulo."""
    cascas = {c.id: c for c in snap.cascas}
    lateral = vertical = 0.0
    for g in snap.cargas_de_superficie:
        if g.caso == caso:
            a = _area(snap, cascas[g.casca_id])
            lateral += sum(g.pressao) / 4.0 * a
            vertical += -g.q[2] * a
    return lateral, vertical


def test_coeficientes():
    assert em.ka_rankine(math.radians(30.0)) == pytest.approx(KA, rel=1e-12)
    assert em.ka_coulomb(math.radians(30.0), math.radians(20.0), 0.0) == pytest.approx(0.29731, abs=5e-6)
    assert em.k0_jaky(math.radians(30.0)) == pytest.approx(0.5, rel=1e-12)


def test_rankine_resultante_e_momento_no_engaste():
    proj, ed, m = _projeto(engastada=True)
    s = _carregado(proj, ed)
    assert {c.id for c in s.casos} >= {em.EMPUXO, em.SOBRECARGA}
    assert _resultantes(s, em.EMPUXO)[0] == pytest.approx(KA * 18.0 * HF ** 2 / 2 * L, rel=1e-9)
    assert _resultantes(s, em.SOBRECARGA)[0] == pytest.approx(KA * 10.0 * HF * L, rel=1e-9)
    r = ss.resolver_snapshot(s, em.EMPUXO)
    base = [v.no for v in s.vinculos if v.origem[0].elemento_id == m.id]
    fy = sum(r.reacoes[n][1] for n in base)
    mx = sum(r.reacoes[n][3] for n in base)
    # aterro à direita da linha (−Y): o fuste é empurrado para +Y e o engaste reage em −Y
    assert -fy == pytest.approx(KA * 18.0 * HF ** 2 / 2 * L, rel=1e-6)
    assert abs(mx) == pytest.approx(KA * 18.0 * HF ** 3 / 6 * L, rel=1e-6)


def test_peso_e_sobrecarga_no_talao():
    proj, ed, _m = _projeto()
    s = _carregado(proj, ed)
    assert _resultantes(s, em.PESO_ATERRO) == pytest.approx((0.0, 18.0 * HF * TALAO * L), rel=1e-9)
    assert _resultantes(s, em.SOBRECARGA)[1] == pytest.approx(10.0 * TALAO * L, rel=1e-9)
    assert _resultantes(s, em.EMPUXO)[0] == pytest.approx(KA * 18.0 * HF ** 2 / 2 * L, rel=1e-9)
    # o balanço vertical do caso confere com o oráculo (o empuxo não tem componente vertical)
    assert cargas.balanco(s)[em.PESO_ATERRO][0] == pytest.approx(18.0 * HF * TALAO * L, rel=1e-9)
    assert cargas.balanco(s)[em.EMPUXO][0] == pytest.approx(0.0, abs=1e-9)
    # o solver fecha o equilíbrio vertical com as molas da base
    r = ss.resolver_snapshot(s, em.PESO_ATERRO)
    assert r is not None


def test_nivel_dagua():
    _proj, ed0, _ = _projeto()
    proj, ed, _m = _projeto(nivel_agua=_cota_fundo(ed0) + 1.4)
    s = _carregado(proj, ed)
    e = KA * (18.0 * 1.6 ** 2 / 2 + 28.8 * 1.0 + 10.0 * 1.0 ** 2 / 2) * L + 10.0 * 1.0 ** 2 / 2 * L
    assert _resultantes(s, em.EMPUXO)[0] == pytest.approx(e, rel=1e-9)
    assert _resultantes(s, em.PESO_ATERRO)[1] == pytest.approx((18.0 * 1.6 + 20.0 * 1.0) * TALAO * L, rel=1e-9)
    assert "S7-MURO-SUBPRESSAO" in {d.codigo for d in s.diagnosticos}
    # NA acima do aterro: saturado até a superfície (regra do MuroCalc, `_na_fuste`)
    proj, ed, _m = _projeto(nivel_agua=_cota_fundo(ed0) + 10.0)
    e = KA * (20.0 - 10.0) * HF ** 2 / 2 * L + 10.0 * HF ** 2 / 2 * L
    assert _resultantes(_carregado(proj, ed), em.EMPUXO)[0] == pytest.approx(e, rel=1e-9)


def test_altura_do_aterro_da_etapa():
    proj, ed, _m = _projeto(etapas=[mu.EtapaMuro("Obra pronta", altura_aterro=2.0)])
    s = _carregado(proj, ed)
    assert _resultantes(s, em.EMPUXO)[0] == pytest.approx(KA * 18.0 * 2.0 ** 2 / 2 * L, rel=1e-9)
    assert _resultantes(s, em.SOBRECARGA)[0] == pytest.approx(KA * 10.0 * 2.0 * L, rel=1e-9)
    assert _resultantes(s, em.PESO_ATERRO)[1] == pytest.approx(18.0 * 2.0 * TALAO * L, rel=1e-9)


def test_topo_travado_em_repouso():
    proj, ed, _m = _projeto(laje=True)
    s = _carregado(proj, ed)
    assert s.diafragmas
    assert _resultantes(s, em.EMPUXO)[0] == pytest.approx(0.5 * 18.0 * HF ** 2 / 2 * L, rel=1e-9)
    assert _resultantes(s, em.SOBRECARGA)[0] == pytest.approx(0.5 * 10.0 * HF * L, rel=1e-9)
    proj, ed, _m = _projeto(laje=True, repouso=0.0)
    assert _resultantes(_carregado(proj, ed), em.EMPUXO)[0] == pytest.approx(KA * 18.0 * HF ** 2 / 2 * L, rel=1e-9)
    # a etapa final marcada sem travamento: ativo
    proj, ed, _m = _projeto(laje=True, etapas=[mu.EtapaMuro("Obra", travado_pela_laje=False)])
    assert _resultantes(_carregado(proj, ed), em.EMPUXO)[0] == pytest.approx(KA * 18.0 * HF ** 2 / 2 * L, rel=1e-9)


def test_coulomb_na_face_vertical_governa_rankine():
    proj, ed, _m = _projeto(metodo="Coulomb", coesao=5.0)
    s = _carregado(proj, ed)
    assert _resultantes(s, em.EMPUXO)[0] == pytest.approx(KA * 18.0 * HF ** 2 / 2 * L, rel=1e-9)
    assert "S7-MURO-COESAO" in {d.codigo for d in s.diagnosticos}
    m = mu.Muro(altura=H, altura_base=H_BASE, espessura_base=0.2, espessura_topo=0.2)
    k, origem = em.coeficiente(m, ed.empuxo, False, True)
    assert (k, origem) == (pytest.approx(KA), "Rankine")
    # δ = 0 e θ = 0: Coulomb = Rankine (Das); com δ = 0 e face inclinada (θ > 0) o Coulomb passa e governa
    ed.empuxo.delta = 0.0
    m.espessura_base = 0.6
    # θ = atan(0,4/2,6) = 8,746°; à mão: cos²(21,254°) = 0,86861; cos³θ = 0,96553; [1 + 0,5/0,98837]² = 2,26768;
    # Ka = 0,86861/(0,96553·2,26768) = 0,39671; horizontal 0,39671·cos θ = 0,39210
    k, origem = em.coeficiente(m, ed.empuxo, False, True)
    assert origem == "Coulomb" and k == pytest.approx(0.39210, abs=5e-5)


def test_combinacoes_conhecem_os_casos():
    proj, ed, _m = _projeto()
    s = _carregado(proj, ed)
    nomes = [c.id for c in s.casos]
    assert all(combinacoes.TIPO_DO_CASO[c] for c in nomes)
    assert combinacoes.TIPO_DO_CASO[em.SOBRECARGA] != combinacoes.TIPO_DO_CASO[em.EMPUXO]


def test_casos_de_borda():
    # L-EXT (sem talão, a + t = B): só a face
    proj, ed, m = _projeto()
    m.largura_base, m.tipologia = 0.5, "L-EXT"          # S.7h: o motor exige a tipologia coerente com a seção
    s = _carregado(proj, ed)
    assert em.PESO_ATERRO not in {c.id for c in s.casos}
    assert _resultantes(s, em.EMPUXO)[0] == pytest.approx(KA * 18.0 * HF ** 2 / 2 * L, rel=1e-9)
    # aterro de altura zero: nenhum caso do aterro
    proj, ed, _m = _projeto(etapas=[mu.EtapaMuro("Sem aterro", altura_aterro=0.0)])
    assert not {c.id for c in _carregado(proj, ed).casos} & set(em.CASOS)
    # NA abaixo do fundo: sem água nem aviso; NA dentro da base: sem água no fuste, com aviso de subpressão
    _p, ed0, _ = _projeto()
    for dz, aviso in ((-0.5, False), (0.2, True)):
        proj, ed, _m = _projeto(nivel_agua=_cota_fundo(ed0) + dz)
        s = _carregado(proj, ed)
        assert _resultantes(s, em.EMPUXO)[0] == pytest.approx(KA * 18.0 * HF ** 2 / 2 * L, rel=1e-9)
        assert ("S7-MURO-SUBPRESSAO" in {d.codigo for d in s.diagnosticos}) is aviso
    # aterro à esquerda: a reação do engaste troca de sinal
    proj, ed, m = _projeto(engastada=True)
    m.lado_aterro = "Esquerdo"
    s = _carregado(proj, ed)
    r = ss.resolver_snapshot(s, em.EMPUXO)
    fy = sum(r.reacoes[v.no][1] for v in s.vinculos if v.origem[0].elemento_id == m.id)
    assert fy == pytest.approx(KA * 18.0 * HF ** 2 / 2 * L, rel=1e-6)


def test_muros_em_dois_pavimentos():
    proj, ed, _m = _projeto()
    ed.pavimentos.append(Pavimento("Térreo", 3.0, 3.0, "Térreo"))
    ed.pavimentos[1].muros.append(mu.Muro(nome="M2", pontos=[(0.0, 0.0), (L, 0.0)], altura=H, altura_base=H_BASE,
                                          largura_base=2.0, ponta=0.3, espessura_topo=0.2, espessura_base=0.2,
                                          integrado=True, drenagem_eficaz=True, tensao_admissivel=200.0, lado_aterro="Direito"))
    s = _carregado(proj, ed)
    assert _resultantes(s, em.EMPUXO)[0] == pytest.approx(2 * KA * 18.0 * HF ** 2 / 2 * L, rel=1e-9)
