"""Item 8 do 3º ranking de desempenho (13/12/2026, gravar e cópia de recuperação de obra grande).

1. Documento montado depois de lido e não mexido grava o texto do dicionário lido, como o pendente (M10): a
   preparação das folhas (EM.9) monta todos os documentos logo depois de abrir, e o Ctrl+S e a cópia de recuperação
   seguintes refaziam o texto de todos pelo `asdict` (OBRA-7: 2,4 s), embora nenhum tivesse mudado.
2. `dicionario_rapido.como_dicionario` no lugar do `asdict` nas gravações: o mesmo JSON.

Oráculos independentes do código novo:
- o arquivo gravado SEM montar nada (o caminho do M10, já aceito: o pendente grava o dicionário lido), linha a linha
  e byte a byte, contra o arquivo gravado depois de montar tudo;
- o documento mexido (revisão nova): o JSON escrito aqui à mão pelo `dataclasses.asdict` do documento montado;
- `json.dumps(dataclasses.asdict(...))` do projeto inteiro e de dataclasses de teste com todos os tipos de valor.
"""
from __future__ import annotations

import dataclasses
import json
import sqlite3
from pathlib import Path

from estructo.modelo import arquivo
from estructo.modelo import arquivo_provisorio as provisorio
from estructo.modelo.dicionario_rapido import como_dicionario
from estructo.modelo.documentos_sob_demanda import itens_crus, lido_igual, montado

EXEMPLO = Path(__file__).resolve().parents[1] / "exemplos" / "Edificio-exemplo-completo.estr"


def _linhas_do_banco(caminho) -> dict:
    con = sqlite3.connect(caminho)
    saida = {t: sorted(con.execute(f"SELECT * FROM {t}").fetchall())
             for t in ("projeto", "edificios", "pavimentos", "objetos")}
    con.close()
    return saida


def _compacto(valor) -> str:
    return json.dumps(valor, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)


def test_o_exemplo_tem_documento_lido_diferente_do_montado():
    """Pré-condição do teste: o arquivo do exemplo é de antes de campos novos do documento (o texto lido e o do
    `asdict` diferem), senão os testes abaixo não distinguiriam os dois caminhos."""
    projeto = arquivo.abrir(EXEMPLO)
    docs = projeto.edificios[0].documentos
    cru = itens_crus(docs)[0]
    assert _compacto(cru.dados) != _compacto(dataclasses.asdict(docs[0]))


def test_montado_sem_mexer_grava_como_lido(tmp_path):
    sem_montar = arquivo.salvar(arquivo.abrir(EXEMPLO), tmp_path / "sem_montar.estr", memo_textos={})
    projeto = arquivo.abrir(EXEMPLO)
    for e in projeto.edificios:
        e.documentos.montar_todos()
    assert all(lido_igual(d) is not None for e in projeto.edificios for d in itens_crus(e.documentos))
    montados = arquivo.salvar(projeto, tmp_path / "montados.estr", memo_textos={})
    assert _linhas_do_banco(montados) == _linhas_do_banco(sem_montar)
    # sem memorando (o caminho inteiro, `asdict` de cada documento) o arquivo é o de sempre
    inteiro = arquivo.salvar(projeto, tmp_path / "inteiro.estr")
    assert _linhas_do_banco(inteiro) == _linhas_do_banco(montados)


def test_texto_guardado_do_pendente_serve_ao_montado():
    projeto = arquivo.abrir(EXEMPLO)
    memo: dict = {}
    while not arquivo.aquecer_textos(projeto, memo):
        pass
    crus = itens_crus(projeto.edificios[0].documentos)
    textos = [memo[id(x)][2] for x in crus]
    projeto.edificios[0].documentos.montar_todos()
    for d, texto in zip(projeto.edificios[0].documentos, textos):
        assert montado(d)
        assert arquivo.texto_do_documento(d, memo) is texto      # o mesmo texto, sem refazer


def test_documento_mexido_grava_o_montado(tmp_path):
    projeto = arquivo.abrir(EXEMPLO)
    ed = projeto.edificios[0]
    doc = ed.documentos[0]
    doc.nome = "mexido"
    doc.revisao += 1                       # o que todo comando faz ao documento que altera (IU.F37)
    assert lido_igual(doc) is None
    caminho = arquivo.salvar(projeto, tmp_path / "mexido.estr", memo_textos={})
    (linha,) = sqlite3.connect(caminho).execute("SELECT dados FROM edificios").fetchone()
    assert _compacto(json.loads(linha)["documentos"][0]) == _compacto(dataclasses.asdict(doc))
    # o desfazer devolve a revisão lida: volta a gravar o lido
    doc.nome, doc.revisao = itens_crus(arquivo.abrir(EXEMPLO).edificios[0].documentos)[0].dados["nome"], doc.revisao - 1
    assert lido_igual(doc) is not None


