"""SE.10: a bacia de recalques do edifício inteiro, com blocos sobre estacas, sapatas e radier. Contas de mola e de superposição refeitas aqui.

Areia uniforme; estacas ø40 de 8,5 m (blocos da SE.3d, 84 kN). Cargas só nos topos dos pilares, isostáticos: a reação é a carga."""
import math
from dataclasses import replace
from types import SimpleNamespace

import numpy as np
import pytest

from estructo.analitico import combinacoes as cm
from estructo.fundacoes.blocos import cargas as cb
from estructo.fundacoes.interacao import bacia as ba
from estructo.fundacoes.interacao import bases, fundacoes_rasas
from estructo.fundacoes.interacao import modelo_conjunto as mc
from estructo.fundacoes.interacao import perfis
from estructo.modelo import Criterio, Sapata
from tests.test_modelo_conjunto_se7 import resolver
from tests.test_portico_blocos_vizinhos_se3d import edificio, furo
from tests.test_portico_bloco_no_unico_d1964 import _pilar
from tests.test_portico_molas_reacoes_se3e import PESO

B, H = 2.0, 0.60                          # m, a sapata quadrada
PP = 25.0 * B * B * H                     # kN


def com_sapatas(cargas, *, bloco=True, dist=4.0, criterios=(), desvio=0.0, df=None, b=B):
    """O bloco B1 na origem (com `bloco`) e uma sapata de 2 × 2 a cada `dist` m; `cargas`: kN de cada pilar."""
    ed, projeto = edificio([furo("SP-01", 3.0, 10)])
    fund = ed.pavimentos[0]
    if not bloco:
        fund.blocos.clear()
    pilares = [ed.pilares[0]] + [_pilar(ed, f"P{i + 1}", i * dist, fund) for i in range(1, len(cargas))]
    for i, p in list(enumerate(pilares))[1 if bloco else 0:]:
        fund.sapatas.append(Sapata(f"S{i + 1}", origem=(i * dist + desvio, 0.0), altura=H, altura_borda=H, pilares=[p.id], profundidade=df,
                                   contorno=[(-b / 2, -b / 2), (b / 2, -b / 2), (b / 2, b / 2), (-b / 2, b / 2)]))
    projeto.criterios += [Criterio(k, float(v), "edifício", ed.id) for k, v in criterios]
    forcas = {"PP": [(0.0, q) for q in cargas], "Variável": [(0.0, 0.0)] * len(cargas)}
    return ed, projeto, mc.calcular(projeto, ed, resolver(forcas))


def recalque(b):
    return {p.ponto.nome: p.ponto.w for p in b.pilares}


def test_sapata_sozinha_e_n_sobre_area_e_crv():
    """w = (N + peso da sapata) ÷ (A · CRV), à mão, com o CRV da sondagem no lugar da base."""
    _ed, _p, m = com_sapatas([600.0], bloco=False)
    [a] = m.rasas.apoios
    assert (a.base.x, a.base.y, a.base.cota, a.base.bx, a.base.by) == pytest.approx((0.0, 0.0, -0.60, B, B))
    assert a.cargas["CAR1"][0] == pytest.approx(600.0 + PP)
    kv = bases.solo(bases.Base("S", 0.0, 0.0, -0.60, B, B), perfis.do_edificio(_ed)).kv
    b = ba.calcular(m)
    assert recalque(b) == pytest.approx({"P1": (600.0 + PP) / (B * B * kv)}, rel=1e-6)
    assert b.pilares[0].ponto.tipo == fundacoes_rasas.SAPATA and b.pilares[0].limite == pytest.approx(0.025)
    assert b.cota is None and b.conjunto is None and not b.distorcoes
    assert b.maximo > recalque(b)["P1"]                              # no centro da base o terreno desce mais que a média


def test_reaterro_entra_com_a_df():
    _ed, _p, sem = com_sapatas([600.0], bloco=False)
    _ed, _p, com = com_sapatas([600.0], bloco=False, df=1.5)
    dif = com.rasas.apoios[0].cargas["CAR1"][0] - sem.rasas.apoios[0].cargas["CAR1"][0]
    assert dif == pytest.approx(18.0 * 0.90 * (B * B - 0.2 * 0.2), rel=0.02)
    assert any("reaterro" in t for t in sem.rasas.apoios[0].avisos) and not any("reaterro" in t for t in com.rasas.apoios[0].avisos)


