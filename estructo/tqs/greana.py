"""Leitura das reações de apoio dos pilares na listagem GREANA01.LST da grelha do TQS (ROADMAP E.9).

Reaproveitado de `importacao_tqs/greana.py` do CalcPunc (inventário E.1, varrido: sem chaves, URLs ou dados de
cliente), generalizado para a validação: cada número guarda as casas impressas e a conversão para as unidades
internas (ADR-0001) recebe o fator tf→kN do caso.

Só interessa a seção "Reações nos apoio(s) - Pilares - Sistema GLOBAL" de cada caso de carregamento: momento X,
momento Y (tf·m) e força Z (tf) de cada pilar, valores característicos. O resto da listagem é ignorado, inclusive o
cabeçalho com os dados do cliente.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from estructo.tqs import NUMERO, ValorLido, linha_de_cabecalho, normalizar_nome, texto_de_bytes, validar_fator

_CASO = re.compile(r"^\s*Caso\s+de\s+carregamento\s*:\s*(\d+)", re.IGNORECASE)
_SECAO = re.compile(r"^\s*Rea\S*es\s+nos\s+apoios?\b.*Pilares", re.IGNORECASE)
_OUTRA_SECAO = re.compile(r"^\s*Rea\S*es\b", re.IGNORECASE)
_LINHA = re.compile(rf"^\s*(\S.*?)\s+({NUMERO})\s+({NUMERO})\s+({NUMERO})\s*$")
_TOTAL = re.compile(rf"^\s*Total\s+({NUMERO})\s+({NUMERO})\s+({NUMERO})\s*$", re.IGNORECASE)
_TITULOS_COLUNAS = re.compile(r"^\s*Pilar\s+Momento", re.IGNORECASE)
_TEM_UNIDADE = re.compile(r"(?<![A-Za-z])(tf|kN)", re.IGNORECASE)
_MOMENTO = {"tfm": "tf", "tf.m": "tf", "tf·m": "tf", "tf*m": "tf", "knm": "kN", "kn.m": "kN", "kn·m": "kN",
            "kn*m": "kN"}
_FORCA = {"tf": "tf", "kn": "kN"}
DESCONHECIDA = "desconhecida"


def _unidade_da_linha(linha: str) -> str | None:
    """Unidade de força de uma linha de unidades ("tfm tfm tf", "(kN.m) (kN.m) (kN)"): "tf", "kN", DESCONHECIDA se
    a linha cita tf/kN mas não nas três colunas coerentes, ou None se a linha não é de unidades."""
    if not _TEM_UNIDADE.search(linha) or re.search(NUMERO, linha):
        return None
    tokens = [t.strip("()[]").lower() for t in linha.split()]
    if len(tokens) == 3 and tokens[0] in _MOMENTO and tokens[1] in _MOMENTO and tokens[2] in _FORCA \
            and _MOMENTO[tokens[0]] == _MOMENTO[tokens[1]] == _FORCA[tokens[2]]:
        return _FORCA[tokens[2]]
    return DESCONHECIDA


@dataclass(frozen=True)
class Reacao:
    """Reação de um pilar no sistema global do TQS, na unidade da listagem."""
    mx: ValorLido
    my: ValorLido
    fz: ValorLido


@dataclass(frozen=True)
class ReacaoInterna:
    """Reação em unidades internas (kN·m, kN) com o atol de arredondamento de cada componente já convertido."""
    mx: float
    my: float
    fz: float
    atol_mx: float
    atol_my: float
    atol_fz: float


@dataclass
class Caso:
    numero: int
    titulo: str
    reacoes: dict[str, Reacao] = field(default_factory=dict)   # nome normalizado → reação
    nomes: dict[str, str] = field(default_factory=dict)        # nome normalizado → como impresso
    total: Reacao | None = None
    sistema: str = "GLOBAL"
    unidade_forca: str = ""          # "tf" ou "kN" como impresso; "" não impressa; DESCONHECIDA impressa e não lida

    @property
    def soma_fz(self) -> float:
        return sum(r.fz.valor for r in self.reacoes.values())

    @property
    def total_confere(self) -> bool | None:
        """ΣFz lido = Total, com folga de meia unidade por parcela somada (arredondamento de cada linha e do Total)."""
        if self.total is None:
            return None
        folga = sum(r.fz.meia_unidade for r in self.reacoes.values()) + self.total.fz.meia_unidade
        return abs(self.soma_fz - self.total.fz.valor) <= folga + 1e-9

    def em_unidades_internas(self, fator_tf_kn: float, *, assumir_tf: bool = False) -> dict[str, ReacaoInterna]:
        """kN·m e kN (ADR-0001). Listagem em tf multiplica pelo fator do caso (D-17); em kN, fator 1.

        Sem unidade impressa, só converte com `assumir_tf=True` (hipótese a registrar no manifesto: o escritório
        lança em tf, D-17). Unidade impressa e não reconhecida é sempre erro. Caso no sistema LOCAL também é erro:
        o comparador trabalha no GLOBAL."""
        fator = validar_fator(fator_tf_kn)
        if self.sistema != "GLOBAL":
            raise ValueError(f"caso {self.numero}: reações no sistema {self.sistema}; o comparador usa o GLOBAL")
        if self.unidade_forca == DESCONHECIDA:
            raise ValueError(f"caso {self.numero}: unidade impressa não reconhecida")
        if self.unidade_forca == "" and not assumir_tf:
            raise ValueError(f"caso {self.numero}: unidade não impressa; use assumir_tf=True e registre a hipótese")
        if self.unidade_forca == "kN":
            fator = 1.0
        return {nome: ReacaoInterna(r.mx.valor * fator, r.my.valor * fator, r.fz.valor * fator,
                                    r.mx.meia_unidade * fator, r.my.meia_unidade * fator, r.fz.meia_unidade * fator)
                for nome, r in self.reacoes.items()}


@dataclass
class Listagem:
    casos: list[Caso] = field(default_factory=list)
    avisos: list[str] = field(default_factory=list)

    def caso(self, numero: int) -> Caso | None:
        return next((c for c in self.casos if c.numero == numero), None)


def sem_cabecalho(conteudo: bytes | str) -> str:
    """A listagem a partir do 1º "Caso de carregamento" (ou da 1ª seção de reações), sem o cabeçalho."""
    linhas = texto_de_bytes(conteudo).split("\n")
    inicio = next((i for i, l in enumerate(linhas) if _CASO.match(l)), None)
    if inicio is None:
        inicio = next((i for i, l in enumerate(linhas) if _SECAO.match(l)), len(linhas))
    return "\n".join(linhas[inicio:])


def _reacao(m: re.Match, primeiro: int) -> Reacao:
    return Reacao(*(ValorLido.de_texto(m.group(k)) for k in range(primeiro, primeiro + 3)))


def _ler_secao(linhas: list[str], i: int, numero: int, avisos: list[str]):
    """Lê a tabela que começa na linha i+1. Devolve (reações, nomes, total, unidade, índice da última linha lida).

    A tabela termina na linha Total, no próximo caso ou seção de reações, ou na primeira linha que não é dado
    depois que os dados começaram (título de outra tabela, "===="). Cabeçalho de página repetido é pulado."""
    reacoes: dict[str, Reacao] = {}
    nomes: dict[str, str] = {}
    total, unidade = None, ""
    j = i + 1
    while j < len(linhas):
        s = linhas[j]
        if m := _TOTAL.match(s):
            total = _reacao(m, 1)
            return reacoes, nomes, total, unidade, j
        if _CASO.match(s) or _OUTRA_SECAO.match(s):
            return reacoes, nomes, total, unidade, j - 1
        if linha_de_cabecalho(s):          # quebra de página: o cabeçalho repete e a tabela continua
            j += 1
            continue
        if reacoes and _TITULOS_COLUNAS.match(s):   # títulos de coluna repetidos depois da quebra de página
            j += 1
            continue
        if reacoes and (u := _unidade_da_linha(s)) is not None:
            if u != unidade:
                avisos.append(f"caso {numero}: unidade mudou no meio da tabela: {s.strip()!r}")
                unidade = DESCONHECIDA
            j += 1
            continue
        if not reacoes and (u := _unidade_da_linha(s)) is not None:
            unidade = u
            if u == DESCONHECIDA:
                avisos.append(f"caso {numero}: linha de unidades não reconhecida: {s.strip()!r}")
        elif m := _LINHA.match(s):
            nome = normalizar_nome(m.group(1))
            if nome in reacoes:
                avisos.append(f"caso {numero}: pilar {m.group(1)} repetido nas reações; valeu a última linha")
            reacoes[nome] = _reacao(m, 2)
            nomes[nome] = m.group(1)
        elif reacoes and s.strip() and not set(s.strip()) <= {"-", " "}:
            return reacoes, nomes, total, unidade, j - 1     # outra tabela começou sem a linha Total
        j += 1
    return reacoes, nomes, total, unidade, j


def ler_greana(conteudo: bytes | str) -> Listagem:
    """Casos de carregamento e reações dos pilares. ValueError se não houver nenhuma seção de reações dos pilares.

    Um caso com as seções GLOBAL e LOCAL fica com a GLOBAL, em qualquer ordem."""
    linhas = sem_cabecalho(conteudo).split("\n")
    saida = Listagem()
    caso: Caso | None = None
    i = 0
    while i < len(linhas):
        linha = linhas[i]
        if m := _CASO.match(linha):
            j = i + 1
            while j < len(linhas) and (not linhas[j].strip() or set(linhas[j].strip()) <= {"=", "-"}
                                       or linha_de_cabecalho(linhas[j])):
                j += 1
            titulo = linhas[j].strip() if j < len(linhas) and not _SECAO.match(linhas[j]) \
                and not _CASO.match(linhas[j]) else ""
            caso = Caso(int(m.group(1)), titulo[:120])
            saida.casos.append(caso)
            i = j if titulo else j - 1
        elif _SECAO.match(linha):
            if caso is None:
                caso = Caso(1, "")
                saida.casos.append(caso)
            sistema = "LOCAL" if "LOCAL" in linha.upper() and "GLOBAL" not in linha.upper() else "GLOBAL"
            reacoes, nomes, total, unidade, i = _ler_secao(linhas, i, caso.numero, saida.avisos)
            if sistema == "LOCAL" and caso.reacoes and caso.sistema == "GLOBAL":
                saida.avisos.append(f"caso {caso.numero}: seção no sistema LOCAL ignorada; vale a GLOBAL")
            elif reacoes and caso.reacoes and sistema == caso.sistema:
                # a mesma seção continua (título repetido na página seguinte): junta as linhas
                repetidos = set(reacoes) & set(caso.reacoes)
                if repetidos:
                    saida.avisos.append(f"caso {caso.numero}: pilares repetidos na continuação da seção: "
                                        f"{', '.join(sorted(repetidos))}; valeu a última linha")
                if unidade and caso.unidade_forca and unidade != caso.unidade_forca:
                    saida.avisos.append(f"caso {caso.numero}: unidade mudou na continuação da seção")
                    caso.unidade_forca = DESCONHECIDA
                caso.reacoes.update(reacoes)
                caso.nomes.update(nomes)
                caso.total = total or caso.total
                caso.unidade_forca = caso.unidade_forca or unidade
            elif reacoes:
                if caso.reacoes:
                    saida.avisos.append(f"caso {caso.numero}: seção no sistema LOCAL substituída pela GLOBAL")
                caso.reacoes, caso.nomes, caso.total, caso.unidade_forca = reacoes, nomes, total, unidade
                caso.sistema = sistema
                if sistema == "LOCAL":
                    saida.avisos.append(f"caso {caso.numero}: reações só no sistema LOCAL; o comparador usa o GLOBAL")
        i += 1
    saida.casos = [c for c in saida.casos if c.reacoes]
    if not saida.casos:
        raise ValueError("a listagem não tem a seção «Reações nos apoio - Pilares» do GREANA")
    for c in saida.casos:
        if not c.unidade_forca:
            saida.avisos.append(f"caso {c.numero}: unidade não impressa; para converter, assumir tf (D-17) e "
                                "registrar a hipótese")
        if c.total is None:
            saida.avisos.append(f"caso {c.numero}: linha «Total» das reações não encontrada; ΣFz não conferido")
        elif not c.total_confere:
            saida.avisos.append(f"caso {c.numero}: ΣFz lido = {c.soma_fz:.2f} não confere com o Total da listagem "
                                f"({c.total.fz.valor:.2f}): confira a leitura")
    return saida
