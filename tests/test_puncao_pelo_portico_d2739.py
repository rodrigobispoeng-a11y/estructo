"""VI.11e6c (D-2739): no Modelo VI a força e os momentos da punção da laje lisa saem do pórtico espacial, no nó do piso.

Oráculo: Fz, Mx e My impressos no desenho da punção do TQS V26 no EST-OP-LAJES-PUN (`tools/obra_padrao_puncao_tqs.py`), os
mesmos de `test_puncao_laje_bordo_d2736`. Conferido no TQS que eles são o salto dos esforços do pilar no nó do piso."""
from __future__ import annotations

import math
import pickle
from types import SimpleNamespace as NS

import pytest

from estructo.modelo import Criterio
from estructo.puncao import do_modelo as dm
from estructo.puncao import do_portico as dp
from tests.test_puncao_laje_bordo_d2736 import TQS
from tools import obra_padrao_puncao_tqs as obra

TF = 9.80665
GAMA = 1.4


@pytest.fixture(scope="module")
def resolvido():
    from estructo.aplicacoes import pilares_do_modelo as pm
    proj = obra.projeto_puncao()
    ed = proj.edificios[0]
    portico = pm.portico_resolvido(proj, ed, "teste")
    dp.guardar(proj, ed, portico)
    return proj, ed, portico


def _pavimento(ed, nome):
    return next(p for p in ed.pavimentos if p.nome == nome)


def _pilar(ed, nome):
    return next(p for p in ed.pilares if p.nome == nome)


def _maior(proj, ed, piso, pilar):
    """(F, Mx, My) característicos como o TQS imprime: a força de compressão e os momentos da laje sobre o pilar, opostos aos
    da reação do pilar na laje (os das reações da grelha, `esforcos_do_pilar`)."""
    lista = dp.da_planta(proj, ed, _pavimento(ed, piso).id)[_pilar(ed, pilar).id]
    _nome, f, mx, my = max(lista, key=lambda x: x[1])
    return [v / GAMA / TF for v in (f, -mx, -my)]


@pytest.mark.parametrize("caso", sorted(TQS))
def test_forca_e_momentos_como_o_tqs(resolvido, caso):
    """Característicos do pilar mais carregado (todas permanentes e variáveis): força a 2,5 % (34 dos 36 a 2 %); o vetor momento a 5 % ou a
    0,25 tf·m, o que for maior (com a grelha do pavimento faltavam até 60 %). Os circulares P3 e P11 ficam a 0,09 tf·m
    com o polígono da D-4083 (antes o P3 chegava a 0,65)."""
    proj, ed, _portico = resolvido
    f, mx, my = _maior(proj, ed, *caso)
    ft, mxt, myt = TQS[caso][:3]
    assert f == pytest.approx(ft, rel=0.025)
    tolerancia = max(0.25, 0.05 * math.hypot(mxt, myt))
    assert math.hypot(mx - mxt, my - myt) <= tolerancia


def test_o_equilibrio_do_no_com_o_pilar_fora_do_eixo():
    """À mão, eixos locais = globais: em cima do nó, a barra entrega (0; 0; −100) kN e (5; 0; 0) kN·m no ponto (0,20; 0);
    embaixo, (0; 0; 160) e (0; −7; 0) em (0; 0). Soma: Fz = 60; Mx = 5; My = −7 − 0,20 × (−100) = 13. A reação é o oposto."""
    ident = ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))
    zero = (0.0,) * 6
    r = NS(esforcos={"cima": (0, 0, -100.0, 5.0, 0, 0, *zero), "baixo": (*zero, 0, 0, 160.0, 0, -7.0, 0)},
           eixos={"cima": ident, "baixo": ident})
    pontas = [("cima", 0, (0.20, 0.0)), ("baixo", 6, (0.0, 0.0))]
    assert dp.reacao_do_pilar(r, pontas, (0.0, 0.0)) == pytest.approx((-60.0, -5.0, -13.0))


def test_a_soma_das_reacoes_de_um_piso_e_a_carga_dele(resolvido):
    """Equilíbrio do piso: Σ F = γ·(peso próprio + permanente + uso)·área da laje do Piso 1, 18 × 10 m, no pórtico principal."""
    proj, ed, _portico = resolvido
    planta = dp.da_planta(proj, ed, _pavimento(ed, "Piso 1").id)
    total = sum(max(f for nome, f, _mx, _my in lista if not nome.endswith("(VTN)")) for lista in planta.values())
    assert total == pytest.approx(GAMA * (0.22 * 25.0 + (0.15 + 0.30) * TF) * 180.0, rel=0.02)


