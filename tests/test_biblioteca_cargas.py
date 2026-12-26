"""D.2C: importador da tabela de cargas no formato do TQS (docs/cargas/TABELA-CARGAS.md).

Arquivo sintético com valores FICTÍCIOS (não são os da NBR 6120): só o formato importa aqui.
O arquivo real fica fora do Git (DUVIDAS D-09); o teste com ele roda só se estiver presente.
"""
from pathlib import Path

import pytest

from estructo.cargas.biblioteca import ArquivoCargasInvalido, Faixa, ler_arquivo, ler_texto, valor_apresentado
from estructo.unidades import KN_POR_TF

SINTETICO = "\r\n".join([
    "//-------------------------------------------",
    "//   Tabela sintética de teste (valores fictícios)",
    "",
    "[Tabela A - Pesos],kN/m3,0",
    "   {Pedras}",
    "      Pedra X, polida=20.0000",
    "      Pedra Ç=10.5000",
    "[Tabela B - Revestimentos],kN/m2,0",
    "   {Pisos}",
    "      Piso a=b (relação)=1.2500",      # '=' na descrição: vale o último
    "[Tabela C - Tubos],N/m,0",
    "   {Diâmetros}",
    "      Tubo 1=1000.0000",
    "[Tabela D - Uso],kN/m2,1",
    "   {Escritórios}",
    "      Salas=2.0000",
    "   {Divisórias}",
    "      peso próprio < 1,0=0.5000",
    "      1,0 < peso próprio < 2,0=0.7500",
    "      algo <= estranho=0.1000",
    "[Tabela E - Concentradas],kN,1",
    "   {Veículos}",
    "      Classe 1=10.0000",
    "[Tabela F - Lineares],kN/m,1",
    "   {Barreiras}",
    "      Barreira=1.0000",
]) + "\r\n"


@pytest.fixture
def arquivo(tmp_path) -> Path:
    caminho = tmp_path / "TABELA-TESTE.DAT"
    caminho.write_bytes(SINTETICO.encode("cp1252"))   # como o TQS grava
    return caminho


def test_contagens_e_naturezas(arquivo):
    b = ler_arquivo(arquivo)
    assert [t.nome for t in b.tabelas] == ["Tabela A - Pesos", "Tabela B - Revestimentos", "Tabela C - Tubos",
                                          "Tabela D - Uso", "Tabela E - Concentradas", "Tabela F - Lineares"]
    assert (len(b.tabelas), b.categorias(), len(b.cargas())) == (6, 7, 10)
    assert [t.variavel for t in b.tabelas] == [False, False, False, True, True, True]
    assert [c.descricao for c in b.tabelas[0].cargas] == ["Pedra X, polida", "Pedra Ç"]   # acento do cp1252


def test_ultimo_igual_separa_descricao_e_valor(arquivo):
    c = ler_arquivo(arquivo).tabelas[1].cargas[0]
    assert (c.descricao, c.valor) == ("Piso a=b (relação)", 1.25)


def test_unidades_e_aplicacao(arquivo):
    b = ler_arquivo(arquivo)
    por = {c.descricao: c for c in b.cargas()}
    # oráculo: 1000 N/m = 1 kN/m (1 kN = 1000 N)
    assert por["Tubo 1"].valor == pytest.approx(1.0) and por["Tubo 1"].grandeza == "forca_por_comprimento"
    assert por["Tubo 1"].valor_arquivo == 1000.0 and por["Tubo 1"].unidade_arquivo == "N/m"
    assert [por[d].aplicacao for d in ("Pedra Ç", "Salas", "Classe 1", "Barreira")] == [
        "peso específico", "por área", "concentrada", "linear"]
    # apresentação TQS: 2 kN/m² ÷ 9,80665 kN/tf = 0,20394 tf/m²
    assert valor_apresentado(por["Salas"], "tf/m²") == pytest.approx(2.0 / 9.80665)
    assert valor_apresentado(por["Classe 1"], "tf") == pytest.approx(10.0 / KN_POR_TF)


def test_faixas_reconhecidas_e_aviso(arquivo):
    b = ler_arquivo(arquivo)
    por = {c.descricao: c for c in b.cargas()}
    assert por["peso próprio < 1,0"].faixa == Faixa("peso próprio", None, 1.0)
    assert por["1,0 < peso próprio < 2,0"].faixa == Faixa("peso próprio", 1.0, 2.0)
    assert por["algo <= estranho"].faixa is None
    assert len(b.avisos) == 1 and "linha 20" in b.avisos[0]
    assert ler_texto("[T],kN/m2,1\n{C}\nSala com h < 2,2 m=1\n").avisos == []


def test_busca_sem_acento_e_origem(arquivo):
    b = ler_arquivo(arquivo)
    assert [c.descricao for c in b.buscar("pedra c")] == ["Pedra Ç"]
    assert [c.descricao for c in b.buscar("escritorios")] == ["Salas"]
    origem = b.origem(b.buscar("salas")[0])
    assert origem.texto() == "TABELA-TESTE.DAT › Tabela D - Uso › Escritórios › Salas = 2 kN/m2"


def test_ida_e_volta(arquivo):
    b = ler_arquivo(arquivo)
    de_novo = ler_texto(b.para_texto())
    assert [(c.tabela, c.categoria, c.descricao, c.valor, c.variavel) for c in de_novo.cargas()] == \
           [(c.tabela, c.categoria, c.descricao, c.valor, c.variavel) for c in b.cargas()]


@pytest.mark.parametrize("texto, mensagem", [
    ("[T],kN/m2,0\n{C}\nsem igual\n", "linha 3: carga sem '='"),
    ("[T],kN/m2,0\n{C}\nx=1,5\n", "linha 3: valor não numérico"),
    ("[T],kgf/m2,0\n{C}\nx=1\n", "linha 1: unidade desconhecida"),
    ("{C}\nx=1\n", "linha 1: categoria fora de tabela"),
    ("x=1\n", "linha 1: carga fora de tabela"),
    ("[T],kN/m2,0\nx=1\n", "linha 2: carga fora de categoria"),
    ("[T],kN/m2,2\n{C}\nx=1\n", "linha 1: var deve ser 0"),
    ("[T],kN/m2\n{C}\nx=1\n", "linha 1: cabeçalho"),
    ("[T],kN/m2,0\n{C}\nx=-1\n", "linha 3: valor inválido"),
    ("[T],kN/m2,0\n{C}\nx=nan\n", "linha 3: valor inválido"),
    ("[T],kN/m2,0\n{C}\nx=1\n[T],kN,1\n{C}\ny=1\n", "linha 4: tabela repetida"),
    ("[T],kN/m2,0\n[U],kN,1\n{C}\ny=1\n", "linha 1: tabela 'T' sem cargas"),
    ("// só comentário\n", "nenhuma tabela"),
])
def test_erros_claros(texto, mensagem):
    with pytest.raises(ArquivoCargasInvalido, match=mensagem):
        ler_texto(texto)


REAL = Path("/mnt/project-files/estructo/privado/NBR-6120-2018.DAT")


@pytest.mark.skipif(not REAL.exists(), reason="arquivo real fora do Git (DUVIDAS D-09)")
def test_arquivo_real_do_escritorio():
    b = ler_arquivo(REAL)
    assert (len(b.tabelas), len(b.cargas())) == (22, 534)   # contagem de TABELA-CARGAS.md seção 2
    assert sum(not t.variavel for t in b.tabelas) == 9
    assert len([c for c in b.cargas() if c.faixa]) == 3      # tabela 11
    assert b.avisos == []    # "h < 2,2 m" em descrição comum não é faixa
