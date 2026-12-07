"""P.12d6b (07/12/2026, Eng. Rodrigo: «para todas, adicione um botão para exportar o detalhe em dxf», «detalhe de
armaduras e memorial de cálculo»): o detalhe das calculadoras que ainda não tinham desenho, pelos desenhos do modelo.

Oráculos à mão (cada teste diz o cálculo): o número de barras no corte é o do arranjo do motor; o comprimento do
estribo é o das medidas externas, 2·(b + h) + 2 ganchos, com o gancho de 135° = máx(5φ; 5 cm) + 2,5φ (9.4.6.1)."""
import ezdxf
import pytest

from estructo.aplicacoes import calculadoras_detalhe as cdet
from estructo.aplicacoes import viga_desenho as vd
from estructo.desenho import dxf_documento as dx


def _textos(doc) -> list[str]:
    return [o.anotacao.texto for o in doc.objetos if o.anotacao is not None and o.anotacao.texto]


def _circulos(doc, nivel) -> int:
    return sum(1 for o in doc.objetos if o.nivel == nivel and o.primitiva is not None
               and o.primitiva.tipo == "Círculo")


def _dentro(p, poli) -> bool:
    """Raio para a direita (contagem de cruzamentos)."""
    x, y, dentro = p[0], p[1], False
    for (x1, y1), (x2, y2) in zip(poli, poli[1:] + poli[:1]):
        if (y1 > y) != (y2 > y) and x < x1 + (y - y1) * (x2 - x1) / (y2 - y1):
            dentro = not dentro
    return dentro


def _relê(doc, tmp_path, nome="d.dxf"):
    caminho = tmp_path / nome
    dx.exportar(doc, str(caminho))
    lido = ezdxf.readfile(caminho)
    assert dx.do_estructo(lido) and len(lido.modelspace()) > 0
    return lido


# ------------------------------------------------------------------------------------------------ viga
def test_viga_secao_com_barras_estribo_e_porta_estribos(tmp_path):
    from estructo.vigas import calculadora as calc
    r = calc.calcular(calc.DadosSecao(bw=0.20, h=0.60, fck=25, md=180, vd=150))
    doc = cdet.documento_viga(r)
    # barras no corte: as do arranjo tracionado + 2 porta-estribos (não há As′)
    assert r.arranjo_comp is None
    assert _circulos(doc, vd.N_PONTOS) == r.arranjo.n + 2
    t = _textos(doc)
    assert "Seção" in t and "20/60" in t
    # estribo de 2 ramos ø5, cobrimento 3 cm: b = 20 − 6 = 14, h = 60 − 6 = 54, gancho = máx(2,5; 5) + 1,25 = 6,25;
    # C = 2·(14 + 54) + 2·6,25 = 148,5 → 149 cm; espaçamento do motor na chamada
    assert "C=149" in t and f"C/{vd._cm(r.estribos.s)}" in t
    assert "2" in t and "ø 10" in t                     # a chamada dos porta-estribos
    _relê(doc, tmp_path)


def test_viga_negativa_com_as_linha_pele_e_quatro_ramos(tmp_path):
    from estructo.vigas import calculadora as calc
    r = calc.calcular(calc.DadosSecao(bw=0.25, h=0.70, fck=25, md=-300, vd=300, td=20, ramos=4))
    doc = cdet.documento_viga(r)
    n_comp = r.arranjo_comp.n if r.arranjo_comp is not None else 2
    pele = 2 * r.pele.n_face if r.pele is not None else 0
    assert _circulos(doc, vd.N_PONTOS) == r.arranjo.n + n_comp + pele
    t = _textos(doc)
    # 4 ramos: 2 estribos iguais por posição, «2 N3 …»
    i = t.index(next(x for x in t if x.startswith("C/")))
    assert t[i - 3] == "2"
    _relê(doc, tmp_path)


def test_viga_sem_md_nao_detalha():
    from estructo.vigas import calculadora as calc
    r = calc.calcular(calc.DadosSecao(bw=0.20, h=0.50, fck=25, md=0.0, vd=50))
    with pytest.raises(cdet.SemDetalhe):
        cdet.documento_viga(r)


def test_viga_secao_t_desenha_a_mesa(tmp_path):
    from estructo.vigas import calculadora as calc
    r = calc.calcular(calc.DadosSecao(bw=0.20, h=0.50, fck=25, md=200, vd=100, bf=0.80, hf=0.10))
    doc = cdet.documento_viga(r)
    contorno = next(o for o in doc.objetos if o.nivel == vd.N_TEXTOS and o.primitiva is not None
                    and o.primitiva.tipo == "Polilinha" and o.primitiva.fechada)
    xs = [p[0] for p in contorno.primitiva.pontos]
    # a mesa de 80 cm a 1:25 no documento de 1:50: 80/25 cm de papel × 0,5 m do documento por cm = 1,6 m
    assert max(xs) - min(xs) == pytest.approx(80 / 25 * 0.5)
    assert len(contorno.primitiva.pontos) == 8
    _relê(doc, tmp_path)


