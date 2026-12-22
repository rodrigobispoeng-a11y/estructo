"""C5 (11/12/2026, D-1841 e D-1842): ℓe por direção da seção e lance com λ > 90 pelo método geral com fluência, como o TQS
Pilar (OBRA-3 R02: P9 e P13 com λ = 138,9 nos três lances; P20 com a viga 88 cm acima do Superior).

Oráculo, à mão (NBR 6118:2023, 15.6, 15.8.2 e 15.8.4; Tabela 8.1):
- 15.6: ℓ é a distância entre os eixos dos elementos que vinculam o pilar. O TQS grava a viga de travamento por direção
  (PILAR\\INICIA.LST, HVx/HVy e DFSx/DFSy) e o ℓe = FLAMB·PD sai entre os eixos delas; sem viga na direção (HV = 0) o
  nível não trava; a laje encostada trava, com o eixo no meio da espessura (HV = 16 na Cobertura do P9).
- Caso P9 (montado à mão com as cotas da OBRA-3): fundação 0,00; Térreo 1,00; Superior 4,45; Cobertura 7,70. Pilar
  19 × 40 com o lado de 19 em x; vigas só em y (h = 0,50) no Térreo, no Superior e na Cobertura; laje de 16 cm na
  Cobertura. Direção x: Térreo e Superior não travam; embaixo a fundação (0,00), em cima a laje (7,70 − 0,08 = 7,62):
  ℓx = 7,62 m em todos os lances. λ = 7,62·√12/0,19 = 138,93 (TQS 138,9). Direção y: vigas em y em todos os níveis,
  ℓy do lance do Superior = (4,45 − 0,25) − (1,00 − 0,25) = 3,45 m.
- Caso P20: no Superior a viga e a laje estão 0,88 m acima (dfs = rebaixo = −0,88). Lance do Superior: ℓ = (4,45 + 0,88
  − 0,25) − (1,00 − 0,25) = 4,33 m (TQS 1,255 × 3,45 = 4,33). Lance da Cobertura: entre eixos (7,70 − 0,08) − (5,33 −
  0,25) = 2,54 m < 3,25 m do lance: fica 3,25 m (HIPÓTESE CONSERVADORA da D-1841, o ℓ por direção nunca reduz o ℓe).
- Planta sem nenhuma viga nem laje (ainda não lançada): trava no próprio nível, ℓ de piso a piso como antes.
- 15.8.4 (fluência, λ > 90): φef = φ·Msg/Md (conta feita no teste, passo a passo).
"""
from __future__ import annotations

import math

import pytest

from estructo.modelo import Edificio, Pavimento
from estructo.modelo import elementos as el
from estructo.modelo import travamento_pilar as tp


def _edificio(dfs_superior=0.0, laje_cobertura=True):
    fund = Pavimento("Fundação", 0.0, 0.0)
    ter = Pavimento("Térreo", 1.00, 1.00)
    sup = Pavimento("Superior", 4.45, 3.45)
    cob = Pavimento("Cobertura", 7.70, 3.25)
    e = Edificio(pavimentos=[fund, ter, sup, cob])
    for pv in (ter, sup, cob):        # vigas só na direção y, passando pelo pilar
        pv.vigas.append(el.Viga("V" + pv.nome[:3], b=0.19, h=0.50, pontos=[(0.0, -3.0), (0.0, 3.0)],
                                dfs=dfs_superior if pv is sup else 0.0))
    if dfs_superior:                  # P20: vigas em x também (no Superior, na mesma cota elevada)
        ter.vigas.append(el.Viga("V12", b=0.14, h=0.50, pontos=[(-3.0, 0.0), (3.0, 0.0)]))
        sup.vigas.append(el.Viga("VX", b=0.14, h=0.50, pontos=[(-3.0, 0.0), (3.0, 0.0)], dfs=dfs_superior))
    if laje_cobertura:
        cob.lajes.append(el.Laje("L306", contorno=[(0.095, -2.0), (4.0, -2.0), (4.0, 2.0), (0.095, 2.0)],
                                 espessura=0.16))
    p = el.Pilar("P9", x=0.0, y=0.0, nasce_pavimento_id=fund.id, morre_pavimento_id=cob.id)
    el.sincronizar_lances(e, p)
    for lc in p.lances:
        lc.b, lc.h = 0.19, 0.40
    e.pilares.append(p)
    return e, p, (fund, ter, sup, cob)


