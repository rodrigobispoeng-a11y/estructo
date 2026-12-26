"""P.12d6 (07/12/2026, Eng. Rodrigo): «para todas [as calculadoras], adicione um botão para exportar o detalhe em dxf»
e «detalhe de armaduras e memorial de cálculo». Oráculos: o DXF gravado relê no ezdxf com as mesmas entidades do
documento (contagem > 0 e o cabeçalho do Estructo), o PDF tem a assinatura %PDF e as páginas; sem resultado em dia
nada é gravado."""
import ezdxf
import pytest
from PySide6.QtWidgets import QMessageBox

from estructo.desenho import dxf_documento as dx


@pytest.fixture
def avisos(monkeypatch):
    lista = []
    monkeypatch.setattr(QMessageBox, "warning", staticmethod(lambda *a, **k: lista.append(a[2])))
    return lista


def _dxf_valido(caminho) -> None:
    doc = ezdxf.readfile(caminho)
    assert len(doc.modelspace()) > 0
    assert dx.do_estructo(doc)


def _pdf_valido(caminho) -> None:
    with open(caminho, "rb") as f:
        assert f.read(5) == b"%PDF-"


def test_todas_as_calculadoras_tem_os_dois_botoes(qtbot):
    from estructo_ui.janelas.calculadora_viga import JanelaCalculadoraViga
    from estructo_ui.janelas.calculadora_laje import CalculadoraLaje
    for j in (JanelaCalculadoraViga(perfil="TQS"), CalculadoraLaje()):
        qtbot.addWidget(j)
        assert j.exportador.botao_pdf.isEnabled()
        acoes = [j.exportador.botao_dxf, j.exportador.botao_pdf]
        assert all(b.parent() is not None for b in acoes)


def test_laje_exporta_as_duas_plantas_e_o_memorial(qtbot, tmp_path, avisos):
    from estructo_ui.janelas.calculadora_laje import CalculadoraLaje
    j = CalculadoraLaje()
    qtbot.addWidget(j)
    gravados = j.exportador.exportar_dxf(str(tmp_path / "laje.dxf"))
    assert len(gravados) == 2 and not avisos                      # positiva e negativa, um arquivo cada
    for g in gravados:
        _dxf_valido(g)
    pdf = j.exportador.exportar_pdf(str(tmp_path / "laje"))
    assert pdf.endswith(".pdf")
    _pdf_valido(pdf)


def test_sem_calcular_nao_exporta(qtbot, tmp_path, avisos):
    from estructo_ui.janelas.calculadora_estaca import CalculadoraEstaca
    j = CalculadoraEstaca()
    qtbot.addWidget(j)
    j.ponta.setValue(6.0)                                          # desatualiza
    assert j.exportador.exportar_dxf(str(tmp_path / "e.dxf")) is None
    assert j.exportador.exportar_pdf(str(tmp_path / "e.pdf")) is None
    assert len(avisos) == 2 and "Calcular" in avisos[0]
    assert not list(tmp_path.iterdir())
    assert j.calcular()
    _dxf_valido(j.exportador.exportar_dxf(str(tmp_path / "e.dxf"))[0])


def test_viga_memorial_traz_entrada_e_memoria(qtbot, tmp_path, avisos):
    from estructo_ui.exportar_calculadora import paginas
    from estructo_ui.janelas.calculadora_viga import JanelaCalculadoraViga
    j = JanelaCalculadoraViga(perfil="TQS")
    qtbot.addWidget(j)
    entrada, resultados = j.exportador._memorial()
    pags, imagens = paginas("Calculadora de viga", "", entrada, resultados, "ok")
    texto = " ".join(h for _c, h in pags)
    assert "bw" in texto and "20,00 cm" in texto                   # o campo como está na tela
    assert "bf" not in texto.split("Resultados")[0]                # mesa desligada: campo fora do memorial
    assert "Flexão (17.2)" in texto                                # a memória da tela
    assert len(imagens) == 1                                       # a seção
    _pdf_valido(j.exportador.exportar_pdf(str(tmp_path / "v.pdf")))


def test_puncao_muro_sapata_e_bloco_exportam_o_detalhe(qtbot, tmp_path, avisos):
    from estructo.fundacoes.blocos.contrato import Esforcos
    from estructo_ui.blocos.calculadora import CalculadoraBloco
    from estructo_ui.janelas.calculadora_muro import CalculadoraMuro
    from estructo_ui.janelas.calculadora_puncao import CalculadoraPuncao
    from estructo_ui.sapatas.calculadora import CalculadoraSapata
    p = CalculadoraPuncao()
    m = CalculadoraMuro()
    s = CalculadoraSapata(esforcos={"G": Esforcos(N=600.0), "Q": Esforcos(N=200.0)})
    b = CalculadoraBloco()
    for j in (p, m, s, b):
        qtbot.addWidget(j)
    assert p.calcular() and m.calcular() and s.calcular()
    for r in range(b.tabela.rowCount()):                          # só N: sem arranque tracionado (Q.5d3)
        for c in range(1, b.tabela.columnCount()):
            b.tabela.item(r, c).setText("0")
    b.calcular()
    for nome, j in (("p", p), ("m", m), ("s", s), ("b", b)):
        gravados = j.exportador.exportar_dxf(str(tmp_path / f"{nome}.dxf"))
        assert gravados, (nome, avisos)
        _dxf_valido(gravados[0])