def test_janela_da_viga_exporta_o_detalhe(qtbot, tmp_path, monkeypatch):
    from PySide6.QtWidgets import QMessageBox
    from estructo_ui.janelas.calculadora_viga import JanelaCalculadoraViga
    avisos = []
    monkeypatch.setattr(QMessageBox, "warning", staticmethod(lambda *a, **k: avisos.append(a[2])))
    j = JanelaCalculadoraViga(perfil="TQS")
    qtbot.addWidget(j)
    assert j.exportador.botao_dxf.isEnabled()
    gravados = j.exportador.exportar_dxf(str(tmp_path / "viga.dxf"))
    assert gravados and not avisos


# ------------------------------------------------------------------------------------------------ pilar
@pytest.mark.parametrize("kw", [dict(), dict(b=0.25, h=0.60, n=1500.0, mx_topo=-60.0, my_topo=40.0, mx_base=30.0),
                                dict(forma="circular", b=0.40, h=0.40, n=1500.0),
                                dict(forma="L", b=0.60, h=0.60, esp_x=0.20, esp_y=0.20, n=1500.0),
                                dict(forma="U", b=0.80, h=0.60, esp_x=0.20, esp_y=0.20, n=1500.0)])
def test_pilar_detalhe_pelo_desenho_do_modelo(kw, tmp_path):
    from estructo.pilares import calculadora as calc
    d = calc.DadosPilar(**kw)
    r = calc.calcular(d)
    doc = cdet.documento_pilar(d, r)
    assert doc.tipo == "armadura_pilar"
    t = _textos(doc)
    assert "Topo" in t and "Base" in t
    from estructo.desenho import ferro_desenho as fd
    chamadas = [fd.texto_chamada(o.ferro) for o in doc.objetos if o.ferro is not None]
    # sem arranque nem espera (D-1191): uma posição de barras só, com as barras do arranjo do motor, do pé ao topo
    # menos o cobrimento: 300 − 3 = 297 cm (fim no topo, 7.4.7 e D-309)
    arr = r.escolha.arranjo
    longas = [c for c in chamadas if "C=297" in c]
    assert longas and all(c.startswith(f"{arr.n_barras} N") for c in longas)
    _relê(doc, tmp_path)


def test_pilar_vazado_avisa_sem_detalhe():
    from estructo.pilares import calculadora as calc
    d = calc.DadosPilar(forma="vazada", b=0.80, h=0.80, esp_x=0.20, esp_y=0.20, n=1500.0)
    r = calc.calcular(d)
    with pytest.raises(cdet.SemDetalhe):
        cdet.documento_pilar(d, r)


# ------------------------------------------------------------------------------------------------ seção oblíqua
@pytest.mark.parametrize("kw, n", [(dict(), 6), (dict(forma="circular", n_barras=8), 8),
                                   (dict(forma="vazada", b=0.80, h=0.80, esp_x=0.20, esp_y=0.20), None),
                                   (dict(tabela=((-0.05, -0.2, 16.0), (0.05, -0.2, 16.0), (-0.05, 0.2, 12.5),
                                                 (0.05, 0.2, 12.5))), 4)])
def test_secao_obliqua_com_as_barras_dadas(kw, n, tmp_path):
    from estructo.pilares import secao_avulsa as sa
    d = sa.DadosSecaoAvulsa(**kw)
    secao = sa.montar_secao(d)
    doc = cdet.documento_secao_obliqua(secao, d)
    # um círculo por barra da seção (2 × 3 do padrão; 8 da circular; as 4 da tabela)
    assert _circulos(doc, vd.N_PONTOS) == (n if n is not None else len(secao.barras))
    t = _textos(doc)
    if "tabela" in kw:                       # a chamada separa as bitolas: «2 ø 16 + 2 ø 12.5»
        assert t[t.index("ø 16") - 1] == "2" and t[t.index("ø 12.5") - 1] == "2" and "+" in t
    assert "Estribo" in t
    if kw.get("forma") == "vazada":         # a hachura não cobre o furo (a seção é centrada: (0,1; 0,03) do documento está no furo)
        hachuras = [o.anotacao.pontos for o in doc.objetos if o.nivel == vd.N_HACHURA_SECAO]
        assert hachuras and not any(_dentro((0.1, 0.03), h) for h in hachuras)
    _relê(doc, tmp_path)