def test_o_no_da_base_nao_entra_no_piso_de_cima(resolvido):
    """O nó da fundação leva a planta do lance que nasce nele; sem lance embaixo, não é apoio da laje."""
    _proj, ed, portico = resolvido
    pontas = dp._pontas(portico[0], {_pilar(ed, "P1").id})
    assert sorted((k[0] for k in pontas)) == sorted(p.id for p in ed.pavimentos if p.lajes)
    assert sorted(len(v) for v in pontas.values()) == [1, 2, 2]             # a Cobertura só tem o lance de baixo


def test_a_verificacao_usa_o_portico_e_o_criterio_volta_a_grelha(resolvido):
    from estructo.puncao import memoria_puncao as mp
    from estructo.vigas import processamento as vp
    proj, ed, _portico = resolvido
    pav, pilar = _pavimento(ed, "Piso 1"), _pilar(ed, "P5")
    proc = vp.resolver_grelha(proj, ed, pav.id)
    novo = dm.puncao_do_pilar(proj, ed, pav.id, pilar, proc)
    assert novo.esforcos_de == "pórtico espacial"
    assert any("pórtico espacial" in s.titulo for s in mp.memoria(novo).secoes)
    outro = obra.projeto_puncao()
    e2 = outro.edificios[0]
    outro.criterios.append(Criterio(dp.CRITERIO, False, "edifício", e2.id))
    antigo = dm.puncao_do_pilar(outro, e2, _pavimento(e2, "Piso 1").id, _pilar(e2, "P5"),
                                vp.resolver_grelha(outro, e2, _pavimento(e2, "Piso 1").id))
    assert antigo.esforcos_de == "grelha do pavimento" and dp.ATRIBUTO not in outro.__dict__
    momento = [max(x.m_dir_x for x in r.esforcos) for r in (novo, antigo)]
    assert momento[0] > 1.3 * momento[1]


def test_no_modelo_iv_fica_a_grelha():
    proj = obra.projeto_puncao()
    ed = proj.edificios[0]
    ed.modelo_estrutural = "IV"
    assert not dp.vale(proj, ed) and dp.garantir(proj, ed) is None
    assert dm.esforcos_do_portico(proj, ed, _pavimento(ed, "Piso 1"), ed.pilares) is None


def test_os_esforcos_vao_com_o_projeto_aos_processos_e_caem_quando_o_modelo_muda(resolvido, monkeypatch):
    """O processo de trabalho recebe o projeto em pickle e não resolve o pórtico de novo; com outra carga, resolve."""
    from estructo import execucao_global as eg
    chamadas = []

    def resolver(*_a, **_k):
        chamadas.append(1)
        raise RuntimeError("sem pórtico neste teste")
    monkeypatch.setattr(eg, "portico_completo", resolver)
    proj, ed, _portico = resolvido
    copia = pickle.loads(pickle.dumps(proj))
    ec = copia.edificios[0]
    pid = _pavimento(ec, "Piso 1").id
    assert dp.da_planta(copia, ec, pid) == dp.da_planta(proj, ed, pid) and not chamadas
    _pavimento(ec, "Piso 1").lajes[0].espessura = 0.25
    assert dp.da_planta(copia, ec, pid) is None and len(chamadas) == 1
    assert dp.da_planta(copia, ec, pid) is None and len(chamadas) == 1          # a falha também fica guardada


def test_sem_o_portico_a_grelha_entra_com_aviso(resolvido, monkeypatch):
    from estructo.vigas import processamento as vp
    proj, ed, _portico = resolvido
    pav = _pavimento(ed, "Piso 1")
    avisos = []
    lista, origem = dm.esforcos_da_puncao(proj, ed, pav.id, vp.resolver_grelha(proj, ed, pav.id), _pilar(ed, "P6"),
                                          (6.0, 5.0), avisos=avisos, do_portico={})
    assert origem == "grelha do pavimento" and lista and "D-2739" in avisos[0]


def test_pilar_de_secao_nao_suportada_so_tira_ele_mesmo(resolvido):
    """Revisão de 24/12: um pilar trapezoidal derrubava a punção da planta e deixava os outros na grelha."""
    original, _ed, portico = resolvido
    proj = pickle.loads(pickle.dumps(original))              # os mesmos ids do pórtico do módulo
    ed = proj.edificios[0]
    p6 = _pilar(ed, "P6")
    p6.forma = "Poligonal"
    for lance in p6.lances:
        lance.poligono = [(-0.3, -0.2), (0.3, -0.2), (0.2, 0.2), (-0.2, 0.2)]
    dp.guardar(proj, ed, portico)
    pav = _pavimento(ed, "Piso 1")
    feitos, avisos = dm.processar_pavimento(proj, ed, pav.id)
    assert len(feitos) == 11 and {r.esforcos_de for r in feitos} == {"pórtico espacial"}
    assert any("P6" in a for a in avisos)


