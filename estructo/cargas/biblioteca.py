"""Biblioteca de cargas no formato de tabela de cargas do TQS (D.2C). Sem Qt.

Formato (docs/cargas/TABELA-CARGAS.md seção 1), uma linha por registro:
    // comentário            (linhas vazias e começadas por // são ignoradas)
    [nome da tabela],unidade,var      var: 0 permanente, 1 variável
       {categoria}
          descrição=valor             ponto decimal; separador é o ÚLTIMO "="
A indentação não tem significado. Leitura estrita: linha que não se encaixa é erro com o número
da linha, nunca adivinhação. Os valores ficam na unidade interna (ADR-0001); o valor e a unidade do
arquivo também ficam guardados, para a origem de cada carga e para exportar de volta.

O arquivo real do escritório (transcrição da NBR 6120) não entra no repositório (DUVIDAS D-09).
"""
from __future__ import annotations

import math
import re
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path

from estructo.unidades import de_interna, para_interna

# unidade do arquivo → (grandeza interna, unidade de estructo.unidades)
UNIDADES_ARQUIVO: dict[str, tuple[str, str]] = {
    "kN/m3": ("peso_especifico", "kN/m³"),
    "kN/m2": ("pressao", "kN/m²"),
    "kN/m": ("forca_por_comprimento", "kN/m"),
    "kN": ("forca", "kN"),
    "N/m": ("forca_por_comprimento", "N/m"),
}
# Como a carga se aplica, pela unidade (seção 2: "o tipo de aplicação vem da unidade")
APLICACAO = {"peso_especifico": "peso específico", "pressao": "por área", "forca_por_comprimento": "linear",
             "forca": "concentrada"}

_CABECALHO = re.compile(r"^\[(?P<nome>[^\]]+)\],(?P<unidade>[^,]+),(?P<var>[^,]+)$")
_CATEGORIA = re.compile(r"^\{(?P<nome>[^}]*)\}$")
_NUMERO_BR = r"\d+(?:,\d+)?"
# "peso próprio < 1,0" ou "1,0 < peso próprio < 2,0" (tabela 11): a carga vale para uma faixa
_FAIXA = re.compile(rf"^(?:(?P<min>{_NUMERO_BR})\s*<\s*)?(?P<var>[^<>=\d][^<>=]*?)\s*<\s*(?P<max>{_NUMERO_BR})$")


class ArquivoCargasInvalido(ValueError):
    pass


@dataclass(frozen=True)
class Faixa:
    """Regra em vez de valor: a carga vale quando `variavel` está entre os limites (texto do arquivo,
    na unidade escrita na categoria)."""
    variavel: str
    minimo: float | None
    maximo: float


@dataclass(frozen=True)
class CargaTabela:
    tabela: str
    categoria: str
    descricao: str
    valor: float                 # unidade interna da grandeza
    grandeza: str
    variavel: bool               # ação variável (True) ou permanente (False)
    valor_arquivo: float
    unidade_arquivo: str
    faixa: Faixa | None = None
    linha: int = 0

    @property
    def aplicacao(self) -> str:
        return APLICACAO[self.grandeza]


@dataclass(frozen=True)
class TabelaCargas:
    nome: str
    unidade: str
    variavel: bool
    cargas: tuple[CargaTabela, ...]


@dataclass(frozen=True)
class OrigemCarga:
    """O que cada carga escolhida guarda (PLANEJAMENTO 4.4 e 7.2): mudar a biblioteca depois não
    muda carga já lançada."""
    arquivo: str
    tabela: str
    categoria: str
    descricao: str
    valor_arquivo: float
    unidade_arquivo: str

    def texto(self) -> str:
        return (f"{self.arquivo} › {self.tabela} › {self.categoria} › {self.descricao} = "
                f"{self.valor_arquivo:g} {self.unidade_arquivo}")


def _normalizar(texto: str) -> str:
    decomposto = unicodedata.normalize("NFD", texto.casefold())
    return "".join(c for c in decomposto if unicodedata.category(c) != "Mn")


@dataclass
class BibliotecaCargas:
    tabelas: list[TabelaCargas] = field(default_factory=list)
    arquivo: str = ""
    avisos: list[str] = field(default_factory=list)

    def cargas(self) -> list[CargaTabela]:
        return [c for t in self.tabelas for c in t.cargas]

    def categorias(self) -> int:
        return len({(c.tabela, c.categoria) for c in self.cargas()})

    def buscar(self, texto: str) -> list[CargaTabela]:
        """Cargas cuja tabela, categoria ou descrição contém todas as palavras (sem acento e caixa)."""
        termos = _normalizar(texto).split()
        if not termos:
            return self.cargas()
        return [c for c in self.cargas()
                if all(t in _normalizar(f"{c.tabela} {c.categoria} {c.descricao}") for t in termos)]

    def origem(self, carga: CargaTabela) -> OrigemCarga:
        return OrigemCarga(Path(self.arquivo).name if self.arquivo else "(sem arquivo)", carga.tabela,
                           carga.categoria, carga.descricao, carga.valor_arquivo, carga.unidade_arquivo)

    def para_texto(self) -> str:
        """Mesmo formato, para ida e volta com o TQS (valores na unidade original do arquivo)."""
        linhas = ["// Tabela de cargas exportada pelo Estructo"]
        for t in self.tabelas:
            linhas.append(f"[{t.nome}],{t.unidade},{1 if t.variavel else 0}")
            categoria = None
            for c in t.cargas:
                if c.categoria != categoria:
                    categoria = c.categoria
                    linhas.append(f"   {{{categoria}}}")
                linhas.append(f"      {c.descricao}={c.valor_arquivo:.4f}")
        return "\r\n".join(linhas) + "\r\n"


