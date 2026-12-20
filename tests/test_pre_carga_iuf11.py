"""IU.F11 (05/12/2026): scipy e VTK carregados numa linha à parte na partida (o 1.º «Abrir» parava 7 s no notebook)."""
import importlib.util
from pathlib import Path

from estructo_ui import pre_carga


def test_modulos_existem_e_sao_de_terceiros():
    for nome in pre_carga.MODULOS:
        assert not nome.startswith(("estructo", "PySide6")), nome      # sem módulos do Estructo nem objetos do Qt
        assert importlib.util.find_spec(nome) is not None, nome


def test_carrega_e_ignora_o_que_falta():
    assert pre_carga._carregar(("scipy.linalg", "modulo_que_nao_existe_iuf11")) == ["scipy.linalg"]


def test_linha_de_fundo_daemon():
    linha = pre_carga.iniciar(("scipy.linalg",))
    assert linha.daemon and linha.name == "pre-carga"
    linha.join(30)
    assert not linha.is_alive()


def test_app_inicia_depois_da_coleta_na_linha_da_interface():
    texto = (Path(__file__).resolve().parents[1] / "app.py").read_text(encoding="utf-8")
    assert texto.index("pre_carga.iniciar()") > texto.index("coleta_lixo.instalar(app)")
    assert texto.index("pre_carga.iniciar()") < texto.index("from estructo_ui.janela_principal import")


def test_scipy_optimize_na_pre_carga_ja8f():
    """JA.8f (19/12/2026): o ELU da seção (calculadora de pilar) e as bielas do bloco importam o scipy.optimize; ele
    entra na pré-carga (a 1ª abertura da calculadora de pilar esperava ~0,5 s pelo import)."""
    assert "scipy.optimize" in pre_carga.MODULOS
    assert pre_carga.MODULOS.index("scipy.optimize") > pre_carga.MODULOS.index("scipy.linalg")
