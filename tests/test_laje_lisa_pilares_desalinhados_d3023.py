"""VI.11e6f (D-3023): negativo da laje lisa com pilares desalinhados sem faixas em dobro. Oráculos: a fila e os limites das faixas à mão, pelas
coordenadas dos pilares do EST-OP-LAJES-PUN; e o momento das barras lido estação por estação, sem passar pelo código das faixas."""
from __future__ import annotations

import pytest

from estructo.analitico import combinacoes as cm
from estructo.fundacoes.blocos import cargas as cb
from estructo.lajes import dimensionamento as dm
from estructo.lajes import do_portico as ldp
from estructo.lajes import esforcos as es
from estructo.lajes import lisa as ls
from estructo.lajes import processamento as pr
from estructo.modelo import Criterio
from estructo.vigas import processamento as vp
from tools import obra_padrao_puncao_tqs as obra

MALHA = 0.35


class _Painel:
    def faces(self, eixo):
        return (0.0, 18.0) if eixo == "x" else (0.0, 10.0)

    eixos = faces


def _pilares():
    return [ls.PilarInterno(f"P{k}", (x, y), (x - b / 2, y - h / 2, x + b / 2, y + h / 2))
            for k, (x, y, b, h) in enumerate(obra.PILARES, start=1)]


@pytest.mark.parametrize("nome, direcao, t0, t1, vizinhos", [
    ("P1", "x", 0.0, 2.65, ["P5"]),                      # x = 0,15 e 0,50 em 4,70 m: a fila vai até (0,30 + 5,00)/2
    ("P5", "x", 2.65, 7.20, ["P1", "P9"]),
    ("P9", "x", 7.20, 10.0, ["P5"]),
    ("P12", "x", 7.40, 10.0, ["P8"]),                    # x = 17,30 e 17,85 em 4,80 m
    ("P12", "y", 14.65, 18.0, ["P11"]),                  # y = 9,80 e 9,45 em 5,30 m
])
def test_a_fila_desalinhada_se_divide_no_meio(nome, direcao, t0, t1, vizinhos):
    pilares = _pilares()
    p = next(q for q in pilares if q.nome == nome)
    a, b, viz = ls._faixa_transversal(p, pilares, _Painel(), direcao, MALHA)
    assert (a, b) == pytest.approx((t0, t1)) and [q.nome for q in viz] == vizinhos


def test_vao_ate_o_pilar_desalinhado():
    """P12 em y: o vão é até o P8 (9,80 − 5,00 = 4,80 m), não até o bordo de baixo (9,80 m)."""
    pilares = _pilares()
    assert ls.vao_da_linha(pilares[11], pilares, _Painel(), "y", MALHA) == pytest.approx(4.80)


def test_desvio_maior_que_um_para_quatro_nao_e_fila():
    def pil(nome, x, y):
        return ls.PilarInterno(nome, (x, y), (x - 0.2, y - 0.2, x + 0.2, y + 0.2))
    a, perto, longe = pil("A", 5.0, 1.0), pil("B", 6.0, 5.0), pil("C", 6.1, 5.0)
    assert ls._vizinhos(a, [a, perto], 1, MALHA) == (None, perto)          # 1,00 m em 4,00 m
    assert ls._vizinhos(a, [a, longe], 1, MALHA) == (None, None)           # 1,10 m em 4,00 m


@pytest.fixture(scope="module", params=list(obra.LAJES))
def piso(request, lajes_padrao_tqs_d2463):
    proj = obra.projeto_puncao()
    ed = proj.edificios[0]
    pav = next(p for p in ed.pavimentos if p.nome == request.param)
    grelha = vp.resolver_grelha(proj, ed, pav.id)
    (lp,) = pr.processar_pavimento(proj, ed, pav.id, proc=grelha).lajes.values()
    assert not lp.erro
    return lp, ldp.com_o_portico(proj, ed, pav.id, grelha)[0]           # D-3944: os esforços com que ela se dimensiona


@pytest.mark.parametrize("nome", list(obra.LAJES))
@pytest.mark.parametrize("pelo_portico", [False, True])
def test_nenhuma_faixa_em_dobro(nome, pelo_portico, lajes_padrao_tqs_d2463):
    """No trecho comum das larguras, duas faixas da mesma direção só se encostam pelas pontas: menos de 0,15 m, a folga do comprimento padrão
    (6 m entre pilares a 6 m). Antes, até 4,00 m. Com os esforços do pórtico (D-3944) o P12 do Piso 2 pede 3,07 m, e o comprimento padrão
    seguinte é 4,00 m: aí a conta é sobre o comprimento necessário, sem o arredondamento de usina."""
    proj = obra.projeto_puncao()
    ed = proj.edificios[0]
    proj.criterios.append(Criterio("lajes_negativo_submultiplo_usina", False, "edifício", ed.id) if pelo_portico
                          else Criterio(ldp.CRITERIO, False, "edifício", ed.id))
    pav = next(p for p in ed.pavimentos if p.nome == nome)
    (lp,) = pr.processar_pavimento(proj, ed, pav.id).lajes.values()
    faixas = lp.faixas_pilar
    assert len(faixas) > 20
    for i, a in enumerate(faixas):
        for b in faixas[i + 1:]:
            if a.direcao == b.direcao and min(a.t1, b.t1) - max(a.t0, b.t0) > 1e-3:
                assert min(a.de[1], b.de[1]) - max(a.de[0], b.de[0]) < 0.15, (a.chave, b.chave)


