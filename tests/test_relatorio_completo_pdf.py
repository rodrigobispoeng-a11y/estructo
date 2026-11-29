"""R.7 (29/11/2026): o relatório completo do edifício em PDF (frente «Apresentação dos resultados»).

Oráculos, à mão e sem o código:
- roteiro no caso da fatia de pilares (`test_fatia_pilar.caso`: dois pilares, P1 e P2, de um lance cada): Básico =
  Validação por grupo, Resumo estrutural, Resumo de materiais, Pilares e o anexo (5 seções, sem página por pilar);
  Intermediário = as 5 + uma por pilar (7); Completo = as 7 + um lance por pilar (9);
- paginação: uma tabela de 200 linhas em A4 retrato não cabe numa folha; cada linha sai uma vez só (nenhuma cortada ou
  repetida), o título das colunas se repete no topo de cada folha e as folhas do sumário batem com as do documento;
- título com as maiúsculas de 4 mm (regra 7 do projeto): altura das maiúsculas da fonte × tamanho do h1 na página da
  tela × escala da tela para o papel = 4 mm.
"""
from __future__ import annotations

import re

import pytest

from estructo import execucao_global as eg
from estructo import relatorio_completo as rc
from estructo import relatorios_resultados as rr
from estructo.modelo.registro_processamento import RegistroProcessamento

from test_fatia_pilar import caso


@pytest.fixture(scope="module")
def ctx_pilares():
    from estructo.pilares import processamento as pp
    proj, ed = caso()
    r = eg.ResultadoGlobal((eg.PORTICO, eg.PILARES))
    r.pilares = pp.processar(proj, ed)
    ed.processamento = RegistroProcessamento()
    return rr.Contexto(ed, r, registro=ed.processamento, projeto=proj)


def test_roteiro_por_nivel(ctx_pilares):
    basico = rc.roteiro(ctx_pilares, rc.Opcoes(nivel=rc.BASICO))
    assert [s.titulo for s in basico] == ["Validação por grupo", "Resumo estrutural", "Resumo de materiais", "Pilares",
                                         "Anexo A — Ocorrências do processamento"]
    assert [s.numero for s in basico] == ["1", "2", "3", "4", "A"]
    inter = rc.roteiro(ctx_pilares)                              # Intermediário é o padrão
    pilares = [s for s in inter if s.endereco.startswith("pilar/")]
    assert len(inter) == 7 and [s.numero for s in pilares] == ["4.1", "4.2"]
    assert [s.titulo.split(" — ")[0] for s in pilares] == ["P1", "P2"]
    completo = rc.roteiro(ctx_pilares, rc.Opcoes(nivel=rc.COMPLETO))
    lances = [s for s in completo if s.nivel == 3]
    assert len(completo) == 9 and [s.numero for s in lances] == ["4.1.1", "4.2.1"]
    assert lances[0].endereco == f"{pilares[0].endereco}/1"


def test_grupos_e_resumos_escolhidos(ctx_pilares):
    so = rc.roteiro(ctx_pilares, rc.Opcoes(grupos=set(), resumo=False, materiais=False, ocorrencias=False))
    assert [s.titulo for s in so] == ["Validação por grupo"]


def test_versao_de_impressao_sem_acoes_e_com_numero(ctx_pilares):
    p1 = ctx_pilares.resultado.pilares.ordenados()[0]
    tela = rr.pagina("grupo/pilares", ctx_pilares)
    assert "acao:conferir" in tela and "estructo:pilar/" in tela and "Clique no pilar" in tela
    papel = rc.para_impressao(tela, "4", "h1 { font-size: 30px; }")
    assert "acao:" not in papel and "estructo:" not in papel and "Clique" not in papel
    assert "Marcar o grupo como conferido" not in papel
    inicio = rr.pagina("inicio", ctx_pilares)
    assert "acao:pdf_completo" in inicio and "Relatório completo em PDF" not in rc.para_impressao(inicio)
    assert "<h1>4&nbsp;&nbsp;Pilares" in papel and f">{p1.nome}<" in papel        # o nome fica, sem o link
    assert papel.index("h1 { font-size: 30px; }") < papel.index("</style>")
    pilar = rc.para_impressao(rr.pagina(f"pilar/{p1.pilar_id}", ctx_pilares))
    assert "acao:3d" not in pilar and "|</span>" not in pilar                     # a barra de atalhos sai inteira


def test_capa_avisa_grupo_nao_conferido(ctx_pilares):
    capa = rc.capa(ctx_pilares, rc.Opcoes(), "29/11/2026")
    assert "Grupos ainda não conferidos pelo engenheiro: Pilares" in capa and "29/11/2026" in capa
    assert "Intermediário" in capa


def test_anexo_de_ocorrencias(ctx_pilares):
    html = rc.pagina_da_secao(rc.Secao("A", "Anexo", "ocorrencias"), ctx_pilares)
    assert "Ocorrências do processamento" in html


def test_sumario_com_as_folhas():
    secoes = [rc.Secao("1", "Validação por grupo", "inicio"), rc.Secao("2", "Pilares", "grupo/pilares"),
              rc.Secao("2.1", "P1", "pilar/p1", 2)]
    html = rc.sumario(secoes, {"1": 3, "2": 4, "2.1": 5})
    assert re.search(r"2\.1&nbsp;&nbsp;P1</td><td[^>]*>5<", html)


def test_nome_do_arquivo():
    from types import SimpleNamespace as NS
    assert rc.nome_do_arquivo(NS(nome="Ed. Sol: torre A"), "2026-11-29") == "Relatorio-Ed.-Sol-torre-A-2026-11-29.pdf"


