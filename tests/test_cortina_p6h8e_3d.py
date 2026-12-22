"""P.6h8e (pedido do Eng. Rodrigo, 28/11/2026: «quero verificar o 3D de armaduras da cortina»): o trecho da cortina
montado na janela «Ferros em 3D» (estacas, viga de coroamento, longarinas e tirantes).

Oráculo: a geometria do caso C12 (`test_cortina_p6h8._caso_com_lajes`) à mão, pelas convenções do desenho:
- viga de coroamento b = 0,80 m, h = 0,75 m; estacas ø 0,60 m a s = 0,60 m, 11 estacas; o eixo da estaca k fica em
  X = b/2 + k·s (a viga começa b/2 antes da 1ª estaca, `cortina_desenho.viga_de_coroamento`);
- topo 0,00, arrasamento −0,75: Z = 0 no arrasamento;
- linha 1 de tirantes a z = 2,00 m do topo: elevação −2,00 → Z = −2,00 − (−0,75) = −1,25; longarina 0,60 × 0,60
  entrando 10 cm na estaca (D-780): face interna em −(0,30 − 0,10) = −0,20, Y de −0,80 a −0,20, Z de −1,55 a −0,95;
- tirante: 3 por linha, a L/n = 2,00 m a partir do meio vão (1,00; 3,00; 5,00 m do eixo da 1ª estaca), levados à
  junta entre estacas mais perto ((k + ½)·0,60: 0,90; 2,70; 5,10, D-780), da face da longarina (Y = −0,80) para o solo
  (+Y) inclinado de 15°, livre 8 m + bulbo 6 m;
- cabeça DYWIDAG (ETA-05/0123) para A_s = 804 mm²: barra 32 WR, placa 180 × 180 × 40 mm, porca 2099 com 90 mm, ponta de
  90 mm; cunha (detalhe 1:10): e = (0,15·sen 15° + 0,03)/cos 15° = 0,071251 m; a barra começa em
  s = −(0,071251 + 0,040 + 0,090 + 0,090) = −0,291251 m;
- caixa deslizante de 5 m (pedido do Eng. Rodrigo, 28/11/2026): a cortina tem L + b = 6,00 + 0,80 = 6,80 m; de 0 a
  5 m entram as estacas de eixo 0,40 + 0,60·k ≤ 5 (k ≤ 7: E1 a E8) e os tirantes de cabeça em 1,30 e 3,10 m; de 1,80
  a 6,80 m, as de k ≥ 2,33 (E4 a E11) e os tirantes em 3,10 e 5,50 m.
"""
from __future__ import annotations

import math
import random

import pytest

from estructo.colisao import barra3d as b3
from estructo.colisao import distancia as dist
from estructo.colisao import hospedeiro as hp
from estructo.colisao import ocorrencias as oc


@pytest.fixture(scope="module")
def docs():
    from estructo.aplicacoes import detalhar as dtl
    from estructo.modelo import comandos as cm
    from tests.test_cortina_p6h8 import _caso_com_lajes
    from estructo.aplicacoes import impossivel_dimensionar as imp
    proj, ed, _c = _caso_com_lajes()
    # o caso não atende no ELU (arrancamento do tirante da linha 2): o detalhe armado sai só sem o crivo da ID.2
    # (D-1291), que aqui não está em teste
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(imp, "recusa_cortina", lambda res: None)
        cm.aplicar(ed, dtl.detalhar(proj, ed, ("cortinas",)).diferenca)
    return [d for d in ed.documentos if (d.aplicacao or {}).get("tipo") == "cortina"]


@pytest.fixture(scope="module")
def colocacao(docs):
    from estructo.colisao import colocacao as co
    return co.do_documento(next(d for d in docs if d.nome.endswith("ESTACAS")))


def test_viga_de_coroamento_e_longarina_tem_modelo_3d(docs):
    """O resultado da viga de coroamento e da longarina é um SimpleNamespace: o modelo 3D da viga falhava
    («replace() should be called on dataclass instances») e a janela abria vazia."""
    vigas = [d for d in docs if d.aplicacao.get("parte") in ("viga", "longarina")]
    assert len(vigas) == 3
    for d in vigas:
        assert "erro" not in d.aplicacao["modelo_3d"], d.aplicacao["modelo_3d"]