def test_p9_sem_viga_na_direcao_atravessa_os_pisos():
    e, p, (_f, ter, sup, cob) = _edificio()
    for lance in (ter.id, sup.id, cob.id):
        lx, _ly = tp.comprimentos_por_direcao(e, p, lance, 0.0)
        assert lx == pytest.approx(7.62, abs=1e-9)
    assert tp.comprimentos_por_direcao(e, p, sup.id, 0.0)[1] == pytest.approx(3.45, abs=1e-9)
    assert 7.62 * math.sqrt(12.0) / 0.19 == pytest.approx(138.93, abs=0.01)      # TQS: 138,9


def test_seção_girada_troca_as_direções():
    e, p, (_f, _t, sup, _c) = _edificio()
    lx, ly = tp.comprimentos_por_direcao(e, p, sup.id, math.pi / 2.0)
    assert (lx, ly) == (pytest.approx(3.45), pytest.approx(7.62))


def test_sem_laje_na_cobertura_vai_ate_o_topo_do_pilar():
    e, p, (_f, _t, sup, _c) = _edificio(laje_cobertura=False)
    # sem nada em x na Cobertura, o topo do pilar conta como travado (como antes): 7,70 − 0,00
    assert tp.comprimentos_por_direcao(e, p, sup.id, 0.0)[0] == pytest.approx(7.70)


def test_p20_viga_elevada_no_superior():
    e, p, (_f, _ter, sup, cob) = _edificio(dfs_superior=-0.88)
    lx, ly = tp.comprimentos_por_direcao(e, p, sup.id, 0.0)
    assert lx == pytest.approx(4.33, abs=1e-9) and ly == pytest.approx(4.33, abs=1e-9)
    # lance de cima: 2,54 m entre eixos, abaixo dos 3,25 m do lance: fica 3,25 (D-1841, conservador)
    assert tp.comprimentos_por_direcao(e, p, cob.id, 0.0) == (pytest.approx(3.25), pytest.approx(3.25))


def test_lance_desconhecido_devolve_none():
    e, p, _pv = _edificio()
    assert tp.comprimentos_por_direcao(e, p, "outro", 0.0) is None


def test_criterio_padrao_e_opcoes():
    from estructo import criterios as cr
    from estructo.pilares.opcoes import opcoes_dos_criterios
    assert cr.POR_CHAVE["pilares_le_por_direcao"].padrao is True
    assert cr.POR_CHAVE["pilares_coeficiente_fluencia"].padrao == 2.5
    op = opcoes_dos_criterios()
    assert op.le_por_direcao is True and op.fluencia_phi == 2.5
    assert op.kw_lance()["fluencia_phi"] == 2.5


def test_dimensionamento_usa_o_le_por_direcao(monkeypatch):
    """O lance do Superior do P9 vai ao motor com ℓe,y (My, lado de 19 em x) = 7,62 e ℓe,x = 3,45; sem o critério,
    3,45 nas duas."""
    from dataclasses import replace

    from estructo.pilares import calculadora as calc
    from estructo.pilares.contrato import EsforcoPilar
    from estructo.pilares.dimensionamento import dimensionar_lance_do_modelo
    from estructo.pilares.opcoes import OpcoesPilar
    e, p, (_f, _t, sup, _c) = _edificio()
    vistos = []
    monkeypatch.setattr(calc, "dimensionar_lance", lambda d, la, es: vistos.append((d.le_x, d.le_y)) or "ok")
    es = [EsforcoPilar(p.id, sup.id, est, z, "C1", "ELU", "Estructo", N=200.0)
          for est, z in (("base", 1.00), ("topo", 4.45))]
    import estructo.pilares.dimensionamento as dm
    monkeypatch.setattr(dm, "replace", lambda r, **kw: r)
    dimensionar_lance_do_modelo(e, p, sup.id, es, opcoes=OpcoesPilar())
    dimensionar_lance_do_modelo(e, p, sup.id, es, opcoes=replace(OpcoesPilar(), le_por_direcao=False))
    assert vistos[0] == (pytest.approx(3.45), pytest.approx(7.62))
    assert vistos[1] == (pytest.approx(3.45), pytest.approx(3.45))


