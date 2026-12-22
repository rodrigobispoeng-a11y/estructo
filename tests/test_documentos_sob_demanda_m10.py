"""M10 (D-1950, 13/12/2026, Eng. Rodrigo: «Sim, sob demanda»): os documentos de desenho só se montam quando a folha
ou o editor os pedem. Abrir a OBRA-7 gastava 72 % do tempo montando e conferindo os 509 documentos que o modelador
não usa.

Oráculos independentes do código novo:
- o documento montado: `documento.de_dict` aplicado aqui à mão ao dicionário lido direto do SQLite (o caminho antigo);
- o arquivo regravado: as linhas do banco gravado depois de montar tudo (o caminho de sempre, `asdict` de cada
  documento), comparadas linha a linha com as do banco gravado sem montar nada;
- a validação: `validar` do projeto com tudo montado (a conta de sempre);
- a semântica de lista: a mesma operação numa `list` comum com os documentos montados pelo caminho antigo.
"""
from __future__ import annotations

import copy
import json
import pickle
import sqlite3
from pathlib import Path

import pytest

from estructo.desenho import documento as dd
from estructo.modelo import arquivo, validar
from estructo.modelo import arquivo_provisorio as provisorio
from estructo.modelo.arquivo_provisorio import ArquivoInvalido
from estructo.modelo.comandos import localizar
from estructo.modelo.documentos_sob_demanda import ListaDocumentos, Pendente, itens_crus, pendentes_no_projeto

EXEMPLO = Path(__file__).resolve().parents[1] / "exemplos" / "Edificio-exemplo-completo.estr"


def _docs_do_banco(caminho) -> list:
    """Oráculo: os documentos montados pelo caminho antigo, a partir das linhas do SQLite."""
    con = sqlite3.connect(caminho)
    saida = []
    for (dados,) in con.execute("SELECT dados FROM edificios ORDER BY ordem"):
        for d in json.loads(dados).get("documentos", []):
            saida.append(dd.de_dict({"formato": dd.FORMATO, "versao_formato": dd.VERSAO_FORMATO, **d}))
    con.close()
    return saida


def _linhas_do_banco(caminho) -> dict:
    con = sqlite3.connect(caminho)
    saida = {t: sorted(con.execute(f"SELECT * FROM {t}").fetchall())
             for t in ("projeto", "edificios", "pavimentos", "objetos")}
    con.close()
    return saida


@pytest.fixture(scope="module")
def canonico(tmp_path_factory) -> Path:
    """O exemplo regravado com tudo montado (o caminho de sempre): o arquivo que esta versão grava."""
    projeto = arquivo.abrir(EXEMPLO)
    for e in projeto.edificios:
        e.documentos.montar_todos()
    return arquivo.salvar(projeto, tmp_path_factory.mktemp("m10") / "canonico.estr")


def test_abrir_nao_monta_e_monta_igual_ao_caminho_antigo(canonico):
    projeto = arquivo.abrir(canonico)
    total = sum(len(e.documentos) for e in projeto.edificios)
    assert total > 0 and pendentes_no_projeto(projeto) == total
    montados = [d for e in projeto.edificios for d in e.documentos]
    assert montados == _docs_do_banco(canonico)
    assert pendentes_no_projeto(projeto) == 0
    # o mesmo objeto nas leituras seguintes (a identidade conta: memo de textos, histórico)
    assert all(a is b for a, b in zip(montados, (d for e in projeto.edificios for d in e.documentos)))


def test_validar_sem_montar_igual_a_conta_de_sempre(canonico):
    projeto = arquivo.abrir(canonico)
    referencia = arquivo.abrir(canonico)
    for e in referencia.edificios:
        e.documentos.montar_todos()
    assert validar(projeto) == validar(referencia)
    assert pendentes_no_projeto(projeto) == sum(len(e.documentos) for e in projeto.edificios)


