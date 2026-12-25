"""D-2930 (VI.11f2, OBRA-7; P9L0007SE.por e FOR0014MSE.GRE do TQS V22, Modelo VI): no pórtico com as lajes, o pilar-parede
com «Inércia à torção aproximada» («DSC 1») entra em faixas, e a viga chega à faixa mais perto, sem a mola da ligação P1;
antes era uma barra no centro com o trecho rígido até a face, e o momento negativo da viga saía 28 % acima do TQS.

Caso: P1 0,25 × 1,70 ao longo de x em (0; 0), P2 0,30 × 0,30 em (6; 0), P3 e P4 em y = 5; dois lances de 3,24 m; V1 0,25 × 0,80
do P1 ao P2. Duas faixas de 0,85 (⌈1,70 / mín(1,00; 5·0,25)⌉ = 2), com os centros em x = ±0,425.

Oráculos (à mão):
- geometria e seções lidas no P9L0007SE.por (0,85 × 0,25; horizontais 0,25 × 3,24/6 = 0,54; 5 trechos de 0,648);
- estática do balanço: P no topo de uma faixa, a 0,425 m do centroide, dá N = P e M = 0,425·P na base;
- giro do topo: pórtico plano de duas colunas e seis travessas montado no próprio teste (matriz de barra de 6 GL; Weaver e
  Gere, *Matrix Analysis of Framed Structures*, 3.ª ed., 4.9), sem o núcleo do programa."""
import dataclasses
import math

import numpy as np
import pytest

from estructo.analitico import cargas, combinacoes as cbn, modelo_vi, portico
from estructo.analitico import contrato as ct
from estructo.analitico.solver import snapshot as ss
from estructo.modelo import Criterio, Edificio, Pavimento, Projeto
from estructo.modelo import elementos as el

H, W, T, A = 3.24, 0.85, 0.25, 0.425
TESTE = cbn.CombinacaoAnalise("T", "característica", (("Teste", 1.0),))


def _predio(b=1.70, parede="Inércia à torção aproximada", ligado=1.0, giro=0.0, b_cima=None, viga=True, so_p1=False):
    ed = Edificio("D-2930", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, H, "Fundação"),
                                                      Pavimento("Piso 1", H, H, "Tipo"),
                                                      Pavimento("Piso 2", 2 * H, H, "Cobertura")])
    ed.modelo_estrutural = "VI"
    fund, piso, cob = ed.pavimentos
    lista = [("P1", 0.0, 0.0, b, T), ("P2", 6.0, 0.0, 0.3, 0.3), ("P3", 0.0, 5.0, 0.3, 0.3), ("P4", 6.0, 5.0, 0.3, 0.3)]
    for nome, x, y, bb, hh in lista[:1] if so_p1 else lista:
        p = el.Pilar(nome, x=x, y=y, nasce_pavimento_id=fund.id, morre_pavimento_id=cob.id)
        el.converter_pilar_antigo(ed, p)
        el.sincronizar_lances(ed, p)
        for k, lc in enumerate(p.lances):
            lc.b, lc.h = (b_cima if k and b_cima and nome == "P1" else bb), hh
        if nome == "P1":
            p.pilar_parede, p.angulo = parede, giro
        ed.pilares.append(p)
    if viga and not so_p1:
        for pav in (piso, cob):
            for nome, pts in (("V1", [(0.0, 0.0), (6.0, 0.0)]), ("V2", [(0.0, 5.0), (6.0, 5.0)]),
                              ("V3", [(0.0, 0.0), (0.0, 5.0)]), ("V4", [(6.0, 0.0), (6.0, 5.0)])):
                pav.vigas.append(el.Viga(nome, b=0.25, h=0.80, pontos=pts))
            pav.lajes.append(el.Laje("L1", contorno=[(0.0, 0.0), (6.0, 0.0), (6.0, 5.0), (0.0, 5.0)], espessura=0.15))
    proj = Projeto(edificios=[ed])
    proj.criterios = [Criterio("portico_vi_pilar_em_faixas", ligado, "edifício", ed.id)]
    return proj, ed


def _vi(**k):
    proj, ed = _predio(**k)
    snap = modelo_vi.incorporar_lajes(proj, ed, portico.gerar(proj, ed), grelhas=[] if k.get("so_p1") else None)
    return snap, {n.id: n for n in snap.nos}, ed.pilares[0].id


def _faixas(snap, pid):
    return [b for b in snap.barras if any(o.motivo.startswith("lamina:") for o in b.origem) and b.origem[0].elemento_id == pid]


def _horizontais(snap):
    return [b for b in snap.barras if b.origem and b.origem[0].motivo == "faixa_horizontal"]