def test_lance_esbelto_vai_pelo_metodo_geral_d1842(monkeypatch):
    """D-1842: λ > 90 numa direção (P9: 7,62·√12/0,19 = 138,9) → o lance inteiro vai ao método geral do lance, com
    o φ do critério (2,5), ℓe entre travamentos (não é balanço) e as combinações de maior N primeiro;
    λ ≤ 90 segue pelo pilar-padrão."""
    from test_vi2_pilares_livros import _secao

    import estructo.pilares.lance_metodo_geral as lmg
    from estructo.pilares.contrato import EsforcoPilar, LancePilar
    from estructo.pilares.secoes_lance import analisar_lance_pilar_padrao, esbelto
    pos = [(x, y) for x in (-0.06, 0.06) for y in (-0.16, 0.0, 0.16)]
    sec = _secao(0.19, 0.40, 30.0, pos, 6 * math.pi * 0.0125 ** 2 / 4.0)       # 19 (x) × 40 (y), 6 ø12,5
    esbelto_ = LancePilar("L2", 3.45, 1.00, 3.45, 7.62, sec)                    # ℓe,y (My, lado de 19) = 7,62
    curto = LancePilar("L2", 3.45, 1.00, 3.45, 3.45, sec)
    assert 7.62 / math.sqrt(0.19 ** 2 / 12.0) == pytest.approx(138.93, abs=0.01)
    assert esbelto(esbelto_) and not esbelto(curto)
    vistos = {}

    def espia(lance, esforcos, rotacao, **kw):
        vistos.update(kw, combs=[e.combinacao for e in esforcos])
        return (), None
    monkeypatch.setattr(lmg, "analisar_lance_metodo_geral", espia)
    es = [EsforcoPilar("p", "L2", est, z, c, "ELU", "Estructo", N=n, Mx=1.0, My=2.0)
          for c, n in (("C1", 100.0), ("C2", 170.0)) for est, z in (("base", 1.00), ("topo", 4.45))]
    analisar_lance_pilar_padrao(esbelto_, es, 0.0, metodo="kappa_iterativo", fluencia_phi=2.5)
    assert vistos["fluencia_phi"] == pytest.approx(2.5)
    assert vistos["le_entre_travamentos"] is True
    assert vistos["combs"][:2] == ["C2", "C2"]
    vistos.clear()
    analisar_lance_pilar_padrao(curto, es, 0.0, metodo="kappa_iterativo", fluencia_phi=2.5, verificar=False)
    assert not vistos


def test_metodo_geral_aceita_le_entre_travamentos():
    """O método geral do lance recusa ℓe > ℓ (balanço) salvo quando o ℓe vem dos travamentos por direção."""
    from test_vi2_pilares_livros import _secao

    from estructo.pilares.contrato import EsforcoPilar, LancePilar
    from estructo.pilares.lance_metodo_geral import analisar_lance_metodo_geral
    from estructo.pilares.pilar_padrao import ForaDoDominio
    pos = [(x, y) for x in (-0.06, 0.06) for y in (-0.16, 0.0, 0.16)]
    sec = _secao(0.19, 0.40, 30.0, pos, 6 * math.pi * 0.0125 ** 2 / 4.0)
    la = LancePilar("L2", 3.45, 1.00, 3.45, 7.62, sec)
    es = [EsforcoPilar("p", "L2", est, z, "C1", "ELU", "Estructo", N=170.0, Mx=2.0, My=2.0)
          for est, z in (("base", 1.00), ("topo", 4.45))]
    with pytest.raises(ForaDoDominio):
        analisar_lance_metodo_geral(la, es, 0.0, fluencia_ef=1.0, verificar=False)
    secoes, _r = analisar_lance_metodo_geral(la, es, 0.0, fluencia_ef=1.0, verificar=False, le_entre_travamentos=True,
                                             n_elementos=8)
    assert secoes