def test_trecho_montado(colocacao):
    c = colocacao
    assert c.origem == "cortina"
    estacas = {b.id.split(":")[0] for b in c.barras if b.id.startswith("E")}
    assert estacas == {f"E{k}" for k in range(1, 9)}
    assert c.janela == {"total": pytest.approx(6.80), "comprimento": 5.0, "passo": 0.60, "inicio": 0.0}
    # eixo da estaca k: média das 15 longitudinais N2 no topo do arranque
    b, s = 0.80, 0.60
    for k in (1, 6, 8):
        tops = [x.pontos[0] for x in c.barras if x.id.startswith(f"E{k}:N2#")]
        assert len(tops) == 15
        assert sum(p[0] for p in tops) / 15 == pytest.approx(b / 2 + (k - 1) * s, abs=1e-9)
        assert sum(p[1] for p in tops) / 15 == pytest.approx(0.0, abs=1e-9)
        assert tops[0][2] == pytest.approx(0.40)               # arranque de 40 cm acima do arrasamento
    # viga de coroamento: Y em ±b/2, Z de 0 a 0,75
    vc = [x for x in c.barras if x.id.startswith("VC:")]
    ys = [p[1] for x in vc for p in x.pontos]
    zs = [p[2] for x in vc for p in x.pontos]
    assert -0.40 < min(ys) and max(ys) < 0.40 and 0.0 < min(zs) and max(zs) < 0.75
    # longarina da linha 1: Y de −0,80 a −0,20, Z de −1,55 a −0,95
    l1 = [x for x in c.barras if x.id.startswith("L1:")]
    ys = [p[1] for x in l1 for p in x.pontos]
    zs = [p[2] for x in l1 for p in x.pontos]
    assert -0.80 < min(ys) and max(ys) < -0.20
    assert -1.55 < min(zs) and max(zs) < -0.95
    # o concreto da longarina centrado na linha: Y de −0,80 a −0,20 e Z de −1,55 a −0,95
    h = next(x for x in colocacao.hospedeiros if x.id.startswith("L1:"))
    us = [h.origem[1] + p[0] for p in h.contorno]
    vs = [h.origem[2] + p[1] for p in h.contorno]
    assert (min(us), max(us), min(vs), max(vs)) == pytest.approx((-0.80, -0.20, -1.55, -0.95))


def test_tirantes(colocacao):
    t1 = sorted((x for x in colocacao.barras if x.id.startswith("T1.")), key=lambda x: x.pontos[0][0])
    assert len(t1) == 2 and all(x.papel == oc.TIRANTE for x in t1)
    al = math.radians(15.0)
    assert all(x.bitola == 32.0 for x in t1)
    for x, xp in zip(t1, (0.90, 2.70)):
        a, z = x.pontos
        # a barra começa na ponta além da porca e vai até o fim do bulbo (8 + 6 m)
        cabeca = (0.40 + xp, -0.80, -1.25)
        s0 = -0.291251
        assert a == pytest.approx((cabeca[0], cabeca[1] + s0 * math.cos(al), cabeca[2] - s0 * math.sin(al)), abs=1e-6)
        assert z == pytest.approx((cabeca[0], cabeca[1] + 14.0 * math.cos(al), cabeca[2] - 14.0 * math.sin(al)))
    bulbos = [p for p in colocacao.pecas if p.tipo == "bulbo"]
    assert len(bulbos) == 4
    # placa 180 × 180 × 40 mm e porca sextavada de 60 mm entre faces, 90 mm de comprimento
    import numpy as np
    placa = next(p for p in colocacao.pecas if p.tipo == "placa")
    v = np.asarray(placa.vertices)
    assert v[:, 0].max() - v[:, 0].min() == pytest.approx(0.180)
    assert len(v) == 8
    assert np.linalg.norm(v[4] - v[0]) == pytest.approx(0.040)
    porca = next(p for p in colocacao.pecas if p.tipo == "porca")
    v = np.asarray(porca.vertices)
    assert v[:, 0].max() - v[:, 0].min() == pytest.approx(0.060 / math.sqrt(3.0) * 2 * math.cos(math.pi / 6) * 1.0,
                                                          abs=0.07)
    assert np.linalg.norm(v[6] - v[0]) == pytest.approx(0.090)
    assert {p.tipo for p in colocacao.pecas} == {"bulbo", "cunha", "placa", "porca", "tubo"}


