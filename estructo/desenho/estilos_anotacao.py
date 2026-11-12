"""Estilos de anotação (pedido do Eng. Rodrigo, 11/11/2026 09h20). Sem Qt.

Para a tag, o texto com chamada, a nota e o título da planta: estilos com nome e valores prontos (altura do texto em
mm de papel, fonte, negrito, itálico, cor, e o que é próprio do tipo: ponta da chamada, forma da tag, caixa da nota).
Cada tipo tem um estilo "em uso", que vale para os desenhos novos; o desenho guarda o nome do estilo e, quando o
estilo muda, os desenhos dele acompanham (como os estilos de texto e de cota dos CADs).

Os estilos ficam no edifício (`Edificio.estilos_anotacao`), por isso vão junto no template de edifício. O usuário
pode gravar o conjunto como padrão dele (no programa, fora do projeto); edifícios novos sem template começam com esse
padrão. Formato do dicionário: {"estilos": [{nome, tipo, campos...}], "em_uso": {tipo: nome}}; vazio = só os estilos
"Padrão" do programa. Arquivo para trocar entre computadores: JSON com extensão .ESTANOT.

Hipóteses (DUVIDAS D-71): cor vazia = a cor da layer (do esquema de plotagem); os valores do "Padrão" são os que os
comandos usavam até hoje; mudar uma propriedade do desenho pelo painel não o solta do estilo (a próxima mudança do
estilo volta a valer para ele).
"""
from __future__ import annotations

import copy
import json
import math
from dataclasses import asdict, dataclass, fields
from pathlib import Path

from estructo.modelo import elementos as el

FORMATO = "estructo-estilos-anotacao"
VERSAO = 1
EXTENSAO = ".ESTANOT"
NOME_PADRAO = "Padrão"
TIPOS = ("Tag", "Chamada", "Nota", "Título")
NOMES_TIPO = {"Tag": "Tag", "Chamada": "Texto com chamada", "Nota": "Nota", "Título": "Título da planta"}
COMUNS = ("altura_texto", "fonte", "negrito", "italico", "cor")
CAMPOS = {"Tag": COMUNS + ("terminacao", "forma_tag", "margem", "borda", "espessura_borda"),
          "Chamada": COMUNS + ("terminacao",),
          "Nota": COMUNS + ("largura", "margem", "borda", "espessura_borda", "cor_fundo", "opacidade"),
          "Título": COMUNS}
# campo: (mínimo, máximo), mm de papel (opacidade de 0 a 1)
FAIXAS = {"altura_texto": (0.5, 20.0), "margem": (0.0, 10.0), "espessura_borda": (0.05, 2.0),
          "largura": (5.0, 400.0), "opacidade": (0.0, 1.0)}
ESCOLHAS = {"fonte": el.FONTES_DESENHO, "terminacao": el.TERMINACOES_CHAMADA, "forma_tag": el.FORMAS_TAG,
            "borda": el.ESTILOS_BORDA}


class EstilosAnotacaoInvalidos(ValueError):
    def __init__(self, erros):
        self.erros = [erros] if isinstance(erros, str) else list(erros)
        super().__init__("; ".join(self.erros))


@dataclass
class EstiloAnotacao:
    nome: str = NOME_PADRAO
    tipo: str = "Chamada"
    altura_texto: float = 2.5        # mm de papel
    fonte: str = el.FONTE_PADRAO      # GOST de fábrica (pedido de 11/11/2026 21h22)
    negrito: bool = False
    italico: bool = False
    cor: str = ""                    # "#RRGGBB"; vazio = a cor da layer
    terminacao: str = "Seta cheia"   # Chamada e Tag
    forma_tag: str = "Círculo"       # Tag
    margem: float = 1.5              # Tag e Nota, mm de papel
    borda: str = "Contínua"          # Tag e Nota
    espessura_borda: float = 0.25    # Tag e Nota, mm de papel
    largura: float = 50.0            # Nota, mm de papel
    cor_fundo: str = "#FFF176"       # Nota
    opacidade: float = 0.45          # Nota

    def campos(self) -> dict:
        """Os valores que este estilo leva ao desenho (só os do tipo)."""
        return {c: getattr(self, c) for c in CAMPOS[self.tipo]}


def padrao_do_tipo(tipo: str) -> EstiloAnotacao:
    """O "Padrão" do programa: os valores que os comandos usavam até 11/11/2026 (título da planta com 8 mm)."""
    base = el.DesenhoPlanta()
    est = EstiloAnotacao(NOME_PADRAO, tipo, **{c: getattr(base, c) for c in CAMPOS[tipo] if c != "cor"})
    if tipo == "Título":
        est.altura_texto = el.ALTURA_TITULO_MM
    return est