def test_giro_da_base_pelo_pilar_fora_do_centro():
    """Pilar 0,20 m à esquerda do centro: θ = 12·N·e/(CRV·B⁴), e no eixo do pilar o recalque cresce θ·e."""
    e, n = 0.20, 600.0
    _ed, _p, m = com_sapatas([n], bloco=False, desvio=e)
    [a] = m.rasas.apoios
    teta = 12.0 * n * e / (a.solo.kv * B ** 4)
    assert a.giro("CAR1") == pytest.approx((-teta, 0.0), abs=1e-9)
    assert recalque(ba.calcular(m))["P1"] == pytest.approx((n + PP) / (B * B * a.solo.kv) + teta * e, rel=1e-6)


def test_duas_sapatas_distorcao_e_diferencial():
    """β = (w1 − w2) ÷ L, cada recalque somando o que a vizinha causa; a inclinação do edifício de dois pilares é o próprio β."""
    _ed, _p, m = com_sapatas([900.0, 300.0], bloco=False)
    a1, a2 = m.rasas.apoios
    q1, q2 = 900.0 + PP, 300.0 + PP
    f = bases.recalques([a1.base, a2.base], [a1.solo, a2.solo], [[1.0, 0.0], [0.0, 1.0]])        # m por kN, [carregada, base]
    w1, w2 = q1 * f[0, 0] + q2 * f[1, 0], q1 * f[0, 1] + q2 * f[1, 1]
    assert f[0, 0] == pytest.approx(1.0 / (B * B * a1.solo.kv)) and 0.0 < f[1, 0] < f[0, 0]
    b = ba.calcular(m)
    assert recalque(b) == pytest.approx({"P1": w1, "P2": w2}, rel=1e-9)
    [d] = b.distorcoes
    assert d.distorcao.beta == pytest.approx((w1 - w2) / 4.0) and d.distorcao.dw == pytest.approx(w1 - w2)
    assert b.conjunto.diferenca == pytest.approx(w1 - w2) and b.conjunto.extremos == ("P1", "P2")
    assert b.conjunto.inclinacao == pytest.approx((w1 - w2) / 4.0)


def test_limites_dos_criterios():
    criterios = {"fundacoes_distorcao_limite": 500.0, "fundacoes_recalque_limite": 25.0, "fundacoes_recalque_diferencial_limite": 20.0}
    _ed, _p, m = com_sapatas([900.0, 300.0], bloco=False)
    base = ba.calcular(m)
    [d] = base.distorcoes
    dw, w1 = 1000.0 * d.distorcao.dw, 1000.0 * recalque(base)["P1"]
    for chave, passa, falha in (("fundacoes_recalque_limite", w1 + 0.1, w1 - 0.1), ("fundacoes_recalque_diferencial_limite", dw + 0.1, dw - 0.1),
                                ("fundacoes_distorcao_limite", 0.99 * d.distorcao.um_sobre, 1.01 * d.distorcao.um_sobre)):
        for valor, ok in ((passa, True), (falha, False)):
            folgados = {"fundacoes_distorcao_limite": 100.0, "fundacoes_recalque_limite": 200.0, "fundacoes_recalque_diferencial_limite": 200.0}
            b = ba.calcular(com_sapatas([900.0, 300.0], bloco=False, criterios={**folgados, chave: valor}.items())[2])
            assert (b.pilares[0].ok and b.distorcoes[0].ok) == ok, (chave, valor)
    assert (m.distorcao_limite, m.recalque_limite, m.diferencial_limite) == pytest.approx(
        (1.0 / criterios["fundacoes_distorcao_limite"], 0.025, 0.020))


