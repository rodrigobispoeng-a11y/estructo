"""D-2468 (VI.11e3d5): faixas do negativo de continuidade das maciças como as FAN do TQS.

Oráculos:
1. Conta à mão com seis linhas de 0,50 m (pct 50/20/50/20, sem piso), momentos 1, 4, 6, 9, 5, 1 e comprimentos 3, 2, 2, 2, 2, 3:
   C̄ = 14/6 = 2,3333; limite 2,80 → a primeira e a última saem. No meio, M̄ = 24/4 = 6; limite 7,2 → a linha de 9 é o pico;
   lado esquerdo (4 + 6)/2 = 5; direito 5. Com piso 4,6: M̄ = (4,6 + 6 + 9 + 5)/4 = 6,15; esquerda (4,6 + 6)/2 = 5,3.
   Com o pico em 7,1 (limite 1,2 × 22,1/4 = 6,63 → ainda separa) e em 6,2 (limite 1,2 × 5,3 = 6,36 → uma faixa de 5,3).
2. Faixas gravadas pelo TQS V25 na Cobertura da EST-OP-LAJES (momentos característicos das linhas lidos no .WOD, tf·m/m, e
   os Mk das FAN): L1–L4 e L2–L5. As linhas estão em `L1_L4` e `L2_L5`; o Md,mín característico é 0,3594.
3. Laje inteira (Cobertura da EST-OP-LAJES resolvida aqui): Md das faixas das pontas e do pico do TQS (tolerância de 2 %, a dos
   esforços da obra-padrão) e a média das linhas da L2–L5 (idem).
"""
from __future__ import annotations

import pytest

from estructo import criterios as cr
from estructo.lajes import dimensionamento as dm
from estructo.lajes import faixas as fx
from estructo.lajes import faixas_apoio as fap

G = 9.80665
PCT = fap.Percentuais()
L1_L4 = [0.383, 0.489, 0.566, 0.614, 0.635, 0.637, 0.619, 0.580, 0.518, 0.435, 0.337, 0.294]
L2_L5 = [0.261, 0.350, 0.426, 0.484, 0.520, 0.536, 0.535, 0.517, 0.478, 0.417, 0.337, 0.246]
PISO = 0.3594


def _linhas(ms, cs, b=0.5):
    return [fx.Faixa("x", (i + 0.5) * b, b, m, comprimento=c) for i, (m, c) in enumerate(zip(ms, cs, strict=True))]


def _resumo(ap):
    return [(len(z.linhas), pytest.approx(z.md), z.tipo) for z in ap.faixas]


def test_conta_a_mao():
    cs = [3, 2, 2, 2, 2, 3]
    ap = fap.agrupar(_linhas([1, 4, 6, 9, 5, 1], cs), PCT)
    assert ap.c_lim == pytest.approx(2.80)
    assert _resumo(ap) == [(1, 1.0, "média"), (2, 5.0, "média"), (1, 9.0, "pico"), (1, 5.0, "média"), (1, 1.0, "média")]
    assert ap.md == 9.0 and ap.faixas[2].m_lim == pytest.approx(7.2)
    com_piso = fap.agrupar(_linhas([1, 4, 6, 9, 5, 1], cs), PCT, piso=4.6)
    assert com_piso.faixas[1].md == pytest.approx(5.3) and com_piso.faixas[2].media == pytest.approx(6.15)
    assert com_piso.faixas[0].md == pytest.approx(1.0)               # nunca acima do maior momento da faixa
    assert len(fap.agrupar(_linhas([1, 4, 6, 7.1, 5, 1], cs), PCT).faixas) == 5
    junta = fap.agrupar(_linhas([1, 4, 6, 6.2, 5, 1], cs), PCT)
    assert _resumo(junta) == [(1, 1.0, "média"), (4, 5.3, "média"), (1, 1.0, "média")]


def test_percentual_1_governa_sobre_a_media():
    # %M1 = 90 %: M̄ = 0,9 × 9 = 8,1 > média 6; limite 9,72: nada se separa e a faixa leva 8,1
    ap = fap.agrupar(_linhas([4, 6, 9, 5], [2, 2, 2, 2]), fap.Percentuais(m1=0.9))
    assert _resumo(ap) == [(4, 8.1, "média")]


def test_medias_das_faixas_gravadas_pelo_tqs():
    def media(ms):
        (z,) = fap.agrupar(_linhas(ms, [2] * len(ms), 0.35), fap.Percentuais(m2=1.0), PISO).faixas
        return z.md
    assert media(L1_L4[:4]) == pytest.approx(0.5131, abs=5e-4)
    assert media(L1_L4[6:]) == pytest.approx(0.4787, abs=5e-4)
    assert media(L2_L5) == pytest.approx(0.4461, abs=5e-4)


