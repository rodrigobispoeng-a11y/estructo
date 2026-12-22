"""JA.23 (20/12/2026): depois de cada `abrir`, uma linha de fundo desfaz a cópia seguinte da biblioteca de detalhes
(detalhe a detalhe, cedendo a vez à tela); a próxima abertura leva a cópia pronta. Oráculo: a leitura estrita do texto
(`_de_texto`); cada abertura continua com objetos novos."""
import pytest

from estructo.desenho import detalhes_tipicos as dt


@pytest.fixture(autouse=True)
def _sem_memoria(monkeypatch, tmp_path):
    monkeypatch.setenv("ESTRUCTO_MEMORIA_LANCES", str(tmp_path / "memoria-lances"))
    dt._COPIAS.update(par=None, proxima=None)
    yield
    _esperar()
    dt._COPIAS.update(par=None, proxima=None)


def _esperar():
    linha = dt._COPIAS["linha"]
    if linha is not None:
        linha.join(30)


def _biblioteca(nome="Detalhe A", n=3):
    b = dt.BibliotecaDetalhes()
    for k in range(n):
        b.detalhes.append(dt.DetalheTipico(nome=f"{nome} {k}", categoria=b.categorias[k % 2], escala=25,
                                           primitivas=[dt.Primitiva("Linha", [(0.0, 0.0), (1.0, 0.5 + k)])]))
    return b


def _chave(b):
    return b.categorias, [dt.para_dict(d) for d in b.detalhes], b.camadas


def test_segunda_abertura_leva_a_copia_pronta(tmp_path, monkeypatch):
    arq = tmp_path / "b.estructo-detalhes.json"
    dt.gravar(_biblioteca(), arq)
    estrita = dt._de_texto(arq.read_text(encoding="utf-8"), arq)
    a = dt.abrir(arq)
    _esperar()
    pronta = dt._COPIAS["proxima"][1]
    import threading
    na_tela = []
    original = dt._desempacotar
    monkeypatch.setattr(dt, "_desempacotar", lambda *x, **k: (
        na_tela.append(1) if threading.current_thread() is threading.main_thread() else None) or original(*x, **k))
    b = dt.abrir(arq)
    assert b is pronta and na_tela == []                      # a da linha de fundo, sem desfazer na tela
    assert _chave(a) == _chave(b) == _chave(estrita)
    assert a is not b and all(x is not y for x, y in zip(a.detalhes, b.detalhes))
    assert a.categorias is not b.categorias and a.detalhes[0].primitivas[0] is not b.detalhes[0].primitivas[0]
    _esperar()
    c = dt.abrir(arq)                                         # e a seguinte é outra cópia nova
    assert c is not b and _chave(c) == _chave(estrita)


def test_copia_pronta_de_conteudo_antigo_nao_serve(tmp_path):
    arq = tmp_path / "b.estructo-detalhes.json"
    dt.gravar(_biblioteca("Detalhe A"), arq)
    dt.abrir(arq)
    _esperar()
    dt.gravar(_biblioteca("Detalhe B"), arq)
    assert dt.abrir(arq).detalhes[0].nome == "Detalhe B 0"


def test_linha_de_fundo_cede_entre_os_detalhes(tmp_path, monkeypatch):
    from estructo import prioridade
    cedidas = []
    monkeypatch.setattr(prioridade, "ceder", lambda: cedidas.append(1) or 0.0)
    arq = tmp_path / "b.estructo-detalhes.json"
    dt.gravar(_biblioteca(n=5), arq)
    dt.abrir(arq)
    _esperar()
    assert len(cedidas) == 5 and dt._COPIAS["proxima"] is not None
