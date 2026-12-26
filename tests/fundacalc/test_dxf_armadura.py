"""Desenho da armadura em DXF: o arquivo abre no ezdxf e as tabelas batem com o quantitativo."""
# Estructo (Q.9g2): cópia dos testes do FundaCalc, só com os imports trocados; fora test_memorial_traz_o_detalhe_da_armadura (memorial, análise de Winkler ou PDF, que não vieram).


import io
import math

import ezdxf
import pytest

from estructo.fundacoes.estacas.fundacalc import armadura as arm
from estructo.fundacoes.estacas.fundacalc import calculo as calc
from estructo.fundacoes.estacas.fundacalc import dxf_armadura as dx
from estructo.fundacoes.estacas.fundacalc import parametros as pm

CAMADAS = [calc.Camada(0, 3, "Argila arenosa"), calc.Camada(3, 20, "Areia argilosa")]
SPT = [calc.LeituraSPT(z, n) for z, n in
       zip(range(1, 19), (4, 6, 8, 12, 15, 20, 25, 30, 32, 34, 36, 38, 40, 42, 44, 45, 46, 47))]


def verificar(d_cm: float, n: int, phi: float, comp: float | None = None):
    par = pm.Parametros()
    res = calc.calcular(calc.Estaca(pm.HELICE, d_cm, 12.0), CAMADAS, SPT, par)
    a = arm.Armadura(n, phi, *arm.ESTRIBOS[phi], comprimento_m=comp)
    return res, arm.verificar(res, a, par), par


def textos(dados: bytes) -> list[str]:
    doc = ezdxf.read(io.StringIO(dados.decode("utf8")))
    return [t.dxf.text for t in doc.modelspace().query("TEXT")]


@pytest.mark.parametrize("d_cm,n,phi", [(30, 6, 10.0), (40, 6, 12.5), (60, 8, 16.0),
                                        (100, 12, 20.0)])
def test_dxf_para_qualquer_diametro(d_cm, n, phi):
    res, ra, par = verificar(d_cm, n, phi, 6.0)
    t = textos(dx.gerar_dxf(res, ra, par, 3, "Obra X"))
    arranque = dx._acima(40 * phi / 10)
    assert f"ESTACAS Ø{d_cm}" in t and "(X3)" in t
    assert f"{n} N2 Ø {dx._n(phi)} C={dx._n(600 + arranque)}" in t
    assert "RESUMO DE AÇO" in t and "TÉRMINO" in t and "N4" in t
    assert "N3" in t and "ENRIJECEDOR" in t and "ESPAÇADOR PLÁSTICO" in t