@dataclass
class EstilosAnotacao:
    estilos: list[EstiloAnotacao]
    em_uso: dict[str, str]

    def do_tipo(self, tipo: str) -> list[EstiloAnotacao]:
        return [e for e in self.estilos if e.tipo == tipo]

    def estilo(self, tipo: str, nome: str) -> EstiloAnotacao | None:
        return next((e for e in self.estilos if e.tipo == tipo and e.nome == nome), None)

    def atual(self, tipo: str) -> EstiloAnotacao:
        return self.estilo(tipo, self.em_uso.get(tipo, NOME_PADRAO)) or self.do_tipo(tipo)[0]


def _cor_valida(cor, vazia: bool) -> bool:
    return isinstance(cor, str) and ((vazia and cor == "") or (
        len(cor) == 7 and cor[0] == "#" and all(c in "0123456789abcdefABCDEF" for c in cor[1:])))


def _ler_estilo(dados, caminho: str, erros: list) -> EstiloAnotacao | None:
    if not isinstance(dados, dict):
        erros.append(f"{caminho}: esperado objeto")
        return None
    nomes = {f.name for f in fields(EstiloAnotacao)}
    for chave in set(dados) - nomes:
        erros.append(f"{caminho}.{chave}: campo desconhecido")
    tipo = dados.get("tipo")
    if tipo not in TIPOS:
        erros.append(f"{caminho}.tipo: um de {list(TIPOS)}")
        return None
    est = padrao_do_tipo(tipo)
    nome = dados.get("nome")
    if not isinstance(nome, str) or not nome.strip() or len(nome) > 60:
        erros.append(f"{caminho}.nome: texto de 1 a 60 caracteres")
        return None
    est.nome = nome.strip()
    for campo in nomes - {"nome", "tipo"}:
        if campo not in dados:
            continue
        v = dados[campo]
        if campo in FAIXAS:
            lo, hi = FAIXAS[campo]
            if isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) and lo <= v <= hi:
                setattr(est, campo, float(v))
            else:
                erros.append(f"{caminho}.{campo}: de {lo:g} a {hi:g}")
        elif campo in ESCOLHAS:
            if v in ESCOLHAS[campo]:
                setattr(est, campo, v)
            else:
                erros.append(f"{caminho}.{campo}: um de {list(ESCOLHAS[campo])}")
        elif campo in ("negrito", "italico"):
            if isinstance(v, bool):
                setattr(est, campo, v)
            else:
                erros.append(f"{caminho}.{campo}: sim ou não")
        elif campo in ("cor", "cor_fundo"):
            if _cor_valida(v, campo == "cor"):
                setattr(est, campo, v.upper() if v else v)
            else:
                erros.append(f"{caminho}.{campo}: #RRGGBB" + (" ou vazia (cor da layer)" if campo == "cor" else ""))
    return est


def ler(dados: dict | None) -> EstilosAnotacao:
    """O conjunto a partir do dicionário gravado (vazio: só os "Padrão"); sempre há um "Padrão" de cada tipo."""
    dados = dados or {}
    if not isinstance(dados, dict):
        raise EstilosAnotacaoInvalidos("estilos de anotação: esperado objeto")
    erros: list[str] = []
    for chave in set(dados) - {"formato", "versao", "descricao", "estilos", "em_uso"}:
        erros.append(f"{chave}: campo desconhecido")
    if "formato" in dados and dados["formato"] != FORMATO:
        erros.append(f"formato: esperado {FORMATO!r}")
    if "versao" in dados and not (isinstance(dados["versao"], int) and 1 <= dados["versao"] <= VERSAO):
        erros.append(f"versao: este programa lê até a versão {VERSAO}")
    lista = dados.get("estilos", [])
    if not isinstance(lista, list):
        erros.append("estilos: esperado lista")
        lista = []
    estilos: list[EstiloAnotacao] = []
    for i, bruto in enumerate(lista):
        est = _ler_estilo(bruto, f"estilos[{i}]", erros)
        if est is None:
            continue
        if any(e.tipo == est.tipo and e.nome == est.nome for e in estilos):
            erros.append(f"estilos[{i}]: nome repetido no tipo {est.tipo} ({est.nome})")
            continue
        estilos.append(est)
    for tipo in TIPOS:                                    # o "Padrão" de cada tipo existe sempre
        if not any(e.tipo == tipo and e.nome == NOME_PADRAO for e in estilos):
            estilos.append(padrao_do_tipo(tipo))
    em_uso = dados.get("em_uso", {})
    if not isinstance(em_uso, dict):
        erros.append("em_uso: esperado objeto")
        em_uso = {}
    for tipo, nome in em_uso.items():
        if tipo not in TIPOS:
            erros.append(f"em_uso.{tipo}: tipo desconhecido")
        elif not any(e.tipo == tipo and e.nome == nome for e in estilos):
            erros.append(f"em_uso.{tipo}: estilo inexistente ({nome})")
    if erros:
        raise EstilosAnotacaoInvalidos(erros)
    ordem = {t: k for k, t in enumerate(TIPOS)}
    estilos.sort(key=lambda e: (ordem[e.tipo], e.nome != NOME_PADRAO))
    return EstilosAnotacao(estilos, {t: em_uso.get(t, NOME_PADRAO) for t in TIPOS})


