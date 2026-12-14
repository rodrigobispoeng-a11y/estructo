"""GD.15 (14/12/2026): a biblioteca do escritório com os mesmos bytes da padrão é lida uma vez só (as duas leituras do
«Gerar detalhamento» eram ~2,5 s cada na OBRA-3); com conteúdo diferente, cada uma é lida do seu arquivo."""
import shutil

from estructo.desenho import detalhes_tipicos as dt


def _biblioteca(caminho, nome):
    b = dt.BibliotecaDetalhes()
    b.detalhes.append(dt.DetalheTipico(nome=nome, categoria=b.categorias[0],
                                       primitivas=[dt.Primitiva("Linha", [(0.0, 0.0), (1.0, 0.0)])]))
    dt.gravar(b, caminho)


def test_escritorio_igual_a_padrao_le_uma_vez(tmp_path, monkeypatch):
    padrao = tmp_path / "padrao" / dt.NOME_PADRAO
    _biblioteca(padrao, "TIPICO A")
    usuario = tmp_path / ("detalhes-tipicos" + dt.EXTENSAO)
    shutil.copyfile(padrao, usuario)
    monkeypatch.setenv(dt.VARIAVEL_PADRAO, str(padrao))
    monkeypatch.setattr(dt, "_POR_CONTEUDO", {"chave": None, "lida": None})
    monkeypatch.setattr(dt, "_PADRAO_LIDA", {"chave": None, "lida": None})
    monkeypatch.setattr(dt, "_ESCRITORIO", {"caminho": None, "lida": None, "mtime": None})
    lidas = []
    original = dt._de_texto
    monkeypatch.setattr(dt, "_de_texto", lambda t, c: lidas.append(c) or original(t, c))
    dt.definir_biblioteca_do_escritorio(usuario)
    a, b = dt.biblioteca_do_escritorio(), dt.biblioteca_padrao()
    assert a is b and len(lidas) == 1
    assert [d.nome for d in a.detalhes] == [d.nome for d in dt.abrir(padrao).detalhes]

    # a do usuário editada (outro conteúdo): lida do arquivo dela; a padrão continua a que já estava lida
    _biblioteca(usuario, "TIPICO B")
    a2 = dt.biblioteca_do_escritorio()
    assert a2 is not b and [d.nome for d in a2.detalhes] == ["TIPICO B"]
    assert dt.biblioteca_padrao() is b and [d.nome for d in b.detalhes] == ["TIPICO A"]


def test_biblioteca_guardada_em_disco_volta_igual(tmp_path, monkeypatch):
    """GD.10b: a 2ª sessão lê a biblioteca do pickle guardado (pelo conteúdo e pelo código), igual à lida do JSON."""
    from dataclasses import asdict
    padrao = tmp_path / "padrao" / dt.NOME_PADRAO
    _biblioteca(padrao, "TIPICO A")
    monkeypatch.setenv("ESTRUCTO_MEMORIA_LANCES", str(tmp_path / "memoria" / "memoria-lances"))
    monkeypatch.setattr(dt, "_POR_CONTEUDO", {"chave": None, "lida": None})
    lidas = []
    original = dt._de_texto
    monkeypatch.setattr(dt, "_de_texto", lambda t, c: lidas.append(c) or original(t, c))
    a = dt._abrir_para_leitura(padrao)
    assert len(lidas) == 1 and list((tmp_path / "memoria" / "memoria-tipicos").rglob("*.pk"))
    monkeypatch.setattr(dt, "_POR_CONTEUDO", {"chave": None, "lida": None})      # outra sessão
    b = dt._abrir_para_leitura(padrao)
    assert len(lidas) == 1 and b is not a
    assert [asdict(d) for d in b.detalhes] == [asdict(d) for d in a.detalhes] and b.categorias == a.categorias