def test_arranque_de_40_phi_e_estribos_em_escala():
    res, ra, _ = verificar(40, 6, 12.5, 6.0)
    dt = dx.detalhe(res, ra)
    assert dt.arranque == 50 and dt.c_long == 650           # 40 × 1,25 cm
    assert dt.n_estribos == int((600 - dx.CONE) // 15) + 1  # só fora do bloco
    assert dt.c_x == 125                                    # enrijecedor da referência: 126


def test_estribos_desenhados_no_espacamento_real():
    """Elevação em verdadeira grandeza na vertical: estribos a s cm entre si no arquivo."""
    res, ra, par = verificar(40, 6, 12.5, 6.0)
    doc = ezdxf.read(io.StringIO(dx.gerar_dxf(res, ra, par).decode("utf8")))
    r = dx.detalhe(res, ra).r_est
    ys = sorted({round(l.dxf.start.y, 3) for l in doc.modelspace().query("LINE[layer=='FERRO']")
                 if abs(abs(l.dxf.end.x - l.dxf.start.x) - 2 * r) < 1e-6})
    passos = {round(b - a, 3) for a, b in zip(ys, ys[1:])}
    assert 15.0 in passos and len(ys) >= dx.detalhe(res, ra).n_estribos


def test_tabela_e_resumo():
    res, ra, _ = verificar(40, 6, 12.5, 6.0)
    pos = dx.posicoes(res, ra, 10)
    assert [p.pos for p in pos] == ["1", "2", "3", "4", "5"]
    n2 = pos[1]
    assert (n2.quant, n2.unit_cm) == (60, 650)
    peso = {phi: p for phi, _, p in dx.resumo(pos)}
    m_125 = sum(p.total_cm for p in pos if p.phi_mm == 12.5) / 100
    assert peso[12.5] == pytest.approx(m_125 * arm.KG_POR_M_MM2 * 12.5 ** 2, abs=1)


def test_sem_cone_fora_da_helice_e_armadura_inteira():
    par = pm.Parametros()
    res = calc.calcular(calc.Estaca(pm.ESC_SECO, 40, 12.0), CAMADAS, SPT, par)
    ra = arm.verificar(res, arm.Armadura(6, 12.5, *arm.ESTRIBOS[12.5], comprimento_m=12.0), par)
    assert [p.pos for p in dx.posicoes(res, ra)] == ["1", "2", "3"]
    t = textos(dx.gerar_dxf(res, ra, par))
    assert "TÉRMINO" not in t and not any("SLUMP" in s for s in t)


def test_pre_moldada_nao_gera():
    par = pm.Parametros()
    res = calc.calcular(calc.Estaca(pm.PM_CIRCULAR, 40, 12.0), CAMADAS, SPT, par)
    ra = arm.verificar(res, arm.Armadura(), par)
    with pytest.raises(ValueError):
        dx.gerar_dxf(res, ra, par)


def test_ferros_na_layer_ferro_cor_160_e_sem_estribo_no_bloco():
    res, ra, par = verificar(40, 6, 12.5, 6.0)
    doc = ezdxf.read(io.StringIO(dx.gerar_dxf(res, ra, par).decode("utf8")))
    assert doc.layers.get("FERRO").color == 160
    assert not any("%%c" in t for t in textos(dx.gerar_dxf(res, ra, par)))
    dt = dx.detalhe(res, ra)
    r = dt.r_est
    estribos = [l for l in doc.modelspace().query("LINE[layer=='FERRO']")
                if abs(abs(l.dxf.end.x - l.dxf.start.x) - 2 * r) < 1e-6]
    topo = max(l.dxf.start.y for l in estribos)
    # o primeiro estribo fica no fundo do bloco, abaixo do topo das barras (arranque)
    barras = doc.modelspace().query("LWPOLYLINE[layer=='FERRO']")
    topo_barras = max(p[1] for b in barras for p in b.get_points("xy"))
    assert topo_barras - topo == pytest.approx(dt.arranque)


@pytest.mark.parametrize("escala", dx.ESCALAS)
def test_escala_e_secao_no_diametro_real(escala):
    res, ra, par = verificar(40, 6, 12.5, 6.0)
    dados = dx.gerar_dxf(res, ra, par, escala=escala)
    t = textos(dados)
    assert f"ESCALA 1/{escala}" in t and not any(s.endswith("X") and s[:-1].isdigit() for s in t)
    doc = ezdxf.read(io.StringIO(dados.decode("utf8")))
    raios = {round(c.dxf.radius, 3) for c in doc.modelspace().query("CIRCLE[layer=='CONTORNO']")}
    assert 20.0 in raios                                     # seção com Ø40 cm em verdadeira grandeza
    estilo = doc.dimstyles.get(dx.COTA).dxf
    assert estilo.dimscale == 1 and estilo.dimtxt == pytest.approx(dx.ALT_COTA * escala / 10)
    # o texto de toda cota sai com a mesma altura dos textos de 2,2 mm, inclusive as vermelhas
    alturas = {round(e.dxf.char_height, 6) for d in doc.modelspace().query("DIMENSION")
               for e in doc.blocks.get(d.dxf.geometry) if e.dxftype() == "MTEXT"}
    assert alturas == {round(dx.ALT_COTA * escala / 10, 6)}


@pytest.mark.parametrize("escala,total,comp", [(75, 7.0, 4.0), (50, 12.0, 6.0), (50, 5.0, None)])
def test_barra_n2_fora_do_gabarito_e_secao_sem_sobrepor_niveis(escala, total, comp):
    par = pm.Parametros()
    res = calc.calcular(calc.Estaca(pm.HELICE, 60, total), CAMADAS, SPT, par)
    ra = arm.verificar(res, arm.Armadura(6, 12.5, *arm.ESTRIBOS[12.5], comprimento_m=comp), par)
    doc = ezdxf.read(io.StringIO(dx.gerar_dxf(res, ra, par, escala=escala).decode("utf8")))
    msp = doc.modelspace()
    dt = dx.detalhe(res, ra)
    # a barra N2 desenhada à parte, com o texto de identificação girado sobre ela
    assert any(p.dxf.layer == "FERRO" and len(p) == 3 for p in msp.query("LWPOLYLINE"))
    rotulo = [t for t in msp.query("TEXT") if t.dxf.text.startswith("6 N2 Ø 12,5 C=")]
    assert rotulo and rotulo[0].dxf.rotation == 90
    assert rotulo[0].dxf.text.endswith(dx._n(dt.c_long))
    # nenhum rótulo de nível cai dentro da faixa vertical ocupada pela seção e pelo estribo
    k = escala / 10
    secao = [c for c in msp.query("CIRCLE") if abs(c.dxf.radius - 30) < 1e-6]
    sec = max(secao, key=lambda c: c.dxf.center.y)              # a da elevação, não a da ponta
    textos_secao = [t.dxf.insert.y for t in msp.query("TEXT")
                    if "N1 Ø" in t.dxf.text or t.dxf.text == "6 N2 Ø 12,5"]
    y_min, y_max = min(textos_secao) - 2 * k, sec.dxf.center.y + 30 + 12 * k
    for t in msp.query("TEXT"):
        if t.dxf.text in ("TÉRMINO", "NÍVEL PONTA", "DA ESTACA", "ARMADURA"):
            assert not (y_min < t.dxf.insert.y < y_max), (t.dxf.text, escala)


def test_layers_cores_estilo_standard_e_titulo_a_esquerda():
    res, ra, par = verificar(60, 6, 16.0, 6.0)
    doc = ezdxf.read(io.StringIO(dx.gerar_dxf(res, ra, par).decode("utf8")))
    cores = {"FERRO": 160, "TEXTARM": 50, "TÍTULOS": 124, "HATCH": 253}
    assert {n: doc.layers.get(n).color for n in cores} == cores
    msp = doc.modelspace()
    assert {t.dxf.style for t in msp.query("TEXT")} == {"Standard"}
    solo = [h for h in msp.query("HATCH") if h.dxf.pattern_name == "EARTH"]
    assert solo and {h.dxf.layer for h in solo} == {"HATCH"}
    assert {h.dxf.color for h in solo} == {256} and {h.dxf.pattern_angle for h in solo} == {45}
    titulos = {t.dxf.text: t for t in msp.query("TEXT[layer=='TÍTULOS']")}
    assert "ESTACAS Ø60" in titulos and "ESCALA 1/50" in titulos
    assert titulos["ESTACAS Ø60"].dxf.halign == titulos["ESCALA 1/50"].dxf.halign == 0  # esquerda
    assert titulos["ESTACAS Ø60"].dxf.align_point.x == titulos["ESCALA 1/50"].dxf.align_point.x
    assert "N3" in {t.dxf.text for t in msp.query("TEXT[layer=='TEXTARM']")}


def test_niveis_reais_estribo_e_aneis_no_diametro_real():
    res, ra, par = verificar(60, 8, 16.0, 6.0)
    doc = ezdxf.read(io.StringIO(dx.gerar_dxf(res, ra, par, escala=75).decode("utf8")))
    msp = doc.modelspace()
    t = {e.dxf.text for e in msp.query("TEXT")}
    assert {"+0,00m", "-6,00m", "-12,00m"} <= t           # fundo do bloco, término e ponta
    dt = dx.detalhe(res, ra)
    raios = [round(c.dxf.radius, 3) for c in msp.query("CIRCLE[layer=='FERRO']")]
    assert raios.count(round(dt.r_est, 3)) >= 2            # estribo da seção e o desenhado à parte
    a = ra.armadura
    assert round(dx._r_anel(dt.r_ponta, a), 3) in raios   # estribo final N4
    assert round(dt.r_est_em(dt.z_cone[0]), 3) in raios     # N5: um círculo, o maior
    assert round(dt.r_est_em(dt.z_cone[-1]), 3) not in raios
    assert {"AÇO", "UNIT", "TOTAL", "mm", "cm", "kgf", "(X1)", "50A"} <= t


def test_estribos_n5_no_cone_com_espacamento_dos_n1_e_comprimento_var():
    res, ra, par = verificar(60, 8, 16.0, 6.0)
    a, dt = ra.armadura, dx.detalhe(res, ra)
    s = a.s_cm
    ultimo_n1 = (dt.n_estribos - 1) * s
    assert dt.z_cone[0] == pytest.approx(ultimo_n1 + s)
    assert all(b - a_ == pytest.approx(s) for a_, b in zip(dt.z_cone, dt.z_cone[1:]))
    assert dt.z_cone[-1] < dt.comp and dt.z_cone[0] >= dt.comp - dt.cone
    raios = [dt.r_est_em(z) for z in dt.z_cone]
    assert raios == sorted(raios, reverse=True) and raios[0] < dt.r_est   # afunilando
    n5 = {p.pos: p for p in dx.posicoes(res, ra, 3)}["5"]
    assert n5.variavel and n5.quant == 3 * len(dt.z_cone) and n5.phi_mm == a.phi_t_mm
    assert n5.total_cm == 3 * sum(round(2 * 3.141592653589793 * r) for r in raios)
    doc = ezdxf.read(io.StringIO(dx.gerar_dxf(res, ra, par, 3).decode("utf8")))
    t = [e.dxf.text for e in doc.modelspace().query("TEXT")]
    assert "VAR" in t and "C=VAR" in t and f"{len(dt.z_cone)} N5 Ø 6,3" in t
    # estribos desenhados no cone, um por posição, cada vez mais estreitos
    larg = {round(abs(l.dxf.end.x - l.dxf.start.x), 3)
            for l in doc.modelspace().query("LINE[layer=='FERRO']")}
    assert all(round(2 * r, 3) in larg for r in raios)


@pytest.mark.parametrize("escala", dx.ESCALAS)
def test_cotas_na_layer_cotas_cor_3_texto_acima_e_hachura_earth_proporcional(escala):
    res, ra, par = verificar(40, 6, 12.5, 6.0)
    doc = ezdxf.read(io.StringIO(dx.gerar_dxf(res, ra, par, escala=escala).decode("utf8")))
    msp = doc.modelspace()
    assert doc.layers.get("COTAS").color == 3
    assert {d.dxf.layer for d in msp.query("DIMENSION")} == {"COTAS"}
    estilo = doc.dimstyles.get(dx.COTA).dxf
    assert estilo.dimtad == 1 and estilo.dimtix == 1         # texto acima da linha de cota
    terra = [h for h in msp.query("HATCH") if h.dxf.pattern_name == "EARTH"]
    assert {round(h.dxf.pattern_scale, 4) for h in terra} == {round(escala / 20, 4)}  # 1/50: 2,5


@pytest.mark.parametrize("escala", dx.ESCALAS)
def test_texto_das_cotas_verticais_a_esquerda_da_linha(escala):
    res, ra, par = verificar(60, 8, 16.0, 6.0)
    doc = ezdxf.read(io.StringIO(dx.gerar_dxf(res, ra, par, escala=escala).decode("utf8")))
    verticais = [d for d in doc.modelspace().query("DIMENSION") if d.dxf.angle == 90]
    assert len(verticais) >= 4
    for d in verticais:
        x_linha = d.dxf.defpoint.x                    # ponto na linha de cota
        texto = next(e for e in doc.blocks.get(d.dxf.geometry) if e.dxftype() == "MTEXT")
        assert texto.dxf.insert.x < x_linha, d.dxf.text


def test_faixas_de_distribuicao_n1_e_n5_com_texto_junto_a_linha():
    res, ra, par = verificar(60, 8, 16.0, 6.0)
    dt = dx.detalhe(res, ra)
    doc = ezdxf.read(io.StringIO(dx.gerar_dxf(res, ra, par).decode("utf8")))
    msp = doc.modelspace()
    textos_faixa = {t.dxf.text: t for t in msp.query("TEXT[layer=='COTAS_N1']")}
    assert f"N1 {dt.n_estribos} C/18" in textos_faixa
    assert f"N5 {len(dt.z_cone)} C/18" in textos_faixa
    linhas = [l for l in msp.query("LINE[layer=='COTAS_N1']")
              if abs(l.dxf.start.x - l.dxf.end.x) < 1e-6 and abs(l.dxf.start.y - l.dxf.end.y) > 1]
    assert len(linhas) == 2                                     # uma faixa para cada posição
    x_linha = linhas[0].dxf.start.x
    for t in textos_faixa.values():                             # texto a 0,8 mm de papel
        assert x_linha - t.dxf.align_point.x == pytest.approx(0.8 * 5)


@pytest.mark.parametrize("tipo", [pm.HELICE, pm.ESC_FLUIDO])
def test_cone_mantido_com_armadura_integral(tipo):
    par = pm.Parametros()
    res = calc.calcular(calc.Estaca(tipo, 40, 12.0), CAMADAS, SPT, par)
    ra = arm.verificar(res, arm.Armadura(6, 12.5, *arm.ESTRIBOS[12.5], comprimento_m=12.0), par)
    dt = dx.detalhe(res, ra)
    assert dt.comp == dt.L and dt.cone == dx.CONE and dt.z_cone
    assert [p.pos for p in dx.posicoes(res, ra)] == ["1", "2", "3", "4", "5"]


def test_escavada_sem_fluido_sem_cone_mesmo_com_armadura_parcial():
    par = pm.Parametros()
    res = calc.calcular(calc.Estaca(pm.ESC_SECO, 40, 12.0), CAMADAS, SPT, par)
    ra = arm.verificar(res, arm.Armadura(6, 12.5, *arm.ESTRIBOS[12.5], comprimento_m=6.0), par)
    assert dx.detalhe(res, ra).cone == 0
    t = textos(dx.gerar_dxf(res, ra, par))
    assert "N4" not in t and "E CONE)" not in t


def test_quantidade_abaixo_da_escala_e_volume_de_concreto():
    res, ra, par = verificar(60, 6, 16.0, 6.0)
    doc = ezdxf.read(io.StringIO(dx.gerar_dxf(res, ra, par, qtd_estacas=20).decode("utf8")))
    textos = {t.dxf.text: t for t in doc.modelspace().query("TEXT")}
    escala, qtd = textos["ESCALA 1/50"], textos["x20"]
    assert qtd.dxf.layer == "TÍTULOS" and qtd.dxf.insert.x == escala.dxf.insert.x
    assert qtd.dxf.insert.y < escala.dxf.insert.y
    assert "(X20)" in textos
    g = res.geometria
    vol = math.pi * 0.6 ** 2 / 4 * g.comprimento
    assert f"VOLUME DE CONCRETO UNITÁRIO = {vol:.2f} m3".replace(".", ",") in textos


def test_legenda_n2_com_circulo_da_barra_e_sem_simbolos_fora_da_fonte():
    res, ra, par = verificar(60, 6, 16.0, 6.0)
    msp = ezdxf.read(io.StringIO(dx.gerar_dxf(res, ra, par).decode("utf8"))).modelspace()
    assert not [t.dxf.text for t in msp.query("TEXT") if "·" in t.dxf.text]
    rot = next(t for t in msp.query("TEXT") if t.dxf.text == "6 N2 Ø 16")
    x, y = rot.dxf.align_point.x, rot.dxf.align_point.y
    pontos = [h for h in msp.query("HATCH") if h.dxf.layer == "FERRO"]
    assert any(abs(p.paths[0].edges[0].center.y - y) < 1e-6 and p.paths[0].edges[0].center.x < x
               for p in pontos if p.paths[0].edges)


def test_desenho_para_o_memorial_cabe_na_area_e_omite_a_escala():
    from reportlab.graphics.shapes import Path

    from estructo.fundacoes.estacas.fundacalc import desenho_pdf
    res, ra, par = verificar(40, 6, 12.5, 6.0)
    dados = dx.gerar_dxf(res, ra, par, 20)
    d = desenho_pdf.desenho(dados, 500, 700)
    assert d.width <= 500 + 1e-6 and d.height <= 700 + 1e-6
    assert max(d.width - 500, d.height - 700) == pytest.approx(0, abs=1e-6)  # encosta num lado
    letras = lambda dw: sum(isinstance(e, Path) for e in dw.contents[0].contents)  # noqa: E731
    sem = desenho_pdf.desenho(dados, 500, 700, sem_textos=("ESCALA 1/",))
    assert 0 < letras(sem) < letras(d)




def test_tarja_verificar_dimensionamento_quando_a_armadura_nao_atende():
    """Como no SapataCalc: com alguma verificação «não atende», a prancha leva a tarja
    «VERIFICAR DIMENSIONAMENTO!» a 45° sobre as tabelas de aço (layer ALERTA, vermelha também no
    alto contraste); com a armadura atendendo, não há tarja."""
    from estructo.fundacoes.estacas.fundacalc import desenho_pdf
    res, ok, par = verificar(40, 6, 12.5)                 # comprimento mínimo: atende
    assert ok.ok
    doc = ezdxf.read(io.StringIO(dx.gerar_dxf(res, ok, par).decode("utf8")))
    assert not doc.modelspace().query("*[layer=='ALERTA']")
    res, ruim, par = verificar(40, 6, 12.5, 6.0)          # comprimento menor que o mínimo
    assert not ruim.ok
    dados = dx.gerar_dxf(res, ruim, par)
    doc = ezdxf.read(io.StringIO(dados.decode("utf8")))
    tarja = doc.modelspace().query("TEXT[layer=='ALERTA']")
    assert sorted(t.dxf.text for t in tarja) == ["DIMENSIONAMENTO!", "VERIFICAR"]
    assert all(t.dxf.rotation == 45.0 for t in tarja)
    assert doc.modelspace().query("LWPOLYLINE[layer=='ALERTA']")
    # a tarja fica sobre a tabela de aço: o centro dela cai dentro da caixa das tabelas
    linhas = doc.modelspace().query("LINE[layer=='TEXTARM']")
    tab = [t for t in doc.modelspace().query("TEXT") if t.dxf.text == "RESUMO DE AÇO"][0]
    cx = sum(t.dxf.align_point.x for t in tarja) / 2
    assert abs(cx - tab.dxf.align_point.x) < 40 * 50 / 10 and linhas
    for modo in (desenho_pdf.PAPEL, desenho_pdf.CONTRASTE):
        assert desenho_pdf.VERMELHO_ALERTA in desenho_pdf.svg(dados, modo)