def test_bloco_e_sapata_somam_o_efeito_um_do_outro():
    """No terreno, a soma das duas bacias. A sapata recebe a média do que a estaca causa no fundo dela; o bloco, o que a sapata causa na ponta."""
    lado = 5.0                            # m: a influência dela passa da ponta das estacas
    _ed, _p, m = com_sapatas([300.0, 600.0], dist=4.0, b=lado)
    [e], [a] = m.elementos, m.rasas.apoios
    b = ba.calcular(m, "CAR1")
    carga = ba.cargas(m, [("CAR1", m.modelos[0])])
    assert sum(np.ravel(carga)) == pytest.approx(300.0 + PESO, rel=1e-6)
    do_bloco = float(ba.do_terreno(m, a.base.malha(), carga, a.base.cota).mean())
    q = 600.0 + PP * lado ** 2 / B ** 2
    ponta = float(bases.bacia([a.base], [a.solo], [q], [(0.0, 0.0)], e.cota - e.comprimento)[0, 0])
    assert do_bloco > 1e-5 and ponta > 1e-6
    assert recalque(b) == pytest.approx({"P1": m.recalque_em(e.id, (0.0, 0.0), "CAR1", m.modelos[0]) + ponta, "P2": q / (lado ** 2 * a.solo.kv) + do_bloco},
                                        rel=1e-6)
    j, i = 12, 20
    ponto = [(b.xs[i], b.ys[j])]
    assert b.w[j, i] == pytest.approx(float(ba.do_terreno(m, ponto, carga, b.cota)[0, 0] + bases.bacia([a.base], [a.solo], [q], ponto)[0, 0]), rel=1e-9)
    [d] = b.distorcoes
    assert {d.a, d.b} == {"P1", "P2"} and d.distorcao.distancia == pytest.approx(4.0)


def test_recalque_abaixo_da_base_e_o_das_camadas_de_baixo():
    """O recalque na superfície é o encolhimento das camadas até a cota mais o recalque nela: em solo de E constante, a diferença entre as duas
    cotas é a integral da deformação no meio. Refeita com a solução de Boussinesq sob o centro (Poulos e Davis, 1974, 3.1)."""
    ed, _p, m = com_sapatas([600.0], bloco=False)
    [a] = m.rasas.apoios
    [meio] = a.solo.meios
    q, z = 100.0, 3.0
    acima, abaixo = (float(bases.bacia([a.base], [a.solo], [q * a.base.area], [(0.0, 0.0)], c)[0, 0]) for c in (None, a.base.cota - z))
    fator = 1.0 / (meio.medio * a.solo.kv)
    encolhe = 0.0
    n = 3000
    for k in range(n):                                                # ε = [σz − ν(σx + σy)]/E sob o centro da área quadrada
        h = (k + 0.5) * z / n
        c = next(c for c in meio.camadas if meio.prof + h <= c.base + 1e-9)
        x = B / 2.0
        r1, r3 = math.hypot(x, h), math.sqrt(2.0 * x * x + h * h)
        angulo = math.atan(x * x / (h * r3))
        sz = 4.0 * q / (2.0 * math.pi) * (angulo + x * x * h / r3 * (2.0 / r1 ** 2))
        soma = 4.0 * (1.0 + c.nu) * q / math.pi * angulo             # σx + σy + σz = (1 + ν)·q·(ângulo sólido)/π
        encolhe += (sz - c.nu * (soma - sz)) / (1000.0 * c.es) * z / n
    assert acima - abaixo == pytest.approx(encolhe * fator, rel=0.01)
    assert 0.0 < abaixo < acima


def test_sapata_corrida_pesa_no_terreno_e_nao_tem_pilar():
    ed, projeto, _m = com_sapatas([600.0], bloco=False)
    ed.pavimentos[0].sapatas.append(Sapata("SC1", tipo="Corrida", origem=(3.0, 0.0), altura=0.30, altura_borda=0.30, carga_linear=80.0,
                                           contorno=[(-0.4, -3.0), (0.4, -3.0), (0.4, 3.0), (-0.4, 3.0)]))
    m = mc.calcular(projeto, ed, resolver({"PP": [(0.0, 600.0)], "Variável": [(0.0, 0.0)]}))
    s, c = m.rasas.apoios
    assert c.cargas["CAR1"][0] == pytest.approx(80.0 * 6.0 + 25.0 * 0.8 * 6.0 * 0.30) and (c.base.bx, c.base.by) == pytest.approx((6.0, 0.8))
    b = ba.calcular(m)
    assert list(recalque(b)) == ["P1"]
    efeito = float(bases.bacia([c.base], [c.solo], [c.cargas["CAR1"][0]], s.base.malha()).mean())
    assert recalque(b)["P1"] == pytest.approx((600.0 + PP) / (B * B * s.solo.kv) + efeito, rel=1e-9)