def test_o_aco_cobre_o_negativo_da_grelha_nas_secoes_dos_pilares(piso):
    """Em toda linha da malha, nas estações sobre a seção do pilar da faixa, as barras resistem ao momento: 1,05·As·fyd·0,95·d ≥ m. O braço
    aproximado de 0,95·d, no lugar do equilíbrio da seção, é o motivo dos 5 %."""
    lp, proc = piso
    snap, elu = proc.snapshot, [c for c in proc.combinacoes if c.finalidade == cb.ELU]
    casos = {caso for c in elu for caso, _f in c.parcelas}
    bases = es.larguras_das_secoes(snap)                  # D-2467
    vistos = 0
    for b in snap.barras:
        if b.tipo != "grelha_laje" or not b.largura_tributaria:
            continue
        d = es._direcao(b)
        k = 0 if d == "x" else 1
        t = es._alinhamento(snap, b, d, lp.painel)
        donas = [f for f in lp.faixas_pilar if f.direcao == d and f.camada.papel == dm.NEGATIVA_PILAR and f.t0 - 1e-6 <= t <= f.t1 + 1e-6]
        ests = cm.estacoes(snap, b.id)
        por_caso = {c: cm.esforcos_nas_estacoes(snap, proc.resultados[c], b.id, ests) for c in casos}
        for i, e in enumerate(ests):
            u = cm.ponto_da_estacao(snap, e)[k]
            m = max(sum(f * float(por_caso[c][i][4]) for c, f in comb.parcelas) for comb in elu) / bases[b.id]
            sobre = [f for f in donas if f.u0 <= u <= f.u1]
            if m <= 0 or not sobre:
                continue
            vistos += 1
            resistente = max(f.camada.as_efetiva * 43.48 * 0.95 * f.camada.d for f in sobre)
            assert resistente * 1.05 >= m, (d, t, u)
    assert vistos > 50


def test_capitel_com_vizinho_desalinhado(lajes_padrao_tqs_d2463, monkeypatch):
    """P6 com capitel de 1,60 m e o P2 e o P10 na fila. Se o P2 desvia 0,60 m, a linha ao lado do capitel leva o pico da laje também sobre a
    seção do P2; a que cruza o capitel conserva a altura dele, com o pico do próprio pilar."""
    proj = obra.projeto_puncao()
    ed = proj.edificios[0]
    pav = next(p for p in ed.pavimentos if p.nome == "Piso 1")
    ed.pilares[1].x += 0.60
    laje = pav.lajes[0]
    laje.capiteis_macica = [[(5.2, 4.2), (6.8, 4.2), (6.8, 5.8), (5.2, 5.8)]]
    laje.espessura_capitel = 0.32
    janelas = []
    original = ls.picos_na_linha
    monkeypatch.setattr(ls, "picos_na_linha", lambda *a, **k: janelas.append((a, k, original(*a, **k))) or janelas[-1][2])
    (lp,) = pr.processar_pavimento(proj, ed, pav.id).lajes.values()
    assert not lp.erro
    faixas = [f for f in lp.faixas_pilar if (f.pilar, f.direcao) == ("P6", "x")]
    # a fila inteira: do meio até o P2 (2,65) ao meio até o P10 (7,25)
    assert (min(f.t0 for f in faixas), max(f.t1 for f in faixas)) == pytest.approx((2.65, 7.25))
    # u: P6 de 5,75 a 6,25; P2 de 6,40 a 6,80; P10 de 5,70 a 6,30
    da_fila = next(r for a, k, r in janelas if a[2] == "x" and a[3:7] == pytest.approx((5.70, 6.80, 2.65, 7.25)) and not k.get("fora"))
    do_pilar = next(r for a, k, r in janelas if a[2] == "x" and a[3:7] == pytest.approx((5.75, 6.25, 2.65, 7.25)))
    fora, dentro = [f for f in da_fila if not 4.2 <= f.coord <= 5.8], [f for f in do_pilar if 4.2 <= f.coord <= 5.8]
    usados = {q.coord: q.m for f in faixas for q in f.alinhamentos}
    assert usados == pytest.approx({f.coord: f.m for f in fora + dentro})


def test_a_memoria_diz_ate_onde_procurou_o_pico(piso):
    """P5 em x: a seção dele (0,30 a 0,70 m) com a do P1 (0,00 a 0,30) e a do P9 (0,30 a 0,90)."""
    from estructo.lajes import memoria
    lp = piso[0]
    f = next(f for f in lp.faixas_pilar if (f.pilar, f.direcao) == ("P5", "x"))
    assert f.apoio == pytest.approx((0.0, 0.90))
    texto = memoria.texto(memoria.memoria_laje(lp))
    assert "pilares vizinhos da fila, de x = 0,00 a 0,90 m" in texto
