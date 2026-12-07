"""P.7l (DOC-19, DOC-23): Emitir as folhas em DXF e PDF numa pasta.

Oráculo, pelas regras do fluxo de emissão (PLANEJAMENTO 13.6 e P.7g):
- uma folha montada e «aguardando emissão», nunca emitida, sai como R00 (carimbo e nome do arquivo) e fica Emitida R00;
- a folha «Atualizar detalhamento» R00 sai como R01 com a descrição das alterações;
- a já emitida em dia, se escolhida, sai com a revisão que tem e não sobe;
- «Emitir sem gerar revisão» grava os arquivos com a revisão atual e não muda a lista;
- a folha de fôrmas sem vistas sai como a planta do pavimento em DXF (P.7l1); o PDF dela é a P.7l2 (test_emitir_pdf_planta_p7l2).
"""
from __future__ import annotations

from pathlib import Path

import ezdxf

from estructo.desenho import arvore_detalhes as ad
from estructo.desenho import emitir as emt
from estructo.modelo import comandos as cm
from estructo.modelo import emissao as em
from tests.test_detalhes_arvore_p7i import _com_detalhes, _pav


def _montado():
    projeto, e, s1 = _com_detalhes()
    # liberadas para obra: a tarja «projeto não liberado» (25/11/2026) tem teste próprio
    e.folhas.append(em.Folha("Fundações", "Armação de fundações", "A1", _pav(e, "Fundação").id, fase=em.LIBERADO_OBRA))
    e.folhas.append(em.Folha("Fôrmas do Tipo", "Formas", "A1", _pav(e, "Tipo").id, fase=em.LIBERADO_OBRA))
    cm.aplicar(e, ad.puxar(e, e.folhas[0].id, [s1.id]).diferenca)
    em.salvar_folha(e.folhas[0])
    return projeto, e, s1


def test_emite_dxf_e_pdf_com_a_revisao_nova(tmp_path):
    projeto, e, s1 = _montado()
    folha = e.folhas[0]
    r = emt.emitir(projeto, e, [folha.id], tmp_path, "14/11/2026")
    nomes = sorted(Path(p).name for p in r.arquivos)
    assert nomes == ["001-SCO-LO-OBR-ARM-FUN-GER-R00.dxf", "001-SCO-LO-OBR-ARM-FUN-GER-R00.pdf"]    # 07/12: o código do escritório
    assert r.emitidas == [folha.id] and folha.status == em.AGUARDANDO               # o edifício não muda aqui
    nova = next(f for f in r.folhas if f.id == folha.id)
    assert (nova.status, nova.rotulo_revisao, nova.data_emissao) == (em.EMITIDA, "R00", "14/11/2026")
    textos = {t.dxf.text for t in ezdxf.readfile(next(p for p in r.arquivos if p.endswith(".dxf"))).query("TEXT")}
    # o carimbo já sai emitido; P.7m5: no carimbo do escritório a revisão sai como «00», com a descrição
    assert {"00", "14/11/2026", "EMISSÃO INICIAL DA PRANCHA"} <= textos
    assert (tmp_path / nomes[1]).read_bytes().startswith(b"%PDF")


def test_atualizar_sai_na_revisao_seguinte_e_sem_revisao_nao_muda(tmp_path):
    projeto, e, s1 = _montado()
    folha = e.folhas[0]
    em.emitir(folha, "14/11/2026")
    r = emt.emitir(projeto, e, [folha.id], tmp_path / "a", "15/11/2026", ["dxf"])
    assert r.emitidas == [] and r.arquivos[0].endswith("-R00.dxf")                  # emitida em dia: não sobe
    em.registrar_alteracao(folha, em.DETALHAMENTO, "armadura_fundacao", "S1")
    r = emt.emitir(projeto, e, [folha.id], tmp_path / "b", "15/11/2026", ["dxf"], sem_revisao=True)
    assert r.emitidas == [] and r.arquivos[0].endswith("-R00.dxf") and r.avisos == [emt.AVISO_SEM_REVISAO]
    r = emt.emitir(projeto, e, [folha.id], tmp_path / "c", "15/11/2026", ["dxf"])
    nova = next(f for f in r.folhas if f.id == folha.id)
    assert r.arquivos[0].endswith("-R01.dxf") and (nova.rotulo_revisao, nova.status) == ("R01", em.EMITIDA)
    assert nova.revisoes[-1].descricao == "Alterado detalhamento da fundação S1"


def test_folha_vazia_e_planta_sem_gravador_avisam(tmp_path):
    projeto, e, s1 = _montado()
    e.folhas.append(em.Folha("Vazia", "Armação de vigas"))
    formas, vazia = e.folhas[1], e.folhas[2]
    assert emt.e_de_planta(e, formas) and not emt.e_de_planta(e, e.folhas[0])
    r = emt.emitir(projeto, e, [formas.id, vazia.id], tmp_path, "14/11/2026")
    assert r.arquivos == [] and r.emitidas == []
    assert any("sem pavimento" in a for a in r.avisos) and any("vazia" in a for a in r.avisos)
    gravadas = []
    r = emt.emitir(projeto, e, [formas.id], tmp_path, "14/11/2026", ["dxf"],
                   gravar_planta=lambda pav, caminho: gravadas.append((pav, caminho)) or open(caminho, "w").close())
    assert gravadas == [(formas.pavimento_id, r.arquivos[0])] and r.emitidas == [formas.id]
    assert emt.emitir(projeto, e, [e.folhas[0].id], tmp_path, "14/11/2026", []).avisos == [
        "Escolha ao menos um formato (DXF ou PDF)."]


def test_janela_emitir_e_a_janela_principal(qtbot, tmp_path, monkeypatch):
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.janelas.emitir import JanelaEmitir
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.show()
    projeto, e, s1 = _montado()
    j.definir_projeto(projeto)
    janela = JanelaEmitir(projeto, e, str(tmp_path))
    qtbot.addWidget(janela)
    assert janela.escolhidas() == [e.folhas[0].id, e.folhas[1].id] and janela.formatos() == ["dxf", "pdf"]
    assert janela.tabela.item(1, 4).text() == "Planta do pavimento"
    janela.sem_revisao.setChecked(True)
    assert janela.aviso.isVisibleTo(janela) and "sem gerar revisão" in janela.aviso.text()
    monkeypatch.setattr(j, "_gravar_planta", lambda ed, pav, caminho: open(caminho, "w").close())
    r = j.emitir_folhas(str(tmp_path), [e.folhas[0].id, e.folhas[1].id], ["dxf"], False, "14/11/2026")
    assert len(r.arquivos) == 2 and [f.status for f in e.folhas] == [em.EMITIDA, em.EMITIDA]
    j.pilha_configuracoes.undo()
    assert [f.status for f in e.folhas] == [em.AGUARDANDO, em.EM_EDICAO]