def test_caixa_deslizante(docs):
    from estructo.colisao import colocacao as co
    c = co.do_documento(next(d for d in docs if d.nome.endswith("ESTACAS")), inicio=1.8)
    assert {b.id.split(":")[0] for b in c.barras if b.id.startswith("E")} == {f"E{k}" for k in range(4, 12)}
    assert sorted(round(x.pontos[0][0], 6) for x in c.barras if x.id.startswith("T1.")) == [3.1, 5.5]
    # as longitudinais da viga cortadas no plano X = 1,80 (a ponta da viga em 6,80 continua a do detalhe)
    vc = [x for x in c.barras if x.id.startswith("VC:") and x.papel == "longitudinal"]
    assert vc and min(p[0] for x in vc for p in x.pontos) == pytest.approx(1.80)
    # os estribos só com o plano na janela; o concreto da viga 0,50 m antes do corte
    est = [x for x in c.barras if x.id.startswith("VC:") and x.papel == "estribo"]
    assert est and all(1.80 - 1e-9 <= sum(p[0] for p in x.pontos) / len(x.pontos) <= 6.80 + 1e-9 for x in est)
    h = [x for x in c.hospedeiros if x.id.startswith("VC:")]
    assert min(x.origem[0] for x in h) == pytest.approx(1.30)
    # o início passa do fim: a caixa encosta no fim da cortina
    assert co.do_documento(next(d for d in docs if d.nome.endswith("ESTACAS")), inicio=99.0).janela["inicio"] \
        == pytest.approx(1.80)


def test_ligacao_so_da_peca_do_documento(docs, colocacao):
    """As barras da peça do documento se ligam aos objetos do desenho; as outras peças ficam só de vista."""
    from estructo.colisao import colocacao as co
    ligadas = {i.split(":")[0] for i, g in colocacao.grupos.items() if g}
    assert ligadas and all(i.startswith("E") for i in ligadas)
    c2 = co.do_documento(next(d for d in docs if "LINHA 2" in d.nome))
    ligadas = {i.split(":")[0] for i, g in c2.grupos.items() if g}
    assert ligadas == {"L2"}


def test_tirante_fora_do_concreto_nao_e_ocorrencia():
    """O tirante atravessa o solo: só o choque com as barras conta (C5 e C3 não valem para ele)."""
    h = hp.Prisma("viga", ((0.0, 0.0), (0.2, 0.0), (0.2, 0.4), (0.0, 0.4)), 1.0, eixo_u=(0.0, 1.0, 0.0),
                  eixo_v=(0.0, 0.0, 1.0), cobrimento=0.03)
    t = b3.Barra3D("T", ((0.5, -0.5, 0.2), (0.5, 3.0, 0.2)), bitola=32.0, papel=oc.TIRANTE, uso=oc.TIRANTE)
    barra = b3.Barra3D("B", ((0.03, 0.10, 0.2), (0.97, 0.10, 0.2)), bitola=10.0)
    lista = oc.verificar([t, barra], [h])
    assert {o.classe for o in lista} == {"C1"}
    assert set(lista[0].ids) == {"T", "B"}