def test_ida_e_volta_grava_o_mesmo_arquivo(canonico, tmp_path):
    projeto = arquivo.abrir(canonico)
    sem_montar = arquivo.salvar(projeto, tmp_path / "sem_montar.estr")
    assert pendentes_no_projeto(projeto) == sum(len(e.documentos) for e in projeto.edificios)
    assert _linhas_do_banco(sem_montar) == _linhas_do_banco(canonico)
    # metade montada (um documento editado no meio): o texto dos montados sai do asdict, o dos outros do lido
    projeto = arquivo.abrir(canonico)
    docs = projeto.edificios[0].documentos
    for k in range(0, len(docs), 2):
        docs[k]
    meio = arquivo.salvar(projeto, tmp_path / "meio.estr", memo_textos={})
    assert _linhas_do_banco(meio) == _linhas_do_banco(canonico)


def test_textos_guardados_do_salvar_nao_montam(canonico):
    projeto = arquivo.abrir(canonico)
    memo = {}
    while not arquivo.aquecer_textos(projeto, memo, limite_s=10):
        pass
    assert pendentes_no_projeto(projeto) == sum(len(e.documentos) for e in projeto.edificios)
    assert arquivo._linhas(projeto, memo) == arquivo._linhas(projeto)


def test_copia_de_recuperacao_sem_montar_volta_igual(canonico, tmp_path):
    projeto = arquivo.abrir(canonico)
    caminho = provisorio.salvar(projeto, tmp_path / "rec.json", memo_textos={}, incompleto=False)
    assert pendentes_no_projeto(projeto) == sum(len(e.documentos) for e in projeto.edificios)
    de_volta = provisorio.abrir(caminho)
    assert [d for e in de_volta.edificios for d in e.documentos] == _docs_do_banco(canonico)


def test_localizar_documento_sem_montar_os_outros(canonico):
    projeto = arquivo.abrir(canonico)
    e = projeto.edificios[0]
    alvo = json.loads(sqlite3.connect(canonico).execute("SELECT dados FROM edificios").fetchone()[0])["documentos"][-1]
    tipo, _pav, k, doc = localizar(e, alvo["id"])
    assert (k, doc.id) == (len(e.documentos) - 1, alvo["id"])
    assert e.documentos.pendentes() == len(e.documentos) - 1


# --- semântica de lista -------------------------------------------------------------------------------------------
def _lista(canonico) -> tuple[ListaDocumentos, list]:
    projeto = arquivo.abrir(canonico)
    return projeto.edificios[0].documentos, _docs_do_banco(canonico)[:len(projeto.edificios[0].documentos)]


def test_operacoes_de_lista_iguais_a_lista_comum(canonico):
    docs, comum = _lista(canonico)
    assert len(docs) == len(comum) >= 3
    assert docs[-1] == comum[-1] and docs[1:3] == comum[1:3]
    assert list(reversed(docs)) == list(reversed(comum))
    assert comum[0] in docs and docs.index(comum[2]) == 2 and docs.count(comum[0]) == 1
    assert docs == comum and not (docs != comum)
    docs, comum = _lista(canonico)
    assert docs.pop(1) == comum.pop(1) and docs == comum
    docs.remove(comum[0]); comum.remove(comum[0])
    assert docs == comum
    docs.sort(key=lambda d: d.nome); comum.sort(key=lambda d: d.nome)
    assert docs == comum and docs + [] == comum


def test_copias_e_pickle_levam_os_pendentes_sem_montar(canonico):
    docs, comum = _lista(canonico)
    docs[0]
    rasa = copy.copy(docs)
    assert isinstance(rasa, ListaDocumentos) and rasa.pendentes() == len(docs) - 1 and rasa[0] is docs[0]
    funda = copy.deepcopy(docs)
    assert funda.pendentes() == len(docs) - 1 and funda[0] is not docs[0]
    volta = pickle.loads(pickle.dumps(docs))
    assert volta.pendentes() == len(docs) - 1
    assert funda == comum and volta == comum
    # a cópia profunda divide o dicionário lido: montar e mudar um lado não muda o outro
    original = _lista(canonico)[0]
    copia = copy.deepcopy(original)
    original[1].aplicacao["marca_do_teste"] = 1
    original[1].niveis[0].nome = "MUDADO"
    assert "marca_do_teste" not in copia[1].aplicacao and copia[1].niveis[0].nome != "MUDADO"
    assert copia[1] == comum[1]


