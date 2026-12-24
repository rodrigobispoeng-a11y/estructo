"""OBRA-14 (10/12/2026, D-1766): vigas protendidas lançadas no editor de lajes protendidas do TQS (uma RPU ao longo
de cada viga). (1) O PRO####E.DXF pode vir com escala vertical exagerada (ESC H 1:75, ESC V 1:50): as ordenadas e a
altura voltam à escala real. (2) Com a RPU sob a viga, o cabo do PRO####E é o de mesmo número de cabos e mesmo perfil
da RPU; comprimento e altura sozinhos trocam cabos entre vigas de mesmo vão.

Oráculos à mão: viga de 1000 cm × h 30, cabo médio a 20 cm nas pontas e 5 cm no meio; no desenho 1:75 × 1:50 as
alturas ficam × 75/50 = 1,5 (30 → 45, 20 → 30, 5 → 7,5)."""
from types import SimpleNamespace as NS

import ezdxf

from estructo.modelo.elementos import Viga
from estructo.modelo.protensao_lajes import RegiaoProtensaoUniforme
from estructo.protensao.vigacalc import protensao_tqs as ptqs
from estructo.tqs import cabos_vigas as cv


def _pro_e(caminho, k: float, escala: str | None):
    doc = ezdxf.new("R2000")
    msp = doc.modelspace()
    y0 = -100.0                                    # fundo da viga no desenho
    for i, texto in enumerate(escala.split("|") if escala else ()):
        # o TQS escreve «ESC H= 1:75» e, 30 abaixo, «ESC V= 1:50» (camada NOMEVIGA, Térreo da OBRA-14)
        msp.add_text(texto, dxfattribs={"layer": "NOMEVIGA", "insert": (0.0, 90.0 - 30.0 * i)})
    msp.add_text("C1 (2X)", dxfattribs={"layer": "9", "insert": (400.0, 40.0)})
    msp.add_lwpolyline([(0.0, y0), (1000.0, y0), (1000.0, y0 + 30 * k), (0.0, y0 + 30 * k)], close=True,
                       dxfattribs={"layer": "4"})
    msp.add_lwpolyline([(0.0, y0 + 20 * k), (500.0, y0 + 5 * k), (1000.0, y0 + 20 * k)], dxfattribs={"layer": "6"})
    for x, o in ((0.0, 20), (500.0, 5), (1000.0, 20)):
        msp.add_text(str(o), dxfattribs={"layer": "2", "insert": (x - 5.0, y0 - 10.0)})
    doc.saveas(caminho)


def test_escala_vertical_exagerada_volta_a_real(tmp_path):
    for escala in ("ESC H= 1:75|ESC V= 1:50", "ESC H 1:75  ESC V 1:50"):
        _pro_e(tmp_path / "PRO0004E.DXF", 1.5, escala)
        (c,) = ptqs.ler_cabos(tmp_path / "PRO0004E.DXF")
        assert c.altura == 30.0
        assert [round(z, 2) for _x, z in c.perfil] == [20.0, 5.0, 20.0]
        assert max(y for anel in c.contorno for _x, y in anel) == 30.0


def test_escalas_iguais_nao_mudam_nada(tmp_path):
    _pro_e(tmp_path / "PRO0004E.DXF", 1.0, "ESC H 1:50  ESC V 1:50")
    (c,) = ptqs.ler_cabos(tmp_path / "PRO0004E.DXF")
    assert c.altura == 30.0 and [round(z, 2) for _x, z in c.perfil] == [20.0, 5.0, 20.0]
    _pro_e(tmp_path / "PRO0005E.DXF", 1.0, None)
    (c,) = ptqs.ler_cabos(tmp_path / "PRO0005E.DXF")
    assert c.altura == 30.0


def _cabo(nome, qtd, comprimento, z_meio):
    perfil = [(0.0, 20.0), (comprimento / 2, z_meio), (comprimento, 20.0)]
    contorno = [[(0.0, 0.0), (comprimento, 0.0), (comprimento, 30.0), (0.0, 30.0)]]
    return ptqs.CaboTQS(nome, qtd, perfil, [(0.0, 20.0)], 30.0, contorno, "P", "A", "LONGITUDINAIS")


def _rpu(y, n, z_meio, comprimento=18.81):
    L = comprimento * 100
    return RegiaoProtensaoUniforme(pontos=[(0.0, y), (comprimento, y)], largura=0.5, numero_cabos=n,
                                   perfil=[(0.0, 20.0, 0.0), (L / 2, z_meio, 0.0), (L, 20.0, 0.0)])


