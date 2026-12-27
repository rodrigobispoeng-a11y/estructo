"""D-2593 (VI.11b2c5, 23/12/2026; superelemento FOR0003MSE.GRE do EST-OP-PROTENDIDAS-5VI, TQS V26, Modelo VI, P6 e P7
40 × 65 sem viga): a laje lisa liga ao pilar por um nó próprio no centro e UMA ligação de 0,10 m até o nó do pilar; antes,
cada face ia por elo rígido direto ao pilar e os momentos de P5 a P8 saíam 5 a 10 % acima.

Caso: quadrado 8 × 8 m com vigas no contorno, laje de 18 cm (malha de 0,35 m) e o P5 40 × 65 em (4; 4), sem viga; um lance
de 3,00 m abaixo e outro acima; pilares C30 e laje C35.

Oráculo (à mão, com Σ = 2/3,00):
- P1 da D-183 com Capo = 0,40 e Leqv = Lapo = 0,65: I = 0,75·0,65·0,40³/12·Σ/1,1·Ecs(C30)/Ecs(C35), com
  Ecs = αi·5600·√fck, αi = 0,8 + 0,2·fck/80 (NBR 6118:2023 8.2.8): 26 838 e 29 403 MPa; J = 1,4·I;
- giros transversais 4·E·(0,40·0,65³/12)·Σ, do TQS 78 950 tf·m/rad = 4 × 1,1 × 29 403 MPa × 0,0091542 × 2/3.

VI.11e6c (24/12/2026): a mola k dos giros transversais está nas duas pontas da ligação, medido no giro relativo do
EST-OP-LAJES-PUN (D-2593); o k do oráculo é o mesmo, e a barra de 0,10 m tem E·I/L = k/2. A comparação com os momentos do
TQS está em `test_puncao_pelo_portico_d2739`."""
import math

import pytest

from estructo.analitico import modelo_vi, portico
from estructo.analitico.solver import snapshot as ss
from estructo.modelo import Criterio, Edificio, Pavimento, Projeto
from estructo.modelo import elementos as el

SOMA = 2.0 / 3.0
E30, E35 = (0.8 + 0.2 * 30 / 80) * 5600 * math.sqrt(30), (0.8 + 0.2 * 35 / 80) * 5600 * math.sqrt(35)


def _vi(ligado=1.0, viga_no_pilar=False, giro=0.0, lados=(0.40, 0.65), tangente=0.0,
        lados_do_pilar=1.0):   # 0: a P1 com o módulo do pórtico
    ed = Edificio("D-2593", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                      Pavimento("Piso 1", 3.0, 3.0, "Tipo"),
                                                      Pavimento("Piso 2", 6.0, 3.0, "Cobertura")])
    ed.modelo_estrutural = "VI"
    ed.fck_pilares = 30.0
    fund, piso, cob = ed.pavimentos
    piso.fck = cob.fck = 35.0
    for nome, x, y, b, h in (("P1", 0.0, 0.0, 0.40, 0.40), ("P2", 8.0, 0.0, 0.40, 0.40), ("P3", 0.0, 8.0, 0.40, 0.40),
                             ("P4", 8.0, 8.0, 0.40, 0.40), ("P5", 4.0, 4.0, *lados)):
        p = el.Pilar(nome, x=x, y=y, nasce_pavimento_id=fund.id, morre_pavimento_id=cob.id)
        el.converter_pilar_antigo(ed, p)
        el.sincronizar_lances(ed, p)
        if nome == "P5":
            p.angulo = giro
        for lc in p.lances:
            lc.b, lc.h = b, h
        ed.pilares.append(p)
    for pav in (piso, cob):
        for nome, pts in (("V1", [(0.0, 0.0), (8.0, 0.0)]), ("V2", [(0.0, 8.0), (8.0, 8.0)]),
                          ("V3", [(0.0, 0.0), (0.0, 8.0)]), ("V4", [(8.0, 0.0), (8.0, 8.0)])):
            pav.vigas.append(el.Viga(nome, b=0.20, h=0.50, pontos=pts))
        if viga_no_pilar:
            pav.vigas.append(el.Viga("V5", b=0.20, h=0.50, pontos=[(0.0, 4.0), (4.0, 4.0)]))
        pav.lajes.append(el.Laje("L1", contorno=[(0.0, 0.0), (8.0, 0.0), (8.0, 8.0), (0.0, 8.0)], espessura=0.18))
    proj = Projeto(edificios=[ed])
    proj.criterios = [Criterio("portico_vi_laje_lisa_no_central", ligado, "edifício", ed.id),
                      Criterio("G11_apoio_elastico_continuo", 0.0, "edifício", ed.id),
                      Criterio("portico_vi_laje_lisa_lados_do_pilar", lados_do_pilar, "edifício", ed.id),
                      Criterio("portico_vi_p1_modulo_tangente", tangente, "edifício", ed.id)]
    vi = modelo_vi.incorporar_lajes(proj, ed, portico.gerar(proj, ed))
    return vi, {n.id: n for n in vi.nos}


def _ligacoes(vi):
    return [b for b in vi.barras if b.origem and b.origem[0].motivo == "vi_laje_lisa_p1"]


def _elos_no_centro(vi, nos, z=3.0):
    """Nós do centro do P5 na cota `z` com elo de face da laje."""
    return {n for b in vi.barras if b.tipo == "elo_rigido" and b.origem[0].motivo == "vi_laje_pilar"
            for n in (b.no_i, b.no_j) if math.hypot(nos[n].x - 4.0, nos[n].y - 4.0) < 1e-6 and abs(nos[n].z - z) < 1e-6}