def test_copia_de_recuperacao_montado_sem_mexer_igual_ao_pendente():
    sem_montar = provisorio.para_texto(arquivo.abrir(EXEMPLO), memo_textos={}, incompleto=False)
    projeto = arquivo.abrir(EXEMPLO)
    memo: dict = {}
    provisorio.para_partes(projeto, memo_textos=memo, incompleto=False)         # textos dos pendentes guardados
    for e in projeto.edificios:
        e.documentos.montar_todos()
    assert provisorio.para_texto(projeto, memo_textos=memo, incompleto=False) == sem_montar
    assert provisorio.para_texto(projeto, memo_textos={}, incompleto=False) == sem_montar


# --- como_dicionario ------------------------------------------------------------------------------------------------
@dataclasses.dataclass
class _Folha:
    nome: str = "f"
    pontos: list = dataclasses.field(default_factory=lambda: [(0.0, 1.5), (2, 3)])


@dataclasses.dataclass
class _Tudo:
    texto: str = "á \"b\"\n"
    inteiro: int = 3
    real: float = 1e-300
    logico: bool = True
    nada: None = None
    tupla: tuple = (1, "a", None)
    lista_vazia: list = dataclasses.field(default_factory=list)
    folhas: list = dataclasses.field(default_factory=lambda: [_Folha(), _Folha("g", [])])
    por_numero: dict = dataclasses.field(default_factory=lambda: {1: _Folha(), 3: [(_Folha(),)], 2.5: {"x": ()}})
    aninhada: _Folha | None = dataclasses.field(default_factory=_Folha)
    conjunto_em_tupla: tuple = ((1, 2), ((3,),))


def test_como_dicionario_mesmo_json_que_asdict():
    for obj in (_Tudo(), _Tudo(folhas=[], aninhada=None), _Folha()):
        for opcoes in ({"sort_keys": True, "separators": (",", ":")}, {"indent": 2}):
            assert (json.dumps(como_dicionario(obj), ensure_ascii=False, **opcoes)
                    == json.dumps(dataclasses.asdict(obj), ensure_ascii=False, **opcoes))


def test_como_dicionario_no_projeto_inteiro():
    projeto = arquivo.abrir(EXEMPLO)
    for e in projeto.edificios:
        e.documentos.montar_todos()
    antes = json.dumps(dataclasses.asdict(projeto), ensure_ascii=False, sort_keys=True)
    assert json.dumps(como_dicionario(projeto), ensure_ascii=False, sort_keys=True) == antes
    # o modelo não muda (as listas só de valores simples saem como estão: o dicionário é só para o texto)
    assert json.dumps(dataclasses.asdict(projeto), ensure_ascii=False, sort_keys=True) == antes


# --- cópia de recuperação com o texto noutra linha ------------------------------------------------------------------
def _janela(qtbot, tmp_path):
    from PySide6.QtCore import QSettings

    from estructo.modelo import Criterio, Obra, Projeto
    from estructo_ui import preferencias as pref
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.janelas.criterios import SubstituirCriterios
    c = QSettings(str(tmp_path / "u.ini"), QSettings.Format.IniFormat)
    pref.gravar(c, pref.Preferencias(pasta_recuperacao=str(tmp_path / "rec")))
    jp = JanelaPrincipal(c)
    qtbot.addWidget(jp)
    jp.definir_projeto(Projeto(obra=Obra("Obra item 8")))
    jp.pilha_desfazer.push(SubstituirCriterios(jp.projeto, [Criterio("gama_c", 1.5)], jp.projeto.norma))
    return jp, SubstituirCriterios, Criterio


def test_copia_em_segundo_plano_grava_o_texto_de_sempre(qtbot, tmp_path):
    jp, _sub, _crit = _janela(qtbot, tmp_path)
    copia = jp.salvar_recuperacao(segundo_plano=True)
    qtbot.waitUntil(lambda: getattr(jp, "_copia_recuperacao", None) is None, timeout=10_000)
    jp._esperar_gravacao_recuperacao()
    assert copia.read_text(encoding="utf-8") == provisorio.para_texto(jp.projeto, incompleto=jp.incompleto_conhecido())


def test_copia_largada_se_o_modelo_mudou_no_meio(qtbot, tmp_path, monkeypatch):
    from estructo_ui import janela_principal as jpm
    jp, SubstituirCriterios, Criterio = _janela(qtbot, tmp_path)
    tentativas = []
    monkeypatch.setattr(jpm.QTimer, "singleShot", staticmethod(lambda ms, *a: tentativas.append(ms)))
    copia = jp.salvar_recuperacao(segundo_plano=True)
    jp._copia_recuperacao.linha.join()
    # um comando antes de a tela conferir o texto: o retrato não vale, nada é gravado e a cópia tenta de novo
    jp.pilha_desfazer.push(SubstituirCriterios(jp.projeto, [Criterio("gama_c", 1.4)], jp.projeto.norma))
    jp._esperar_gravacao_recuperacao()
    assert not copia.exists()
    assert jp.NOVA_TENTATIVA_SALVAMENTO_MS in tentativas
    # a próxima (sem comando no meio) grava
    jp.salvar_recuperacao(segundo_plano=True)
    jp._esperar_gravacao_recuperacao()
    assert copia.read_text(encoding="utf-8") == provisorio.para_texto(jp.projeto, incompleto=jp.incompleto_conhecido())