def test_fluencia_phi_ef_pelo_momento_permanente_d1842(monkeypatch):
    """D-1842: φef = φ·Msg/Md por barra (EC2 5.8.4(2), forma do TQS-Pilar). Oráculo à mão, P9 19 × 40, ℓe,y = 7,62
    (λ = 138,9 só no lado de 19, momentos My) e ℓe,x = 3,45 (λ = 29,9, sem fluência):
    - barra da combinação (M1 real, mínimo só na envoltória): Msg = My/1,4 → φef = 2,5/1,4 = 1,7857;
    - barra da envoltória mínima em y: Md = M1d,mín,y = 170·(0,015 + 0,03·0,19) = 3,519 kN·m, Msg = 2,0/1,4
      → φef = 2,5·(2,0/1,4)/3,519 = 1,0149;
    - barra da envoltória mínima em x (direção sem fluência, λ = 29,9, e My = 0): φef = 2,5/1,4."""
    from test_vi2_pilares_livros import _secao

    import estructo.pilares.metodo_geral_obliquo as mgo
    from estructo.pilares.contrato import EsforcoPilar, LancePilar
    from estructo.pilares.lance_metodo_geral import analisar_lance_metodo_geral
    pos = [(x, y) for x in (-0.06, 0.06) for y in (-0.16, 0.0, 0.16)]
    sec = _secao(0.19, 0.40, 30.0, pos, 6 * math.pi * 0.0125 ** 2 / 4.0)
    la = LancePilar("L2", 3.45, 1.00, 3.45, 7.62, sec)
    vistos = []

    class Lei:
        def __init__(self, secao, n, gama_f3=1.1, fluencia_ef=0.0):
            self.n, self.fluencia_ef = n, fluencia_ef

    class Res:
        x = (0.0, 0.5, 1.0)
        mx = (0.0, 0.0, 0.0)
        my = (0.0, 0.0, 0.0)

    def barra(lei, **kw):
        vistos.append((round(lei.fluencia_ef, 4), kw["mx_base"], kw["my_base"]))
        return Res()
    monkeypatch.setattr(mgo, "LeiSecao2D", Lei)
    monkeypatch.setattr(mgo, "analisar_barra_obliqua", barra)
    es = [EsforcoPilar("p", "L2", est, z, "C1", "ELU", "Estructo", N=170.0, Mx=0.0, My=2.0)
          for est, z in (("base", 1.00), ("topo", 4.45))]
    analisar_lance_metodo_geral(la, es, 0.0, fluencia_phi=2.5, verificar=False, le_entre_travamentos=True,
                                minimo_so_envoltoria=True)
    mmin_y = 170.0 * (0.015 + 0.03 * 0.19)
    phi = {(round(mx, 3), round(my, 3)): f for f, mx, my in vistos}
    assert phi[(0.0, 2.0)] == pytest.approx(2.5 / 1.4, abs=1e-4)
    assert phi[(0.0, round(mmin_y, 3))] == pytest.approx(2.5 * (2.0 / 1.4) / mmin_y, abs=1e-4)
    assert phi[(round(170.0 * (0.015 + 0.03 * 0.40), 3), 0.0)] == pytest.approx(2.5 / 1.4, abs=1e-4)


def test_planta_vazia_trava_no_proprio_nivel():
    """Modelo só de pilares (nenhuma viga nem laje em nenhum nível): ℓ de piso a piso nas duas direções, como antes."""
    e, p, (_f, ter, sup, cob) = _edificio(laje_cobertura=False)
    for pv in (ter, sup, cob):
        pv.vigas.clear()
    assert tp.comprimentos_por_direcao(e, p, sup.id, 0.0) == (pytest.approx(3.45), pytest.approx(3.45))
    assert tp.eixos_de_travamento(e, p, sup.id, 1, 0.0) == [pytest.approx(4.45)]
    # sem travamento nenhum a D-1360 junta os trechos num lance contínuo com o id do de cima; os esforços dizem qual
    # dos dois o dimensionamento usa (lance sozinho da Cobertura, base 4,45: 3,25 m)
    assert tp.comprimentos_por_direcao(e, p, cob.id, 0.0, cota_base=4.45) == (pytest.approx(3.25), pytest.approx(3.25))