def test_fator_das_molas_divide_o_recalque_da_base():
    _ed, _p, m = com_sapatas([600.0], bloco=False)
    _ed, _p, dobro = com_sapatas([600.0], bloco=False, criterios=[(f"portico_molas_vertical_{k}", 2.0) for k in ("minimo", "maximo", "portico")])
    assert set(dobro.fator_vertical.values()) == {2.0}
    assert recalque(ba.calcular(dobro))["P1"] == pytest.approx(recalque(ba.calcular(m))["P1"] / 2.0, rel=1e-9)
    assert ba.calcular(dobro).maximo == pytest.approx(ba.calcular(m).maximo / 2.0, rel=1e-9)


def test_peso_proprio_da_sapata_com_o_coeficiente_da_combinacao():
    _ed, _p, m = com_sapatas([600.0], bloco=False)
    [a] = m.rasas.apoios
    assert (a.cargas["ELU1"][0], a.cargas["ELU2"][0]) == pytest.approx((1.4 * (600.0 + PP), 600.0 + PP))


def test_sem_sondagem_fica_fora_com_o_motivo():
    ed, projeto, _m = com_sapatas([300.0, 600.0])
    ed.pavimentos[0].sondagens.clear()
    m = mc.calcular(projeto, ed, resolver({"PP": [(0.0, 300.0), (0.0, 600.0)], "Variável": [(0.0, 0.0)] * 2}))
    assert not m.rasas and [n for _i, n, _t in m.rasas.fora] == ["S2"] and m.rasas.fora[0][2]
    with pytest.raises(ValueError, match="Nenhuma fundação"):
        ba.calcular(m)


def test_radier_entra_com_os_nos_dele():
    """Um radier plano inclinado, w = 10 + 2x mm: o mapa interpola os nós, zero fora dele, e o pilar pega o nó mais perto."""
    xs, ys = np.meshgrid(np.linspace(0.0, 6.0, 13), np.linspace(0.0, 4.0, 9))
    nos = np.column_stack((xs.ravel(), ys.ravel()))
    borda = ((0.0, 0.0), (6.0, 0.0), (6.0, 4.0), (0.0, 4.0))
    campo = fundacoes_rasas.CampoRadier("r", "R1", "f", -0.4, (borda,), nos, {"CAR1": (10.0 + 2.0 * nos[:, 0]) / 1000.0},
                                        (("p1", "P1", 1.0, 1.0), ("p2", "P2", 5.0, 1.0)), ((), ()))
    m = mc.ModeloConjunto((), [], [cm.CombinacaoAnalise("CAR1", cb.CARACTERISTICA, (("PP", 1.0),))], {"portico": {}}, 0, [])
    m.rasas = fundacoes_rasas.Rasas(radiers=[campo])
    b = ba.calcular(m)
    assert recalque(b) == pytest.approx({"P1": 0.012, "P2": 0.020})
    assert b.distorcoes[0].distorcao.beta == pytest.approx(0.008 / 4.0) and all(p.limite is None and p.ok for p in b.pilares)
    for j, y in enumerate(b.ys):
        for i, x in enumerate(b.xs):
            if 1e-6 < x < 6.0 - 1e-6 and 1e-6 < y < 4.0 - 1e-6:
                assert b.w[j, i] == pytest.approx((10.0 + 2.0 * x) / 1000.0, rel=1e-9)
            elif x < -1e-6 or x > 6.0 + 1e-6 or y < -1e-6 or y > 4.0 + 1e-6:
                assert b.w[j, i] == 0.0


def test_edificio_sem_fundacao_nenhuma():
    ed, projeto, _m = com_sapatas([600.0], bloco=False)
    ed.pavimentos[0].sapatas.clear()
    with pytest.raises(ValueError, match="não tem blocos"):
        mc.calcular(projeto, ed, resolver({"PP": [(0.0, 600.0)], "Variável": [(0.0, 0.0)]}))