def para_dados(conjunto: EstilosAnotacao, completo: bool = False) -> dict:
    """O dicionário do edifício: só o que difere do programa (os "Padrão" sem mudança e o em uso "Padrão" ficam de
    fora); `completo` grava tudo (arquivo para outro computador)."""
    estilos = [asdict(e) for e in conjunto.estilos if completo or e != padrao_do_tipo(e.tipo)]
    em_uso = {t: n for t, n in conjunto.em_uso.items() if completo or n != NOME_PADRAO}
    dados: dict = {}
    if completo:
        dados.update(formato=FORMATO, versao=VERSAO)
    if estilos:
        dados["estilos"] = estilos
    if em_uso:
        dados["em_uso"] = em_uso
    return dados


def validar(dados) -> list[str]:
    if dados == {}:
        return []
    try:
        ler(dados)
    except EstilosAnotacaoInvalidos as erro:
        return erro.erros
    return []


def campos_para_desenho(conjunto: EstilosAnotacao, tipo: str, nome: str | None = None) -> dict:
    """Os campos de um desenho novo do tipo: os do estilo (o em uso, se `nome` não vier) e o nome do estilo."""
    if tipo not in TIPOS:
        return {}
    est = conjunto.estilo(tipo, nome) if nome else conjunto.atual(tipo)
    est = est or conjunto.atual(tipo)
    return {**copy.deepcopy(est.campos()), "estilo_anotacao": est.nome}


def desenhos_a_atualizar(edificio, conjunto: EstilosAnotacao,
                         renomeados: dict[tuple[str, str], str] | None = None) -> dict[str, dict]:
    """Desenho → campos que mudam para seguir o estilo dele (os que têm nome de estilo existente e diferem).
    `renomeados` ((tipo, nome antigo) → nome novo): o desenho do estilo renomeado passa a ter o nome novo."""
    renomeados = renomeados or {}
    mudancas: dict[str, dict] = {}
    for pav in edificio.pavimentos:
        for d in getattr(pav, "desenhos", ()):
            if d.tipo not in TIPOS or not d.estilo_anotacao:
                continue
            nome = renomeados.get((d.tipo, d.estilo_anotacao), d.estilo_anotacao)
            est = conjunto.estilo(d.tipo, nome)
            if est is None:
                continue
            campos = {c: v for c, v in est.campos().items() if getattr(d, c) != v}
            if nome != d.estilo_anotacao:
                campos["estilo_anotacao"] = nome
            if campos:
                mudancas[d.id] = campos
    return mudancas


def do_desenho(desenho, nome: str) -> EstiloAnotacao:
    """Estilo novo com os valores de um desenho que já está na planta."""
    est = padrao_do_tipo(desenho.tipo)
    est.nome = nome
    for c in CAMPOS[desenho.tipo]:
        setattr(est, c, copy.deepcopy(getattr(desenho, c)))
    return est


def para_texto(dados: dict) -> str:
    return json.dumps(para_dados(ler(dados), completo=True), ensure_ascii=False, indent=1)


def de_texto(texto: str) -> dict:
    """Lê o texto de um arquivo .ESTANOT (ou do padrão do usuário) e devolve o dicionário (só o que difere)."""
    try:
        dados = json.loads(texto)
    except json.JSONDecodeError as erro:
        raise EstilosAnotacaoInvalidos(f"o arquivo não é JSON válido (linha {erro.lineno})") from None
    if not isinstance(dados, dict) or dados.get("formato") != FORMATO:
        raise EstilosAnotacaoInvalidos(f"o arquivo não é de estilos de anotação do Estructo (formato {FORMATO!r})")
    return para_dados(ler(dados))


def exportar(dados: dict, caminho: str | Path) -> Path:
    destino = Path(caminho)
    destino.write_text(para_texto(dados), encoding="utf-8")
    return destino


def importar(caminho: str | Path) -> dict:
    try:
        texto = Path(caminho).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as erro:
        raise EstilosAnotacaoInvalidos(f"não foi possível ler o arquivo ({erro})") from None
    return de_texto(texto)