def test_limite_de_20_por_cento_nas_linhas_do_tqs():
    """A regra lida (20 %) fecha na L1–L4; na L2–L5 o pico passa do limite por 0,2 % e se separa, a favor da segurança
    (o TQS deixou uma faixa só). Diferença registrada na D-2468; o percentual não se ajusta. À mão: média com piso =
    (4 × 0,3594 + 0,426 + 0,484 + 0,520 + 0,536 + 0,535 + 0,517 + 0,478 + 0,417)/12 = 0,44588; 1,2 × = 0,53506;
    0,536/0,53506 = 1,0018."""
    a = fap.agrupar(_linhas(L1_L4, [2.13] * 12, 0.35), PCT, PISO)
    assert [len(z.linhas) for z in a.faixas] == [4, 2, 6]
    b = fap.agrupar(_linhas(L2_L5, [2.15] * 12, 0.35), PCT, PISO)
    pico = next(z for z in b.faixas if z.tipo == fap.PICO)
    assert pico.md == pytest.approx(0.536) and max(L2_L5) / pico.m_lim == pytest.approx(1.0018, abs=2e-4)


def test_linhas_das_duas_lajes():
    a = [fx.Faixa("x", 0.5, 0.5, 3.0, comprimento=1.0), fx.Faixa("x", 1.0, 0.5, 2.0, comprimento=1.1)]
    b = [fx.Faixa("x", 0.5, 0.5, 4.0, comprimento=0.9), fx.Faixa("x", 1.5, 0.5, 1.0, comprimento=0.8)]
    ls = fap.linhas_do_apoio(a, b)
    assert [(f.coord, f.m, pytest.approx(f.comprimento)) for f in ls] == [(0.5, 4.0, 1.9), (1.0, 2.0, 1.1), (1.5, 1.0, 0.8)]


def test_trecho_negativo_da_linha():
    from estructo.lajes.esforcos import _trecho_negativo
    # +4 em 0,5 e −1 em 1,0: zero a 0,5 + 0,5·4/5 = 0,9; a tração que volta depois de uma barra sem ela não conta
    assert _trecho_negativo({0.0: 5.0, 0.5: 4.0, 1.0: -1.0, 1.5: -2.0, 2.0: 0.3}) == pytest.approx(0.9)
    assert _trecho_negativo({0.0: -0.1, 0.1: 2.0, 0.6: -2.0}) == pytest.approx(0.35)      # canto: o eixo sem tração
    assert _trecho_negativo({0.0: 1.0, 0.5: 1.0}) == 0.5 and _trecho_negativo({}) == 0.0
    # linha x = 4,90 da L1 no apoio L1–L4 (TQS, mtf·m por barra): o nó a 0,45 (−4) não interrompe; zero a 1,5 + 0,35·4/12
    canto = {0.2: 13, 0.21: 31, 0.45: -4, 0.8: 39, 1.15: 17, 1.5: 4, 1.85: -8, 2.2: -18}
    assert _trecho_negativo(canto) == pytest.approx(1.5 + 0.35 * 4 / 12)
    # linha y = 2,45 da L2 no apoio L1–L2: a tração junto do furo (2,0 m) não é do apoio; zero a 0,95 + 0,35·7/38
    furo = {0.0: 208, 0.25: 142, 0.6: 65, 0.95: 7, 1.3: -31, 1.65: -42, 2.0: 9, 2.2: 7}
    assert _trecho_negativo(furo) == pytest.approx(0.95 + 0.35 * 7 / 38)


def _camada(md):
    from test_lajes_faixas_tqs_d2463 import _painel, _par
    p = _painel()
    return dm.dimensionar_continuidade(p, "x1", md, p, "x0", 0.0, _par(camadas_tqs=True, minima_md_min_tqs=True))


def test_lados_so_se_separam_com_largura_e_economia():
    ls = _linhas([1, 5, 6, 9, 5, 1], [3, 2, 2, 2, 2, 3])
    ap = fap.agrupar(ls, PCT)
    cam = _camada(ap.md)
    fap.homogeneizar(ap, cam, _camada, 1.0, 0.10)
    assert set(ap.lados) == {"antes", "depois"}
    ts = ap.trechos()
    assert [(n, len(x)) for n, x, _a, _b in ts] == [("antes", 3), ("", 1), ("depois", 2)]
    assert [(a, b) for _n, _x, a, b in ts] == [pytest.approx(v) for v in ((0.0, 1.5), (1.5, 2.0), (2.0, 3.0))]
    assert ap.lados["antes"].md == pytest.approx(5.5)
    estreito = fap.agrupar(ls, PCT)
    fap.homogeneizar(estreito, cam, _camada, 1.2, 0.10)                 # o lado direito tem 1,0 m
    assert set(estreito.lados) == {"antes"}
    assert [(n, len(x)) for n, x, _a, _b in estreito.trechos()] == [("antes", 3), ("", 3)]
    caro = fap.agrupar(ls, PCT)
    fap.homogeneizar(caro, cam, _camada, 1.0, 0.90)
    assert not caro.lados and "economizaria" in caro.motivo and len(caro.trechos()) == 1


