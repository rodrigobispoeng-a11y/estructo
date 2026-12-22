"""G14V.14 (pedido do Eng. Rodrigo, 22/12/2026): resumo estrutural e relatório geral de vigas na aba «Relatórios» do
Viewer 3D, gerados junto com ele."""
from __future__ import annotations

import base64
import json
import re

import pytest

from estructo import execucao_global as eg
from estructo import relatorios_resultados as rr
from estructo.bim.viewer import Prancha, html_do_viewer
from estructo.modelo import Edificio, Pavimento
from estructo.vigas import processamento as pr
from estructo_ui import relatorios_viewer as rv
from test_fatia_viga_grelha import caso

PDF = b"%PDF-1.7\n%%EOF"


def _dados(html: str) -> dict:
    return json.loads(re.search(r"const D=(\{.*?\});\n", html, re.S).group(1))


@pytest.fixture
def arquivos(tmp_path):
    saida = []
    for nome in ("EST-01", "relatorio-resumo-estrutural"):
        (tmp_path / f"{nome}.pdf").write_bytes(PDF)
        saida.append(Prancha(nome, tmp_path / f"{nome}.pdf"))
    return saida


def _edificio():
    return Edificio("Torre", pavimentos=[Pavimento("Térreo", 0.0, 3.0, "Térreo")])


def test_relatorio_dentro_do_arquivo_sem_senha(arquivos):
    d = _dados(html_do_viewer(_edificio(), arquivos[:1], relatorios=arquivos[1:]))
    assert [p["titulo"] for p in d["pranchas"]] == ["EST-01"]
    (r,) = d["relatorios"]
    assert r["arquivo"] == "relatorio-resumo-estrutural" and base64.b64decode(r["uri"].split(",")[1]) == PDF
    assert _dados(html_do_viewer(_edificio(), arquivos[:1]))["relatorios"] == []


def test_com_senha_o_relatorio_nao_vai_no_arquivo_aberto(arquivos):
    html = html_do_viewer(_edificio(), arquivos[:1], relatorios=arquivos[1:], pranchas_no_site=True)
    d = _dados(html)
    assert [p["nome"] for p in d["pranchas"]] == ["EST-01"]
    assert [p["nome"] for p in d["relatorios"]] == ["relatorio-resumo-estrutural"]
    assert base64.b64encode(PDF).decode() not in html


@pytest.fixture
def contexto():
    proj, ed, ter, _v = caso(q=20.0)
    r = eg.ResultadoGlobal((eg.VIGAS,))
    r.vigas = {ter.id: pr.processar_pavimento(proj, ed, ter.id)}
    proj.obra.cliente = "Fulano de Tal | 529.982.247-25"
    proj.obra.clientes = ["Fulano de Tal | 529.982.247-25"]
    return rr.Contexto(ed, r, projeto=proj)


def test_gera_os_dois_pdf_sem_o_cpf_do_cliente(qapp, contexto, tmp_path, monkeypatch):
    from estructo_ui import relatorio_pdf as rp
    paginas, real = {}, rp.exportar

    def exportar(caminho, ctx, pags, **k):
        paginas[k["titulo"]] = "".join(h for _c, h in pags)
        return real(caminho, ctx, pags, **k)
    monkeypatch.setattr(rp, "exportar", exportar)
    saida = rv.gerar(contexto, tmp_path, [rv.RESUMO, rv.GERAL])
    assert [p.titulo for p in saida] == ["Resumo estrutural", "Relatório geral de vigas"]
    assert all(p.caminho.parent.name == "Relatorios" and p.caminho.read_bytes().startswith(b"%PDF") for p in saida)
    assert all(rv.do_viewer(p) for p in saida)
    assert "Fulano de Tal" in paginas["Resumo estrutural"] and "529.982" not in "".join(paginas.values())
    assert contexto.projeto.obra.clientes == ["Fulano de Tal | 529.982.247-25"]        # o projeto não muda


def test_dialogo_liga_os_relatorios_so_com_resultado(qtbot, contexto):
    from estructo_ui.janelas.opcoes_viewer import DialogoOpcoesViewer
    d = DialogoOpcoesViewer([], False, relatorios=rv.situacao(None))
    qtbot.addWidget(d)
    assert d.opcoes()["relatorios"] == [] and "processamento global" in d.nota_relatorios.text()
    d = DialogoOpcoesViewer([], False, relatorios=rv.situacao(contexto))
    qtbot.addWidget(d)
    assert d.opcoes()["relatorios"] == ["resumo", "geral"]
    d.relatorios["geral"].setChecked(False)
    assert d.opcoes()["relatorios"] == ["resumo"]