def test_malha_fina_na_planta_grande():
    lugar = SimpleNamespace(contorno=((0.0, 0.0), (28.0, 0.0), (28.0, 10.0), (0.0, 10.0)))
    m = SimpleNamespace(elementos=(), rasas=fundacoes_rasas.Rasas(apoios=[lugar]))
    assert len(ba._malha(m)[0]) == math.ceil(30.0 / 0.75) + 1
    lugar.contorno = ((0.0, 0.0), (80.0, 0.0), (80.0, 10.0), (0.0, 10.0))
    assert len(ba._malha(m)[0]) == 61
    lugar.contorno = ((0.0, 0.0), (8.0, 0.0), (8.0, 10.0), (0.0, 10.0))
    assert len(ba._malha(m)[0]) == 31


# --- Central, janela e relatório ----------------------------------------------------------------------------------------
APERTADOS = (("fundacoes_distorcao_limite", 2000.0), ("fundacoes_recalque_limite", 5.0), ("fundacoes_recalque_diferencial_limite", 2.0))


def test_avisos_na_central():
    from estructo import avisos as av
    ed, projeto, m = com_sapatas([900.0, 300.0], bloco=False)
    folgado = com_sapatas([900.0, 300.0], bloco=False, criterios=[("fundacoes_recalque_limite", 200.0), ("fundacoes_distorcao_limite", 100.0),
                                                                 ("fundacoes_recalque_diferencial_limite", 200.0)])
    assert not av.montar_central(folgado[1], folgado[0], {av.RECALQUES: folgado[2]}, modelo=False).avisos()
    ed, projeto, m = com_sapatas([900.0, 300.0], bloco=False, criterios=APERTADOS)
    m.rasas.fora.append(("x", "S9", "sem sondagem"))
    avisos = av.montar_central(projeto, ed, {av.RECALQUES: m}, modelo=False).avisos()
    por = {}
    for a in avisos:
        por.setdefault(a.codigo, []).append(a)
    s1 = ed.pavimentos[0].sapatas[0]
    assert set(por) == {"REC-01", "REC-02", "REC-03", "REC-04"} and {a.gravidade for a in avisos} == {av.AVISO}
    [d] = por["REC-01"]
    assert (d.elemento_id, d.pavimento_id, d.ponto) == (s1.id, ed.pavimentos[0].id, (0.0, 0.0)) and "P1 e P2" in d.mensagem and "1/2.000" in d.mensagem
    assert "2 mm" in por["REC-02"][0].mensagem and "5 mm" in por["REC-03"][0].mensagem and "S9" in por["REC-04"][0].mensagem


def _janela(ed, projeto, m):
    from PySide6.QtWidgets import QApplication

    from estructo_ui.janelas import interacao_solo_estrutura as ise
    app = QApplication.instance() or QApplication([])
    j = ise.JanelaInteracao(projeto, ed, configurar=lambda novos: setattr(projeto, "criterios", novos), calcular=lambda: m)
    j.processar()
    return app, j


def _coluna(t, c):
    return [t.item(i, c).text() for i in range(t.rowCount())]


def test_janela_sem_blocos_abre_nas_sapatas():
    ed, projeto, m = com_sapatas([900.0, 300.0], bloco=False)
    _app, j = _janela(ed, projeto, m)
    assert j.fundacoes.currentWidget() is j.tabela_sapatas and j.tabela_blocos.rowCount() == 0 and j.botao_relatorio.isEnabled() and j.botao_agregar.isEnabled()     # SE.3f
    j.abas.setCurrentWidget(j.bacia)
    assert _coluna(j.bacia.pilares, 1) == ["S1 (sapata)", "S2 (sapata)"] and _coluna(j.bacia.distorcoes, 0) == ["P1 e P2"]
    assert "Inclinação do conjunto: 1/" in j.bacia.texto.text() and "das sapatas" in j.bacia.texto.text()
    j.grab()


def test_janela_com_bloco_e_sapata_e_limite_passado():
    ed, projeto, m = com_sapatas([300.0, 600.0], criterios=APERTADOS)
    _app, j = _janela(ed, projeto, m)
    assert "Na bacia de recalques" in j.estado.text() and j.botao_agregar.isEnabled()
    j.abas.setCurrentWidget(j.bacia)
    assert sorted(_coluna(j.bacia.pilares, 1)) == ["B1 (bloco)", "S2 (sapata)"]
    assert _coluna(j.bacia.distorcoes, j.bacia.distorcoes.columnCount() - 1)[0] == "Não atende"
    assert "distorção" in j.bacia.distorcoes.item(0, 0).toolTip() and len(j.bacia.mapa.pares) == 1
    j.combinacao.setCurrentIndex(j.combinacao.findData("ELU1"))
    assert not j.bacia.mapa.pares
    assert _coluna(j.bacia.distorcoes, j.bacia.distorcoes.columnCount() - 1) == ["—"]
    j.grab()