def test_dentro_poligono_igual_ao_de_antes():
    """A borda do polígono agora em conta direta: o mesmo resultado da distância por `dist.segmentos`."""
    def antes(p, pol, borda=True):
        n = len(pol)
        for i in range(n):
            a, b = pol[i], pol[(i + 1) % n]
            if dist.segmentos((*a, 0.0), (*b, 0.0), (*p, 0.0), (*p, 0.0))[0] <= hp.TOL:
                return borda
        dentro = False
        for i in range(n):
            (x1, y1), (x2, y2) = pol[i], pol[(i + 1) % n]
            if (y1 > p[1]) != (y2 > p[1]):
                x = x1 + (p[1] - y1) * (x2 - x1) / (y2 - y1)
                if x > p[0]:
                    dentro = not dentro
        return dentro
    rnd = random.Random(7)
    pol = ((0.0, 0.0), (1.0, 0.0), (1.0, 0.5), (0.4, 0.5), (0.4, 1.0), (0.0, 1.0))
    pontos = [(rnd.uniform(-0.2, 1.2), rnd.uniform(-0.2, 1.2)) for _ in range(400)]
    pontos += [(0.5, 0.0), (1.0, 0.25), (0.4, 0.75), (0.0, 0.0), (0.4 + hp.TOL / 2, 0.75)]
    for p in pontos:
        for borda in (True, False):
            assert hp.dentro_poligono(p, pol, borda) == antes(p, pol, borda), p


def test_montagem_sem_choque_entre_pecas(colocacao):
    """D-783: no trecho de 0 a 5 m do C12 o 3D apontava 44 C1 arranque × viga de coroamento e 12 C1 tirante ×
    armadura da longarina; com a montagem (estribos e barras afastados o mínimo, até 50 mm) não sobra nenhum C1
    entre peças. Só os arranques (acima de Z = −0,10) e as barras da viga, das longarinas e dos tirantes entram."""
    perto = [x for x in colocacao.barras if not x.id.startswith("E") or max(p[2] for p in x.pontos) > -0.10]
    perto += [x for x in colocacao.barras if x.id.startswith("E") and x.marca == 2]       # longitudinais inteiras
    perto = list({x.id: x for x in perto}.values())
    entre = [o for o in oc.interpenetracoes(perto, colocacao.contatos)
             if len({i.split(":")[0][:2] if ":" in i else i[:2] for i in o.ids}) > 1]
    assert entre == []


def test_cobrimento_da_estaca_dentro_da_longarina(colocacao):
    """D-783: a barra da estaca dentro da longarina (que entra 10 cm na estaca, D-780) vale com o cobrimento da estaca
    (45 mm), não com o da longarina (60 mm): os 6 C3 falsos de 53 mm somem."""
    e1 = [x for x in colocacao.barras if x.id.startswith("E1:N2#")]
    assert all(x.cobrimento_aceito == pytest.approx(0.045) for x in e1)
    hl = [h for h in colocacao.hospedeiros if h.id.startswith("L")]
    assert [o for o in oc.cobrimentos(e1, hl + [h for h in colocacao.hospedeiros if h.id.startswith("E1:")])
            if o.severidade == "grave" and o.ids[1].startswith("L")] == []


def test_pe_da_estaca_sem_c3(colocacao):
    """CA3D.7 (D-784): no C12 as 15 longitudinais da E1 acusavam 44,5 < 45 mm no pé (ponta inclinada no cone); a
    ponta recua r·tg α e nenhuma longitudinal de estaca fica com C3."""
    n2 = [x for x in colocacao.barras if x.marca == 2 and x.id[:1] == "E" and not x.so_choque]
    assert n2
    assert [o for o in oc.cobrimentos(n2, colocacao.hospedeiros) if o.classe == "C3"] == []


def test_montagem_igual_em_qualquer_janela(docs, colocacao):
    """O ajuste é feito na peça inteira, antes do recorte: o estribo da viga em X ≈ 2,5 m sai no mesmo lugar nas
    janelas que começam em 0 e em 1,8 m."""
    from estructo.colisao import colocacao as co
    c2 = co.do_documento(next(d for d in docs if d.nome.endswith("ESTACAS")), inicio=1.8)

    def estribos(c):
        return {x.id: x.pontos for x in c.barras if x.id.startswith(("VC:", "L1:")) and x.papel == "estribo"
                and 1.9 < x.pontos[0][0] < 4.9}
    a, b = estribos(colocacao), estribos(c2)
    assert a and a == b