def test_duas_faixas_em_cinco_trechos_com_as_horizontais():
    snap, nos, pid = _vi()
    secoes = {s.id: s for s in snap.secoes}
    fx = _faixas(snap, pid)
    assert len(fx) == 2 * 2 * 5                                      # 2 lances × 2 faixas × 5 trechos
    assert {round(nos[b.no_i].x, 6) for b in fx} == {-A, A} and {round(nos[b.no_i].y, 6) for b in fx} == {0.0}
    assert {round(nos[b.no_j].z - nos[b.no_i].z, 6) for b in fx} == {0.648}
    s = secoes[fx[0].secao_id]
    # no plano da parede t·w³/12, em torno do z local (a normal da faixa): 0,25·0,85³/12 × 0,8 = 0,01024 m⁴ no .por
    assert (s.area, s.iz, s.iy) == pytest.approx((0.2125, T * W ** 3 / 12, W * T ** 3 / 12), rel=1e-6)
    assert dict(fx[0].modificadores)["ELU_horizontal"][:3] == pytest.approx((0.8, 0.8, 0.8))
    assert s.iz * 0.8 == pytest.approx(0.01024, rel=1e-3)
    hs = _horizontais(snap)
    assert len(hs) == 2 * 6                                          # as dos dois lances no nível comum
    assert {(secoes[b.secao_id].dimensoes) for b in hs} == {(("b", 0.25), ("h", 0.54))}


def test_viga_na_faixa_mais_perto_sem_a_mola_e_centro_numa_faixa_so():
    snap, nos, pid = _vi()
    off = {o.id: o for o in snap.offsets}
    v1 = [b for b in snap.barras if b.origem and b.origem[0].motivo == "trecho_viga" and abs(nos[b.no_i].x - A) < 1e-6
          and abs(nos[b.no_i].y) < 1e-6 and b.offset_i and nos[b.no_j].x > 0.85]
    assert len(v1) == 2 and all(b.mola_i is None for b in v1)
    antes, nos0, _ = _vi(ligado=0.0)
    off0 = {o.id: o for o in antes.offsets}
    ref = next(b for b in antes.barras if b.origem and b.origem[0].motivo == "trecho_viga" and b.mola_i is not None
               and abs(nos0[b.no_i].x) < 1e-6 and abs(nos0[b.no_i].y) < 1e-6 and nos0[b.no_j].x > 0.85)
    # a ponta física da viga não muda: só o nó a que o trecho rígido chega
    assert A + off[v1[0].offset_i].vetor[0] == pytest.approx(off0[ref.offset_i].vetor[0], abs=1e-6)
    for z in (H, 2 * H):
        centro = [n.id for n in snap.nos if abs(n.x) < 1e-6 and abs(n.y) < 1e-6 and abs(n.z - z) < 1e-6
                  and any(o.motivo == "pilar" for o in n.origem)]
        elos = [b for b in snap.barras if b.tipo == "elo_rigido" and set(centro) & {b.no_i, b.no_j}]
        assert len(centro) == 1 and len(elos) == 1
    base = [b for b in snap.barras if b.tipo == "elo_rigido" and b.origem[0].motivo == "vi_faixa_pilar" and nos[b.no_i].z < 1e-6]
    assert len(base) == 2                                            # na base, a seção inteira


def test_criterio_desligado_e_sem_a_opcao_fica_a_barra_unica():
    for k in ({"ligado": 0.0}, {"parede": "Não"}):
        snap, _nos, pid = _vi(**k)
        assert not _faixas(snap, pid) and not _horizontais(snap)


def test_uma_faixa_so_sem_a_mola_p1():
    """OBRA-7, P7 (40 × 95, «DSC 1» de uma faixa): sem ligação tipo 7 no .GRE, a viga e a laje vão por RIGID ao nó dele."""
    snap, nos, pid = _vi(b=0.70)
    assert len(_faixas(snap, pid)) == 2 and not _horizontais(snap)
    chegam = [b for b in snap.barras if b.origem and b.origem[0].motivo == "trecho_viga"
              and abs(nos[b.no_i].x) < 1e-6 and abs(nos[b.no_i].y) < 1e-6 and nos[b.no_i].z > 0]
    assert chegam and all(b.mola_i is None for b in chegam)
    assert not [b for b in snap.barras if b.origem and b.origem[0].motivo == "vi_laje_pilar_p1" and b.origem[0].elemento_id == pid]