def test_documento_corrompido_abre_o_arquivo_e_acusa_ao_pedir(canonico, tmp_path):
    destino = tmp_path / "corrompido.estr"
    destino.write_bytes(Path(canonico).read_bytes())
    con = sqlite3.connect(destino)
    eid, dados = con.execute("SELECT id, dados FROM edificios").fetchone()
    e = json.loads(dados)
    e["documentos"][0]["escala"] = -5                     # escala fora da faixa: documento inválido
    con.execute("UPDATE edificios SET dados = ? WHERE id = ?", (json.dumps(e, sort_keys=True), eid))
    con.commit()
    con.close()
    projeto = arquivo.abrir(destino)                      # D-1950: o arquivo abre
    docs = projeto.edificios[0].documentos
    assert docs[1] is not None
    with pytest.raises(ArquivoInvalido, match=r"documentos\[0\].*escala"):
        docs[0]
    assert type(itens_crus(docs)[0]) is Pendente          # continua pendente; o erro volta a cada pedido


def test_forma_da_lista_ainda_e_conferida_ao_abrir(canonico, tmp_path):
    destino = tmp_path / "forma.estr"
    destino.write_bytes(Path(canonico).read_bytes())
    con = sqlite3.connect(destino)
    eid, dados = con.execute("SELECT id, dados FROM edificios").fetchone()
    e = json.loads(dados)
    e["documentos"][0] = "não é objeto"
    con.execute("UPDATE edificios SET dados = ? WHERE id = ?", (json.dumps(e, sort_keys=True), eid))
    con.commit()
    con.close()
    with pytest.raises(ArquivoInvalido, match="esperado objeto"):
        arquivo.abrir(destino)


# --- comandos do modelador (item 7 do 3º ranking de desempenho, 13/12/2026) ------------------------------------------
def test_comando_do_modelador_nao_monta_os_documentos(canonico):
    """O instantâneo do rollback copia as listas pelos itens crus: mover um pilar, desfazer e refazer não montam
    nenhum documento, e um comando recusado devolve a lista como estava (os mesmos itens, ainda pendentes).
    Oráculo: os documentos montados pelo caminho antigo, iguais aos de antes."""
    from estructo.modelo import comandos as cm
    projeto = arquivo.abrir(canonico)
    e = projeto.edificios[0]
    n = len(e.documentos)
    assert n and e.documentos.pendentes() == n
    itens = list(itens_crus(e.documentos))
    hist = cm.Historico(projeto)
    pilar = e.pilares[0]
    x0 = pilar.x
    hist.executar(cm.mover(e, [pilar.id], 0.05, 0.0))
    assert e.pilares[0].x == pytest.approx(x0 + 0.05)
    hist.desfazer()
    hist.refazer()
    assert e.documentos.pendentes() == n
    # recusado: o executar sem diferença (instantâneo de tudo) e com ela devolvem as listas cruas
    with pytest.raises(cm.ComandoRecusado):
        hist.executar(cm.mover(e, ["nao-existe"], 0.05, 0.0))
    assert list(itens_crus(e.documentos)) == itens and e.documentos.pendentes() == n
    instantaneo = cm._instantaneo(e)
    cm._restaurar(e, instantaneo)
    assert list(itens_crus(e.documentos)) == itens and e.documentos.pendentes() == n
    assert list(e.documentos) == _docs_do_banco(canonico)[:n]
