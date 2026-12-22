"""Dados do cliente na importação do TQS (pedido do Eng. Rodrigo em 19/12/2026): o TQS não tem campo de CPF/CNPJ e o
escritório o escreve no «Título do edifício»; o nome fica no «Cliente». Listagens e LDF inventados no formato dos reais
(cabeçalho «Planta lida do edifício» da listagem; comentário do LDF com o título e o cliente nas duas linhas depois do
«Edifício … Projeto 1»). Nomes e documentos fictícios: CPF 111.444.777-35 e CNPJ 11.222.333/0001-81 são os exemplos
de escola do cálculo do dígito verificador (módulo 11)."""
from __future__ import annotations

import pytest

from estructo.tqs.edificio_pasta import (
    EdificioPasta,
    clientes_do_tqs,
    documento_no_texto,
    ler_cabecalho_ldf,
    ler_listagem_planta,
    ler_pasta,
)
from tests.test_lancamento import janela_planta  # noqa: F401  (fixture)
from tests.test_tqs_edificio_pasta import (  # noqa: F401  (fixture)
    LDF_BASE,
    LDF_TOPO,
    _lst,
    pasta,
)


def _com_cliente(lst: str, titulo: str, cliente: str) -> str:
    """A listagem do Modelador com o «Título geral» e o «Cliente» como o TQS grava (o Cliente logo abaixo do título)."""
    return lst.replace("Título geral.. Edifício de teste\n", f"Título geral.. {titulo}\nCliente ...... {cliente}\n")


def _ldf_com_cabecalho(ldf: str, titulo: str, cliente: str) -> str:
    return ("$------------------------------------------------------------------------------\n"
            "$     CAD/TQS - Modelador Estrutural\n$\n$     19/12/2026 - 10:00:00\n"
            "$     Pasta C:\\TQS\\EDIF-T\\Fundacao\n$     Pavimento Fundacao    Projeto 2\n"
            "$     Edifício  EDIF-T  Projeto 1\n"
            f"$     {titulo}\n$     {cliente}\n$\n$     Arquivo LDF de descrição de plantas de formas.\n" + ldf)


def test_listagem_le_o_campo_cliente():
    lst = _com_cliente(_lst("EDIF-T", "Tipo", "Tipo", []), "Casa 111.444.777-35", "FULANO DE TAL")
    lida = ler_listagem_planta(lst.encode("latin-1"))
    assert (lida.titulo_geral, lida.cliente) == ("Casa 111.444.777-35", "FULANO DE TAL")
    assert ler_listagem_planta(_lst("E", "Tipo", "Tipo", [])).cliente == ""          # listagem sem o campo


def test_cabecalho_do_ldf():
    assert ler_cabecalho_ldf(_ldf_com_cabecalho("", "Residência 01", "FULANO")) == ("Residência 01", "FULANO")
    assert ler_cabecalho_ldf(_ldf_com_cabecalho("", "", "")) == ("", "")             # campos vazios no TQS
    assert ler_cabecalho_ldf("DEFINE NLISTA\nFIM\n") == ("", "")                      # LDF sem o comentário


@pytest.mark.parametrize("texto, doc, resto", [
    ("111.444.777-35", "111.444.777-35", ""),
    ("CPF: 111.444.777-35", "111.444.777-35", ""),
    ("Residência - CNPJ 11.222.333/0001-81", "11.222.333/0001-81", "Residência"),
    ("11222333000181 Galpão", "11222333000181", "Galpão"),
    ("Casa Modelo 02-05-2025", "", "Casa Modelo 02-05-2025"),      # data não é documento
    ("Lote 12345678901", "", "Lote 12345678901"),                  # 11 dígitos sem o verificador certo: não é CPF
    ("Obra 111.444.777-00", "111.444.777-00", "Obra"),             # pontuado vale mesmo errado (avisa adiante)
])
def test_documento_no_texto(texto, doc, resto):
    assert documento_no_texto(texto) == (doc, resto)


def _ed(titulo: str, cliente: str) -> EdificioPasta:
    return EdificioPasta(pasta=None, nome="EDIF-T", titulo=titulo, cliente=cliente)