# ------------------------------------------------------------------------------------------------ escada
def test_escada_pelo_desenho_das_escadas(tmp_path):
    from estructo.aplicacoes import escada_lisa_calculo as ec
    from estructo.aplicacoes import escada_lisa_dimensionamento as edim
    from estructo.desenho import ferro_desenho as fd
    r = ec.calcular(ec.DadosEscadaLisa(vao=4.2, h=0.15, vinculo_pe="engastado"))
    doc = cdet.documento_escada(r)
    par = edim.parametros_da_rotina(r)
    n1 = [o.ferro for o in doc.objetos if o.ferro is not None and fd.texto_chamada(o.ferro).startswith("N1 ")]
    # a principal com a bitola e o espaçamento do cálculo (a mesma regra do escritório do modelo, `esc:escolher`)
    assert n1 and all(f.bitola == par.bitola_principal for f in n1)
    assert any(f.faixa and f.faixa[2] == pytest.approx(par.espacamento_principal) for f in n1)
    # 4,20 m / 0,28 = 15 pisos iguais: o lance do desenho tem a mesma inclinação do cálculo (tg α = 17,5/28)
    e = cdet.escada_do_calculo(r.dados)
    assert e.piso == pytest.approx(0.28) and e.desnivel_inicio == pytest.approx(16 * 0.175)
    _relê(doc, tmp_path)


def test_escada_com_patamar_avisa():
    from estructo.aplicacoes import escada_lisa_calculo as ec
    r = ec.calcular(ec.DadosEscadaLisa(patamar=1.2))
    with pytest.raises(cdet.SemDetalhe):
        cdet.documento_escada(r)


# ------------------------------------------------------------------------------------------------ chumbamento
def test_chumbamento_secao_e_elevacao(tmp_path):
    import math
    from estructo.concreto import chumbamento as ch
    from estructo.desenho import ferro_desenho as fd  # noqa: F401
    r = ch.calcular(ch.DadosChumbamento(vk=150.0, h=0.60, phi=16.0))
    doc = cdet.documento_chumbamento(r)
    assert _circulos(doc, vd.N_PONTOS) == r.n
    t = _textos(doc)
    # comprimento da barra = hef + ℓb (o ℓb básico, 9.4.2.4, para cima em cm): 15 + ⌈60,27⌉ = 76 cm
    lb = math.ceil(r.lb * 100 - 1e-9)
    assert lb == 61 and f"C={15 + lb}" in t
    assert "15" in t and "61" in t                       # as cotas do embutimento e do ℓb na elevação
    assert "existente" in t
    _relê(doc, tmp_path)


def test_janelas_ligam_o_botao_do_detalhe(qtbot, tmp_path, monkeypatch):
    from PySide6.QtWidgets import QMessageBox
    from estructo_ui.janelas.calculadora_chumbamento import CalculadoraChumbamento
    from estructo_ui.janelas.calculadora_escada import CalculadoraEscada
    from estructo_ui.janelas.calculadora_pilar import JanelaCalculadoraPilar
    from estructo_ui.janelas.calculadora_protendida import JanelaCalculadoraProtendida
    from estructo_ui.janelas.secao_obliqua import JanelaSecaoObliqua
    avisos = []
    monkeypatch.setattr(QMessageBox, "warning", staticmethod(lambda *a, **k: avisos.append(a[2])))
    for k, cls in enumerate((CalculadoraChumbamento, CalculadoraEscada, JanelaCalculadoraPilar, JanelaSecaoObliqua,
                               JanelaCalculadoraProtendida)):
        j = cls()
        qtbot.addWidget(j)
        if hasattr(j, "calcular"):
            j.calcular()
        else:
            j.recalcular()
        assert j.exportador.botao_dxf.isEnabled(), cls
        gravados = j.exportador.exportar_dxf(str(tmp_path / f"{k}.dxf"))
        assert gravados and not avisos, (cls, avisos)


