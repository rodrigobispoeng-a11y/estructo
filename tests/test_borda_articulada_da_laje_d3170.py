"""D-3170 (VI.11h6): lado da laje com apoio articulado imposto («APO» do LDF do TQS).

Oráculo de campo: FOR0009M.GRE do TQS V26 da OBRA-8 (só no material privado): as barras da L603 que chegam ao lado «8 APO 9» levam o código 000020
(rótula na ponta de lá) e a flecha tem um bico sobre a viga; a L602, do outro lado, não leva.

Caso à mão: faixa de duas lajes maciças de 4,00 m (12 cm) sobre três vigas em x = 0, 4 e 8, com a viga do meio apoiada em pilares nas pontas. Com o
lado da L1 sobre a viga do meio articulado, nenhuma barra da L1 tem momento ali. No peso próprio, q = 25 · 0,12 = 3,0 kN/m²."""
import pytest

from estructo.analitico import grelha
from estructo.analitico.solver import snapshot as ss
from estructo.modelo import Edificio, Pavimento, Projeto
from estructo.modelo import elementos as el
from tests.test_grelha_pavimento import _pilar

MEIO, LARGURA = 4.0, 6.0


def _caso(articulada):
    ed = Edificio("Borda", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                      Pavimento("Cobertura", 3.0, 3.0, "Cobertura")])
    proj = Projeto(edificios=[ed])
    fund, cob = ed.pavimentos
    n = 0
    for k, x in enumerate((0.0, MEIO, 2 * MEIO), start=1):
        for y in (0.0, LARGURA / 2, LARGURA):
            n += 1
            _pilar(ed, f"P{n}", x, y, fund, fund)
        cob.vigas.append(el.Viga(f"V{k}", b=0.20, h=0.60, pontos=[(x, 0.0), (x, LARGURA)]))
    for nome, x0 in (("L1", 0.0), ("L2", MEIO)):
        cob.lajes.append(el.Laje(nome, contorno=[(x0, 0.0), (x0 + MEIO, 0.0), (x0 + MEIO, LARGURA), (x0, LARGURA)], espessura=0.12))
    if articulada:
        cob.lajes[0].bordas_articuladas = [[(MEIO, 0.0), (MEIO, LARGURA)]]
    return proj, ed, cob


def _momentos_no_meio(s, r, laje):
    """|M| na ponta das barras em x da laje que está sobre o eixo da viga do meio."""
    nos = {n.id: n for n in s.nos}
    saida = []
    for b in s.barras:
        if b.tipo != "grelha_laje" or b.origem[0].elemento_id != laje.id or abs(nos[b.no_i].y - nos[b.no_j].y) > 1e-6:
            continue
        for no, k in ((b.no_i, 4), (b.no_j, 10)):
            if abs(nos[no].x - MEIO) < 1e-6:
                saida.append(abs(r.esforcos[b.id][k]))
    return saida


def test_a_barra_da_laje_marcada_chega_sem_momento_e_a_da_outra_nao_tem_rotula():
    proj, ed, cob = _caso(True)
    s = grelha.carregada(proj, ed, cob.id, 1, 0)
    assert s.erros == []
    r = ss.resolver_snapshot(s, "PP")
    m = _momentos_no_meio(s, r, cob.lajes[0])
    assert len(m) > 10 and max(m) < 1e-6
    rotuladas = {b.origem[0].elemento_id for b in s.barras if b.tipo == "grelha_laje" and (b.liberacoes_i[4] or b.liberacoes_j[4])}
    assert rotuladas == {cob.lajes[0].id}


def test_sem_a_marca_a_laje_e_continua():
    proj, ed, cob = _caso(False)
    s = grelha.carregada(proj, ed, cob.id, 1, 0)
    r = ss.resolver_snapshot(s, "PP")
    assert min(_momentos_no_meio(s, r, cob.lajes[0])) > 0.05
    assert not any(b.liberacoes_i[4] or b.liberacoes_j[4] for b in s.barras if b.tipo == "grelha_laje")


def _momento_da_secao(s, r, laje, x):
    """Soma dos momentos das barras em x da laje no corte x, somados em toda a largura (kN·m): equilíbrio da metade da laje."""
    nos, total = {n.id: n for n in s.nos}, 0.0
    for b in s.barras:
        a, c = nos[b.no_i].x, nos[b.no_j].x
        if b.tipo == "grelha_laje" and b.origem[0].elemento_id == laje.id and abs(nos[b.no_i].y - nos[b.no_j].y) < 1e-6 and min(a, c) < x <= max(a, c):
            f, t = r.esforcos[b.id], abs(x - a) / abs(c - a)
            total += -f[4] * (1 - t) + f[10] * t if c > a else f[4] * (1 - t) - f[10] * t
    return abs(total)


def test_momento_total_do_vao_fecha_com_a_estatica():
    """No meio do vão, M = q·b·L²/8 − (M na borda de fora + M na viga do meio) / 2. Com o lado do meio articulado e a borda de fora quase solta
    (ponta de 1 cm com 1/40 da inércia), fica entre 80 % e 100 % de 3,0 · 6 · 16 / 8 = 36 kN·m; contínua, abaixo disso."""
    vao = {}
    for articulada in (False, True):
        proj, ed, cob = _caso(articulada)
        s = grelha.carregada(proj, ed, cob.id, 1, 0)
        vao[articulada] = _momento_da_secao(s, ss.resolver_snapshot(s, "PP"), cob.lajes[0], 2.0)
    assert vao[False] < 0.95 * vao[True]
    assert 0.80 * 36.0 < vao[True] < 1.02 * 36.0


def test_lado_sem_viga_nem_apoio_nao_recebe_rotula():
    """Bordo livre marcado por engano: a ponta só chega a barras de laje e fica como estava."""
    proj, ed, cob = _caso(False)
    cob.lajes[0].bordas_articuladas = [[(0.0, 0.0), (MEIO, 0.0)]]
    s = grelha.gerar(proj, ed, cob.id, 1)
    assert not any(b.liberacoes_i[4] or b.liberacoes_j[4] for b in s.barras if b.tipo == "grelha_laje")


def test_a_marca_do_ldf_vai_ao_lado_que_comeca_no_vertice():
    from tests.test_grelha_base_elastica_be1 import FUND, _importar
    linha = next(x for x in FUND.splitlines() if "GRE" in x)
    assert " LIV" in linha
    _proj, e = _importar(FUND.replace(linha, linha.replace(" LIV", " APO", 1)))
    laje = next(x for p in e.pavimentos for x in p.lajes)
    (lado,) = laje.bordas_articuladas
    c = [tuple(q) for q in laje.contorno]
    k = c.index(tuple(lado[0]))
    assert tuple(lado[1]) == c[(k + 1) % len(c)]