def test_uma_ligacao_por_planta_com_a_rigidez_do_pilar():
    vi, nos = _vi()
    lig = [b for b in _ligacoes(vi) if abs(nos[b.no_i].z - 3.0) < 1e-6]
    assert len(lig) == 1 and len(_ligacoes(vi)) == 2
    b = lig[0]
    # todas as faces no nó da laje, nenhuma direto no pilar
    assert _elos_no_centro(vi, nos) == {b.no_i}
    assert b.no_j != b.no_i and any(o.motivo == "pilar" for o in nos[b.no_j].origem)
    off = {o.id: o.vetor for o in vi.offsets}
    pj = off[b.offset_j]
    comp = math.hypot(*pj)
    assert b.offset_i is None                                          # sai do centro; só a ponta do pilar volta a ele
    assert comp == pytest.approx(0.10, abs=1e-6)
    s = {x.id: x for x in vi.secoes}[b.secao_id]
    mat = {x.id: x for x in vi.materiais}[b.material_id]
    e, g = (mat.fator_e * x for x in ss.modulos(mat.fck))
    inercia = 0.75 * 0.65 * 0.40 ** 3 / 12.0 * SOMA / 1.1 * E30 / E35
    assert g * s.j / comp == pytest.approx(1.1 * E35 * 1e3 / 2.4 * 1.4 * inercia / 0.10, rel=1e-4)
    k = 4.0 * 1.1 * E35 * 1e3 * 0.40 * 0.65 ** 3 / 12.0 * SOMA
    assert k == pytest.approx(789500.0, rel=1e-3)                      # campo do .GRE do TQS, 1 tf = 10 kN
    # k em cada ponta, em série com a barra rígida: θ = (Mi + Mj)/k; na barra uniforme, θ = (Mi + Mj)/2·L/(E·I)
    assert e * s.iy / comp == pytest.approx(k / 2.0, rel=1e-4)
    assert e * s.iz / comp == pytest.approx(k / 2.0, rel=1e-4)


def test_ligacao_perpendicular_ao_rigido_da_ultima_linha_y():
    vi, nos = _vi()
    b = next(b for b in _ligacoes(vi) if abs(nos[b.no_i].z - 3.0) < 1e-6)
    faces = [nos[n] for x in vi.barras if x.tipo == "elo_rigido" and b.no_i in (x.no_i, x.no_j)
             for n in (x.no_i, x.no_j) if n != b.no_i]
    alta = max((f for f in faces if abs(f.y - 4.325) < 1e-6), key=lambda f: f.x)      # face de cima, última linha y
    v = {o.id: o.vetor for o in vi.offsets}[b.offset_j]
    assert v[0] * (alta.x - 4.0) + v[1] * (alta.y - 4.0) == pytest.approx(0.0, abs=1e-6)
    assert v[0] < 0.0                                                  # como o TQS: (−0,099; 0,015) no P6


@pytest.mark.parametrize("caso", [{"ligado": 0.0}, {"viga_no_pilar": True}, {"giro": 30.0, "lados_do_pilar": 0.0}])
def test_fora_da_regra_as_faces_seguem_rigidas_ao_pilar(caso):
    # o pilar girado entrou na regra com a D-3991, medido na OBRA-6 (`test_vi_laje_lisa_lados_do_pilar_d3991`)
    vi, nos = _vi(**caso)
    assert not _ligacoes(vi)
    assert all(any(o.motivo == "pilar" for o in nos[n].origem) for n in _elos_no_centro(vi, nos))


@pytest.mark.parametrize("lados", [(0.40, 0.65), (0.65, 0.40)])
def test_inercia_transversal_e_x_y3_com_qualquer_lado_maior(lados):
    """VI.11e6c: a hipótese do lado maior em x (D-2593) foi medida: P9 (60 × 30) e P10 (60 × 40), além do P2 (40 × 60), do
    EST-OP-LAJES-PUN dão I = x·y³/12 nos dois casos."""
    vi, nos = _vi(lados=lados)
    b = next(b for b in _ligacoes(vi) if abs(nos[b.no_i].z - 3.0) < 1e-6)
    s, mat = {x.id: x for x in vi.secoes}[b.secao_id], {x.id: x for x in vi.materiais}[b.material_id]
    k = 4.0 * 1.1 * E35 * 1e3 * lados[0] * lados[1] ** 3 / 12.0 * SOMA
    assert mat.fator_e * ss.modulos(mat.fck)[0] * s.iy / 0.10 == pytest.approx(k / 2.0, rel=1e-4)
    assert not [d for d in vi.diagnosticos if d.codigo == "VI-LAJE-LISA-HIPOTESE"]


def test_carga_perto_do_topo_acha_o_lance_e_nao_o_no_da_laje():
    from estructo.analitico import transferencia
    vi, nos = _vi()
    pilar = next(b.origem[0].elemento_id for b in vi.barras if b.origem and b.origem[0].motivo == "lance_pilar"
                 and abs(nos[b.no_i].x - 4.0) < 1e-6)
    achado = transferencia._Portico(vi).no_pilar(pilar, 5.8)            # topo do pilar em 6,00
    assert achado is not None and achado[0].origem[0].motivo == "lance_pilar"
