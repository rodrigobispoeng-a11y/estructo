"""JA.22 (20/12/2026): a biblioteca de detalhes típicos do usuário é lida num processo de trabalho depois da partida;
a 1ª abertura de Blocos de detalhes só desfaz o pickle pronto. Oráculo: a leitura estrita do texto (`_de_texto`)."""
import pytest

from estructo.desenho import detalhes_tipicos as dt


@pytest.fixture(autouse=True)
def _sem_memoria(monkeypatch, tmp_path):
    monkeypatch.setenv("ESTRUCTO_MEMORIA_LANCES", str(tmp_path / "memoria-lances"))
    dt._COPIAS.update(par=None, proxima=None)
    yield
    dt._COPIAS.update(par=None, proxima=None)


def _biblioteca(nome="Detalhe A"):
    b = dt.BibliotecaDetalhes()
    b.detalhes.append(dt.DetalheTipico(nome=nome, categoria=b.categorias[0], escala=25,
                                       primitivas=[dt.Primitiva("Linha", [(0.0, 0.0), (1.0, 0.5)])]))
    return b


def _chave(b):
    return b.categorias, [dt.para_dict(d) for d in b.detalhes], b.camadas


def _sem_leitura(*_a, **_k):
    raise AssertionError("leu o arquivo de novo")


def test_copia_preparada_serve_a_primeira_abertura_sem_ler(tmp_path, monkeypatch):
    arq = tmp_path / "b.estructo-detalhes.json"
    dt.gravar(_biblioteca(), arq)
    estrita = dt._de_texto(arq.read_text(encoding="utf-8"), arq)
    dt.guardar_copia(dt.copia_preparada(arq))
    monkeypatch.setattr(dt, "_lida_do_conteudo", _sem_leitura)
    a, b = dt.abrir(arq), dt.abrir(arq)
    assert _chave(a) == _chave(b) == _chave(estrita) and a is not b


def test_arquivo_mudado_depois_da_copia_le_de_novo(tmp_path):
    arq = tmp_path / "b.estructo-detalhes.json"
    dt.gravar(_biblioteca("Detalhe A"), arq)
    dt.guardar_copia(dt.copia_preparada(arq))
    dt.gravar(_biblioteca("Detalhe B"), arq)
    assert dt.abrir(arq).detalhes[0].nome == "Detalhe B"


def test_sem_arquivo_nada_a_guardar(tmp_path):
    assert dt.copia_preparada(tmp_path / "nao-existe.json") is None
    dt.guardar_copia(None)
    assert dt._COPIAS["par"] is None


def test_janela_principal_le_num_processo_de_trabalho(qtbot, tmp_path, monkeypatch):
    from estructo_ui.janela_principal import JanelaPrincipal
    arq = tmp_path / "b.estructo-detalhes.json"
    dt.gravar(_biblioteca(), arq)
    estrita = dt._de_texto(arq.read_text(encoding="utf-8"), arq)
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    monkeypatch.setattr(j, "caminho_detalhes_tipicos", lambda: arq)
    monkeypatch.setattr(j, "BIBLIOTECA_EM_SEGUNDO_PLANO_BYTES", 1)
    futuro = j._ler_biblioteca_em_segundo_plano()
    futuro.result(120)
    qtbot.waitUntil(lambda: dt._COPIAS["par"] is not None, timeout=10000)
    monkeypatch.setattr(dt, "_lida_do_conteudo", _sem_leitura)
    assert _chave(dt.abrir(arq)) == _chave(estrita)
    # biblioteca pequena: nada em segundo plano (abre na hora)
    monkeypatch.setattr(j, "BIBLIOTECA_EM_SEGUNDO_PLANO_BYTES", 10 ** 9)
    assert j._ler_biblioteca_em_segundo_plano() is None


def test_app_prepara_a_biblioteca_depois_de_mostrar_a_janela():
    from pathlib import Path
    texto = (Path(__file__).resolve().parents[1] / "app.py").read_text(encoding="utf-8")
    assert texto.index("janela.preparar_biblioteca_em_segundo_plano()") > texto.index("janela.show()")