# ------------------------------------------------------------------------------------------------ protendida
def test_protendida_viga_desenha_feixe_no_cabo_e_passiva_pelas_areas():
    """Oráculo à mão (D-1191): As,inf = máx(ELU; mín; ato) em ø 12.5 → n = ⌈As/1,227⌉ (≥ 2); em cima 2 ø 10;
    estribo de 2 ramos: s = ⌊2·Aφ/(Asw/s)·100⌋ limitado a 0,6·d ≤ 30 cm; o feixe tem o centroide no y do cabo."""
    import math
    from estructo.protensao import calculadora as calc
    from estructo.aplicacoes import calculadoras_detalhe as cd
    from estructo.vigas import parametros as pm
    r = calc.calcular(calc.DadosProtendida(mg1=250, mg2=100, mq=120, vg=150, vq=60))
    doc = cd.documento_protendida(r)
    t = [" ".join(_textos(doc))]
    as_inf = max(r.as_elu_inf, r.as_min, r.as_ato_inf)
    n = max(2, math.ceil(as_inf / pm.area_barra(12.5) - 1e-9))
    assert any(f"Inferior {n} ø 12.5" in x for x in t), t
    assert any("Superior 2 ø 10" in x for x in t), t
    phi_t = 5.0
    s = math.floor(min(2 * pm.area_barra(5.0) / r.cortante.asw * 100, 30.0, 0.6 * (70 - 4)))
    if s < 7:
        phi_t, s = 6.3, math.floor(min(2 * pm.area_barra(6.3) / r.cortante.asw * 100, 30.0, 0.6 * 66))
    assert any(f"Estribo ø {phi_t:g} c/{s}" in x for x in t), t
    assert any("8 cordoalhas" in x and "12,7" in x for x in t), t
    # círculos: as barras (contorno + cheio) e as 8 cordoalhas vazadas; pele 2x5 ø 8 com h = 70 > 60
    from estructo.aplicacoes import viga_desenho as vd
    assert _circulos(doc, vd.N_PONTOS) == n + 2 + 10 + 8


def test_protendida_laje_faixa_de_1m_com_cordoalhas_por_metro():
    from estructo.protensao import calculadora as calc
    from estructo.aplicacoes import calculadoras_detalhe as cd
    import math
    from estructo.vigas import parametros as pm
    r = calc.calcular(calc.DadosProtendida(elemento=calc.LAJE, h=0.22, n=4.0, y_cabo=0.04, mg1=40, mg2=20, mq=25,
                                           vg=40, vq=15))
    doc = cd.documento_protendida(r)
    t = [" ".join(_textos(doc))]
    as_inf = max(r.as_elu_inf, r.as_min, r.as_ato_inf)
    s = max(5, min(20, math.floor(pm.area_barra(10.0) / as_inf * 100)))
    assert any(f"Inferior ø 10 c/{s}" in x for x in t), t
    assert any("faixa 100/22" in x for x in t), t
    assert any("4 cordoalhas/m" in x for x in t), t


# ------------------------------------------------------------------------------------------------ V-PRO
def test_vpro_exporta_o_detalhe_de_passiva_e_cabos_e_o_memorial(qtbot, tmp_path, monkeypatch):
    from PySide6.QtWidgets import QMessageBox
    from estructo.protensao import vpro
    from estructo_ui.janelas import calculadora_vpro as cv
    avisos = []
    monkeypatch.setattr(QMessageBox, "warning", staticmethod(lambda *a, **k: avisos.append(a[2])))
    jan = cv.JanelaCalculadoraVPro(vpro.viga_avulsa("V1", 1000.0, 30.0, 30.0, 30.0, 50.0, 25.0, 140.0, 60.0))
    qtbot.addWidget(jan)
    gravados = jan.exportador.exportar_dxf(str(tmp_path / "vpro.dxf"))
    assert gravados and not avisos
    lido = ezdxf.readfile(gravados[0])
    camadas = {e.dxf.layer for e in lido.modelspace()}
    # o detalhe é o do «Detalhar viga» (passiva + cabos): o mesmo número de objetos do documento
    doc = jan.documentos_do_detalhe()[0]
    ref = vpro.documento_viga(jan.res, jan.passiva, jan.ajustes_cabos, "C1", jan.viga.nome,
                              edicoes=jan.edicoes_passiva, fretagem=jan.fretagem)
    assert len(doc.objetos) == len(ref.objetos)
    assert camadas
    from estructo_ui.exportar_calculadora import paginas
    entrada, resultados = jan.memorial_widgets()
    pags, _img = paginas("Viga protendida", "V1", entrada, resultados, jan.situacao())
    texto = " ".join(h for _c, h in pags)
    assert "Seção bw × h (cm)" in texto and "Asw/s (cm²/m)" in texto and "Poo (tf)" in texto
    pdf = jan.exportador.exportar_pdf(str(tmp_path / "vpro.pdf"))
    with open(pdf, "rb") as f:
        assert f.read(5) == b"%PDF-"
    jan.res = None                                              # sem resultado: nada é gravado
    assert jan.exportador.exportar_dxf(str(tmp_path / "x.dxf")) is None and avisos
