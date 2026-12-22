"""JA.17 (20/12/2026): `dt.abrir` guarda a 1ª leitura do mesmo conteúdo e devolve uma cópia nova a cada vez (a janela
Blocos de detalhes edita a biblioteca no lugar). Oráculo: a leitura estrita do texto (`_de_texto`)."""
import json

import pytest

from estructo.desenho import detalhes_tipicos as dt


@pytest.fixture(autouse=True)
def _sem_memoria(monkeypatch, tmp_path):
    monkeypatch.setenv("ESTRUCTO_MEMORIA_LANCES", str(tmp_path / "memoria-lances"))
    dt._COPIAS.update(par=None, proxima=None)


def _biblioteca(nome="Detalhe A"):
    b = dt.BibliotecaDetalhes()
    b.detalhes.append(dt.DetalheTipico(nome=nome, categoria=b.categorias[0], escala=25,
                                       primitivas=[dt.Primitiva("Linha", [(0.0, 0.0), (1.0, 0.5)])]))
    return b


def _chave(b):
    return b.categorias, [dt.para_dict(d) for d in b.detalhes], b.camadas


def test_copias_novas_e_iguais_a_leitura_estrita(tmp_path):
    arq = tmp_path / "b.estructo-detalhes.json"
    dt.gravar(_biblioteca(), arq)
    estrita = dt._de_texto(arq.read_text(encoding="utf-8"), arq)
    a, b = dt.abrir(arq), dt.abrir(arq)
    assert _chave(a) == _chave(b) == _chave(estrita)
    assert a is not b and a.detalhes[0] is not b.detalhes[0] and a.categorias is not b.categorias
    dt.renomear_categoria(a, a.categorias[0], "Outra")          # editar uma não muda a próxima abertura
    assert _chave(dt.abrir(arq)) == _chave(estrita)


def test_conteudo_novo_le_de_novo(tmp_path):
    arq = tmp_path / "b.estructo-detalhes.json"
    dt.gravar(_biblioteca("Detalhe A"), arq)
    assert dt.abrir(arq).detalhes[0].nome == "Detalhe A"
    dt.gravar(_biblioteca("Detalhe B"), arq)
    assert dt.abrir(arq).detalhes[0].nome == "Detalhe B"


def test_arquivo_invalido_continua_erro(tmp_path):
    arq = tmp_path / "b.estructo-detalhes.json"
    dt.gravar(_biblioteca(), arq)
    dt.abrir(arq)
    dados = json.loads(arq.read_text(encoding="utf-8"))
    dados["detalhes"][0]["escala"] = 0
    arq.write_text(json.dumps(dados), encoding="utf-8")
    for _ in range(2):
        with pytest.raises(dt.ArquivoInvalido):
            dt.abrir(arq)
