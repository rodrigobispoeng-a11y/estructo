"""Recalques da fundação, bacia e distorção angular (D-722). Oráculos calculados à mão no próprio teste; os motores de
recalque (SapataCalc e FundaCalc) têm os testes deles (`test_recalque_estacas_fundacalc.py` e os do SapataCalc)."""
import math

import pytest

from estructo.fundacoes import recalques as rq


def _p(pid, x, y, w, el="E", tipo="sapata"):
    return rq.RecalquePilar(pid, pid, x, y, 0.0, w, el + pid if el == "E" else el, el, tipo)


def test_plano_do_bloco_rigido():
    """Quatro estacas com w = 10 + 2x + 3y (mm): o plano volta exato e o pilar em (0,5; 0,5) recalca 12,5 mm."""
    est = [(1, 0), (-1, 0), (0, 1), (0, -1)]
    a, b, c = rq.plano_rigido([(x, y, 10 + 2 * x + 3 * y) for x, y in est])
    assert (a, b, c) == pytest.approx((10, 2, 3))
    assert a + b * 0.5 + c * 0.5 == pytest.approx(12.5)
    # duas estacas a ±1,5 m com 4 e 8 mm: linear entre elas, o pilar em x = 0,75 → 4 + (0,75 + 1,5)/3·4 = 7 mm
    a, b, c = rq.plano_rigido([(-1.5, 0.0, 4.0), (1.5, 0.0, 8.0)])
    assert a + b * 0.75 == pytest.approx(7.0) and c == pytest.approx(0.0)


def test_pressao_liquida_do_sapatacalc():
    """q = (N + W)/A − γ·Df: (900 + 60)/4 − 18 × 1,5 = 240 − 27 = 213 kPa."""
    assert rq.pressao_liquida(900.0, 60.0, 4.0, 18.0, 1.5) == pytest.approx(213.0)


def test_distorcao_entre_vizinhos_e_no_mesmo_bloco():
    """P1 (0, 0) 10 mm, P2 (6, 0) 22 mm: β = 12/6000 = 1/500, no limite (atende); P3 (0, 5) 10 mm: β = 0 com P1;
    P2–P3: |22 − 10| / √61 = 12/7810,2 = 1/650,9."""
    ps = [_p("P1", 0, 0, 0.010), _p("P2", 6, 0, 0.022), _p("P3", 0, 5, 0.010)]
    ds = {(d.a, d.b): d for d in rq.distorcoes(ps)}
    assert set(ds) == {("P1", "P2"), ("P1", "P3"), ("P2", "P3")}
    assert ds["P1", "P2"].beta == pytest.approx(1 / 500) and ds["P1", "P2"].ok
    assert ds["P1", "P3"].um_sobre is None
    assert ds["P2", "P3"].um_sobre == pytest.approx(math.sqrt(61) / 0.012)
    # β acima do limite: 13 mm em 6 m = 1/461,5 não atende
    assert not rq.Distorcao("a", "b", 6.0, 0.013, False).ok


def test_pares_de_delaunay_e_do_mesmo_elemento():
    """Quadrado 4 × 4: Delaunay dá os 4 lados e uma diagonal (5 pares). A e C (diagonal) no mesmo bloco: o par entra
    sempre, seja qual for a diagonal que a triangulação escolher."""
    quad = [(0, 0), (4, 0), (4, 4), (0, 4)]
    assert len(rq.pares_vizinhos(quad)) == 5
    ps = [_p("A", 0, 0, 0.01, "B1"), _p("B", 4, 0, 0.01, "S1"), _p("C", 4, 4, 0.012, "B1"), _p("D", 0, 4, 0.01, "S2")]
    ds = {(d.a, d.b): d for d in rq.distorcoes(ps)}
    assert ("A", "C") in ds and ds["A", "C"].mesmo_elemento
    assert ds["A", "C"].distancia == pytest.approx(4 * math.sqrt(2))
    # alinhados (sem triângulo): os vizinhos em sequência ao longo da linha
    assert rq.pares_vizinhos([(0, 0), (10, 0), (5, 0)]) == {(0, 2), (1, 2)}