def test_clientes_do_tqs():
    # o costume do escritório: CPF/CNPJ no título, nome no Cliente
    assert clientes_do_tqs(_ed("111.444.777-35", "FULANO DE TAL"))[0] == ["FULANO DE TAL | 111.444.777-35"]
    assert clientes_do_tqs(_ed("CNPJ 11222333000181", "EMPRESA X"))[0] == ["EMPRESA X | 11.222.333/0001-81"]
    # o documento no próprio Cliente também vale
    assert clientes_do_tqs(_ed("Casa", "FULANO 111.444.777-35"))[0] == ["FULANO | 111.444.777-35"]
    # só o nome, sem documento
    clientes, avisos = clientes_do_tqs(_ed("Casa Modelo 02-05-2025", "FULANO E BELTRANA"))
    assert clientes == ["FULANO E BELTRANA"] and avisos == ["cliente lido do TQS: FULANO E BELTRANA"]
    # sem nada nos dois campos: nenhum cliente, nenhum aviso
    assert clientes_do_tqs(_ed("", "")) == ([], [])
    # sem o Cliente: o nome sai do resto do título, com aviso
    clientes, avisos = clientes_do_tqs(_ed("Fulano 111.444.777-35", ""))
    assert clientes == ["Fulano | 111.444.777-35"] and any("veio do título" in a for a in avisos)
    # documento com o verificador errado entra, com aviso para conferir
    clientes, avisos = clientes_do_tqs(_ed("111.444.777-00", "FULANO"))
    assert clientes == ["FULANO | 111.444.777-00"] and any("dígito verificador errado" in a for a in avisos)


def test_pasta_pela_listagem_e_pelo_ldf(pasta):  # noqa: F811
    # com as listagens: o Cliente e o título delas
    for nome in ("Fundacao", "Cobertura"):
        arq = pasta / nome / f"{nome}.LST"
        arq.write_bytes(_com_cliente(arq.read_bytes().decode("latin-1"), "111.444.777-35", "FULANO DE TAL")
                        .encode("latin-1"))
    ed = ler_pasta(pasta)
    assert (ed.titulo, ed.cliente) == ("111.444.777-35", "FULANO DE TAL")
    assert clientes_do_tqs(ed)[0] == ["FULANO DE TAL | 111.444.777-35"]
    # sem listagens: o comentário do LDF
    for nome, ldf in (("Fundacao", LDF_BASE), ("Cobertura", LDF_TOPO)):
        (pasta / nome / f"{nome}.LST").unlink()
        (pasta / nome / f"{nome}.LDF").write_bytes(
            _ldf_com_cabecalho(ldf, "Residência CNPJ 11.222.333/0001-81", "EMPRESA X").encode("latin-1"))
    ed = ler_pasta(pasta)
    assert (ed.titulo, ed.cliente) == ("Residência CNPJ 11.222.333/0001-81", "EMPRESA X")


def test_importar_pela_tela_traz_o_cliente(janela_planta, pasta):  # noqa: F811
    janela, *_ = janela_planta
    for nome in ("Fundacao", "Cobertura"):
        arq = pasta / nome / f"{nome}.LST"
        arq.write_bytes(_com_cliente(arq.read_bytes().decode("latin-1"), "Casa 111.444.777-35", "FULANO DE TAL")
                        .encode("latin-1"))
    mostrado = {}
    janela.pode_descartar_alteracoes = lambda: True
    janela.comandos_modelador.pedir_importacao_tqs = lambda fck: (ler_pasta(pasta), "EDIF-T", 30.0)
    janela.comandos_modelador.mostrar_consulta = lambda titulo, linhas, nota="": mostrado.update(linhas=linhas)
    assert janela.registro.executar("bim.importar_tqs") is not False
    obra = janela.projeto.obra
    assert obra.clientes == ["FULANO DE TAL | 111.444.777-35"] and obra.cliente == "FULANO DE TAL"
    assert any("cliente lido do TQS: FULANO DE TAL | 111.444.777-35" in str(l) for l in mostrado["linhas"])
