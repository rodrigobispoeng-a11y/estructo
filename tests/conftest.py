"""Configuração comum dos testes."""
import os

# Pedido do Eng. Rodrigo (09/11/2026): no Windows os testes não abrem janelas na tela. A plataforma
# "offscreen" do Qt desenha em memória; para ver as janelas, rode com QT_QPA_PLATFORM=windows.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest  # noqa: E402
from PySide6.QtCore import QSettings


@pytest.fixture(autouse=True)
def configuracoes_isoladas(tmp_path, monkeypatch):
    """Nenhum teste grava no layout real do usuário (registro do Windows)."""
    arquivo = str(tmp_path / "usuario.ini")
    monkeypatch.setattr("estructo_ui.janela_principal.configuracoes_do_usuario",
                        lambda: QSettings(arquivo, QSettings.Format.IniFormat))


@pytest.fixture(autouse=True)
def sem_dialogos_bloqueantes(monkeypatch):
    """Ao fechar janelas no fim dos testes, alterações não salvas são descartadas sem perguntar."""
    from PySide6.QtWidgets import QMessageBox
    monkeypatch.setattr(QMessageBox, "question", staticmethod(lambda *a, **k: QMessageBox.StandardButton.Discard))
    monkeypatch.setattr(QMessageBox, "critical", staticmethod(lambda *a, **k: QMessageBox.StandardButton.Ok))


@pytest.fixture(autouse=True)
def dados_do_edificio_sem_bloquear(monkeypatch):
    """Criar projeto abre os Dados do edifício (07/11/2026); nos testes a janela não bloqueia.
    Testes que precisam da janela trocam `exec` por conta própria."""
    from estructo_ui.janelas.edificio import JanelaEdificio
    monkeypatch.setattr(JanelaEdificio, "exec", lambda self: 0)


@pytest.fixture(autouse=True)
def apresentacao_de_unidades_padrao():
    """A apresentação de unidades é global (a do projeto aberto): cada teste começa no TQS."""
    import estructo.unidades as u
    u.definir_apresentacao()
    yield
    u.definir_apresentacao()


@pytest.fixture(autouse=True)
def escolha_de_novo_edificio_sem_bloquear(monkeypatch):
    """Novo edifício começa por uma escolha (edifício ou template); nos testes, aceita o padrão."""
    from estructo_ui.janelas.novo_edificio import DialogoNovoEdificio
    monkeypatch.setattr(DialogoNovoEdificio, "exec", lambda self: 1)


@pytest.fixture(autouse=True)
def janela_de_insercao_sem_bloquear(monkeypatch):
    """Pilar, viga e laje abrem a janela de inserção (MOD-17); nos testes ela aceita os valores lembrados."""
    from estructo_ui.janelas.insercao import JanelaInsercao
    monkeypatch.setattr(JanelaInsercao, "exec", lambda self: 1)


# Testes lentos (13/11/2026): mais de ~20 s cada na medição da suíte (Linux, um processo). Somam uns
# 14 min de cerca de 35 min. O CI do PR roda com -m "not lento"; o do main roda tudo, então nenhum
# teste deixa de rodar, só passa a rodar depois do merge. Teste novo que leve mais de ~20 s: pôr aqui
# ou usar @pytest.mark.lento no próprio teste. Medir: pytest --durations=30.
TESTES_LENTOS = {
    "tests/test_pilar_dimensoes.py::test_nm1r_sem_typeerror_quando_a_curva_comeca_fora",
    "tests/test_rotulos_inteiros.py::test_nenhum_rotulo_do_ribbon_cortado[500]",
    "tests/test_pilar_dimensoes.py::test_gama_n_envoltoria_das_duas_leituras",
    "tests/test_pilar_dimensoes.py::test_calculadora_majora_os_esforcos_finais_por_gama_n",
    "tests/test_pilar_calculadora.py::test_torcao_minima_com_bitola_menor_no_fim",
    "tests/test_pilar_calculadora_janela.py::test_torcao_e_estribo_automatico",
    "tests/test_pilar_metodo_geral_obliquo.py::test_so_mx_na_retangular_e_recusa",
    "tests/test_pilar_calculadora_janela.py::test_campos_com_unidade_tf_e_o_resultado_bate_com_o_nucleo",
    "tests/test_duplo_clique_maximiza.py::test_dois_cliques_no_vazio_maximizam_e_no_elemento_abrem_propriedades",
    "tests/test_marcadores_consistencia.py::test_marcadores_na_planta_no_3d_e_nas_ocorrencias",
    "tests/test_tema.py::test_amostra_abre_com_tema",
    "tests/test_pilar_calculadora.py::test_estribo_do_lance_na_calculadora",
    "tests/test_vista3d_widget.py::test_trocar_arranjo_modelo_e_fechar_aba_finalizam_a_vista_vtk",
}


# Testes que dependem do laço de eventos do Qt e falham com pytest-xdist no Windows (Predator, 13/11/2026: o QTimer
# do Despachante do MCP às vezes não dispara em 20 s, em testes diferentes do arquivo a cada rodada; o caminho não
# encurta depois do resize). Passam num processo só, então o CI roda estes num passo separado sem -n. Não deixam de
# rodar. Um item é um teste ou um arquivo inteiro.
TESTES_SERIAIS = {
    "tests/test_mcp_m2b.py",
    # O teste do caminho só encurta o nome se um teste anterior do arquivo já abriu a JanelaPrincipal (tema e fonte
    # da aplicação); sozinho no Windows ele falha. Por isso o arquivo inteiro, na ordem dele.
    "tests/test_rotulos_inteiros.py",
}


def _na_lista(nodeid: str, lista) -> bool:
    return any(nodeid == item or nodeid.startswith(item + "::") for item in lista)


def pytest_collection_modifyitems(config, items):
    for item in items:
        if item.nodeid in TESTES_LENTOS:
            item.add_marker(pytest.mark.lento)
        if _na_lista(item.nodeid, TESTES_SERIAIS):
            item.add_marker(pytest.mark.serial)
