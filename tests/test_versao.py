"""Versão do programa a cada atualização (pedido do Eng. Rodrigo, 14/11/2026).

Oráculo: contagem manual dos commits criados em cada teste (repositório git temporário), não a saída do próprio código.
"""
from __future__ import annotations

import shutil
import sqlite3
import subprocess

import pytest

from estructo import versao
from estructo.modelo import arquivo as arq
from tests.test_arquivo_projeto import ctx  # noqa: F401 (fixture)

pytestmark = pytest.mark.skipif(shutil.which("git") is None, reason="git não instalado")


def _git(raiz, *args):
    subprocess.run(["git", "-C", str(raiz), "-c", "user.name=t", "-c", "user.email=t@t", *args],
                   check=True, capture_output=True)


def _repo(tmp_path, titulos):
    raiz = tmp_path / "repo"
    raiz.mkdir()
    _git(raiz, "init", "-q", "-b", "main")
    for i, titulo in enumerate(titulos):
        (raiz / "a.txt").write_text(str(i))
        _git(raiz, "add", "a.txt")
        _git(raiz, "commit", "-q", "-m", titulo)
    return raiz


def test_numero_conta_as_atualizacoes_da_main(tmp_path):
    raiz = _repo(tmp_path, ["A.1: início (#1)", "A.2: tela (#2)", "A.3: arquivo (#5)"])
    v = versao.ler_versao(raiz)
    assert v.numero == f"{versao.SERIE}.3"        # 3 commits na main, à mão
    assert v.publicada and len(v.commit) >= 7 and v.data
    # mais uma atualização mesclada: o número sobe 1
    (raiz / "b.txt").write_text("x")
    _git(raiz, "add", "b.txt")
    _git(raiz, "commit", "-q", "-m", "A.4: mais (#7)")
    assert versao.ler_versao(raiz).numero == f"{versao.SERIE}.4"


def test_fora_da_main_leva_o_commit(tmp_path):
    raiz = _repo(tmp_path, ["um (#1)", "dois (#2)"])
    _git(raiz, "checkout", "-q", "-b", "frente")
    (raiz / "c.txt").write_text("x")
    _git(raiz, "add", "c.txt")
    _git(raiz, "commit", "-q", "-m", "trabalho")
    v = versao.ler_versao(raiz)
    assert not v.publicada
    assert v.numero == f"{versao.SERIE}.3+{v.commit}"


def test_sem_git_a_contagem_fica_desconhecida(tmp_path):
    v = versao.ler_versao(tmp_path)
    assert v.numero == f"{versao.SERIE}.?" and v.commit == ""
    assert versao.chave(v.numero) is None
    assert not versao.mais_nova(v.numero, "0.1.3") and not versao.mais_nova("0.1.3", v.numero)


def test_comparacao_de_versoes():
    assert versao.chave("0.1.421") == (0, 1, 421)
    assert versao.chave("0.1.421+abc1234") == (0, 1, 421)
    assert versao.mais_nova("0.1.10", "0.1.9")         # numérica, não alfabética
    assert versao.mais_nova("0.2.1", "0.1.900")
    assert not versao.mais_nova("0.1.9", "0.1.9")
    assert not versao.mais_nova("", "0.1.9")


def test_novidades_com_numero_do_pr(tmp_path):
    raiz = _repo(tmp_path, ["A.1: início (#1)", "sem PR", "A.3: arquivo (#15)"])
    itens = versao.novidades(raiz=raiz)
    assert [(n.titulo, n.pr) for n in itens] == [("A.3: arquivo", 15), ("sem PR", None), ("A.1: início", 1)]
    desde = versao.novidades(desde=f"{versao.SERIE}.1", raiz=raiz)       # 3 − 1 = 2 posteriores
    assert [n.pr for n in desde] == [15, None]
    assert versao.novidades(desde=f"{versao.SERIE}.3", raiz=raiz) == []
    md = versao.novidades_markdown(itens)
    assert md.startswith("## ") and "- A.3: arquivo (#15)" in md and "- sem PR\n" in md


# --- versão no arquivo de projeto -----------------------------------------------------------------
def _fixar(monkeypatch, numero):
    monkeypatch.setattr(versao, "atual", lambda: versao.Versao(numero, "abc1234", "2026-11-14T16:00:00-04:00", True))


def test_estr_guarda_a_versao_que_gravou(ctx, tmp_path, monkeypatch):  # noqa: F811
    proj, _, _, _ = ctx
    _fixar(monkeypatch, "0.1.400")
    caminho = arq.salvar(proj, tmp_path / "p.estr")
    con = sqlite3.connect(caminho)
    manifesto = dict(con.execute("SELECT chave, valor FROM manifesto"))
    con.close()
    assert manifesto["programa_versao"] == "0.1.400" and manifesto["programa_commit"] == "abc1234"
    assert arq.abrir_detalhado(caminho).versao_programa == "0.1.400"