@pytest.mark.parametrize("bloco", (True, False))
def test_relatorio_com_a_bacia_do_edificio(tmp_path, bloco):
    from pypdf import PdfReader

    from estructo.desenho import relatorio_interacao as ri
    ed, projeto, m = com_sapatas([300.0, 600.0], bloco=bloco)
    folhas = ri.gerar_pdf(projeto, ed, m, tmp_path / "r.pdf", "24/12/2026")
    texto = " ".join(" ".join(p.extract_text() for p in PdfReader(tmp_path / "r.pdf").pages).split())
    assert folhas >= 2 and ("4" if bloco else "3") + ". Bacia de recalques do edifício" in texto and "S2 (sapata)" in texto
    assert ("2. Blocos sobre estacas" in texto) == bloco and ("3" if bloco else "2") + ". Sapatas" in texto and "20 mm de diferença" in texto and "TQS" not in texto


def test_no_global_so_com_sapatas():
    from estructo import execucao_global as eg
    ed, projeto, m = com_sapatas([900.0, 300.0], bloco=False)
    portico = resolver({"PP": [(0.0, 900.0), (0.0, 300.0)], "Variável": [(0.0, 0.0)] * 2})(projeto, ed)
    r = eg.ResultadoGlobal((eg.SAPATAS,))
    eg._recalques_do_edificio(projeto, ed, portico, r)
    assert recalque(ba.calcular(r.recalques)) == pytest.approx(recalque(ba.calcular(m))) and not r.avisos_portico
    ed, projeto, _m = com_sapatas([300.0, 600.0])
    r = eg.ResultadoGlobal((eg.SAPATAS,))
    eg._recalques_do_edificio(projeto, ed, portico, r)
    assert r.recalques is None                                       # com blocos, só pela janela da interação


# --- achados da revisão ---------------------------------------------------------------------------------------------------
def test_associada_girada_com_momentos_e_horizontais(monkeypatch):
    """Base de 4 × 2 m girada 30° com dois pilares: a flexão composta refeita nos eixos do edifício, w = (N/A + g·p)/CRV, com I·g = M."""
    from estructo.fundacoes.blocos.contrato import Esforcos
    ed, projeto = edificio([furo("SP-01", 3.0, 10)])
    fund, p1 = ed.pavimentos[0], ed.pilares[0]
    fund.blocos.clear()
    p2, pontos, bx, by, giro = _pilar(ed, "P2", 5.0, fund), ((1.0, 0.4), (-0.6, -0.5)), 4.0, 2.0, math.radians(30.0)
    (p1.x, p1.y), (p2.x, p2.y) = pontos
    fund.sapatas.append(Sapata("S1", tipo="Associada", angulo=giro, altura=H, altura_borda=H, pilares=[p1.id, p2.id],
                               contorno=[(-bx / 2, -by / 2), (bx / 2, -by / 2), (bx / 2, by / 2), (-bx / 2, by / 2)]))
    esf = {p1.id: Esforcos(800.0, 20.0, -15.0, 30.0, -40.0, 0.0), p2.id: Esforcos(500.0, -10.0, 25.0, -20.0, 10.0, 0.0)}
    monkeypatch.setattr(cm, "acoes_na_fundacao", lambda _s, _r, combs, *_a, **_k: {c.nome: esf for c in combs})
    m = mc.calcular(projeto, ed, resolver({"PP": [(0.0, 1.0)] * 2, "Variável": [(0.0, 0.0)] * 2}))
    [a] = m.rasas.apoios
    area, n = bx * by, 1300.0 + 25.0 * bx * by * H
    mx = sum(e.N * x + e.My + e.Vx * H for e, (x, _y) in zip(esf.values(), pontos))
    my = sum(e.N * y - e.Mx + e.Vy * H for e, (_x, y) in zip(esf.values(), pontos))
    c, s = math.cos(giro), math.sin(giro)
    r = np.array([[c, -s], [s, c]])
    g = np.linalg.solve(r @ np.diag([by * bx ** 3 / 12.0, bx * by ** 3 / 12.0]) @ r.T, [mx, my])
    esperado = {f"P{i + 1}": (n / area + float(g @ np.array(p))) / a.solo.kv for i, p in enumerate(pontos)}
    assert recalque(ba.calcular(m, "CAR1")) == pytest.approx(esperado, rel=1e-6)


