"""Pedido do Eng. Rodrigo (15/12/2026): «ao emitir uma folha em PDF ela deve automaticamente receber o código da
prancha». A emissão da lista já gravava `<código>.pdf` (D-1300); o «Exportar PDF» da folha aberta sugeria o título.

Oráculo à mão (nomenclatura do escritório NUMPLA-AGE-FASE-OBRA-PLANOS-CODELEM-LOCALIZAÇÃO-RREVISÃO, D-1300): a única
folha da lista (001), agente padrão SCO, fase «Liberado para obra» = LO, sem sigla de obra nos critérios (o campo
sai, D-1350), armação de fundações sem pavimento = ARM-FUN-LOC, nunca emitida = R00 → 001-SCO-LO-ARM-FUN-LOC-R00.
"""
from __future__ import annotations

from tests.test_folha_p7c import aba  # noqa: F401 (fixture)

CODIGO = "001-SCO-LO-ARM-FUN-LOC-R00"


def test_nome_sugerido_e_o_codigo_da_prancha(aba):  # noqa: F811
    assert aba.nome_sugerido("pdf") == f"{CODIGO}.pdf"
    assert aba.nome_sugerido("dxf") == f"{CODIGO}.dxf"
    aba.vista.folha.revisao = 2                       # revisão emitida: o nome acompanha
    assert aba.nome_sugerido("pdf") == "001-SCO-LO-ARM-FUN-LOC-R02.pdf"


def test_exportar_pdf_da_folha_grava_com_o_codigo(aba, tmp_path, monkeypatch):  # noqa: F811
    from PySide6.QtWidgets import QFileDialog
    pedidos = []

    def salvar(_pai, _titulo, sugestao, _filtro):
        pedidos.append(sugestao)
        return str(tmp_path / sugestao), _filtro    # o usuário aceita o nome sugerido
    monkeypatch.setattr(QFileDialog, "getSaveFileName", staticmethod(salvar))
    aba.inserir_documento()
    aba._pedir_arquivo("pdf")
    assert pedidos == [f"{CODIGO}.pdf"]
    assert (tmp_path / f"{CODIGO}.pdf").read_bytes().startswith(b"%PDF")


def test_sem_codigo_montavel_fica_o_titulo(aba, monkeypatch):  # noqa: F811
    from estructo.desenho import emitir as emt

    def falha(*_a, **_k):
        raise KeyError("campo")
    monkeypatch.setattr(emt, "nome_do_arquivo", falha)
    assert aba.nome_sugerido("pdf") == "Fundações.pdf"