@pytest.fixture(scope="module")
def cobertura(lajes_padrao_tqs_d2463):
    from estructo.lajes import processamento as pl
    from tools.obra_padrao_lajes_tqs import projeto_lajes
    proj = projeto_lajes()
    ed = proj.edificios[0]
    pav = next(p for p in ed.pavimentos if p.nome == "Cobertura")
    res = pl.processar_pavimento(proj, ed, pav.id)
    assert all(lp.erro is None for lp in res.lajes.values())
    return res


def _apoio(res, a, b):
    for lp in res.lajes.values():
        for lado, ap in lp.momentos.apoios.items():
            if {lp.nome, lp.painel.apoios[lado].vizinha} == {a, b}:
                return lp, lado, ap
    raise AssertionError((a, b))


# apoio, (Mk da faixa da primeira linha, do pico, da última) gravados pelo TQS, tf·m/m
@pytest.mark.parametrize("a, b, primeira, pico, ultima", [
    ("L1", "L4", 0.3481, 0.6374, 0.1107), ("L1", "L2", 0.3223, 0.5939, 0.1079), ("L2", "L3", 0.3437, 0.5947, 0.1165),
    ("L3", "L6", 0.1080, 0.6383, 0.3538), ("L4", "L5", 0.1445, 0.5903, 0.3448), ("L5", "L6", 0.1448, 0.5906, 0.3792)])
def test_faixas_da_cobertura_como_o_tqs(cobertura, a, b, primeira, pico, ultima):
    _lp, _lado, ap = _apoio(cobertura, a, b)
    # as pontas saem pelo comprimento, uma linha cada uma; na L1–L4 a penúltima (2,80 m) passa do limite (2,78 m) por menos
    # de 1 % e sai junto, com o momento dela governando a faixa (diferença registrada na D-2468)
    assert len(ap.faixas[0].linhas) == 1 and len(ap.faixas[-1].linhas) == (2 if (a, b) == ("L1", "L4") else 1)
    assert ap.faixas[0].linhas[0].comprimento > ap.c_lim and ap.faixas[-1].linhas[0].comprimento > ap.c_lim
    assert ap.md == pytest.approx(1.4 * G * pico, rel=0.02)
    # na ponta de menor momento a referência é absoluta: 2 % do pico do apoio
    assert ap.faixas[0].linhas[0].m == pytest.approx(1.4 * G * primeira, abs=0.02 * ap.md)
    assert ap.faixas[-1].linhas[-1].m == pytest.approx(1.4 * G * ultima, abs=0.02 * ap.md)


def test_l2_l5_media_das_linhas_internas(cobertura):
    """O TQS deixou o apoio numa faixa só com a média. Aqui o pico fica a menos de 1 % do limite de 20 %, de um lado ou do
    outro conforme a obra seja a lançada ou a importada: o teste confere as pontas e a média, não o corte."""
    _lp, _lado, ap = _apoio(cobertura, "L2", "L5")
    linhas = [f for z in ap.faixas for f in z.linhas]
    assert len(ap.faixas[0].linhas) == len(ap.faixas[-1].linhas) == 1
    (interna,) = fap.agrupar(linhas[1:-1], fap.Percentuais(m2=1.0, c2=9.0), ap.piso).faixas
    assert interna.md == pytest.approx(1.4 * G * 0.4461, rel=0.02)
    assert max(f.m for f in linhas) == pytest.approx(1.2 * interna.md, rel=0.01)


