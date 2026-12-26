"""D-1960: pilar de uma «ilha» de vigas (grupo pequeno de pilares ligado só entre si, sem viga até o resto do piso) também
fica preso no plano do piso por faixas da laje, como no pórtico do Modelo IV do TQS.

Origem do oráculo (leitura do FOR0001.POR do TQS V26 da OBRA-4, pórtico com 2640 nós; ferramenta em privado/OBRA4):
nos 13 pisos-tipo cada pilar de componente de vigas com 1 a 3 pilares que não é o maior do piso ganha duas barras de
diafragma (seção 3: A = 10⁴ m², 10 × 0,01 m, rígida só no plano) até pilares de fora da sua ilha (6 pilares, 12 barras
por piso; nenhuma barra entre pilares do componente principal). No piso de 12,55 m há dois componentes grandes (24 e 14
pilares) e o TQS não liga um ao outro. Antes, no Estructo, o pilar com qualquer viga contava como preso: a ilha P14–P15
(V509) e a do P19 ficavam soltas do resto do piso e a torre da OBRA-4 tinha um andar 2× mais flexível (4× na torção).

Oráculos:
1. Ligação (por construção, a regra lida no .POR): grupo principal de 4 pilares ligados por vigas, ilha de 2 pilares
   ligada só por uma viga entre eles; cada pilar da ilha ganha faixa até os DOIS pilares mais perto fora da ilha (no
   TQS: P14 → P12 a 3,07 m e P8 a 6,97 m, sem a regra dos 45°), também por cima de um vazio da laje (no TQS a barra
   P14–P12 passa sobre a escada); o principal não ganha nenhuma. Com o limite em 0 (critério), a ilha volta à regra antiga (sem faixa). Dois grupos de 4 pilares (nenhum
   abaixo do limite): nenhuma faixa entre eles (como o piso de 12,55 m do TQS).
2. Mecânica (cálculo à mão): força F em X no topo da ilha, na linha de uma faixa em X; a faixa é rígida no eixo
   (E·A/L = E·h·L/L = E·0,12, contra a rigidez lateral de um pilar 20 × 20 de 3 m, 3·E·I/H³ ≈ E·1,5·10⁻⁵): o nó da ilha
   e o nó do principal na ponta da faixa andam juntos em X (diferença < 10⁻³ do deslocamento) e a ilha deixa de levar a
   força inteira. Sem a faixa a ilha leva F inteira (soma das reações das bases dela = −F). Tolerância fixada antes.
"""
from __future__ import annotations

import math

import pytest

from estructo.analitico import contrato as ct
from estructo.analitico import portico
from estructo.analitico.solver import snapshot as ss
from estructo.modelo import Criterio, Edificio, Pavimento, Projeto
from estructo.modelo import elementos as el

H_LAJE = 0.12
F = 10.0
PRINCIPAL = [(0.0, 0.0), (5.0, 0.0), (5.0, 5.0), (0.0, 5.0)]
VIGAS_PRINCIPAL = [("V1", [(0.0, 0.0), (5.0, 0.0)]), ("V2", [(5.0, 0.0), (5.0, 5.0)]),
                   ("V3", [(5.0, 5.0), (0.0, 5.0)]), ("V4", [(0.0, 5.0), (0.0, 0.0)])]


def _modelo(pontos, vigas, limite=None, aberturas=()):
    ed = Edificio("Ilha", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                     Pavimento("Piso", 3.0, 3.0, "Tipo")])
    fund, piso = ed.pavimentos
    for i, (x, y) in enumerate(pontos, start=1):
        p = el.Pilar(f"P{i}", x=x, y=y, nasce_pavimento_id=fund.id, morre_pavimento_id=fund.id)
        el.converter_pilar_antigo(ed, p)
        el.sincronizar_lances(ed, p)
        for lc in p.lances:
            lc.b, lc.h = 0.20, 0.20
        ed.pilares.append(p)
    for nome, pts in vigas:
        piso.vigas.append(el.Viga(nome, id=nome, b=0.20, h=0.50, pontos=pts))
    xs = [x for x, _ in pontos]
    ys = [y for _, y in pontos]
    piso.lajes.append(el.Laje("L1", contorno=[(min(xs) - 1, min(ys) - 1), (max(xs) + 1, min(ys) - 1),
                                              (max(xs) + 1, max(ys) + 1), (min(xs) - 1, max(ys) + 1)],
                              espessura=H_LAJE))
    for c in aberturas:
        piso.aberturas.append(el.Abertura(contorno=c, laje_id=piso.lajes[0].id))
    proj = Projeto(edificios=[ed])
    if limite is not None:
        proj.criterios.append(Criterio("portico_faixa_ilha_max_pilares", limite, "edifício", ed.id))
    return proj, ed


def _faixas(s):
    return [b for b in s.barras if b.origem and b.origem[0].motivo == "faixa_laje_pilar_solto"]


def _pontas(s, b):
    return {(round(s.no(n).x, 6), round(s.no(n).y, 6)) for n in (b.no_i, b.no_j)}


ILHA = [(10.0, 0.0), (10.0, 5.0)]
VIGA_ILHA = [("V5", [(10.0, 0.0), (10.0, 5.0)])]