def _exemplo_com_sondagem(com=True):
    from estructo.modelo import arquivo
    from estructo.modelo.sondagens import CamadaSolo, Sondagem
    proj = arquivo.abrir("exemplos/Edificio-exemplo-completo.estr")
    ed = proj.edificios[0]
    pav = min(ed.pavimentos, key=lambda p: p.cota)
    if com:
        pav.sondagens.append(Sondagem("SP-01", x=5.0, y=5.0, cota_boca=pav.cota,
                                      nspt=[(float(z), float(min(4 + 2 * z, 50))) for z in range(1, 25)],
                                      camadas=[CamadaSolo(0, 6, "argila arenosa", "Argila arenosa"),
                                               CamadaSolo(6, 25, "areia argilosa", "Areia argilosa")], seco=True))
    return proj, ed


def test_bacia_do_edificio_exemplo():
    """Edifício-exemplo com uma sondagem sintética: os pilares das sapatas (menos as da alavanca) e dos blocos entram;
    a associada S3 recalca por inteiro (mesmo w nos dois pilares, β = 0); w da sapata = próprio + induzido pelas
    vizinhas (≥ 0); o bloco de 1 estaca recalca o que a estaca recalca."""
    proj, ed = _exemplo_com_sondagem()
    b = rq.recalques_da_fundacao(proj, ed)
    assert any("alavanca" in a for a in b.avisos)
    tipos = {p.tipo for p in b.pilares}
    assert tipos == {"sapata", "bloco"} and len(b.pilares) == 10
    s3 = [p for p in b.pilares if p.elemento == "S3"]
    assert len(s3) == 2 and s3[0].w == s3[1].w
    assert any(d.mesmo_elemento and d.beta == 0 for d in b.distorcoes)
    for eid, det in b.detalhes.items():
        if det["tipo"] == "sapata":
            assert det["w_induzido"] >= 0 and det["w_proprio"] > 0
            w = next(p.w for p in b.pilares if p.elemento_id == eid)
            assert w == pytest.approx(det["w_proprio"] + det["w_induzido"])
    b3 = next(p for p in b.pilares if p.elemento == "B3")
    est = [e for e in b.estacas if e.bloco_id == b3.elemento_id]
    assert len(est) == 1 and b3.w == pytest.approx(est[0].w)
    assert 0 < b.maximo < 0.1 and b.triangulos()


def test_sem_sondagem_avisa():
    proj, ed = _exemplo_com_sondagem(com=False)
    b = rq.recalques_da_fundacao(proj, ed)
    assert not b.pilares and any("sondagem" in a for a in b.avisos)


def test_botao_recalques_no_portico(qtbot):
    """«Recalques» no pórtico desenha a bacia em cor, as isolinhas, as linhas de distorção e a tabela."""
    from estructo_ui.janelas.visualizador_esforcos import VisualizadorEsforcos
    proj, ed = _exemplo_com_sondagem()
    j = VisualizadorEsforcos(proj, ed, "", "My", em_segundo_plano=False)
    qtbot.addWidget(j)
    assert j.acao_recalques.isEnabled()
    j.acao_recalques.setChecked(True)
    assert j.recalques is not None and j.recalques.pilares
    for k in ("bacia", "distorcoes", "valores", "legenda", "estacas"):
        assert j._atores.get(k), k
    assert j.tabela.rowCount() == len(j.recalques.pilares) + len(j.recalques.distorcoes)
    assert "Recalques" in j.titulo_dados.text()
    j.acao_tensoes_solo.setChecked(True)          # um desliga o outro
    assert not j.acao_recalques.isChecked()


def test_limite_da_distorcao_pelo_criterio():
    """O limite vem do critério `fundacoes_distorcao_limite` (n de 1/n, padrão 500): 12 mm em 4,5 m = 1/375 passa de
    1/500 e atende 1/300."""
    d = rq.Distorcao("a", "b", 4.5, 0.012, False)
    assert not d.ok and rq.Distorcao("a", "b", 4.5, 0.012, False, 1 / 300).ok
    from estructo.criterios import valor_efetivo
    assert float(valor_efetivo("fundacoes_distorcao_limite", (), "NBR 6118:2023").valor) == 500.0
