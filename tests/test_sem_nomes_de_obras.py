"""S3/S4 (revisão do código, 10/12/2026): o repositório é público e não leva nome de cliente nem código de pasta de obra.
As obras reais aparecem só pelo rótulo OBRA-n (OBRA-1 a OBRA-15; a correspondência fica no material privado).

O teste guarda só o resumo (SHA-256 truncado) de cada nome, para não repetir aqui o que ele proíbe: cada palavra (e
cada par de palavras seguidas) dos arquivos de texto do git é resumida e comparada. Código de pasta de obra do
escritório («E2<4 dígitos>-…») é proibido pelo formato. Obra nova: acrescentar o resumo em `_PROIBIDOS`
(`hashlib.sha256(("estructo:" + nome.lower()).encode()).hexdigest()[:16]`).
"""
import hashlib
import re
import subprocess
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parent.parent
_PROIBIDOS = {"ad6558e947aa934d", "0b5e6ba2efd1319e", "404f6e9004f77a35", "9958e11971f455a4", "adb7278ceaf3321d",
              "ba6238dbc4b682d8", "18abd690fcbb175e", "d02d9e2931954487",
              "6e41f9ea0e189258", "e0c63e5dfe5a921d", "c3ae47e0938eb7f4", "e9a04892762eb6d4", "9d150a4962186e2f",
              "d508584738d38341", "148d20ee35f7135c"}
_CODIGO_PASTA = re.compile(r"\bE2\d{4}-[A-Z]")
# a lista pública de municípios (IBGE): passa só a linha no formato «nome;UF;latitude;longitude»
_MUNICIPIOS = "estructo/normas/dados/municipios.csv"
_LINHA_DE_MUNICIPIO = re.compile(r"[^;\d]+;[A-Z]{2};-?\d+\.\d+;-?\d+\.\d+")
_MUNICIPIOS_SHA256 = "f1e6596420b6fd46621ffe86865ed971df6c1726d284be1ae4c8bb17ae402263"
_PALAVRA = re.compile(r"[a-zà-ÿ]+")


def _resumo(texto: str) -> str:
    return hashlib.sha256(("estructo:" + texto).encode()).hexdigest()[:16]


def _arquivos():
    try:
        saida = subprocess.run(["git", "-C", str(RAIZ), "ls-files", "-z"], capture_output=True, check=True).stdout
    except (OSError, subprocess.CalledProcessError):
        pytest.skip("fora de um repositório git")
    for nome in saida.decode("utf-8", "surrogateescape").split("\0"):
        if nome:
            yield nome


def _achados(nome: str, texto: str):
    for linha, conteudo in enumerate(texto.splitlines(), 1):
        if nome == _MUNICIPIOS and _LINHA_DE_MUNICIPIO.fullmatch(conteudo):
            continue
        if _CODIGO_PASTA.search(conteudo):
            yield f"{nome}:{linha}: código de pasta de obra"
        palavras = _PALAVRA.findall(conteudo.lower())
        for a, b in zip(palavras, palavras[1:] + [""]):
            if _resumo(a) in _PROIBIDOS or (b and _resumo(f"{a} {b}") in _PROIBIDOS):
                yield f"{nome}:{linha}: nome de obra de cliente (use OBRA-n)"


def test_resumos_conferem_com_a_regra():
    assert _resumo("obra") not in _PROIBIDOS and len(_PROIBIDOS) == 15


def test_nenhum_nome_de_obra_de_cliente_no_repositorio():
    achados = []
    for nome in _arquivos():
        caminho = RAIZ / nome
        achados += list(_achados(nome, nome.lower().replace("-", " ").replace("_", " ")))
        try:
            dados = caminho.read_bytes()
        except OSError:
            continue
        if b"\0" in dados[:8192]:
            continue                                   # binário
        achados += list(_achados(nome, dados.decode("utf-8", "replace")))
    assert not achados, "\n".join(achados[:40])


def test_lista_de_municipios_e_a_conferida():
    """A lista fica fora da busca por nomes; linha nova falha aqui até alguém conferir que é município e trocar o resumo."""
    conteudo = (RAIZ / _MUNICIPIOS).read_bytes().replace(b"\r\n", b"\n")              # o git do Windows pode trocar o fim de linha
    assert hashlib.sha256(conteudo).hexdigest() == _MUNICIPIOS_SHA256


def test_acha_nome_e_codigo_de_pasta():
    """O detector acha o que deve: uma palavra proibida (resumo conferido aqui com uma palavra inventada posta na lista
    só neste teste), um par de palavras e o formato do código de pasta; e não acusa o rótulo OBRA-n."""
    _PROIBIDOS.add(_resumo("zebrafoca"))
    _PROIBIDOS.add(_resumo("lobo azul"))
    try:
        assert len(list(_achados("x.md", "conferido no Zebrafoca, V201"))) == 1
        assert len(list(_achados("x.md", "a obra Lobo Azul"))) == 1
        assert len(list(_achados("x.md", "pasta E2" + "6999-RES-X_0"))) == 1
        assert not list(_achados(_MUNICIPIOS, "Lobo Azul;SP;-20.100;-45.200"))
        assert len(list(_achados(_MUNICIPIOS, "obra Lobo Azul"))) == 1 == len(list(_achados("x.csv", "Lobo Azul;SP;-20.100;-45.200")))
        assert not list(_achados("x.md", "conferido na OBRA-3 e na OBRA-5"))
    finally:
        _PROIBIDOS.discard(_resumo("zebrafoca"))
        _PROIBIDOS.discard(_resumo("lobo azul"))