def test_pilares_da_ilha_ganham_faixa_ate_o_principal():
    proj, ed = _modelo(PRINCIPAL + ILHA, VIGAS_PRINCIPAL + VIGA_ILHA)
    s = portico.gerar(proj, ed)
    assert s.erros == []
    faixas = _faixas(s)
    tocados = set().union(*(_pontas(s, b) for b in faixas))
    assert set(ILHA) <= tocados                                # os dois pilares da ilha
    for b in faixas:                                           # nenhuma faixa entre pilares do principal
        assert not _pontas(s, b) <= set(PRINCIPAL)
    assert any(_pontas(s, b) & set(PRINCIPAL) for b in faixas)  # e a ilha chega ao principal
    assert any(d.codigo == "S11-FAIXA-LAJE" and "ilha" in d.mensagem for d in s.diagnosticos)
    # os dois mais perto fora da ilha: P5 (10, 0) → P2 a 5 m e P3 a 7,07 m; P6 (10, 5) → P3 a 5 m e P2 a 7,07 m
    pares = sorted(tuple(sorted(_pontas(s, b))) for b in faixas)
    assert pares == sorted([((5.0, 0.0), (10.0, 0.0)), ((5.0, 5.0), (10.0, 0.0)),
                            ((5.0, 5.0), (10.0, 5.0)), ((5.0, 0.0), (10.0, 5.0))])


def test_vazio_no_caminho_nao_corta_a_faixa_da_ilha():
    vazio = [(6.0, -0.9), (9.0, -0.9), (9.0, 5.9), (6.0, 5.9)]   # faixa vertical entre o principal e a ilha
    proj, ed = _modelo(PRINCIPAL + ILHA, VIGAS_PRINCIPAL + VIGA_ILHA, aberturas=[vazio])
    proj.criterios.append(Criterio("portico_faixa_secao_tqs", 0.0, "edifício", ed.id))     # painel da laje (D-1050)
    s = portico.gerar(proj, ed)
    assert len(_faixas(s)) == 4
    secoes = {x.id: x for x in s.secoes}
    for b in _faixas(s):                                       # seção da laje do pilar da ilha
        comp = math.dist(*sorted(_pontas(s, b)))
        assert secoes[b.secao_id].area == pytest.approx(comp * H_LAJE)


def test_limite_zero_volta_a_regra_antiga():
    proj, ed = _modelo(PRINCIPAL + ILHA, VIGAS_PRINCIPAL + VIGA_ILHA, limite=0.0)
    assert _faixas(portico.gerar(proj, ed)) == []


def test_dois_grupos_grandes_nao_se_ligam():
    outro = [(10.0, 0.0), (15.0, 0.0), (15.0, 5.0), (10.0, 5.0)]
    vigas = VIGAS_PRINCIPAL + [("V5", [(10.0, 0.0), (15.0, 0.0)]), ("V6", [(15.0, 0.0), (15.0, 5.0)]),
                               ("V7", [(15.0, 5.0), (10.0, 5.0)]), ("V8", [(10.0, 5.0), (10.0, 0.0)])]
    proj, ed = _modelo(PRINCIPAL + outro, vigas)
    assert _faixas(portico.gerar(proj, ed)) == []


def _resolver(proj, ed):
    s = portico.gerar(proj, ed)
    topo = {(round(n.x, 6), round(n.y, 6)): n.id for n in s.nos if abs(n.z - 3.0) < 1e-9}
    carga = ct.CargaNodal("C1", "H", topo[(10.0, 0.0)], (F, 0.0, 0.0), (0.0, 0.0, 0.0), ())
    s = ct.AnalysisSnapshot(**{**s.__dict__, "cargas_nodais": (carga,), "casos": (ct.CasoAnalise("H", "ELS"),)})
    r = ss.resolver_snapshot(s, "H")
    base = {(round(n.x, 6), round(n.y, 6)): n.id for n in s.nos if abs(n.z) < 1e-9}
    reacao_ilha = sum(r.reacoes[base[p]][0] for p in ILHA)
    return s, r, topo, reacao_ilha


def test_faixa_leva_a_forca_da_ilha_ao_principal():
    proj, ed = _modelo(PRINCIPAL + ILHA, VIGAS_PRINCIPAL + VIGA_ILHA)
    s, r, topo, reacao = _resolver(proj, ed)
    em_x = [b for b in _faixas(s) if _pontas(s, b) == {(5.0, 0.0), (10.0, 0.0)}]
    assert em_x                                                 # a faixa em X do P5 ao P2
    u_ilha = r.deslocamentos[topo[(10.0, 0.0)]][0]
    u_principal = r.deslocamentos[topo[(5.0, 0.0)]][0]
    assert u_principal == pytest.approx(u_ilha, rel=1e-3)
    assert abs(reacao) < 0.5 * F                                # o principal leva a maior parte

    proj0, ed0 = _modelo(PRINCIPAL + ILHA, VIGAS_PRINCIPAL + VIGA_ILHA, limite=0.0)
    _s0, _r0, _t0, reacao0 = _resolver(proj0, ed0)
    assert reacao0 == pytest.approx(-F, rel=1e-6)               # sem a faixa a ilha leva F inteira
