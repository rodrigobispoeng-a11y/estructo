"""U.15e (refeito em 30/11/2026, pedido do Eng. Rodrigo: «que o desenho dele [seja] idêntico ao que é enviado à
prancha»): o corte esquemático do memorial é o DXF do corte da folha de fôrmas, desenhado no PDF pelo mesmo caminho do
PDF da folha (`saida_folha.desenhar_no_canvas`).

Oráculos (sem o código do memorial):
- identidade: as entidades do DXF que o memorial desenha (tipo, camada, texto) são as do DXF que vai para a folha
  (`planta_folha.documento` + `saida_folha.dxf_da_vista`), uma a uma;
- só o domínio (sem a tela): o corte guardado no edifício e a escala da vista dele na folha (1:100);
- escala no memorial, à mão (página de 170 × 200 mm, texto mínimo de 2 mm):
  a) corte de 20 000 × 25 000 mm do modelo, texto de 250 mm, folha em 1:100: 200 mm > 170 mm, não cabe na escala da
     folha; textos ≥ 2 mm só até 1:125 (250/125 = 2,0); 1:50, 1:75, 1:100 não cabem; 1:125 dá 160 × 200 mm, cabe → 125;
  b) o mesmo corte com a folha em 1:200: 100 × 125 mm, cabe → 200 (a escala da folha);
  c) texto de 100 mm: ≥ 2 mm só em 1:50, que não cabe (400 × 500 mm) → a menor escala que cabe: 1:125.
"""
from __future__ import annotations

import pytest

from estructo import memoria as me
from estructo.aplicacoes import memorial_descritivo as md
from estructo.desenho import memorial_pdf as mp
from estructo.desenho import planta_folha as plf
from estructo.modelo import Edificio, Pavimento, Projeto


def _caso_a():
    ed = Edificio("Ed. Teste", "Residencial", pavimentos=[
        Pavimento("Fundação", 0.0, 0.0, "Fundação"), Pavimento("Térreo", 3.0, 3.0, "Térreo"),
        Pavimento("Tipo", 6.0, 3.0, "Tipo", 4), Pavimento("Barrilete", 18.0, 3.0, "Barrilete")])
    ed.fundacao = "Sapatas"
    return ed


def _caso_b():
    return Edificio("Ed. Alto", "Residencial", pavimentos=[
        Pavimento("Térreo", 0.0, 0.0, "Térreo"), Pavimento("Tipo", 3.0, 3.0, "Tipo", 60)])


def _corte_da_tela(ed):
    from estructo_ui.corte_esquematico import exportar_dxf
    return plf.em_mm(exportar_dxf(ed, None), 1000.0)


def _entidades(dxf):
    saida = []
    for e in dxf.modelspace():
        texto = e.dxf.text if e.dxftype() == "TEXT" else ""
        saida.append((e.dxftype(), e.dxf.layer, texto))
    return saida


def _desenho(sec):
    return next(b for b in sec.blocos if isinstance(b, me.Desenho))


def test_o_corte_do_memorial_e_o_da_folha(qapp):
    from estructo.desenho import saida_folha as sf
    ed = _caso_a()
    proj = Projeto(edificios=[ed])
    sec = md.descricao_do_edificio(proj, ed, _corte_da_tela(ed))
    b = _desenho(sec)
    folha = sf.dxf_da_vista(plf.documento(plf.TIPO_CORTE, "Corte", _corte_da_tela(ed), 100))
    assert _entidades(plf.dxf_do_texto(b.dxf)) == _entidades(folha)
    textos = {t for _tp, _c, t in _entidades(folha)}
    assert {"CORTE ESQUEMÁTICO", "BARRILETE", "+18,00 m", "0,00 m"} <= textos
    assert b.escala == 0 and b.texto_minimo == proj.criterios_pranchas.texto_minimo_corte


def test_so_dominio_usa_o_corte_guardado_na_folha(qapp):
    from estructo.modelo.emissao import VistaFolha
    ed = _caso_a()
    proj = Projeto(edificios=[ed])
    assert not any(isinstance(b, me.Desenho) for b in md.descricao_do_edificio(proj, ed).blocos)   # nada guardado
    doc = plf.documento(plf.TIPO_CORTE, "Corte", _corte_da_tela(ed), 100)
    ed.documentos.append(doc)
    ed.vistas_folha.append(VistaFolha(folha_id="f1", documento_id=doc.id, escala=100))
    b = _desenho(md.descricao_do_edificio(proj, ed))
    assert b.escala == 100
    assert _entidades(plf.dxf_do_texto(b.dxf)) == _entidades(plf.dxf_do_documento(doc))


@pytest.mark.parametrize("texto, folha, esperado", [(250.0, 100, 125), (250.0, 200, 200), (100.0, 100, 125)])
def test_escala_no_memorial(texto, folha, esperado):
    assert mp.escala_no_memorial(20000.0, 25000.0, texto, folha, 170.0, 2.0, 200.0) == esperado


def test_no_pdf(qapp, tmp_path):
    from estructo.modelo import emissao as em
    from tests.test_saida_folha_p7f import _conteudo_pdf
    for ed in (_caso_a(), _caso_b()):
        proj = Projeto(edificios=[ed])
        caminho = tmp_path / f"{ed.nome}.pdf"
        mp.gerar_pdf(proj, ed, em.Folha("M", em.CONTEUDO_MEMORIAL, "A4"), [], caminho, mp.INTERMEDIARIO,
                     corte=_corte_da_tela(ed))
        assert "o mesmo desenho da folha de fôrmas), escala 1:" in \
            _conteudo_pdf(caminho).decode("cp1252", errors="replace")


def test_janela_passa_o_corte_da_folha(qtbot, tmp_path):
    """Pela janela: o memorial do edifício leva o corte que a folha de fôrmas receberia (sem pavimento destacado)."""
    from estructo_ui.janela_principal import JanelaPrincipal
    ed = _caso_a()
    proj = Projeto(edificios=[ed])
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.definir_projeto(proj, None)
    corte = j._processamentos_do_memorial(ed)["corte"]()
    assert _entidades(corte) == _entidades(_corte_da_tela(ed))