# --------------------------------------------------------------------------------------------- PDF (Qt)
def _paginas_do_pdf(caminho) -> int:
    return len(re.findall(rb"/Type\s*/Page\b", caminho.read_bytes()))


def _textos_por_folha(doc, folha) -> list[str]:
    """O texto de cada folha do documento diagramado (pelo retângulo de cada bloco na paginação do Qt)."""
    from PySide6.QtGui import QTextCursor  # noqa: F401
    h = folha.altura_pagina
    saida = [""] * doc.pageCount()
    b = doc.begin()
    lay = doc.documentLayout()
    while b.isValid():
        r = lay.blockBoundingRect(b)
        if b.text().strip():
            saida[min(int(r.top() // h), len(saida) - 1)] += b.text() + "\n"
        b = b.next()
    return saida


def test_tabela_longa_sem_cortar_linha_e_com_titulo_repetido(qtbot, tmp_path):
    from estructo_ui import relatorio_pdf as rp
    linhas = [[f"linha {i}", f"valor {i}", "ok"] for i in range(200)]
    html = rr._pagina("<h1>Teste</h1>" + rr._tabela(["Coluna A", "Coluna B", "Situação"], linhas))
    caminho = tmp_path / "t.pdf"
    r = rp.exportar(str(caminho), None, [("1", html), ("2", "<h1>Outra</h1>")], titulo="Teste", edificio="Ed",
                    rodape="Estructo · 29/11/2026", capa_html=rr._pagina("<h1 class='capa'>Capa</h1>"),
                    sumario=lambda f: rc.sumario([rc.Secao("1", "Teste", ""), rc.Secao("2", "Outra", "")], f))
    escritor_folha = rp.folha_de(rp._escritor(str(tmp_path / "x.pdf"), "x"))
    doc = rp.documento(rc.para_impressao(html, estilo=rp.estilo_de_impressao(escritor_folha)), escritor_folha, None)
    n = doc.pageCount()
    assert n >= 2                                                  # 200 linhas não cabem numa folha
    # capa + sumário (1 folha) + tabela (n) + «Outra» (1)
    assert r.folhas == 1 + 1 + n + 1 == _paginas_do_pdf(caminho)
    assert dict(r.secoes) == {"1": 3, "2": 3 + n}
    textos = _textos_por_folha(doc, escritor_folha)
    todas = "".join(textos)
    for i in range(200):
        assert len(re.findall(rf"^linha {i}$", todas, re.M)) == 1
    from PySide6.QtGui import QTextTable
    tabela = next(f for f in doc.rootFrame().childFrames() if isinstance(f, QTextTable))
    assert tabela.format().headerRowCount() == 1                   # o Qt repete o título das colunas em cada folha


def test_titulo_com_4_mm(qtbot, tmp_path):
    from PySide6.QtGui import QFont, QFontMetricsF

    from estructo_ui import relatorio_pdf as rp
    folha = rp.folha_de(rp._escritor(str(tmp_path / "x.pdf"), "x"))
    css = rp.estilo_de_impressao(folha)
    px = float(re.search(r"h1 \{ font-size: ([\d.]+)px", css).group(1))
    f = QFont(rp.fonte_padrao())
    f.setPixelSize(int(round(px)))
    f.setWeight(QFont.Weight.DemiBold)
    altura_mm = QFontMetricsF(f).capHeight() * folha.escala / folha.px_por_mm
    assert altura_mm == pytest.approx(4.0, abs=0.15)


def test_relatorio_completo_do_caso(qtbot, tmp_path, ctx_pilares):
    from estructo_ui import relatorio_pdf as rp
    from estructo_ui.janelas.relatorio_global import imagem_do_recurso
    caminho = tmp_path / "rel.pdf"
    r = rp.exportar_relatorio_completo(str(caminho), ctx_pilares, rc.Opcoes(nivel=rc.COMPLETO), data="29/11/2026",
                                       versao="0.1.1", recurso=imagem_do_recurso)
    folhas = dict(r.secoes)
    assert list(folhas) == [s.numero for s in rc.roteiro(ctx_pilares, rc.Opcoes(nivel=rc.COMPLETO))]
    assert list(folhas.values()) == sorted(folhas.values()) and folhas["1"] >= 3     # capa e sumário antes
    assert r.folhas == _paginas_do_pdf(caminho) >= len(folhas) + 2


def test_janela_gera_o_relatorio_completo(qtbot, tmp_path, ctx_pilares):
    from estructo_ui.janelas.relatorio_global import DialogoRelatorioCompleto, JanelaRelatorioGlobal
    j = JanelaRelatorioGlobal([], contexto=ctx_pilares)
    qtbot.addWidget(j)
    assert j.botao_pdf.isEnabled()
    d = DialogoRelatorioCompleto(j, ctx_pilares)
    qtbot.addWidget(d)
    op = d.opcoes()
    assert op.nivel == rc.INTERMEDIARIO and op.grupos == {"pilares"} and op.resumo and op.ocorrencias
    d.grupos.item(0).setCheckState(d.grupos.item(0).checkState().__class__.Unchecked)
    assert d.opcoes().grupos == set()
    assert j.exportar_relatorio_completo(str(tmp_path / "r.pdf"), op) == _paginas_do_pdf(tmp_path / "r.pdf")
    # a página aberta também sai paginada, com cabeçalho e rodapé
    j.ir("grupo/pilares")
    assert j.exportar_pdf(str(tmp_path / "p.pdf")) == _paginas_do_pdf(tmp_path / "p.pdf") >= 1