def test_cabo_pela_rpu_sob_a_viga(tmp_path, monkeypatch):
    # OBRA-14, Cobertura: V806 (RPU 2 cabos, mínimo 6) e V807 (RPU 3 cabos, mínimo 11), mesmo vão; o PRO traz o cabo
    # da V807 antes. Por comprimento e altura a V806 levaria o C15-C16-C17 (errado).
    (tmp_path / "PRO0005E.DXF").write_text("")
    cabos = [_cabo("C15-C16-C17", 3, 1881.0, 11.0), _cabo("C13-C14", 2, 1881.0, 6.0)]
    monkeypatch.setattr(ptqs, "ler_cabos", lambda _c: cabos)
    v806 = Viga("V806", b=0.5, h=0.30, pontos=[(0.0, -3.31), (18.81, -3.31)], protensao="Viga faixa protendida")
    v807 = Viga("V807", b=0.5, h=0.30, pontos=[(0.0, -8.88), (18.81, -8.88)], protensao="Viga faixa protendida")
    pav = NS(id="c", nome="Cobertura", vigas=[v806, v807],
             rpus=[_rpu(-8.88, 3, 11.0), _rpu(-3.31, 2, 6.0)])
    cv.importar_cabos_das_vigas(NS(pavimentos=[pav]), {"c": tmp_path})
    assert v806.protensao_tqs["cabo"]["nome"] == "C13-C14"
    assert v807.protensao_tqs["cabo"]["nome"] == "C15-C16-C17"


def test_rpu_sem_cabo_igual_no_pro_nao_pega_outro(tmp_path, monkeypatch):
    # V820: RPU de 3 cabos sem cabo de 3 no PRO (DXF anterior à RPU): fica o cabo calculado, com aviso; o cabo de 2
    # não vai para ela só por ter o mesmo vão
    (tmp_path / "PRO0005E.DXF").write_text("")
    monkeypatch.setattr(ptqs, "ler_cabos", lambda _c: [_cabo("C1-C2", 2, 2060.0, 6.0)])
    v = Viga("V820", b=0.6, h=0.30, pontos=[(42.94, 0.0), (42.94, 20.60)], protensao="Viga faixa protendida")
    rpu = RegiaoProtensaoUniforme(pontos=[(42.94, 0.0), (42.94, 20.60)], largura=0.6, numero_cabos=3,
                                  perfil=[(0.0, 20.0, 0.0), (1030.0, 6.0, 0.0), (2060.0, 20.0, 0.0)])
    pav = NS(id="c", nome="Cobertura", vigas=[v], rpus=[rpu])
    avisos = cv.importar_cabos_das_vigas(NS(pavimentos=[pav]), {"c": tmp_path})
    assert v.protensao_tqs == {}
    assert any("V820" in a and "RPU" in a and "regerar" in a.lower() for a in avisos)



def test_rpu_sem_cabo_no_pro_nao_vira_viga_armada(tmp_path, monkeypatch):
    # D-1766 com a D-1542 (aprovada em 22/12/2026): com o desenho de armadura do TQS e sem cabo no PRO a viga sairia
    # como armada, sem cabos; a RPU por cima mostra que ela tem cabos, então fica no detalhe das protendidas
    from estructo.modelo.elementos import viga_protendida_no_detalhe
    (tmp_path / "PRO0005E.DXF").write_text("")
    monkeypatch.setattr(ptqs, "ler_cabos", lambda _c: [_cabo("C1-C2", 2, 1881.0, 6.0)])
    com, sem = (Viga(n, b=0.5, h=0.30, pontos=[(0.0, y), (18.81, y)], protensao="Viga faixa protendida")
                for n, y in (("V1", 0.0), ("V2", 9.0)))
    for v in (com, sem):
        v.armadura_tqs = {"arquivo": f"{v.nome}.DWG", "ferros": []}
    pav = NS(id="c", nome="Cobertura", vigas=[com], rpus=[_rpu(0.0, 3, 6.0)])
    cv.importar_cabos_das_vigas(NS(pavimentos=[pav]), {"c": tmp_path})
    assert com.protensao_tqs == {} and viga_protendida_no_detalhe(com)
    assert not viga_protendida_no_detalhe(sem)                       # sem RPU: a D-1542, como antes


