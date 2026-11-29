"""D-930 (29/11/2026): três erros do detalhe de pilares no 3D, achados pela exportação IFC no edifício-exemplo.

1. Documento gravado antes da D-420 (sem «estribos_fundacao»): a quantidade de estribos do 1º lance só tinha os do lance;
   a leitura tirava deles os da fundação e o 3D recusava os grampos («grampos do lance Térreo diferentes da armação»).
2. No último lance as barras iam 45 cm acima do topo (prolongamento anterior à D-309, detalhe antigo do exemplo).
3. Na sapata de divisa do P1 o gancho do arranque, na diagonal para fora (D-388), saía ~10 cm da face da sapata.
"""
import copy
import math

import pytest

from estructo.aplicacoes import pilar_desenho as pdz
from estructo.colisao import colocacao as co
from estructo.modelo import arquivo


def _exemplo():
    return arquivo.abrir("exemplos/Edificio-exemplo-completo" + arquivo.EXTENSAO).edificios[0]


def _doc(e, nome):
    return next(d for d in e.documentos if d.nome == nome)


def _pilares(e):
    return [d for d in e.documentos if (d.aplicacao or {}).get("tipo") == "pilar"]


def test_documento_anterior_a_d420_nao_tira_estribos_da_fundacao():
    """P2: Térreo de −1,00 a 0,00, estribo c/12, arranque embutido 67 cm. Cálculo manual: no lance ⌈100/12⌉ = 9
    camadas; na fundação ⌊67/12⌋ = 5 (D-420). Documento novo grava 9 + 5 = 14 estribos e «estribos_fundacao» = 5.
    O antigo (sem a chave) com 9 estribos não tinha os da fundação: 0, e o 3D monta com as 9 camadas no lance; o antigo
    com 14 (entre 19 e 24/11/2026) tinha: 5."""
    e = _exemplo()
    doc = _doc(e, "P2 Lances 1 - 6")
    dados = doc.aplicacao["dados"]
    assert dados["armacao"]["estribos_fundacao"] == 5
    est = next(p for p in dados["armacao"]["posicoes"] if p["tipo"] == "estribo")
    assert est["quantidades"][est["lances"].index("Térreo")] == 14
    antigo = copy.deepcopy(dados)
    del antigo["armacao"]["estribos_fundacao"]
    lances = pdz.de_dados(antigo)["lances"]
    assert pdz._estribos_fundacao(antigo["armacao"], lances) == 5          # 14 = 9 do lance + 5 da fundação
    est_a = next(p for p in antigo["armacao"]["posicoes"] if p["tipo"] == "estribo")
    est_a["quantidades"][est_a["lances"].index("Térreo")] = 9
    assert pdz._estribos_fundacao(antigo["armacao"], lances) == 0          # 9 = só o lance (antes da D-420)
    barras, _h, _c = co.barras_pilar(pdz.de_dados(antigo))                  # antes: «grampos ... diferentes»
    zs = sorted({round(b.pontos[0][2], 4) for b in barras if b.uso == "estribo" and len(b.pontos) > 2
                 and b.pontos[0][2] < 0.0})
    assert len(zs) == 9 and all(-1.0 < z < 0.0 for z in zs)


def test_todos_os_detalhes_de_pilar_do_exemplo_montam_o_3d():
    """Os sete detalhes do exemplo (antes cinco recusavam os grampos) montam a colocação 3D com barras."""
    e = _exemplo()
    docs = _pilares(e)
    assert len(docs) == 7
    for d in docs:
        assert len(co.do_documento(d).barras) > 100, d.nome


def test_ultimo_lance_termina_no_topo_menos_o_cobrimento():
    """D-309: a barra do último lance vai até o nível menos o cobrimento. Cobertura no topo 20,28 (P1, P2, P3, P8 e
    P12) e 22,28 no núcleo que sobe ao reservatório (P6, P10), cobrimento 3 cm: nenhuma barra acima de 20,25 / 22,25
    (antes 20,73, 45 cm acima do topo)."""
    e = _exemplo()
    for d in _pilares(e):
        dados = d.aplicacao["dados"]
        topo = max(la["cota_topo"] for la in dados["lances"])
        c = float(dados["cobrimento"])
        z = max(q[2] for b in co.do_documento(d).barras for q in b.pontos)
        assert z <= topo - c + 1e-6, (d.nome, z, topo)
        assert z == pytest.approx(topo - c, abs=0.02), d.nome


def test_gancho_vira_para_dentro_na_divisa_calculo_manual():
    """Barra de canto (−0,0587; −0,158) do pilar 20 × 40 rente à face −x da sapata de divisa (x ≥ −0,10, cobrimento
    3 cm); gancho de 20 cm na diagonal para fora: a ponta em x = −0,0587 − 0,20/√2 = −0,200, fora. Eng. Rodrigo
    (29/11/2026, D-933): paralelo à divisa, para o lado dele: (0; −0,20), ponta em (−0,0587; −0,358), dentro
    (x ≥ −0,07 e y ≥ −0,87)."""
    sapata = [((-0.10, -0.90), (0.80, -0.90), (0.80, 0.90), (-0.10, 0.90)), 0.03]
    d = 0.20 / math.sqrt(2.0)
    gx, gy = co._gancho_na_fundacao(-0.0587, -0.158, -d, -d, 0.0125, [(0.0587, -0.158)], [sapata])
    assert (gx, gy) == pytest.approx((0.0, -0.20))
    # sem fundação gravada (documento antigo): fica para fora, como antes
    assert co._gancho_na_fundacao(-0.0587, -0.158, -d, -d, 0.0125, [], []) == (-d, -d)
    # barra no meio da face da divisa: paralela a ela, para +y (a primeira das duas, livre)
    gx, gy = co._gancho_na_fundacao(-0.06, 0.0, -0.20, 0.0, 0.0125, [(0.06, 0.0)], [sapata])
    assert (gx, gy) == pytest.approx((0.0, 0.20))
    # com uma barra no caminho em +y (a 5 cm) e em −y, a paralela não serve: volta à diagonal para dentro
    gx, gy = co._gancho_na_fundacao(-0.06, 0.0, -0.20, 0.0, 0.0125, [(-0.06, 0.05), (-0.06, -0.05)], [sapata])
    assert (gx, gy) == pytest.approx((d, d))


