"""U.15p (30/11/2026, D-1040): as memórias do último processamento guardadas num arquivo ao lado do projeto
(«Projeto.resultados», JSON comprimido), com a assinatura do modelo, para o memorial sair sem a sessão que processou.

Conferência à mão (sem cálculo novo: o arquivo guarda as memórias que o processamento já escreveu):
- caso das sapatas S1 e S2 de `test_fatia_sapata`: processadas, as duas memórias vão ao arquivo e voltam iguais
  (mesmo elemento, mesmas seções e o mesmo passo que não atende);
- reaberto, o memorial do grupo «sapatas» sai do arquivo, sem processamento na sessão (2 memórias);
- mudou a altura da S1 depois do processamento: a assinatura do modelo não bate, nenhuma memória do arquivo entra e
  o aviso diz por quê (hipótese conservadora da D-1040: o edifício inteiro, e não só o elemento mudado);
- com o processamento da sessão, ele vale e o arquivo não entra;
- arquivo ausente ou corrompido: nada, sem erro.
"""
from __future__ import annotations

import json

import pytest

from estructo import memoria as me
from estructo import resultados_salvos as rs


@pytest.fixture(scope="module")
def caso():
    from test_fatia_sapata import _caso

    from estructo.fundacoes.sapatas import processamento as ps
    proj, ed = _caso()
    return proj, ed, {"sapatas": ps.processar(proj, ed)}


def test_grava_e_le_as_memorias(caso, tmp_path):
    from estructo.aplicacoes import memorias as mm
    proj, ed, procs = caso
    projeto = tmp_path / "Obra.estr"
    caminho = rs.gravar(projeto, proj, {ed.id: procs}, data="30/11/2026")
    assert caminho == tmp_path / "Obra.resultados" and caminho.exists()
    salvos = rs.abrir(projeto)
    ms, aviso = rs.memorias_validas(salvos, proj, ed)
    originais = mm.memorias_do_grupo(ed, procs, "sapatas", proj)
    assert aviso is None and len(ms) == len(originais) == 2
    # o JSON troca tupla por lista (e `de_dict` volta o resumo a tupla): compara os dois no formato do JSON
    assert json.loads(json.dumps([m.para_dict() for m in ms])) == \
        json.loads(json.dumps([m.para_dict() for m in originais]))
    assert [(k, v.nome) for k, _t, v in ms[1].falhas()] == [(k, v.nome) for k, _t, v in originais[1].falhas()]


def test_memorial_do_grupo_sai_do_arquivo(caso, tmp_path):
    from estructo.aplicacoes import memorias as mm
    proj, ed, procs = caso
    projeto = tmp_path / "Obra.estr"
    rs.gravar(projeto, proj, {ed.id: procs})
    ms, _ = rs.memorias_validas(rs.abrir(projeto), proj, ed)
    sem_sessao = mm.memorias_do_grupo(ed, {"salvos": ms}, "sapatas", proj)
    assert [m.elemento for m in sem_sessao] == ["Sapata S1", "Sapata S2"]
    assert mm.memorias_do_grupo(ed, {"salvos": ms}, "sapatas", proj, ms[1].elemento_id)[0].elemento == "Sapata S2"
    assert mm.memorias_do_grupo(ed, {"salvos": ms}, "pilares", proj) == []
    todas, _avisos = mm.memorias_do_edificio(ed, processamentos={"salvos": ms}, projeto=proj)
    assert {"Sapata S1", "Sapata S2"} <= {m.elemento for m in todas}


def test_sessao_vale_sobre_o_arquivo(caso):
    from estructo.aplicacoes import memorias as mm
    proj, ed, procs = caso
    falsa = me.Memoria("x", "Sapata X", "Fundações")
    ms = mm.memorias_do_grupo(ed, {**procs, "salvos": [falsa]}, "sapatas", proj)
    assert "Sapata X" not in [m.elemento for m in ms] and len(ms) == 2


def test_modelo_mudado_nao_usa_o_arquivo(tmp_path):
    from test_fatia_sapata import _caso

    from estructo.fundacoes.sapatas import processamento as ps
    proj, ed = _caso()
    projeto = tmp_path / "Obra.estr"
    rs.gravar(projeto, proj, {ed.id: {"sapatas": ps.processar(proj, ed)}}, data="30/11/2026")
    s1 = next(s for p in ed.pavimentos for s in p.sapatas if s.nome == "S1")
    s1.altura += 0.10
    ms, aviso = rs.memorias_validas(rs.abrir(projeto), proj, ed)
    assert ms == [] and "modelo mudou depois do processamento de 30/11/2026" in aviso


def test_arquivo_ausente_ou_corrompido(caso, tmp_path):
    proj, ed, _ = caso
    assert rs.abrir(tmp_path / "Nada.estr") == {}
    (tmp_path / "Ruim.resultados").write_bytes(b"isto nao e gzip")
    assert rs.abrir(tmp_path / "Ruim.estr") == {}
    assert rs.memorias_validas({}, proj, ed) == ([], None)


def test_outro_edificio_do_arquivo_fica(caso, tmp_path):
    proj, ed, procs = caso
    projeto = tmp_path / "Obra.estr"
    rs.gravar(projeto, proj, {ed.id: procs})
    dados = rs.abrir(projeto)
    dados["edificios"]["outro"] = {"nome": "B", "assinaturas": {}, "data": "", "memorias": []}
    rs._escrever(rs.caminho_dos_resultados(projeto), dados)
    rs.gravar(projeto, proj, {ed.id: procs})
    assert set(rs.abrir(projeto)["edificios"]) == {ed.id, "outro"}


def test_janela_grava_ao_processar_e_usa_ao_reabrir(qtbot, monkeypatch, tmp_path):
    """Pela janela: o global de um projeto salvo grava o «.resultados»; outra janela abre o projeto, sem processar, e o
    memorial do grupo das sapatas sai do arquivo. O mesmo projeto com a S1 mudada não usa o arquivo."""
    from test_fatia_sapata import _caso

    from estructo.modelo import arquivo
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.janelas import andamento as ja
    monkeypatch.setattr(ja.JanelaAndamento, "exec", lambda self: ja.JanelaAndamento.executar_aqui(self))
    proj, ed = _caso()
    caminho = tmp_path / "Obra.estr"
    arquivo.salvar(proj, caminho)
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.definir_projeto(proj, caminho)
    j._edificio_de_trabalho = lambda: ed
    j.registro.executar("dimensionamento.fundacoes.processar")
    assert rs.caminho_dos_resultados(caminho).exists()

    reaberto = arquivo.abrir(caminho)
    ed2 = reaberto.edificios[0]
    j2 = JanelaPrincipal()
    qtbot.addWidget(j2)
    j2.definir_projeto(reaberto, caminho)
    assert not getattr(j2, "processamentos_sapatas", {}).get(ed2.id)
    pdf = tmp_path / "m.pdf"
    avisos = j2.memorial_do_relatorio(ed2, "sapatas", caminho=str(pdf))
    assert pdf.exists() and not any(a.startswith("Nenhum elemento") for a in avisos)

    next(s for p in ed2.pavimentos for s in p.sapatas if s.nome == "S1").altura += 0.10
    assert j2._processamentos_do_memorial(ed2)["salvos"] == []