def test_mudanca_de_secao_liga_as_faixas_de_cima_as_de_baixo():
    """1,70 embaixo (centros ±0,425) e 1,20 em cima (±0,30): cada faixa de cima vai por elo à mais perto, do seu lado."""
    snap, nos, _pid = _vi(b_cima=1.20)
    elos = [(nos[b.no_i], nos[b.no_j]) for b in snap.barras if b.tipo == "elo_rigido" and b.origem[0].motivo == "vi_faixa_pilar"
            and abs(nos[b.no_i].z - H) < 1e-6]
    pares = {tuple(sorted((round(a.x, 3), round(c.x, 3)))) for a, c in elos if abs(a.x) > 1e-6 and abs(c.x) > 1e-6}
    assert pares == {(-0.425, -0.30), (0.30, 0.425)}


def test_pilar_girado():
    snap, nos, pid = _vi(giro=math.pi / 2, viga=False)
    assert {(round(nos[b.no_i].x, 6), round(nos[b.no_i].y, 6)) for b in _faixas(snap, pid)} == {(0.0, -A), (0.0, A)}


def _barra(k, nos, i, j, ea, ei):
    """Soma a rigidez da barra plana (u, w, θ) de i a j na matriz k."""
    (x0, z0), (x1, z1) = nos[i], nos[j]
    L = math.hypot(x1 - x0, z1 - z0)
    c, s = (x1 - x0) / L, (z1 - z0) / L
    a, b, d, e, f = ea / L, 12 * ei / L ** 3, 6 * ei / L ** 2, 4 * ei / L, 2 * ei / L
    kl = np.array([[a, 0, 0, -a, 0, 0], [0, b, d, 0, -b, d], [0, d, e, 0, -d, f],
                   [-a, 0, 0, a, 0, 0], [0, -b, -d, 0, b, -d], [0, d, f, 0, -d, e]])
    r = np.array([[c, s, 0], [-s, c, 0], [0, 0, 1]])
    t = np.block([[r, np.zeros((3, 3))], [np.zeros((3, 3)), r]])
    gl = [3 * i, 3 * i + 1, 3 * i + 2, 3 * j, 3 * j + 1, 3 * j + 2]
    k[np.ix_(gl, gl)] += t.T @ kl @ t