def test_base_com_parte_levantada():
    """Carga a 1/3 do lado: o contato é um triângulo de 3·(B/2 − e), com 2·N/(B·3·(B/2 − e)) na borda; o pilar está na linha da carga."""
    n, desvio = 600.0, 0.7
    _ed, _p, m = com_sapatas([n], bloco=False, desvio=desvio)
    [a] = m.rasas.apoios
    e = n * desvio / (n + PP)
    trecho = 3.0 * (B / 2.0 - e)
    borda = 2.0 * (n + PP) / (B * trecho)
    assert trecho < B
    esperado = borda * (1.0 - (B / 2.0 - desvio) / trecho) / a.solo.kv
    assert recalque(ba.calcular(m))["P1"] == pytest.approx(esperado, rel=1e-6)
    assert not any("fora da base" in t for t in a.avisos)
    _ed, _p, m = com_sapatas([-300.0], bloco=False)
    assert any("tração" in t for t in m.rasas.apoios[0].avisos) and recalque(ba.calcular(m))["P1"] == 0.0


def test_corrida_com_a_parede_fora_do_meio_da_base():
    ed, projeto, _m = com_sapatas([600.0], bloco=False)
    ed.pavimentos[0].sapatas.append(Sapata("SC1", tipo="Corrida", origem=(3.0, 0.0), altura=0.30, altura_borda=0.30, carga_linear=80.0,
                                           contorno=[(-0.1, -3.0), (0.9, -3.0), (0.9, 3.0), (-0.1, 3.0)]))
    m = mc.calcular(projeto, ed, resolver({"PP": [(0.0, 600.0)], "Variável": [(0.0, 0.0)]}))
    assert (m.rasas.apoios[1].base.x, m.rasas.apoios[1].base.y) == pytest.approx((3.4, 0.0))


def test_radier_da_grelha_na_combinacao_do_portico():
    """Modelo IV: a CAR2 do pórtico tem a variável e o vento; a da grelha, com o mesmo nome, só as permanentes. Valem as parcelas do pórtico."""
    casos = {"PP": np.array([2.0]), "Variável": np.array([1.0])}
    combs = [cm.CombinacaoAnalise("CAR1", cb.CARACTERISTICA, (("PP", 1.0), ("Variável", 1.0))),
             cm.CombinacaoAnalise("CAR2", cb.CARACTERISTICA, (("PP", 1.0), ("Variável", 1.0), ("Vento", 0.6))),
             cm.CombinacaoAnalise("CAR3", cb.CARACTERISTICA, (("PP", 1.0),))]
    assert {k: float(v[0]) for k, v in fundacoes_rasas._da_grelha(casos, combs).items()} == {"CAR1": 3.0, "CAR2": 3.0, "CAR3": 2.0}


