"""Os quatro memoriais de referência, valor por valor, com o conjunto de critérios alternativo."""

import re
from pathlib import Path

import pytest

from estructo.puncao.calcpunc import calculo as calc
from estructo.puncao.calcpunc import relatorio_texto as rl
from exemplos_calcpunc import CASOS_REFERENCIA, entrada_exemplo

PASTA = Path(__file__).parent / "gabarito"
NUMERO = re.compile(r"^(.*?):\s*(-?\d+(?:\.\d+)?)$")
PUNCAO = re.compile(r"^Punção - (\d+) Ø")
LINHA = re.compile(r"^Punção - Linha (\d+) - (\d+(?:\.\d+)?) cm$")


def valores(texto: str) -> list[tuple[str, str]]:
    """Sequência (rótulo, valor como impresso) de todas as linhas numéricas do relatório."""
    saida = []
    for linha in texto.splitlines():
        linha = linha.strip()
        if linha.startswith("Relatório"):
            continue
        if m := LINHA.match(linha):
            saida += [("Linha", m.group(1)), ("Linha (cm)", m.group(2))]
        elif m := PUNCAO.match(linha):
            saida.append(("Punção", m.group(1)))
        elif m := NUMERO.match(linha):
            saida.append((m.group(1).strip(), m.group(2)))
    return saida


@pytest.mark.parametrize("caso", list(CASOS_REFERENCIA))
def test_memorial_de_referencia(caso):
    esperado = valores((PASTA / f"{caso}.txt").read_text(encoding="utf-8"))
    obtido = valores(rl.relatorio(calc.calcular(entrada_exemplo(CASOS_REFERENCIA[caso]))))
    assert len(obtido) == len(esperado)
    diferencas = [(i, e, o) for i, (e, o) in enumerate(zip(esperado, obtido)) if e != o]
    assert not diferencas, diferencas[:10]


def test_contagem_de_valores():
    total = sum(len(valores((PASTA / f"{c}.txt").read_text(encoding="utf-8")))
                for c in CASOS_REFERENCIA)
    assert total > 400