def test_falha_no_calculo_vale_como_sem_portico(monkeypatch):
    proj = obra.projeto_puncao()
    ed = proj.edificios[0]
    monkeypatch.setattr(dp, "calcular", lambda *_a: 1 / 0)
    assert dp.guardar(proj, ed, object()) is None and dp.em_dia(proj, ed)


# --- malha e ligações que levaram o pórtico aos valores do TQS -----------------------------------------------------------
def _barras_da_laje(proj, ed, piso):
    from estructo.vigas import processamento as vp
    snap = vp.resolver_grelha(proj, ed, _pavimento(ed, piso).id).snapshot
    nos = {n.id: n for n in snap.nos}
    return snap, [(b, nos[b.no_i], nos[b.no_j]) for b in snap.barras if b.tipo == "grelha_laje"]


def test_sem_barra_sobre_o_bordo_livre_e_largura_da_malha_junto_dele(resolvido):
    """FOR0003M.GRE do Piso 1: laje de (0; 0) a (18; 10) e malha de 35 cm com a origem no canto, sem barra em x = 0 nem em
    y = 0; a linha seguinte ao bordo tem a largura inteira da malha, 0,35 m."""
    proj, ed, _portico = resolvido
    snap, barras = _barras_da_laje(proj, ed, "Piso 1")
    assert not [1 for _b, i, j in barras if (abs(i.x) < 1e-6 and abs(j.x) < 1e-6) or (abs(i.y) < 1e-6 and abs(j.y) < 1e-6)]
    larguras = {s.id: dict(s.dimensoes).get("b") for s in snap.secoes}
    junto = {round(larguras[b.secao_id], 3) for b, i, j in barras if abs(i.x - 0.35) < 1e-6 and abs(j.x - 0.35) < 1e-6}
    assert junto == {0.35}


def test_a_face_no_canto_exato_do_pilar_liga_ao_no_da_laje(resolvido):
    """P5 40 × 80 em (0,50; 5,00): a linha x = 0,70 da malha corre sobre a face; os cantos ficam a √(0,20² + 0,40²) do
    centro, o próprio raio do pilar, e o arredondamento os deixava soltos."""
    _proj, _ed, portico = resolvido
    snap = portico[0]
    nos = {n.id: n for n in snap.nos}
    ligados = {(round(n.x, 3), round(n.y, 3)) for b in snap.barras if b.tipo == "elo_rigido"
               and b.origem[0].motivo == "vi_laje_pilar" for n in (nos[b.no_i], nos[b.no_j]) if abs(n.z - 3.0) < 1e-6}
    cantos = {(round(n.x, 3), round(n.y, 3)) for n in nos.values() if abs(n.z - 3.0) < 1e-6
              and abs(abs(n.x - 0.50) - 0.20) < 1e-6 and abs(abs(n.y - 5.0) - 0.40) < 1e-6}
    assert cantos and cantos <= ligados


def _mola_da_laje_no_p3(portico) -> float:
    from estructo.analitico.solver import snapshot as ss
    snap = portico[0]
    nos = {n.id: n for n in snap.nos}
    b = next(b for b in snap.barras if b.origem and b.origem[0].motivo == "vi_laje_lisa_p1"
             and abs(nos[b.no_i].x - 12.0) < 1e-6 and nos[b.no_i].y < 1.0 and abs(nos[b.no_i].z - 3.0) < 1e-6)
    s, mat = next(x for x in snap.secoes if x.id == b.secao_id), next(m for m in snap.materiais if m.id == b.material_id)
    return 2.0 * mat.fator_e * ss.modulos(mat.fck)[0] * s.iy / 0.10           # E·I/0,10 = k/2 na barra


def test_ligacao_da_laje_no_pilar_circular_como_o_tqs(resolvido):
    """FOR0003MSE.GRE do Piso 1 (TQS V26), ligações 3059 (P3) e 3067 (P11), ø 50: 0,2294·10⁵ tf·m/rad nos dois giros (1 tf = 10 kN). À mão,
    4·E·I·Σ(1/L) com a inércia do polígono de 16 lados inscrito (D-4083), 0,9498 da do círculo: 22 940."""
    assert _mola_da_laje_no_p3(resolvido[2]) == pytest.approx(22940.0 * 10.0, rel=1e-3)


