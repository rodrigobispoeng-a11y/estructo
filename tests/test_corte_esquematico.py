"""C.9.2: corte esquemático como componente isolado, com estilo de desenho trocável."""
import math

from estructo_ui.widgets.corte_esquematico import (
    AVISO_PROVISORIO, CorteEsquematico, EstiloCorteProvisorio, NivelCorte, PainelCorte, formatar_cota,
)


class EstiloDeTeste:
    """Estilo substituto, como o desenho-modelo do Eng. Rodrigo entrará depois."""
    nome = "teste"

    def __init__(self):
        self.recebidos = []

    def desenhar(self, pintor, geometria, niveis, formatar):
        self.recebidos.append([(n.titulo, formatar(n.cota), n.selecionado) for n in niveis])


def _niveis():
    return [NivelCorte("t", "Térreo", 0.0, 3.0), NivelCorte("c", "Cobertura", 3.0, 3.0, True)]


def test_estilo_provisorio_continua_disponivel_com_a_nota(qtbot):
    # C.9.7: o padrão passou a ser o desenho-modelo (tests/test_corte_modelo.py); o provisório
    # continua trocável e só ele mostra a nota de representação provisória
    assert "provisória" in AVISO_PROVISORIO
    painel = PainelCorte(EstiloCorteProvisorio())
    qtbot.addWidget(painel)
    assert isinstance(painel.corte.estilo, EstiloCorteProvisorio)
    assert "provisória" in painel.nota.text().lower()


def test_estilo_trocavel_recebe_titulos_cotas_e_selecao(qtbot):
    estilo = EstiloDeTeste()
    corte = CorteEsquematico()
    qtbot.addWidget(corte)
    corte.definir_estilo(estilo)
    corte.definir_niveis(list(reversed(_niveis())))           # o componente ordena de baixo para cima
    corte.resize(320, 400)
    corte.grab()                                            # força o paintEvent
    assert estilo.recebidos[-1] == [("Térreo", formatar_cota(0.0), False), ("Cobertura", formatar_cota(3.0), True)]


def test_escala_vertical_e_clique(qtbot):
    corte = CorteEsquematico()
    qtbot.addWidget(corte)
    corte.resize(320, 400)
    corte.definir_niveis(_niveis())
    # base 0 m e topo 6 m ocupam a altura útil: escala linear
    meio = (corte.y_da_cota(0.0) + corte.y_da_cota(6.0)) / 2
    assert math.isclose(corte.y_da_cota(3.0), meio)
    assert corte.chave_em(corte.y_da_cota(1.5)) == "t"
    assert corte.chave_em(corte.y_da_cota(4.5)) == "c"


def test_nivel_invalido_nao_e_desenhado(qtbot):
    corte = CorteEsquematico()
    qtbot.addWidget(corte)
    corte.definir_niveis(_niveis() + [NivelCorte("x", "X", float("nan"), 3.0)])
    assert len(corte.niveis()) == 2 and corte.ignorados() == 1