def test_radier_e_sapatas_no_modelo_iv_com_vento(tmp_path):
    from estructo.execucao_global import portico_para_consulta
    from estructo.modelo import sapatas as sm
    from tools.obra_padrao_radier_tqs import projeto_radier
    projeto = projeto_radier()
    ed = projeto.edificios[0]
    ed.modelo_estrutural, ed.vento.v0 = "IV", 40.0
    fund = ed.pavimentos[0]
    fund.lajes[0].contorno = [(0.0, 0.0), (8.0, 0.0), (8.0, 7.0), (0.0, 7.0)]
    for p in ed.pilares[4:]:
        fund.sapatas.append(sm.sapata_sob_pilares(ed, fund.id, [p.id], "Isolada", dimensoes=(1.6, 1.6), nome=f"S{p.nome}"))
    f = furo("SP-01", 0.0, 10, fund.cota)
    fund.sondagens.append(f)
    m = mc.calcular(projeto, ed)
    assert not m.rasas.fora and len(m.rasas.apoios) == 2 and len(m.rasas.radiers) == 1
    parcelas = {c.nome: {k: g for k, g in c.parcelas if not k.startswith("Vento")} for c in portico_para_consulta(projeto, ed)[2]}
    iguais = [c.nome for c in m.combinacoes if c.finalidade == cb.CARACTERISTICA and parcelas[c.nome] == parcelas["CAR1"]]
    assert "CAR2" in iguais
    [r] = m.rasas.radiers
    from estructo import avisos as av
    from estructo.desenho import relatorio_interacao as ri
    assert r.fonte is not None and "REC-05" not in {a.codigo for a in av.montar_central(projeto, ed, {av.RECALQUES: m}, modelo=False).avisos()}
    m.rasas.radiers = [replace(r, fonte=None, motivo="sem sondagem")]                  # SE.10c: o aviso só sai quando falta o solo do radier
    m._guardados.clear()
    [a] = [a for a in av.montar_central(projeto, ed, {av.RECALQUES: m}, modelo=False).avisos() if a.codigo == "REC-05"]
    assert a.elemento_id == r.id and "nas outras fundações (sem sondagem)" in a.mensagem
    from pypdf import PdfReader
    ri.gerar_pdf(projeto, ed, m, tmp_path / "r.pdf", "24/12/2026")
    assert "nas outras fundações (sem sondagem)" in " ".join(" ".join(p.extract_text() for p in PdfReader(tmp_path / "r.pdf").pages).split())
    m.rasas.apoios, guardados = [], m.rasas.apoios
    assert not ba.radiers_sem_interacao(m)                           # só o radier: nada a avisar
    m.rasas.apoios = guardados
    _app, j = _janela(ed, projeto, m)
    assert "nas outras fundações (sem sondagem)" in j.avisos.text()
    for nome in iguais:                                              # só o vento muda: o radier recalca o mesmo
        assert r.recalques[nome] == pytest.approx(r.recalques["CAR1"])


def test_sem_caracteristica_avisa_e_nao_quebra():
    from estructo import avisos as av
    ed, projeto, _m = com_sapatas([600.0], bloco=False)
    completo = resolver({"PP": [(0.0, 600.0)], "Variável": [(0.0, 0.0)]})(projeto, ed)
    m = mc.calcular(projeto, ed, lambda _p, _e: (*completo[:2], [c for c in completo[2] if c.finalidade == cb.ELU], []))
    assert not av.montar_central(projeto, ed, {av.RECALQUES: m}, modelo=False).avisos()
    _app, j = _janela(ed, projeto, m)
    assert "características" in j.bacia.texto.text() and "características" in j.estado.text()
    m = mc.calcular(projeto, ed, lambda _p, _e: (*completo[:2], [], []))
    [a] = av.montar_central(projeto, ed, {av.RECALQUES: m}, modelo=False).avisos()
    assert a.codigo == "REC-04" and "combinações" in a.mensagem


def test_bloco_fora_do_calculo_vai_a_central():
    from estructo import avisos as av
    ed, projeto, m = com_sapatas([300.0, 600.0])
    m.fora, m.elementos = [(ed.pavimentos[0].blocos[0].id, "bloco B1: sem as molas da sondagem")], ()
    [a] = av.montar_central(projeto, ed, {av.RECALQUES: m}, modelo=False).avisos()
    assert a.codigo == "REC-04" and a.mensagem == "B1: fora da bacia de recalques (sem as molas da sondagem)."


def test_lista_da_central_vale_enquanto_o_modelo_nao_muda():
    from estructo_ui.principal import processamento as pr
    classe = next(c for c in vars(pr).values() if isinstance(c, type) and hasattr(c, "_recalques_valem"))
    ed, projeto, _m = com_sapatas([900.0, 300.0], bloco=False)
    tela = SimpleNamespace(projeto=projeto)
    assert not classe._recalques_valem(tela, ed)
    classe._marcar_recalques(tela, ed)
    assert classe._recalques_valem(tela, ed)
    ed.pavimentos[0].sapatas[0].altura = 0.90
    assert not classe._recalques_valem(tela, ed)
