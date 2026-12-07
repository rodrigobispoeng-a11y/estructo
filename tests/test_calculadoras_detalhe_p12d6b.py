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