def _plano(e, p):
    """(recalque, giro) do topo da faixa da direita com P para baixo nela: dois lances em balanço."""
    n = 11
    nos = [(s * A, k * H / 5) for s in (-1, 1) for k in range(n)]
    k = np.zeros((66, 66))
    for c in range(2):
        for q in range(n - 1):
            _barra(k, nos, c * n + q, c * n + q + 1, e * W * T, e * T * W ** 3 / 12)
    for lance in range(2):
        for q in range(6):
            _barra(k, nos, 5 * lance + q, n + 5 * lance + q, e * T * H / 6, e * T * (H / 6) ** 3 / 12)
    livres = [g for g in range(66) if g // 3 not in (0, n)]
    f = np.zeros(66)
    f[3 * (2 * n - 1) + 1] = -p
    u = np.zeros(66)
    u[livres] = np.linalg.solve(k[np.ix_(livres, livres)], f[livres])
    return u[3 * (2 * n - 1) + 1], u[3 * (2 * n - 1) + 2]


def _com_forca(snap, no, forca):
    return ct.com_hash(dataclasses.replace(snap, casos=snap.casos + (ct.CasoAnalise("Teste", "ELS"),),
                                           cargas_nodais=(ct.CargaNodal("N-teste", "Teste", no, forca, (0.0, 0.0, 0.0), ()),)))


def test_carga_na_faixa_estatica_e_rigidez():
    snap, nos, _pid = _vi(so_p1=True)
    snap = dataclasses.replace(snap, vinculos=tuple(dataclasses.replace(v, restricoes=(True,) * 6, molas=()) for v in snap.vinculos))
    topo = next(n.id for n in snap.nos if abs(n.x - A) < 1e-6 and abs(n.z - 2 * H) < 1e-6)
    snap = _com_forca(snap, topo, (0.0, 0.0, -100.0))
    r = ss.resolver_snapshot(snap, "Teste")
    es = cbn.esforcos_de_pilares(snap, {"Teste": r}, [TESTE])
    # estática: N = 100 kN e M em torno de y = r × F = 0,425·100 (x = +0,425, força para baixo) em toda a altura; só base e topo
    assert len(es) == 4 and {x.estacao for x in es} == {"base", "topo"}
    for x in es:
        if x.estacao == "base":
            assert (x.N, x.Vx, x.Vy) == pytest.approx((100.0, 0.0, 0.0), abs=1e-5)
            assert (abs(x.My), x.Mx) == pytest.approx((42.5, 0.0), abs=1e-5)
    w, giro = _plano(r.modulos[_faixas(snap, _pid)[0].material_id][0], 100.0)
    d = r.deslocamentos[topo]
    assert d[2] == pytest.approx(w, rel=1e-4) and abs(d[4]) == pytest.approx(abs(giro), rel=1e-4)


def test_peso_do_pilar_inteiro_nas_faixas():
    proj, ed = _predio(so_p1=True)
    snap = modelo_vi.incorporar_lajes(proj, ed, cargas.carregar_portico(proj, ed, portico.gerar(proj, ed)), grelhas=[])
    ids = {b.id for b in snap.barras}
    pp = [c for c in snap.cargas if c.caso == "PP"]
    comp = {b.id: 0.648 for b in _faixas(snap, ed.pilares[0].id)}
    assert all(c.barra_id in ids for c in snap.cargas)
    assert -sum(c.q[2] * comp[c.barra_id] for c in pp) == pytest.approx(25.0 * 1.70 * 0.25 * 2 * H, rel=1e-6)


def test_secao_inteira_do_lance_pelas_faixas():
    """Parede 0,25 × 1,70 girada de 30°: I forte = 0,25·1,70³/12 e fraca = 1,70·0,25³/12 no eixo da parede; em x e y
    globais, ∫x² = If·cos² + Iw·sen², ∫y² = If·sen² + Iw·cos² e ∫xy = (If − Iw)·sen·cos."""
    from estructo.analitico.pilar_em_faixas import secao_do_lance, tensor_das_faixas
    snap, _nos, pid = _vi(giro=math.radians(30), viga=False)
    bs = [b for b in _faixas(snap, pid)]
    bs = [b for b in bs if b.origem[0].intervalo == bs[0].origem[0].intervalo and b.origem[0].ocorrencia == bs[0].origem[0].ocorrencia
          and abs(_nos[b.no_i].z - _nos[bs[0].no_i].z) < 1e-6]
    forte, fraca, c, s = T * 1.7 ** 3 / 12, 1.7 * T ** 3 / 12, math.cos(math.radians(30)), 0.5
    assert tensor_das_faixas(snap, bs) == pytest.approx((forte * s * s + fraca * c * c, forte * c * c + fraca * s * s,
                                                         (forte - fraca) * s * c), rel=1e-6)
    assert dict(next(x for x in snap.secoes if x.id == secao_do_lance(bs[0])).dimensoes) == {"b": 1.7, "h": 0.25}


def test_bloco_com_dois_pilares_recebe_a_acao_da_parede():
    """D-1964: P1 (faixas) e P2 no mesmo bloco, apoio único. A ação de cada um sai do equilíbrio do nó da base dele: a soma é
    a reação total, e a do P1 é o N da base do lance."""
    from estructo.analitico import transferencia
    proj, ed = _predio()
    p1, p2 = ed.pilares[:2]
    ed.pavimentos[0].blocos.append(el.BlocoEstacas("B1", origem=(0.0, 0.0), contorno=[(-1.5, -1), (7, -1), (7, 1), (-1.5, 1)],
                                                   pilares=[p1.id, p2.id]))
    s = transferencia.transferir_edificio(proj, ed, cargas.carregar_portico(proj, ed, portico.gerar(proj, ed))).portico
    r = {"PP": ss.resolver_snapshot(s, "PP")}
    pp = [cbn.CombinacaoAnalise("PP", "característica", (("PP", 1.0),))]
    a = cbn.acoes_na_fundacao(s, r, pp)["PP"]
    assert sum(v.N for v in a.values()) == pytest.approx(sum(x[2] for x in r["PP"].reacoes.values()), rel=1e-6)
    for p in (p1, p2):
        base = next(e for e in cbn.esforcos_de_pilares(s, r, pp) if e.pilar == p.id and e.estacao == "base" and e.cota < 0.1)
        assert (a[p.id].N, a[p.id].Mx, a[p.id].My) == pytest.approx((base.N, base.Mx, base.My), abs=1e-5)


def test_tirante_segue_uma_barra_biarticulada():
    """D-1813: em pedaços, com a articulação em cada um, a matriz ficaria singular."""
    proj, ed = _predio()
    ed.pilares[0].trabalho = "Só tração (tirante)"
    snap = modelo_vi.incorporar_lajes(proj, ed, cargas.carregar_portico(proj, ed, portico.gerar(proj, ed)))
    assert not _faixas(snap, ed.pilares[0].id)
    assert max(abs(c) for d in ss.resolver_snapshot(snap, "PP").deslocamentos.values() for c in d[:3]) < 0.05


def test_peca_pre_moldada_segue_articulada_no_apoio():
    """PRE.6b: o offset da ponta mantém o motivo «apoio da peça», pelo qual a carga da laje entra na peça."""
    from estructo.analitico import transferencia
    from estructo.analitico.apoio_da_peca import MOTIVO_APOIO_DA_PECA
    from tests import test_apoio_rigido_pre6b as pre
    v_pontas = {}
    for ligado in (0.0, 1.0):
        proj, ed, viga = pre._com_laje()
        ed.modelo_estrutural = "VI"
        pre._criterio(proj, ed, "portico_vi_pilar_em_faixas", ligado)
        for q in ed.pilares:
            q.pilar_parede = "Inércia à torção aproximada"
        s = transferencia.transferir_edificio(proj, ed, cargas.carregar_portico(proj, ed, portico.gerar(proj, ed))).portico
        off = {o.id: o.motivo for o in s.offsets}
        bs = sorted((b for b in s.barras if b.tipo == "portico" and b.origem[0].elemento_id == viga.id
                     and b.origem[0].papel == "barra"), key=lambda b: b.origem[0].intervalo)
        assert off[bs[0].offset_i] == off[bs[-1].offset_j] == MOTIVO_APOIO_DA_PECA
        f = ss.resolver_snapshot(s, "PP").esforcos
        v_pontas[ligado] = (f[bs[0].id][2], f[bs[-1].id][8])
    assert v_pontas[1.0] == pytest.approx(v_pontas[0.0], rel=0.01)


def test_parede_que_nasce_em_viga_mantem_o_no_do_superelemento():
    """D-2440: a viga de transição reconhece-se pelo nó da base do pilar que nasce nela, também com ele em faixas."""
    from tests import test_portico_vi_transicao_no_do_superelemento_d2440 as tr
    avisos = []
    for ligado in (0.0, 1.0):
        proj, ed, _tra = tr._caso(True)
        pn = next(p for p in ed.pilares if p.nome == "PN")
        pn.pilar_parede = "Inércia à torção aproximada"
        for lc in pn.lances:
            lc.b, lc.h = 1.70, 0.25
        proj.criterios.append(Criterio("portico_vi_pilar_em_faixas", ligado, "edifício", ed.id))
        s = modelo_vi.incorporar_lajes(proj, ed, portico.gerar(proj, ed))
        assert bool(_faixas(s, pn.id)) == bool(ligado)
        avisos.append([d.mensagem for d in s.diagnosticos if d.codigo == "VI-TRANSICAO-SUPER"])
    assert avisos[0] and avisos[1] == avisos[0]


def test_puncao_pelo_portico_soma_as_faixas():
    """D-2739: a reação do pilar na laje é o salto dos esforços do pilar no piso. Nas faixas, as horizontais e os níveis do
    meio do lance equilibram-se sozinhos: a soma das pontas dá o salto de N, Mx e My da seção inteira."""
    from estructo.puncao import do_portico
    proj, ed = _predio(viga=False)
    for pav in ed.pavimentos[1:]:
        pav.lajes.append(el.Laje("L1", contorno=[(-1.5, -1.0), (7.0, -1.0), (7.0, 6.0), (-1.5, 6.0)], espessura=0.20))
    s = modelo_vi.incorporar_lajes(proj, ed, cargas.carregar_portico(proj, ed, portico.gerar(proj, ed)))
    pid, piso = ed.pilares[0].id, ed.pavimentos[1].id
    assert _faixas(s, pid)
    s = dataclasses.replace(s, cargas_nodais=(ct.CargaNodal("Q", "PP", next(
        b.no_i for b in s.barras if b.tipo == "grelha_laje" and abs(s.no(b.no_i).z - H) < 1e-6 and s.no(b.no_i).x > 1.5),
        (0.0, 0.0, -80.0), (0.0, 0.0, 0.0), ()),))
    r = ss.resolver_snapshot(s, "PP")
    f, mx, my = do_portico.reacao_do_pilar(r, do_portico._pontas(s, {pid})[piso, 1, pid], (0.0, 0.0))
    es = [e for e in cbn.esforcos_de_pilares(s, {"PP": r}, [cbn.CombinacaoAnalise("PP", "característica", (("PP", 1.0),))])
          if e.pilar == pid and abs(e.cota - H) < 1e-6]
    topo, base = next(e for e in es if e.estacao == "topo"), next(e for e in es if e.estacao == "base")
    assert abs(f) > 10.0 and abs(my) > 1.0
    assert abs(f) == pytest.approx(abs(topo.N - base.N), rel=1e-6)
    assert (abs(mx), abs(my)) == pytest.approx((abs(topo.Mx - base.Mx), abs(topo.My - base.My)), abs=1e-4)
