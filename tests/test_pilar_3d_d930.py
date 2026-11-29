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
    3 cm); gancho de 20 cm na diagonal para fora: a ponta em x = −0,0587 − 0,20/√2 = −0,200, fora. Troca o sinal da
    componente que sai: (+0,1414; −0,1414), ponta em x = +0,083 ≥ −0,07, dentro."""
    sapata = [((-0.10, -0.90), (0.80, -0.90), (0.80, 0.90), (-0.10, 0.90)), 0.03]
    d = 0.20 / math.sqrt(2.0)
    gx, gy = co._gancho_na_fundacao(-0.0587, -0.158, -d, -d, 0.0125, [(0.0587, -0.158)], [sapata])
    assert (gx, gy) == pytest.approx((d, -d))
    # sem fundação gravada (documento antigo): fica para fora, como antes
    assert co._gancho_na_fundacao(-0.0587, -0.158, -d, -d, 0.0125, [], []) == (-d, -d)
    # barra no meio da face da divisa: para dentro, reto, ela passaria pela barra da face oposta (0,06; 0); vai na
    # diagonal para dentro, a 0,12/√2 = 0,085 m do eixo dela
    gx, gy = co._gancho_na_fundacao(-0.06, 0.0, -0.20, 0.0, 0.0125, [(0.06, 0.0)], [sapata])
    assert (gx, gy) == pytest.approx((d, d))


def test_gancho_do_arranque_do_p1_fica_dentro_da_sapata_de_divisa():
    """P1 em (0; 0), 20 × 40, ângulo 0, sobre a S1 de divisa. Oráculo: o contorno da S1 no modelo (em planta) menos o
    cobrimento dela; toda ponta de gancho do arranque (o 1º ponto das barras abaixo do pé do pilar) fica dentro dele.
    Nas faces com sapata em volta o gancho continua para fora (D-388)."""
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
        else:                                          # face −x, rente à divisa: vira para dentro
            assert xg > xb