def test_tabela_com_o_nome_prot_for(tmp_path, monkeypatch):
    # OBRA-14 (edifício de 2024): a tabela do Térreo é PROT-FOR0004T.DXF, não PRO0004T.DXF
    (tmp_path / "PRO0004E.DXF").write_text("")
    (tmp_path / "PROT-FOR0004T.DXF").write_text("")
    lidas = []
    monkeypatch.setattr(ptqs, "ler_cabos", lambda _c: [_cabo("C1-C2", 2, 1881.0, 6.0)])
    monkeypatch.setattr(ptqs, "ler_tabela", lambda c: lidas.append(c.name) or ptqs.TabelaProtensao("CP190", "", []))
    v = Viga("V1", b=0.5, h=0.30, pontos=[(0.0, 0.0), (18.81, 0.0)], protensao="Viga faixa protendida")
    cv.importar_cabos_das_vigas(NS(pavimentos=[NS(id="t", nome="Térreo", vigas=[v])]), {"t": tmp_path})
    assert lidas == ["PROT-FOR0004T.DXF"] and v.protensao_tqs["aco"] == "CP190"


def test_linha_de_grupo_da_tabela_repartida_pelo_cabo():
    """OBRA-14 (19/12/2026): a linha «C8 A C10» do PRO0005T (3 Ø 12.7, Q 9, 17,9 m, 27 ativas e 27 passivas) é dos
    cabos de três vigas; a V908 (cabo C8) fica com 1/3: Q 3, 9 ativas, 9 passivas, comprimento total 9 × 17,9 / 3."""
    from estructo.protensao.vigacalc.protensao_tqs import LinhaProtensao, TabelaProtensao
    ln = LinhaProtensao("C8 A C10", 3, 12.7, 9, 17.9, 161.1, 27, 27, 0, 120.0, 0.0)
    t = TabelaProtensao("CP190RB", "", [ln])
    c8 = t.cabo("C8")
    assert (c8.cabo, c8.quantidade, c8.ativas, c8.passivas, c8.comp_total) == ("C8", 3, 9, 9, 53.7)
    assert c8.cordoalhas == 3 and c8.total_cordoalhas == 9
    assert t.cabo("C8 A C10") is ln
    impar = TabelaProtensao("", "", [LinhaProtensao("C1 A C2", 1, 12.7, 3, 10.0, 30.0, 3, 3, 0, 0, 0)])
    assert impar.cabo("C1").quantidade == 3                     # não reparte em inteiros: a linha do TQS


def _curva(x):
    """Perfil (cm) simétrico de 1734 cm: 15 na ponta, parábola até 4 a 392 cm, patamar de 4 até 550 cm, subida
    parabólica curta (reversa, 120 cm) até 24 a 670 cm e patamar de 24 ao meio. Curvatura forte na subida."""
    L = 1734.0
    x = min(x, L - x)
    if x <= 392:
        return 15 - 11 * (1 - (1 - x / 392) ** 2)
    if x <= 550:
        return 4.0
    if x <= 670:
        t = (x - 550) / 120
        return 4 + 40 * t * t if t <= 0.5 else 24 - 40 * (1 - t) ** 2
    return 24.0


def test_cabo_do_pro_so_nos_eixos_confere_com_a_rpu_densa():
    # D-1766: o PRO####E dá ordenadas só nos eixos (a cada 100 cm); a reta entre eles corta a curva da RPU (pontos a
    # cada ~47 cm). A comparação vale nas ordenadas que o TQS escreveu, onde o cabo e a RPU são o mesmo perfil.
    L = 1734.0
    xr = [i * L / 37 for i in range(38)]
    rpu = NS(perfil=[(x, _curva(x)) for x in xr])
    xc = [float(x) for x in range(0, 1734, 100)] + [L]
    cabo = NS(perfil=[(x, _curva(x)) for x in xc])
    # oráculo à mão: nos pontos do cabo a diferença é a da interpolação linear da RPU (corda de ~47 cm de uma
    # parábola de curvatura κ = 2·40/120² = 0,0056 cm⁻¹ dá flecha κ·h²/8 = 1,5 cm; entre vértices do PRO
    # a 100 cm a flecha da subida chega a ~5 cm). Nos vértices do PRO a diferença fica abaixo de 2 cm.
    # O método antigo (41 frações) comparava no meio das cordas de 100 cm do PRO e passava de 2 cm.
    assert cv.diferenca_de_perfil(cabo, rpu) < cv.TOL_RPU_PERFIL


def test_cabo_de_outro_perfil_continua_diferente():
    L = 1734.0
    rpu = NS(perfil=[(i * L / 37, _curva(i * L / 37)) for i in range(38)])
    cabo = NS(perfil=[(x, _curva(x) - 3.5) for x in [float(x) for x in range(0, 1734, 100)] + [L]])
    assert cv.diferenca_de_perfil(cabo, rpu) > cv.TOL_RPU_PERFIL