def ler_texto(texto: str, arquivo: str = "") -> BibliotecaCargas:
    tabelas: list[TabelaCargas] = []
    avisos: list[str] = []
    atual: dict | None = None
    categoria: str | None = None

    def fechar() -> None:
        if atual is not None:
            if not atual["cargas"]:
                raise ArquivoCargasInvalido(f"linha {atual['linha']}: tabela '{atual['nome']}' sem cargas")
            tabelas.append(TabelaCargas(atual["nome"], atual["unidade"], atual["variavel"], tuple(atual["cargas"])))

    for n, bruta in enumerate(texto.splitlines(), start=1):
        linha = bruta.strip()
        if not linha or linha.startswith("//"):
            continue
        if linha.startswith("["):
            m = _CABECALHO.match(linha)
            if not m:
                raise ArquivoCargasInvalido(f"linha {n}: cabeçalho de tabela inválido (esperado [nome],unidade,var)")
            unidade, var = m["unidade"].strip(), m["var"].strip()
            if unidade not in UNIDADES_ARQUIVO:
                raise ArquivoCargasInvalido(f"linha {n}: unidade desconhecida '{unidade}' "
                                            f"(conhecidas: {', '.join(UNIDADES_ARQUIVO)})")
            if var not in ("0", "1"):
                raise ArquivoCargasInvalido(f"linha {n}: var deve ser 0 (permanente) ou 1 (variável), veio '{var}'")
            nome = m["nome"].strip()
            if any(t.nome == nome for t in tabelas) or (atual is not None and atual["nome"] == nome):
                raise ArquivoCargasInvalido(f"linha {n}: tabela repetida '{nome}'")
            fechar()
            atual = {"nome": nome, "unidade": unidade, "variavel": var == "1", "cargas": [], "linha": n}
            categoria = None
            continue
        if linha.startswith("{"):
            m = _CATEGORIA.match(linha)
            if not m:
                raise ArquivoCargasInvalido(f"linha {n}: categoria inválida (esperado {{nome}})")
            if atual is None:
                raise ArquivoCargasInvalido(f"linha {n}: categoria fora de tabela")
            categoria = m["nome"].strip()
            continue
        if "=" not in linha:
            raise ArquivoCargasInvalido(f"linha {n}: carga sem '=' (esperado descrição=valor)")
        if atual is None:
            raise ArquivoCargasInvalido(f"linha {n}: carga fora de tabela")
        if categoria is None:
            raise ArquivoCargasInvalido(f"linha {n}: carga fora de categoria")
        descricao, _, texto_valor = linha.rpartition("=")
        descricao = descricao.strip()
        try:
            valor_arquivo = float(texto_valor.strip())
        except ValueError:
            raise ArquivoCargasInvalido(f"linha {n}: valor não numérico '{texto_valor.strip()}' "
                                        "(use ponto decimal)") from None
        if not math.isfinite(valor_arquivo) or valor_arquivo < 0:
            raise ArquivoCargasInvalido(f"linha {n}: valor inválido {texto_valor.strip()}")
        if not descricao:
            raise ArquivoCargasInvalido(f"linha {n}: carga sem descrição")
        grandeza, unidade = UNIDADES_ARQUIVO[atual["unidade"]]
        faixa = None
        m = _FAIXA.match(descricao)
        if m:
            faixa = Faixa(m["var"].strip(), float(m["min"].replace(",", ".")) if m["min"] else None,
                          float(m["max"].replace(",", ".")))
        atual["cargas"].append(CargaTabela(atual["nome"], categoria, descricao,
                                           para_interna(valor_arquivo, grandeza, unidade), grandeza,
                                           atual["variavel"], valor_arquivo, atual["unidade"], faixa, n))
    fechar()
    if not tabelas:
        raise ArquivoCargasInvalido("nenhuma tabela de cargas no arquivo")
    # Categoria de faixas (ex.: divisórias sem posição) com linha fora do padrão: a regra fica
    # incompleta. Mantém a descrição e avisa. Um "<" solto numa descrição comum (h < 2,2 m) não é faixa.
    for t in tabelas:
        for nome_categoria in dict.fromkeys(c.categoria for c in t.cargas):
            grupo = [c for c in t.cargas if c.categoria == nome_categoria]
            if any(c.faixa for c in grupo):
                for c in grupo:
                    if c.faixa is None:
                        avisos.append(f"linha {c.linha}: '{c.descricao}' está numa categoria de faixas, mas o "
                                      "padrão não foi reconhecido; fica só a descrição")
    return BibliotecaCargas(tabelas, arquivo, avisos)


def ler_arquivo(caminho: str | Path) -> BibliotecaCargas:
    """O TQS grava em Windows-1252; UTF-8 também é aceito (arquivo editado à mão)."""
    bruto = Path(caminho).read_bytes()
    try:
        texto = bruto.decode("utf-8")
    except UnicodeDecodeError:
        texto = bruto.decode("cp1252")
    return ler_texto(texto, str(caminho))


def valor_apresentado(carga: CargaTabela, unidade: str) -> float:
    return de_interna(carga.valor, carga.grandeza, unidade)