def test_gancho_do_arranque_do_p1_fica_dentro_da_sapata_de_divisa():
    """P1 em (0; 0), 20 × 40, ângulo 0, sobre a S1 de divisa. Oráculo: o contorno da S1 no modelo (em planta) menos o
    cobrimento dela; toda ponta de gancho do arranque (o 1º ponto das barras abaixo do pé do pilar) fica dentro dele.
    Nas faces com sapata em volta o gancho continua para fora (D-388); na da divisa, paralelo a ela (D-933)."""
    from estructo.modelo.blocos import cobrimento_do_bloco
    e = _exemplo()
    p1 = next(p for p in e.pilares if p.nome == "P1")
    s1 = next(s for v in e.pavimentos for s in (getattr(v, "sapatas", None) or []) if p1.id in s.pilares)
    assert s1.tipo == "Divisa" and s1.angulo == 0.0 and p1.angulo == 0.0
    xs = [s1.origem[0] + u for u, _v in s1.contorno]
    ys = [s1.origem[1] + v for _u, v in s1.contorno]
    c = cobrimento_do_bloco(e, s1)
    doc = _doc(e, "P1=P4=P9 Lances 1 - 6")
    arr = [b for b in co.do_documento(doc).barras if b.uso != "estribo" and b.pontos[0][2] < -1.0 - 1e-6
           and abs(b.pontos[0][2] - b.pontos[1][2]) < 1e-9]
    assert len(arr) == 4
    for b in arr:
        (xg, yg, _), (xb, yb, _) = b.pontos[0], b.pontos[1]
        assert min(xs) + c - 1e-6 <= p1.x + xg <= max(xs) - c + 1e-6, b.id
        assert min(ys) + c - 1e-6 <= p1.y + yg <= max(ys) - c + 1e-6, b.id
        assert math.hypot(xg - xb, yg - yb) == pytest.approx(0.20, abs=1e-6)
        if xb > 0.0:                                   # face +x: sapata em volta, para fora na diagonal
            assert xg > xb and abs(yg) > abs(yb)
    # os ganchos na mesma cota não se cruzam (eixos a pelo menos um φ)
    segs = [((b.pontos[0][0], b.pontos[0][1]), (b.pontos[1][0], b.pontos[1][1]), b.bitola / 1000.0) for b in arr]
    for k, (a0, a1, fa) in enumerate(segs):
        for b0, b1, fb in segs[k + 1:]:
            assert co._dist_segmentos(a0, a1, b0, b1) >= (fa + fb) / 2.0


def test_p1_sozinho_ganchos_da_divisa_paralelos_a_ela():
    """D-933 (Eng. Rodrigo, 29/11/2026: «paralelo à divisa»). O P1 detalhado sozinho (padrão, sem igualar), só com a
    S1 de divisa: os dois ganchos da face −x correm ao longo dela, cada um para o seu lado (canto em y = ±0,158, ponta
    em ±0,358, dentro da S1: |y| ≤ 0,90 − 0,03); os da face +x seguem na diagonal para fora (D-388). No detalhe
    igualado P1=P4=P9 a sapata estreita do P4 (|y| ≤ 0,32) não deixa (teste acima)."""
    from estructo import criterios as cr
    from estructo.aplicacoes import pilares_do_modelo as pm
    projeto = arquivo.abrir("exemplos/Edificio-exemplo-completo" + arquivo.EXTENSAO)
    e = projeto.edificios[0]
    tr = cr.valor_efetivo("pilares_estribos_traspasse", projeto.criterios or (), e.norma, edificio=e.id).valor
    docs, _av = pm.documentos(e, None, None, tr, pm.opcoes_de_detalhamento(projeto, e), so_do_detalhe="P1")
    doc = next(d for d in docs if (d.aplicacao or {}).get("tipo") == "pilar")
    arr = [b for b in co.do_documento(doc).barras if b.uso != "estribo" and b.pontos[0][2] < -1.0 - 1e-6
           and abs(b.pontos[0][2] - b.pontos[1][2]) < 1e-9]
    assert len(arr) == 4
    for b in arr:
        (xg, yg, _), (xb, yb, _) = b.pontos[0], b.pontos[1]
        if xb < 0.0:
            assert xg == pytest.approx(xb, abs=1e-9) and yg == pytest.approx(yb + math.copysign(0.20, yb))
        else:
            d = 0.20 / math.sqrt(2.0)
            assert (xg - xb, yg - yb) == pytest.approx((d, math.copysign(d, yb)))