def _com_campo_novo(caminho, pilar_id, versao_arquivo=None):
    con = sqlite3.connect(caminho)
    with con:
        con.execute("UPDATE objetos SET dados = json_set(dados, '$.campo_novo', 1) WHERE id = ?", (pilar_id,))
        if versao_arquivo is None:
            con.execute("DELETE FROM manifesto WHERE chave LIKE 'programa_%'")     # arquivo de antes de 14/11/2026
        else:
            con.execute("UPDATE manifesto SET valor = ? WHERE chave = 'programa_versao'", (versao_arquivo,))
    con.close()


def test_arquivo_de_versao_mais_nova_explica_e_pede_atualizar(ctx, tmp_path, monkeypatch):  # noqa: F811
    proj, e, _, _ = ctx
    _fixar(monkeypatch, "0.1.400")
    caminho = arq.salvar(proj, tmp_path / "p.estr")
    _com_campo_novo(caminho, e.pilares[0].id, "0.1.410")
    with pytest.raises(arq.ArquivoMaisNovo) as erro:
        arq.abrir(caminho)
    texto = str(erro.value)
    assert "0.1.410" in texto and "0.1.400" in texto and "Abrir Estructo" in texto and "campo_novo" in texto
    assert (erro.value.versao_arquivo, erro.value.versao_programa) == ("0.1.410", "0.1.400")
    assert isinstance(erro.value, arq.ArquivoInvalido)         # quem já tratava ArquivoInvalido segue tratando


def test_arquivo_antigo_sem_versao_com_campo_desconhecido(ctx, tmp_path, monkeypatch):  # noqa: F811
    """O caso do Edificio-exemplo (14/11/2026): .estr de um programa mais novo, gravado antes do número de versão."""
    proj, e, _, _ = ctx
    _fixar(monkeypatch, "0.1.400")
    caminho = arq.salvar(proj, tmp_path / "p.estr")
    _com_campo_novo(caminho, e.pilares[0].id)
    with pytest.raises(arq.ArquivoMaisNovo, match="versão mais nova") as erro:
        arq.abrir(caminho)
    assert "campo_novo" in str(erro.value) and erro.value.versao_arquivo == ""


def test_arquivo_mais_novo_sem_dado_novo_abre(ctx, tmp_path, monkeypatch):  # noqa: F811
    proj, _, _, _ = ctx
    _fixar(monkeypatch, "0.1.410")
    caminho = arq.salvar(proj, tmp_path / "p.estr")
    _fixar(monkeypatch, "0.1.400")
    assert arq.abrir_detalhado(caminho).versao_programa == "0.1.410"


# --- tela -----------------------------------------------------------------------------------------
def test_aviso_de_atualizacao_e_janela_sobre(qtbot, monkeypatch, tmp_path):
    from PySide6.QtCore import QSettings

    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.janelas.sobre import JanelaSobre
    config = QSettings(str(tmp_path / "c.ini"), QSettings.Format.IniFormat)
    config.setValue("versao/ultima_aberta", "0.1.390")
    _fixar(monkeypatch, "0.1.400")
    janela = JanelaPrincipal(config)
    qtbot.addWidget(janela)
    assert janela.windowTitle() == "ESTRUCTO 0.1.400"
    itens = [janela.lista_comandos.item(i).text() for i in range(janela.lista_comandos.count())]
    assert any("0.1.390 → 0.1.400 (10 atualizações)" in t for t in itens)
    assert config.value("versao/ultima_aberta") == "0.1.400"
    assert janela.barra_topo.versao.text() == "0.1.400 • novidades"
    monkeypatch.setattr(versao, "novidades", lambda limite=60, desde=None, raiz=None: [])
    janela.barra_topo.versao.click()                  # abre o Sobre com as novidades desde a 0.1.390
    assert janela.janela_sobre.isVisible() and janela.barra_topo.versao.text() == "0.1.400"
    janela.janela_sobre.close()
    novidades = [versao.Novidade("abc1234", "2026-11-14T16:01:39-04:00", "P.6i3d5: cálculo da sapata", 416)]
    sobre = JanelaSobre(janela, novidades=novidades)
    qtbot.addWidget(sobre)
    assert sobre.rotulo_versao.text() == "0.1.400"
    assert [sobre.lista.topLevelItem(0).text(c) for c in range(3)] == ["14/11/2026", "P.6i3d5: cálculo da sapata",
                                                                        "#416"]


# G15.1 (instalador): a cópia instalada não tem git; a versão vem do arquivo gravado no build.
def test_versao_empacotada_tem_prioridade_sobre_o_git(tmp_path):
    from estructo import versao as V
    (tmp_path / "estructo").mkdir()
    V.gravar_versao_empacotada(tmp_path / "estructo", V.Versao("0.1.706", "91e1e8a", "2026-11-28T15:00:00-04:00", True))
    v = V.ler_versao(tmp_path)
    assert (v.numero, v.commit, v.publicada) == ("0.1.706", "91e1e8a", True)


def test_versao_empacotada_invalida_cai_no_git(tmp_path):
    from estructo import versao as V
    (tmp_path / "estructo").mkdir()
    (tmp_path / "estructo" / V.ARQ_EMPACOTADA).write_text("{quebrado", encoding="utf-8")
    assert V.ler_versao_empacotada(tmp_path / "estructo") is None
    assert V.ler_versao(tmp_path).numero == f"{V.SERIE}.?"   # pasta sem git
