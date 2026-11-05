"""D.2.1: tabelas de conversão de camadas TQS → CAD (arquivos `LAYERST.DAT`). Sem Qt.

Formato (PLANEJAMENTO 13.5, observado nos arquivos do escritório recebidos em 05/11/2026):
texto CSV, uma linha por regra, `NOME,nível_TQS,campo3,cor`.

- `NOME`: camada final no CAD. Vários níveis TQS podem ir para a mesma camada.
- `nível_TQS`: número da camada (nível) no TQS.
- `campo3`: significado NÃO confirmado (hipótese da 13.5: tipo de linha, 0 contínua, 2 tracejada).
  Guardado como número cru, sem interpretação.
- `cor`: parece ser o índice de cor do AutoCAD (ACI, 1 a 255).

Há um arquivo por tipo de desenho (formas, armaduras). Os números de nível se repetem entre os
dois com significados diferentes, por isso a tabela é SEMPRE escolhida pelo tipo de desenho;
não existe consulta global de nível (13.5).

Leitura estrita e tolerante a erro de linha: uma linha que não segue o formato não derruba a
leitura; vira `ProblemaLeitura` com o número da linha e não entra na tabela. Pontos que a 13.5
não define (comentários, espaços, faixas de valores, repetições, codificação) foram resolvidos
pela leitura mais conservadora e estão registrados em docs/DUVIDAS.md, D-13 — cada um marcado
abaixo com "D-13".

O arquivo real do escritório NUNCA entra neste repositório (CLAUDE.md); os testes usam
arquivos sintéticos em tests/dados/.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path

__all__ = [
    "TipoDesenho", "RegraCamada", "ProblemaLeitura", "TabelaCamadas", "ResultadoLeitura",
    "TabelasCamadas", "TabelaAusente", "ERRO", "AVISO",
    "detectar_codificacao", "ler_layerst", "ler_layerst_bytes", "formatar_layerst",
    "gravar_layerst",
]

ERRO = "erro"    # a linha foi recusada (não entrou na tabela) ou o arquivo não pôde ser lido
AVISO = "aviso"  # a linha entrou na tabela, mas há algo a conferir

NUMERO_CAMPOS = 4
# D-13 (3): faixas aceitas. Cor ACI de 1 a 255 (0 = BYBLOCK e 256 = BYLAYER são recusados);
# nível TQS de 1 a 255 (o observado vai de 1 a 205; 0 e acima de 255 recusados até confirmar);
# campo3 inteiro >= 0, sem limite superior (significado desconhecido, guardado cru).
COR_MIN, COR_MAX = 1, 255
NIVEL_MIN, NIVEL_MAX = 1, 255
# Caracteres que o AutoCAD não aceita em nome de camada (a vírgula já é o separador).
_PROIBIDOS_NOME = set('<>/\\":;?*|=\'`')
COMPRIMENTO_MAX_NOME = 255
_INTEIRO = re.compile(r"[0-9]+")  # só dígitos ASCII: sem sinal, sem decimal, sem espaço (D-13 (2))
# Limite de dígitos ANTES do int(): o Python 3.13 lança ValueError cru acima de 4300 dígitos.
# Nove dígitos sobram para qualquer faixa aceita (o maior limite superior é 255; campo3 não tem
# limite, mas um número com mais de 9 dígitos não é plausível e é recusado).
MAX_DIGITOS = 9


class TipoDesenho(str, Enum):
    """Tipo de desenho a que a tabela se aplica (13.5). O arquivo não diz o tipo: o usuário escolhe."""
    FORMAS = "formas"
    ARMADURAS = "armaduras"

    @property
    def rotulo(self) -> str:
        return {"formas": "Formas", "armaduras": "Armaduras"}[self.value]


@dataclass(frozen=True)
class RegraCamada:
    """Uma linha válida do LAYERST.DAT: nível TQS → camada CAD."""
    camada_cad: str   # NOME
    nivel_tqs: int    # nível_TQS
    campo3: int       # significado não confirmado (13.5; D-13 (5)); não interpretar
    cor_aci: int      # cor (provável ACI, 1 a 255)
    linha: int = 0    # linha de origem no arquivo (1 = primeira); 0 = regra criada fora de arquivo


@dataclass(frozen=True)
class ProblemaLeitura:
    linha: int        # 0 = problema do arquivo como um todo
    gravidade: str    # ERRO ou AVISO
    mensagem: str
    conteudo: str = ""  # texto da linha, como lido (sem o fim de linha)

    def __str__(self) -> str:
        onde = f"linha {self.linha}" if self.linha else "arquivo"
        return f"{onde} ({self.gravidade}): {self.mensagem}"


@dataclass(frozen=True)
class TabelaCamadas:
    """Tabela de conversão de um tipo de desenho. Só contém regras válidas, na ordem do arquivo."""
    tipo: TipoDesenho
    regras: tuple[RegraCamada, ...] = ()
    origem: str = ""        # caminho ou nome do arquivo importado (informativo)
    codificacao: str = ""   # codificação usada na leitura (informativo)

    def __post_init__(self):
        if not isinstance(self.tipo, TipoDesenho):
            raise TypeError("tipo deve ser TipoDesenho")
        vistos: dict[int, RegraCamada] = {}
        for r in self.regras:
            if r.nivel_tqs in vistos:
                raise ValueError(f"nível TQS {r.nivel_tqs} repetido na tabela de {self.tipo.value}")
            vistos[r.nivel_tqs] = r

    def regra_do_nivel(self, nivel_tqs: int) -> RegraCamada | None:
        for r in self.regras:
            if r.nivel_tqs == nivel_tqs:
                return r
        return None

    def camada_do_nivel(self, nivel_tqs: int) -> str | None:
        """Camada CAD do nível TQS nesta tabela; None se o nível não tem regra (sem adivinhar)."""
        r = self.regra_do_nivel(nivel_tqs)
        return r.camada_cad if r else None

    def camadas_cad(self) -> tuple[str, ...]:
        """Camadas de destino, sem repetição, na ordem da primeira ocorrência."""
        vistos: dict[str, None] = {}
        for r in self.regras:
            vistos.setdefault(r.camada_cad, None)
        return tuple(vistos)

    def niveis_da_camada(self, camada_cad: str) -> tuple[int, ...]:
        """Níveis TQS que vão para a camada (comparação sem diferenciar maiúsculas, como no CAD)."""
        alvo = camada_cad.casefold()
        return tuple(r.nivel_tqs for r in self.regras if r.camada_cad.casefold() == alvo)


@dataclass(frozen=True)
class ResultadoLeitura:
    tabela: TabelaCamadas
    problemas: tuple[ProblemaLeitura, ...] = ()
    nota_codificacao: str = ""  # por que essa codificação foi escolhida (mostrar ao usuário)

    @property
    def codificacao(self) -> str:
        return self.tabela.codificacao

    @property
    def erros(self) -> tuple[ProblemaLeitura, ...]:
        return tuple(p for p in self.problemas if p.gravidade == ERRO)

    @property
    def avisos(self) -> tuple[ProblemaLeitura, ...]:
        return tuple(p for p in self.problemas if p.gravidade == AVISO)

    @property
    def ok(self) -> bool:
        """Sem erros (avisos não impedem). A tela deve pedir confirmação se houver erro."""
        return not self.erros


class TabelaAusente(LookupError):
    """Não há tabela importada para o tipo de desenho pedido."""


@dataclass(frozen=True)
class TabelasCamadas:
    """As tabelas do escritório, uma por tipo de desenho. Escolha sempre pelo tipo (13.5)."""
    tabelas: dict = field(default_factory=dict)  # TipoDesenho -> TabelaCamadas

    def __post_init__(self):
        for tipo, tab in self.tabelas.items():
            if not isinstance(tipo, TipoDesenho) or not isinstance(tab, TabelaCamadas):
                raise TypeError("TabelasCamadas: chaves TipoDesenho, valores TabelaCamadas")
            if tab.tipo is not tipo:
                raise ValueError(f"tabela de {tab.tipo.value} guardada como {tipo.value}")

    def com(self, tabela: TabelaCamadas) -> "TabelasCamadas":
        """Cópia com a tabela do tipo dela incluída ou substituída."""
        novas = dict(self.tabelas)
        novas[tabela.tipo] = tabela
        return TabelasCamadas(novas)

    def sem(self, tipo: TipoDesenho) -> "TabelasCamadas":
        novas = dict(self.tabelas)
        novas.pop(tipo, None)
        return TabelasCamadas(novas)

    def tem(self, tipo: TipoDesenho) -> bool:
        return tipo in self.tabelas

    def para(self, tipo: TipoDesenho) -> TabelaCamadas:
        if not isinstance(tipo, TipoDesenho):
            raise TypeError("informe o tipo de desenho (TipoDesenho); não há tabela global")
        try:
            return self.tabelas[tipo]
        except KeyError:
            raise TabelaAusente(f"nenhuma tabela de camadas importada para {tipo.value}") from None

    def camada_cad(self, tipo: TipoDesenho, nivel_tqs: int) -> str | None:
        return self.para(tipo).camada_do_nivel(nivel_tqs)


# --------------------------------------------------------------------------- codificação

_BOM_UTF8 = b"\xef\xbb\xbf"
_BOMS_RECUSADOS = (b"\xff\xfe", b"\xfe\xff")  # UTF-16/32: não é o formato observado


def detectar_codificacao(dados: bytes) -> tuple[str | None, str]:
    """Devolve (codificação, nota). (None, motivo) se não for texto aceito.

    D-13 (6). Ordem, sem adivinhar em silêncio (a nota explica a escolha):
    1. BOM UTF-8 → "utf-8-sig".
    2. BOM UTF-16/UTF-32 ou byte nulo → recusado (não é o texto observado).
    3. Só bytes ASCII → "ascii" (UTF-8 e cp1252 dão o mesmo texto).
    4. UTF-8 válido → "utf-8". Um texto cp1252 com acentos quase nunca é UTF-8 válido, mas é
       possível; a nota avisa para conferir os nomes acentuados.
    5. Senão, cp1252 (Windows, padrão do arquivo do escritório) se todos os bytes forem
       definidos nessa página; senão recusado.
    """
    if dados.startswith(_BOM_UTF8):
        try:
            dados.decode("utf-8-sig")
        except UnicodeDecodeError as e:
            return None, f"marca UTF-8 (BOM) presente, mas o conteúdo não é UTF-8 válido (byte {e.start})"
        return "utf-8-sig", "UTF-8 com marca (BOM)"
    if dados.startswith(_BOMS_RECUSADOS):
        return None, "arquivo em UTF-16/UTF-32 (marca BOM); o formato esperado é texto cp1252 ou UTF-8"
    if b"\x00" in dados:
        return None, "byte nulo no arquivo: não parece texto (arquivo binário ou UTF-16 sem marca)"
    if all(b < 0x80 for b in dados):
        return "ascii", "só caracteres ASCII (cp1252 e UTF-8 leem igual)"
    try:
        dados.decode("utf-8")
        return "utf-8", ("UTF-8 válido com caracteres acentuados; se o arquivo veio do Windows, "
                         "confira os nomes acentuados (poderia ser cp1252)")
    except UnicodeDecodeError:
        pass
    try:
        dados.decode("cp1252")
        return "cp1252", "não é UTF-8 válido; lido como cp1252 (Windows, Europa Ocidental)"
    except UnicodeDecodeError as e:
        return None, f"nem UTF-8 nem cp1252 válido (byte 0x{dados[e.start]:02X} na posição {e.start})"


# --------------------------------------------------------------------------- leitura

def ler_layerst(caminho, tipo: TipoDesenho, codificacao: str | None = None) -> ResultadoLeitura:
    """Lê um LAYERST.DAT do disco. Nunca lança por conteúdo ou E/S: tudo vira problema."""
    caminho = Path(caminho)
    try:
        dados = caminho.read_bytes()
    except OSError as e:
        return ResultadoLeitura(TabelaCamadas(_tipo(tipo), (), str(caminho), ""),
                                (ProblemaLeitura(0, ERRO, f"não foi possível ler o arquivo: {e.strerror or e}"),))
    return ler_layerst_bytes(dados, tipo, origem=str(caminho), codificacao=codificacao)


def ler_layerst_bytes(dados: bytes, tipo: TipoDesenho, origem: str = "",
                      codificacao: str | None = None) -> ResultadoLeitura:
    """Lê o conteúdo de um LAYERST.DAT. `codificacao` força uma codificação (sem detecção)."""
    tipo = _tipo(tipo)
    if codificacao is not None:
        try:
            texto = dados.decode(codificacao)
        except (UnicodeDecodeError, LookupError) as e:
            return ResultadoLeitura(TabelaCamadas(tipo, (), origem, codificacao),
                                    (ProblemaLeitura(0, ERRO, f"não foi possível decodificar como {codificacao}: {e}"),),
                                    f"codificação informada: {codificacao}")
        nota = f"codificação informada pelo usuário: {codificacao}"
        if texto.startswith("﻿"):
            texto = texto[1:]
    else:
        cod, nota = detectar_codificacao(dados)
        if cod is None:
            return ResultadoLeitura(TabelaCamadas(tipo, (), origem, ""),
                                    (ProblemaLeitura(0, ERRO, nota),), nota)
        codificacao = cod
        texto = dados.decode(cod)

    regras: list[RegraCamada] = []
    problemas: list[ProblemaLeitura] = []
    por_nivel: dict[int, RegraCamada] = {}
    por_camada: dict[str, RegraCamada] = {}

    # D-13 (1): fim de linha CRLF, LF ou CR. splitlines() também quebraria em \x0b, \x1c, \x85...;
    # por isso a quebra é feita só nesses três.
    linhas = re.split(r"\r\n|\r|\n", texto)
    if linhas and linhas[-1] == "":
        linhas.pop()  # fim de linha no final do arquivo não é uma linha a mais
    for n, conteudo in enumerate(linhas, start=1):
        regra, erro = _ler_linha(conteudo, n)
        if erro is not None:
            if erro:
                problemas.append(ProblemaLeitura(n, ERRO, erro, conteudo))
            continue
        if regra is None:
            continue  # linha vazia
        anterior = por_nivel.get(regra.nivel_tqs)
        if anterior is not None:
            # D-13 (4): mesmo nível duas vezes deixaria a conversão ambígua → recusa a repetição.
            iguais = (anterior.camada_cad, anterior.campo3, anterior.cor_aci) == \
                     (regra.camada_cad, regra.campo3, regra.cor_aci)
            detalhe = "regra idêntica" if iguais else f"já vai para {anterior.camada_cad}"
            problemas.append(ProblemaLeitura(
                n, ERRO, f"nível TQS {regra.nivel_tqs} repetido ({detalhe}, linha {anterior.linha}); "
                         "linha recusada", conteudo))
            continue
        chave = regra.camada_cad.casefold()
        primeira = por_camada.get(chave)
        if primeira is not None:
            # D-13 (4): mesma camada CAD com cor ou campo3 diferentes. A conversão nível → camada
            # continua inequívoca, então a regra entra, com aviso (a criação da camada no CAD
            # precisará decidir; não se sabe se a cor é da camada ou da entidade).
            difs = []
            if primeira.camada_cad != regra.camada_cad:
                difs.append(f"grafia '{primeira.camada_cad}'")
            if primeira.cor_aci != regra.cor_aci:
                difs.append(f"cor {primeira.cor_aci}")
            if primeira.campo3 != regra.campo3:
                difs.append(f"campo3 {primeira.campo3}")
            if difs:
                problemas.append(ProblemaLeitura(
                    n, AVISO, f"camada {regra.camada_cad} difere da linha {primeira.linha} "
                              f"({', '.join(difs)}); conferir", conteudo))
        else:
            por_camada[chave] = regra
        por_nivel[regra.nivel_tqs] = regra
        regras.append(regra)

    if not regras:
        problemas.append(ProblemaLeitura(0, ERRO, "nenhuma regra válida no arquivo"))
    return ResultadoLeitura(TabelaCamadas(tipo, tuple(regras), origem, codificacao),
                            tuple(problemas), nota)


def _tipo(tipo) -> TipoDesenho:
    if not isinstance(tipo, TipoDesenho):
        raise TypeError("informe o tipo de desenho (TipoDesenho.FORMAS ou TipoDesenho.ARMADURAS)")
    return tipo


def _resumo(s: str, n: int = 20) -> str:
    """Trecho curto do campo para a mensagem (campos enormes não vão inteiros para a tela)."""
    return s if len(s) <= n else s[:n] + "…"


def _ler_linha(conteudo: str, n: int) -> tuple[RegraCamada | None, str | None]:
    """(regra, None) se válida; (None, None) se vazia; (None, mensagem) se recusada."""
    # D-13 (1): linha vazia ou só com espaços/tabulações é ignorada (o arquivo de formas tem duas).
    if conteudo.strip(" \t") == "":
        return None, None
    # D-13 (1): o formato não documenta comentários; qualquer outra linha precisa ser uma regra.
    campos = conteudo.split(",")
    if len(campos) != NUMERO_CAMPOS:
        return None, (f"esperados {NUMERO_CAMPOS} campos separados por vírgula "
                      f"(NOME,nível_TQS,campo3,cor); encontrados {len(campos)}")
    nome, s_nivel, s_campo3, s_cor = campos
    # D-13 (2): espaços em volta dos campos não são documentados → recusa, com mensagem.
    for rotulo, s in (("NOME", nome), ("nível_TQS", s_nivel), ("campo3", s_campo3), ("cor", s_cor)):
        if s != s.strip():
            return None, f"espaço antes ou depois do campo {rotulo} ('{_resumo(s)}'); o formato não prevê espaços"
    if not nome:
        return None, "NOME (camada CAD) vazio"
    if len(nome) > COMPRIMENTO_MAX_NOME:
        return None, f"NOME com mais de {COMPRIMENTO_MAX_NOME} caracteres"
    ruins = sorted({c for c in nome if c in _PROIBIDOS_NOME or ord(c) < 0x20})
    if ruins:
        return None, f"NOME com caractere não aceito em camada de CAD: {' '.join(repr(c) for c in ruins)}"
    valores = []
    for rotulo, s, minimo, maximo in (("nível_TQS", s_nivel, NIVEL_MIN, NIVEL_MAX),
                                      ("campo3", s_campo3, 0, None),
                                      ("cor", s_cor, COR_MIN, COR_MAX)):
        if not _INTEIRO.fullmatch(s):
            return None, f"{rotulo} não é um inteiro sem sinal: '{_resumo(s)}'"
        if len(s) > MAX_DIGITOS:
            return None, f"{rotulo} com {len(s)} dígitos (máximo {MAX_DIGITOS}): '{_resumo(s)}'"
        v = int(s)
        if v < minimo or (maximo is not None and v > maximo):
            faixa = f"{minimo} a {maximo}" if maximo is not None else f">= {minimo}"
            return None, f"{rotulo} = {v} fora da faixa aceita ({faixa})"
        valores.append(v)
    return RegraCamada(nome, valores[0], valores[1], valores[2], n), None


# --------------------------------------------------------------------------- gravação

def formatar_layerst(tabela: TabelaCamadas, fim_de_linha: str = "\r\n") -> str:
    """Texto no mesmo formato (uma regra por linha, na ordem da tabela). Linhas vazias não voltam."""
    if fim_de_linha not in ("\r\n", "\n"):
        raise ValueError("fim de linha deve ser CRLF ou LF")
    return "".join(f"{r.camada_cad},{r.nivel_tqs},{r.campo3},{r.cor_aci}{fim_de_linha}"
                   for r in tabela.regras)


def gravar_layerst(tabela: TabelaCamadas, caminho, codificacao: str = "cp1252",
                   fim_de_linha: str = "\r\n") -> None:
    """Grava a tabela. Padrão cp1252 + CRLF (Windows, como o arquivo do escritório).

    Lança ValueError se algum nome não couber na codificação (nunca troca caractere em silêncio).
    """
    texto = formatar_layerst(tabela, fim_de_linha)
    try:
        dados = texto.encode(codificacao)
    except UnicodeEncodeError as e:
        raise ValueError(f"nome de camada não representável em {codificacao}: "
                         f"{texto[e.start:e.end]!r}") from None
    Path(caminho).write_bytes(dados)
