"""GD.7 (14/12/2026, «Gerar detalhamento» da OBRA-3): a montagem das folhas sem trabalho repetido, com o mesmo
resultado. Oráculos: a biblioteca padrão lida uma vez é a mesma lida por `abrir` (e relida quando o arquivo muda); a
caixa do corte sem o documento é a de `dd.caixa(documento(...))` (a mesma conta, sem gravar o DXF)."""
from __future__ import annotations

import ezdxf
import pytest

from estructo.desenho import documento as dd
from estructo.desenho import detalhes_tipicos as dt
from estructo.desenho import planta_folha as plf


def _det(nome):
    return dt.DetalheTipico(nome=nome, categoria=dt.CATEGORIAS_PADRAO[0],
                            primitivas=[dt.Primitiva("Linha", [(0.0, 0.0), (1.0, 0.0)])])


def test_biblioteca_padrao_lida_uma_vez_e_relida_quando_muda(tmp_path, monkeypatch):
    arquivo = tmp_path / dt.NOME_PADRAO
    monkeypatch.setenv(dt.VARIAVEL_PADRAO, str(arquivo))
    monkeypatch.setitem(dt._PADRAO_LIDA, "chave", None)
    monkeypatch.setattr(dt, "_POR_CONTEUDO", {"chave": None, "lida": None})     # GD.15: a última lida pelo conteúdo
    dt.gravar(dt.BibliotecaDetalhes(detalhes=[_det("A")]), arquivo)
    lidas = []
    abrir = dt.abrir
    ler = dt._abrir_para_leitura
    monkeypatch.setattr(dt, "_abrir_para_leitura", lambda c: lidas.append(c) or ler(c))
    b1 = dt.biblioteca_padrao()
    assert dt.biblioteca_padrao() is b1 and len(lidas) == 1
    assert [d.nome for d in b1.detalhes] == [d.nome for d in abrir(arquivo).detalhes] == ["A"]
    dt.gravar(dt.BibliotecaDetalhes(detalhes=[_det("A"), _det("BB")]), arquivo)
    b2 = dt.biblioteca_padrao()
    assert len(lidas) == 2 and [d.nome for d in b2.detalhes] == ["A", "BB"]


@pytest.mark.parametrize("fixa", [False, True])
def test_caixa_do_desenho_igual_a_do_documento(fixa):
    doc = ezdxf.new("R2018")
    msp = doc.modelspace()
    msp.add_line((120.0, -35.0), (4810.0, 2200.0))
    msp.add_circle((900.0, 300.0), 450.0)
    msp.add_text("CORTE A", dxfattribs={"height": 25.0, "insert": (100.0, 2500.0)})
    if fixa:
        doc.header.custom_vars.append(plf.CAIXA_FIXA, "0;0;6000;3000")
    for n in (25, 50, 100):
        esperado = dd.caixa(plf.documento(plf.TIPO_CORTE, "", doc, n, "pav"))
        assert plf.caixa_do_desenho(doc) == esperado