def test_criterio_do_poligono_em_zero_volta_a_inercia_do_circulo():
    """P3, ø 50, C30, lances de 3 m: k = 4·E·I·Σ(1/L), I = π·0,50⁴/64 (a hipótese da D-2739, antes de ler a ligação no TQS)."""
    from estructo.aplicacoes import pilares_do_modelo as pm
    proj = obra.projeto_puncao()
    ed = proj.edificios[0]
    proj.criterios.append(Criterio("grelha_pilar_circular_poligono", 0.0, "edifício", ed.id))
    ecs = (0.8 + 0.2 * 30 / 80) * 5600 * math.sqrt(30) * 1e3
    k = 4.0 * 1.1 * ecs * math.pi * 0.50 ** 4 / 64.0 * (2.0 / 3.0)
    assert _mola_da_laje_no_p3(pm.portico_resolvido(proj, ed, "teste")) == pytest.approx(k, rel=1e-3)


def test_linha_que_toca_o_vertice_do_circulo_tem_as_duas_pontas_plastificadas(resolvido):
    """FOR0003M.GRE do Piso 1, linha x = 12,25, tangente ao P3 e ao P11 (ø 50): barras de 1 cm dos dois lados do toque com a inércia
    0,2329·10⁻⁵ m⁴, 1/40 dos 0,9317·10⁻⁴ das outras (D-4083)."""
    proj, ed, _portico = resolvido
    _snap, barras = _barras_da_laje(proj, ed, "Piso 1")
    curtas = {tuple(sorted((round(i.y, 4), round(j.y, 4)))): b.modificadores[0][1][1] for b, i, j in barras
              if abs(i.x - 12.25) < 1e-6 and abs(j.x - 12.25) < 1e-6 and abs(i.y - j.y) < 0.0101}
    assert sorted(curtas) == [(0.24, 0.25), (0.25, 0.26), (9.44, 9.45), (9.45, 9.46)]
    assert list(curtas.values()) == pytest.approx([1 / 40] * 4)


def test_linha_a_dois_centimetros_do_bordo_atravessa_o_pilar(resolvido):
    """FOR0003M.GRE do Piso 1, linha x = 11,90 no P3: barra 2508 de y = 0 a 0,0219 e RIGID 2509 e 2510 das duas faces (0,0219 e 0,4781) ao centro."""
    proj, ed, _portico = resolvido
    snap, barras = _barras_da_laje(proj, ed, "Piso 1")
    # no Estructo a barra leva a ponta de 1 cm do G13 (no TQS não); no balanço de 2 cm ela não muda nada
    assert sorted({round(n.y, 4) for _b, i, j in barras for n in (i, j) if abs(i.x - 11.9) < 1e-6 and abs(j.x - 11.9) < 1e-6 and n.y < 0.03}) \
        == [0.0, 0.0119, 0.0219]
    nos = {n.id: n for n in snap.nos}
    elos = {round(a.y, 4) for b in snap.barras if b.tipo == "elo_rigido" for a, c in ((nos[b.no_i], nos[b.no_j]), (nos[b.no_j], nos[b.no_i]))
            if abs(a.x - 11.9) < 1e-6 and a.y < 1.0 and math.dist((c.x, c.y), (12.0, 0.25)) < 1e-6}
    assert elos == {0.0219, 0.4781}


def _barras_junto_do_bordo(folga: float, poligono: float) -> tuple[int, list]:
    """Laje lisa de 6 × 5 m, malha de 35 cm, pilar 40 × 40 com a face inferior a `folga` do bordo: (barras, nós com apoio próprio no bordo)."""
    from estructo.analitico import grelha
    from tools.bench import sortear_pilar_e_viga_na_grelha as sorteio
    from unittest import mock
    lidos = []
    with mock.patch.object(grelha, "gerar", side_effect=lambda *a, _g=grelha.gerar: lidos.append(_g(*a)) or lidos[-1]):
        sorteio.resolver_lisa({"pilares": [(1.0, 0.20 + folga, "Retangular", 0.40, 0.40), (5.0, 1.0, "Retangular", 0.40, 0.40),
                                           (5.0, 4.0, "Retangular", 0.40, 0.40), (1.0, 4.0, "Retangular", 0.40, 0.40)]}, poligono)
    nos = {n.id: n for n in lidos[0].nos}
    return len(lidos[0].barras), [v for v in lidos[0].vinculos if nos[v.no].y < 1e-6]


def test_barra_de_poucos_milimetros_ate_o_bordo_nao_fica_solta():
    """Revisão da D-4083: a 3 mm do bordo a linha não atravessa o pilar; a barra sai em vez de ganhar apoio próprio no bordo."""
    assert not _barras_junto_do_bordo(0.003, 1.0)[1]
    assert not _barras_junto_do_bordo(0.02, 1.0)[1]