def test_detalhe_segue_as_faixas(cobertura):
    lp, lado, ap = _apoio(cobertura, "L1", "L2")
    regs = [r for r in fx.desenho_da_laje(lp, 0.35, cobertura.lajes) if r.chave == lado and r.negativo]
    assert len(regs) == 1 + len(ap.lados) and {r.separada for r in regs} == {True, False}
    pos = [(p, f) for p in lp.armacao.posicoes for f in p.faixas
           if p.papel == dm.NEGATIVA_CONTINUIDADE and f.chave == lado]
    assert len(pos) == len(regs)
    for p, _f in pos:
        assert p.trechos == pos[0][0].trechos                           # a mesma barra, só repartida na largura
    assert {(p.bitola, p.espacamento) for p, _f in pos} == {(r.bitola, r.espacamento) for r in regs}
    # barra a barra: a armadura de cada trecho cobre o Md da faixa
    assert all(r.as_efetiva >= r.as_ - 1e-9 for r in regs)
    # a faixa aparece também na planta da vizinha, uma vez
    viz = cobertura.lajes[lp.painel.apoios[lado].vizinha_id]
    assert sum(r.laje_id == lp.laje_id and r.chave == lado for r in fx.desenho_da_laje(viz, 0.35, cobertura.lajes)) == len(regs)


def test_memoria_mostra_as_faixas(cobertura):
    from estructo.lajes.memoria import memoria_laje
    lp, _lado, _ap = _apoio(cobertura, "L1", "L2")
    texto = "\n".join(linha for item in memoria_laje(lp, cobertura.lajes) for linha in item.linhas)
    assert "D-2468" in texto and "zona do pico" in texto and "lados separados" in texto and "D-443" not in texto


def test_criterios_como_os_do_tqs(lajes_padrao_tqs_d2463):
    v = {k: cr.valor_efetivo(f"lajes_faixas_negativas_{k}", [], "NBR 6118:2023").valor
         for k in ("tqs", "pm1", "pm2", "pc1", "pc2")}
    assert v == {"tqs": True, "pm1": 0.50, "pm2": 0.20, "pc1": 0.50, "pc2": 0.20}


def test_planta_cota_a_largura_de_cada_faixa(lajes_padrao_tqs_d2463):
    """Na planta, cada faixa com a cota da largura dela: as faixas do mesmo apoio somam o vão livre (4,85 m, de face a face
    das vigas de 15 cm), e nenhuma linha de faixa fica em cima de uma barra paralela (menos de 2 mm no papel)."""
    from estructo.aplicacoes import laje_desenho as ld
    from tools.obra_padrao_lajes_tqs import projeto_lajes
    proj = projeto_lajes()
    ed = proj.edificios[0]
    pav = next(p for p in ed.pavimentos if p.nome == "Cobertura")
    docs, _avisos = ld.documentos(proj, ed, pavimentos={pav.id})
    (doc,) = [d for d in docs if "egativa" in d.nome]
    ferros = [o.ferro for o in doc.objetos if o.ferro is not None and not o.ferro.so_relacao]
    das_faixas = [f for f in ferros if getattr(f, "faixa_da_regiao", False)]
    assert das_faixas
    por_viga: dict = {}
    for f in das_faixas:
        (xa, ya), (xb, yb) = ld._reta(f)
        k = 0 if abs(ya - yb) < abs(xa - xb) else 1
        lo, hi = sorted((f.faixa[0][1 - k], f.faixa[1][1 - k]))
        por_viga.setdefault((k, round((xa + xb) / 2 if k == 0 else (ya + yb) / 2, 2), int(lo // 5.0)), []).append((lo, hi))
        u = f.faixa[0][k]
        for g in ferros:
            a, b = ld._reta(g)
            if g is f or abs(a[k] - b[k]) > 1e-6 or abs(a[k] - u) >= 0.10:
                continue
            assert min(max(a[1 - k], b[1 - k]), hi) - max(min(a[1 - k], b[1 - k]), lo) <= 0.10, (f.marca, g.marca)
    for faixas in por_viga.values():
        assert len(faixas) > 1
        assert sum(b - a for a, b in faixas) == pytest.approx(4.85, abs=0.005)


def test_linha_da_ponta_sem_tracao_nao_deixa_trecho_sem_barra(cobertura):
    """Revisão de 22/12/2026: sem tração em cima, a linha da ponta não entra nas faixas; a armadura do lado continua até a
    face da viga."""
    import copy
    lp, lado, ap = _apoio(cobertura, "L1", "L2")
    lp2 = copy.deepcopy(lp)
    novo = lp2.momentos.apoios[lado]
    novo.faixas = novo.faixas[1:]
    assert novo.principal > 0 and novo.trechos()[0][2] > 0.5
    regs = sorted((r for r in fx.desenho_da_laje(lp2, 0.35, cobertura.lajes) if r.chave == lado and r.negativo),
                  key=lambda r: r.intervalos[1][0])
    face0, face1 = lp.painel.faces("y")
    assert (regs[0].intervalos[1][0], regs[-1].intervalos[1][1]) == (pytest.approx(face0), pytest.approx(face1))
    for a, b in zip(regs, regs[1:]):
        assert a.intervalos[1][1] == pytest.approx(b.intervalos[1][0])
