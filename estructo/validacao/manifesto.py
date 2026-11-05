"""Manifesto de caso de validação contra o TQS (item E.5; PLANEJAMENTO 19.1, 19.1A, 19.2). Sem Qt.

O manifesto descreve **uma revisão** de um caso CT/CT-C: em que versão e build do TQS ele foi
executado, com que perfil de norma e modelo (IV/VI), que critérios e parâmetros de calibração
estavam em vigor, quais arquivos formam a baseline e que grandezas são comparadas. Protocolo
completo em `docs/validacao/PROTOCOLO-TQS.md`.

Regras de conteúdo (CLAUDE.md, PLANEJAMENTO 10):
- O manifesto **nunca contém conteúdo** de listagens, modelos ou saídas do TQS. Os arquivos da
  baseline são referenciados por caminho relativo **no repositório privado** `estructo-baselines`
  e pelo SHA-256 dos bytes (DUVIDAS D-15, hipótese 6). Textos livres têm tamanho limitado
  (`TEXTO_MAX`) para não servirem de depósito de listagem.
- **Nenhuma tolerância numérica** aqui: cada grandeza aponta para uma tolerância por referência
  (`tolerancia_ref`), definida no E.7 (`docs/validacao/TOLERANCIAS.md`, ponto de validação).
- **Nenhum valor de baseline** aqui: os valores ficam nos arquivos de extração do repositório privado.

Formato JSON estrito (versão `VERSAO_FORMATO`): todos os campos presentes (ausência é erro; vazio
é `null`, `""` ou `[]`), campo desconhecido é erro, chave repetida é erro, NaN/Infinity são erro,
`true/false` não valem como número. Todos os erros saem juntos em `ManifestoInvalido.erros`, cada
um com o caminho do campo (ex.: `caso.grandezas[2].unidade`).

Hipóteses conservadoras adotadas onde o PLANEJAMENTO não define: DUVIDAS D-15 (marcadas "D-15").
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import sys
import tempfile
from dataclasses import asdict, dataclass, replace
from datetime import date
from pathlib import Path
from typing import Any, Callable

from estructo.modelo import PERFIL_NORMA_2014, PERFIS_NORMA
from estructo.unidades import GRANDEZAS

FORMATO = "estructo-manifesto-caso"
VERSAO_FORMATO = 1
EXTENSAO = ".manifesto.json"
TEXTO_MAX = 2000   # D-15 (5): limite de qualquer texto livre; o manifesto não guarda conteúdo do TQS

# Estados do caso (ordem obrigatória, um passo por vez; D-15, hipótese 1).
RASCUNHO, EXECUTADO, CONFERIDO, ACEITO = "rascunho", "executado", "conferido", "aceito"
ESTADOS = (RASCUNHO, EXECUTADO, CONFERIDO, ACEITO)

# Versões do TQS disponíveis (PLANEJAMENTO 21, P4) e papel que cada uma pode ter (D-06 do
# PLANEJAMENTO 20.2: V22 é o baseline principal; V23 estudante só complementar; V25 em revisão
# pela P13, tratada como complementar até a decisão: D-15, hipótese 2).
VERSOES_TQS = ("V22", "V23", "V25")
PRINCIPAL, COMPLEMENTAR = "principal", "complementar"
PAPEIS = (PRINCIPAL, COMPLEMENTAR)
PAPEIS_POR_VERSAO = {"V22": (PRINCIPAL, COMPLEMENTAR), "V23": (COMPLEMENTAR,), "V25": (COMPLEMENTAR,)}

# Edição da NBR 6118 implementada pelas versões do TQS disponíveis (PLANEJAMENTO 19.1A e P13).
NORMA_TQS = "NBR 6118:2014"
NORMAS_TQS = (NORMA_TQS,)

# Modelo de cálculo do TQS (PLANEJAMENTO 6.1). "outro": casos elementares (CT-01 a CT-04, CT-C)
# que não sejam um edifício em Modelo IV ou VI; exige descrição (D-15, hipótese 3).
MODELO_OUTRO = "outro"
MODELOS = ("IV", "VI", MODELO_OUTRO)

# Compatibilização do modelo (PLANEJAMENTO 19.1): modelos não compatibilizados são comparação de
# idealizações, nunca aprovação ou reprovação do solver.
COMPATIBILIZADO, IDEALIZACOES = "compatibilizado", "comparação de idealizações"
COMPATIBILIZACOES = (COMPATIBILIZADO, IDEALIZACOES)

# Níveis de validação (PLANEJAMENTO 19.1). VAL-01 a VAL-03 valem para os dois perfis (19.1A).
NIVEIS_VAL = tuple(f"VAL-0{k}" for k in range(8))
NIVEIS_INDEPENDENTES_DA_EDICAO = ("VAL-01", "VAL-02", "VAL-03")

# Tipo de cada arquivo da baseline (só formatos documentados: PLANEJAMENTO 19.1 e CLAUDE.md).
TIPOS_ARQUIVO = (
    "modelo TQS",          # pasta/arquivo do modelo, guardado como entregue (não é lido pelo Estructo)
    "listagem",            # listagem texto do TQS (ex.: GREANA01.LST)
    "dxf",                 # desenho exportado em DXF
    "exportação python",   # saída do Python oficial da V25
    "extração",            # valores extraídos pelos extratores do Estructo (estructo/tqs, E.9)
    "transcrição conferida",
    "captura",             # imagem de apoio à inspeção; nunca fonte de valores (19.1)
    "entrada estructo",
    "resultado estructo",
    "relatório",
)
TIPOS_FONTE_DE_VALOR = ("listagem", "dxf", "exportação python", "extração", "transcrição conferida")

PADRAO_ID_CASO = re.compile(r"^CT-(?:\d{2}[a-z]?|C\d{1,2})$")          # CT-01, CT-17b, CT-C1
PADRAO_ID_LOCAL = re.compile(r"^[a-z0-9][a-z0-9_.-]{0,63}$")             # ids de arquivo e grandeza
PADRAO_TOLERANCIA = re.compile(r"^TOL-[A-Z0-9]+(?:-[A-Z0-9]+)*$")        # D-15, hipótese 7
PADRAO_SHA256 = re.compile(r"^[0-9a-f]{64}$")
PADRAO_COMMIT = re.compile(r"^(?:[0-9a-f]{40}|[0-9a-f]{64})$")           # hash completo do commit
PADRAO_DATA = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_SEGMENTO_PROIBIDO = re.compile(r'[\\:*?"<>|\x00-\x1f]')


# --------------------------------------------------------------------------------------------
# Esquema
# --------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class ParametroTQS:
    """Critério ou parâmetro de calibração do TQS como estava na execução (PLANEJAMENTO 6.1, 19.1).

    `valor` é texto, como lido no TQS (sem conversão nem interpretação). `local` diz onde ele é
    editado no TQS. `equivalente_estructo` é a chave ou descrição do equivalente (vazio se não há).
    """
    nome_tqs: str
    valor: str
    local: str
    equivalente_estructo: str = ""


@dataclass(frozen=True)
class ArquivoBaseline:
    """Arquivo da baseline no repositório privado. Só caminho e hash, nunca o conteúdo."""
    id: str
    caminho: str        # relativo à raiz do `estructo-baselines`, separador "/"
    sha256: str         # dos bytes do arquivo (D-15, hipótese 6)
    tipo: str           # um de TIPOS_ARQUIVO
    descricao: str = ""


@dataclass(frozen=True)
class GrandezaComparada:
    """Grandeza comparada: unidade do arquivo-fonte e tolerância por referência (sem valores)."""
    id: str
    descricao: str
    nivel: str                      # um de NIVEIS_VAL
    grandeza: str                   # nome em estructo.unidades.GRANDEZAS
    unidade: str                    # unidade em que a fonte traz o valor (convertida na borda)
    fonte: str | None = None        # id de um ArquivoBaseline; obrigatório a partir de "executado"
    tolerancia_ref: str | None = None   # id de tolerância do E.7; obrigatório em "aceito"
    local: str = ""                 # elemento, estação, pavimento (texto curto)
    combinacao: str = ""            # caso/combinação/etapa (texto curto)


@dataclass(frozen=True)
class Limitacao:
    """Parâmetro TQS indisponível ou diferença não compatibilizada (PLANEJAMENTO 19.1)."""
    descricao: str
    afeta_conclusao: bool


@dataclass(frozen=True)
class Registro:
    """Quem fez a etapa e quando (data ISO AAAA-MM-DD)."""
    por: str
    em: str


@dataclass(frozen=True)
class ManifestoCaso:
    id_caso: str
    revisao: int
    titulo: str
    versao_tqs: str
    build_tqs: str
    modulos_tqs: tuple[str, ...]
    papel: str
    norma_tqs: str
    perfil_norma_estructo: str
    modelo: str
    modelo_descricao: str
    compatibilizacao: str
    criterios: tuple[ParametroTQS, ...]
    parametros_calibracao: tuple[ParametroTQS, ...]
    arquivos: tuple[ArquivoBaseline, ...]
    revisao_repositorio: str | None
    grandezas: tuple[GrandezaComparada, ...]
    limitacoes: tuple[Limitacao, ...]
    estado: str
    executado: Registro | None = None
    conferido: Registro | None = None
    aceito: Registro | None = None
    roteiro: str = ""           # caminho do roteiro público do caso (E.8), se houver
    observacoes: str = ""


# Ordem dos campos no JSON = ordem das classes (asdict preserva).
_REGISTRO_DO_ESTADO = {EXECUTADO: "executado", CONFERIDO: "conferido", ACEITO: "aceito"}


# --------------------------------------------------------------------------------------------
# Erros
# --------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class ErroCampo:
    caminho: str
    mensagem: str

    def __str__(self) -> str:
        return f"{self.caminho}: {self.mensagem}"


class ManifestoInvalido(ValueError):
    def __init__(self, erros: list[ErroCampo]):
        self.erros = list(erros)
        super().__init__("manifesto inválido:\n" + "\n".join(f"- {e}" for e in self.erros))


# --------------------------------------------------------------------------------------------
# Validação semântica
# --------------------------------------------------------------------------------------------

def _texto(erros: list[ErroCampo], caminho: str, valor: str, obrigatorio: bool) -> None:
    if obrigatorio and not valor.strip():
        erros.append(ErroCampo(caminho, "obrigatório (não pode ficar vazio)"))
    elif valor != valor.strip():
        erros.append(ErroCampo(caminho, "espaço no início ou no fim"))
    if len(valor) > TEXTO_MAX:
        erros.append(ErroCampo(caminho, f"texto com mais de {TEXTO_MAX} caracteres; o manifesto só referencia "
                                        "arquivos, não guarda conteúdo (D-15)"))


def _data(erros: list[ErroCampo], caminho: str, valor: str) -> date | None:
    if not PADRAO_DATA.match(valor):
        erros.append(ErroCampo(caminho, "data no formato AAAA-MM-DD"))
        return None
    try:
        return date.fromisoformat(valor)
    except ValueError:
        erros.append(ErroCampo(caminho, "data inexistente"))
        return None


def validar_caminho_relativo(caminho: str) -> str | None:
    """Mensagem de erro se `caminho` não for relativo, com "/", sem "." ou ".." nem drive; senão None."""
    if not caminho:
        return "obrigatório"
    if caminho.startswith("/") or "\\" in caminho or re.match(r"^[A-Za-z]:", caminho):
        return "caminho relativo à raiz do estructo-baselines, com '/' (sem '\\', drive ou '/' inicial)"
    for segmento in caminho.split("/"):
        if segmento in ("", ".", ".."):
            return "segmento vazio, '.' ou '..' no caminho"
        if _SEGMENTO_PROIBIDO.search(segmento) or segmento != segmento.strip() or segmento.endswith("."):
            return f"segmento inválido no Windows: {segmento!r}"
    return None


def _parametros(erros: list[ErroCampo], caminho: str, lista: tuple[ParametroTQS, ...]) -> None:
    vistos: set[str] = set()
    for k, p in enumerate(lista):
        c = f"{caminho}[{k}]"
        _texto(erros, f"{c}.nome_tqs", p.nome_tqs, True)
        _texto(erros, f"{c}.valor", p.valor, True)
        _texto(erros, f"{c}.local", p.local, True)
        _texto(erros, f"{c}.equivalente_estructo", p.equivalente_estructo, False)
        if p.nome_tqs in vistos:
            erros.append(ErroCampo(f"{c}.nome_tqs", f"repetido: {p.nome_tqs!r}"))
        vistos.add(p.nome_tqs)


def validar(m: ManifestoCaso, raiz: str = "caso") -> list[ErroCampo]:
    """Erros de conteúdo do manifesto (lista vazia = válido). Não lê os arquivos da baseline:
    para isso, `verificar_arquivos`."""
    e: list[ErroCampo] = []
    r = raiz

    if not PADRAO_ID_CASO.match(m.id_caso):
        e.append(ErroCampo(f"{r}.id_caso", "formato CT-NN, CT-NNx ou CT-CN (ex.: CT-01, CT-17b, CT-C1)"))
    if m.revisao < 1:
        e.append(ErroCampo(f"{r}.revisao", "inteiro a partir de 1"))
    _texto(e, f"{r}.titulo", m.titulo, True)
    if m.versao_tqs not in VERSOES_TQS:
        e.append(ErroCampo(f"{r}.versao_tqs", f"um de {list(VERSOES_TQS)}"))
    _texto(e, f"{r}.build_tqs", m.build_tqs, False)
    for k, mod in enumerate(m.modulos_tqs):
        _texto(e, f"{r}.modulos_tqs[{k}]", mod, True)
    if m.papel not in PAPEIS:
        e.append(ErroCampo(f"{r}.papel", f"um de {list(PAPEIS)}"))
    elif m.versao_tqs in PAPEIS_POR_VERSAO and m.papel not in PAPEIS_POR_VERSAO[m.versao_tqs]:
        e.append(ErroCampo(f"{r}.papel", f"a {m.versao_tqs} só pode ser {' ou '.join(PAPEIS_POR_VERSAO[m.versao_tqs])} "
                                         "(PLANEJAMENTO D-06 e P13; D-15)"))
    if m.norma_tqs not in NORMAS_TQS:
        e.append(ErroCampo(f"{r}.norma_tqs", f"um de {list(NORMAS_TQS)} (PLANEJAMENTO 19.1A)"))
    if m.perfil_norma_estructo not in PERFIS_NORMA:
        e.append(ErroCampo(f"{r}.perfil_norma_estructo", f"um de {list(PERFIS_NORMA)}"))
    elif m.perfil_norma_estructo != PERFIL_NORMA_2014:
        # 19.1A: a paridade é provada no perfil 2014; só VAL-01 a VAL-03 valem para os dois perfis.
        for k, g in enumerate(m.grandezas):
            if g.nivel in NIVEIS_VAL and g.nivel not in NIVEIS_INDEPENDENTES_DA_EDICAO:
                e.append(ErroCampo(f"{r}.grandezas[{k}].nivel",
                                   f"{g.nivel} só se compara com o Estructo no perfil {PERFIL_NORMA_2014!r} "
                                   "(PLANEJAMENTO 19.1A)"))
    if m.modelo not in MODELOS:
        e.append(ErroCampo(f"{r}.modelo", f"um de {list(MODELOS)}"))
    _texto(e, f"{r}.modelo_descricao", m.modelo_descricao, m.modelo == MODELO_OUTRO)
    if m.compatibilizacao not in COMPATIBILIZACOES:
        e.append(ErroCampo(f"{r}.compatibilizacao", f"um de {list(COMPATIBILIZACOES)}"))
    _parametros(e, f"{r}.criterios", m.criterios)
    _parametros(e, f"{r}.parametros_calibracao", m.parametros_calibracao)

    ids_arquivo: dict[str, ArquivoBaseline] = {}
    caminhos: set[str] = set()
    for k, a in enumerate(m.arquivos):
        c = f"{r}.arquivos[{k}]"
        if not PADRAO_ID_LOCAL.match(a.id):
            e.append(ErroCampo(f"{c}.id", "minúsculas, dígitos, '_', '.', '-' (até 64)"))
        elif a.id in ids_arquivo:
            e.append(ErroCampo(f"{c}.id", f"repetido: {a.id!r}"))
        ids_arquivo.setdefault(a.id, a)
        problema = validar_caminho_relativo(a.caminho)
        if problema:
            e.append(ErroCampo(f"{c}.caminho", problema))
        elif a.caminho.casefold() in caminhos:
            e.append(ErroCampo(f"{c}.caminho", "repetido (sem distinguir maiúsculas, como no Windows)"))
        caminhos.add(a.caminho.casefold())
        if not PADRAO_SHA256.match(a.sha256):
            e.append(ErroCampo(f"{c}.sha256", "64 dígitos hexadecimais minúsculos"))
        if a.tipo not in TIPOS_ARQUIVO:
            e.append(ErroCampo(f"{c}.tipo", f"um de {list(TIPOS_ARQUIVO)}"))
        _texto(e, f"{c}.descricao", a.descricao, False)

    if m.revisao_repositorio is not None and not PADRAO_COMMIT.match(m.revisao_repositorio):
        e.append(ErroCampo(f"{r}.revisao_repositorio", "hash completo do commit (40 ou 64 hexadecimais minúsculos)"))

    ids_grandeza: set[str] = set()
    for k, g in enumerate(m.grandezas):
        c = f"{r}.grandezas[{k}]"
        if not PADRAO_ID_LOCAL.match(g.id):
            e.append(ErroCampo(f"{c}.id", "minúsculas, dígitos, '_', '.', '-' (até 64)"))
        elif g.id in ids_grandeza:
            e.append(ErroCampo(f"{c}.id", f"repetido: {g.id!r}"))
        ids_grandeza.add(g.id)
        _texto(e, f"{c}.descricao", g.descricao, True)
        if g.nivel not in NIVEIS_VAL:
            e.append(ErroCampo(f"{c}.nivel", f"um de {list(NIVEIS_VAL)}"))
        if g.grandeza not in GRANDEZAS:
            e.append(ErroCampo(f"{c}.grandeza", f"um de {sorted(GRANDEZAS)}"))
        elif g.unidade not in GRANDEZAS[g.grandeza].fatores:
            e.append(ErroCampo(f"{c}.unidade", f"{g.unidade!r} não é unidade de {g.grandeza} "
                                               f"({list(GRANDEZAS[g.grandeza].fatores)})"))
        if g.fonte is not None:
            if g.fonte not in ids_arquivo:
                e.append(ErroCampo(f"{c}.fonte", f"arquivo {g.fonte!r} não está em arquivos"))
            elif ids_arquivo[g.fonte].tipo not in TIPOS_FONTE_DE_VALOR:
                e.append(ErroCampo(f"{c}.fonte", f"arquivo do tipo {ids_arquivo[g.fonte].tipo!r} não é fonte de "
                                                 f"valores (só {list(TIPOS_FONTE_DE_VALOR)}; PLANEJAMENTO 19.1)"))
        if g.tolerancia_ref is not None and not PADRAO_TOLERANCIA.match(g.tolerancia_ref):
            e.append(ErroCampo(f"{c}.tolerancia_ref", "formato TOL-XXX[-YYY] (D-15; valores no E.7)"))
        _texto(e, f"{c}.local", g.local, False)
        _texto(e, f"{c}.combinacao", g.combinacao, False)

    for k, lim in enumerate(m.limitacoes):
        _texto(e, f"{r}.limitacoes[{k}].descricao", lim.descricao, True)
    _texto(e, f"{r}.roteiro", m.roteiro, False)
    if m.roteiro:
        problema = validar_caminho_relativo(m.roteiro)
        if problema:
            e.append(ErroCampo(f"{r}.roteiro", problema))
    _texto(e, f"{r}.observacoes", m.observacoes, False)

    e.extend(_validar_estado(m, r))
    return e


def _validar_estado(m: ManifestoCaso, r: str) -> list[ErroCampo]:
    e: list[ErroCampo] = []
    if m.estado not in ESTADOS:
        return [ErroCampo(f"{r}.estado", f"um de {list(ESTADOS)}")]
    nivel = ESTADOS.index(m.estado)

    # Registros: presentes até o estado atual, ausentes depois dele; datas em ordem.
    datas: list[date | None] = []
    for estado, nome in _REGISTRO_DO_ESTADO.items():
        reg: Registro | None = getattr(m, nome)
        if ESTADOS.index(estado) <= nivel:
            if reg is None:
                e.append(ErroCampo(f"{r}.{nome}", f"obrigatório no estado {m.estado!r}"))
                datas.append(None)
                continue
            _texto(e, f"{r}.{nome}.por", reg.por, True)
            datas.append(_data(e, f"{r}.{nome}.em", reg.em))
        elif reg is not None:
            e.append(ErroCampo(f"{r}.{nome}", f"deve ser null no estado {m.estado!r}"))
    nomes = list(_REGISTRO_DO_ESTADO.values())
    for k in range(1, len(datas)):
        if datas[k] is not None and datas[k - 1] is not None and datas[k] < datas[k - 1]:
            e.append(ErroCampo(f"{r}.{nomes[k]}.em", f"anterior a {nomes[k - 1]}.em"))

    if nivel >= ESTADOS.index(EXECUTADO):
        if not m.build_tqs.strip():
            e.append(ErroCampo(f"{r}.build_tqs", "obrigatório a partir de 'executado'"))
        if not m.modulos_tqs:
            e.append(ErroCampo(f"{r}.modulos_tqs", "obrigatório a partir de 'executado' (PLANEJAMENTO 19.1)"))
        if not m.arquivos:
            e.append(ErroCampo(f"{r}.arquivos", "obrigatório a partir de 'executado'"))
        if m.revisao_repositorio is None:
            e.append(ErroCampo(f"{r}.revisao_repositorio", "obrigatório a partir de 'executado'"))
        if not m.grandezas:
            e.append(ErroCampo(f"{r}.grandezas", "obrigatório a partir de 'executado'"))
        for k, g in enumerate(m.grandezas):
            if g.fonte is None:
                e.append(ErroCampo(f"{r}.grandezas[{k}].fonte", "obrigatório a partir de 'executado'"))
    if m.estado == ACEITO:
        for k, g in enumerate(m.grandezas):
            if g.tolerancia_ref is None:
                e.append(ErroCampo(f"{r}.grandezas[{k}].tolerancia_ref",
                                   "obrigatório em 'aceito' (tolerâncias aprovadas no E.7)"))
        for k, lim in enumerate(m.limitacoes):
            if lim.afeta_conclusao:
                e.append(ErroCampo(f"{r}.limitacoes[{k}]", "limitação que afeta a conclusão mantém o caso "
                                                           "pendente (PLANEJAMENTO 19.1)"))
    return e


def validar_ou_falhar(m: ManifestoCaso) -> None:
    erros = validar(m)
    if erros:
        raise ManifestoInvalido(erros)


# --------------------------------------------------------------------------------------------
# Estado e paridade
# --------------------------------------------------------------------------------------------

def avancar(m: ManifestoCaso, novo_estado: str, por: str, em: str) -> ManifestoCaso:
    """Novo manifesto no estado seguinte (só um passo à frente; D-15, hipótese 1). Valida o resultado.

    Voltar de estado não existe: correção de baseline é nova revisão (`nova_revisao`), porque
    baselines são imutáveis (PLANEJAMENTO 19.2).
    """
    if m.estado not in ESTADOS or novo_estado not in ESTADOS:
        raise ManifestoInvalido([ErroCampo("caso.estado", f"um de {list(ESTADOS)}")])
    if ESTADOS.index(novo_estado) != ESTADOS.index(m.estado) + 1:
        raise ManifestoInvalido([ErroCampo("caso.estado", f"de {m.estado!r} só se avança para o estado seguinte; "
                                                          f"{novo_estado!r} não é permitido")])
    novo = replace(m, estado=novo_estado, **{_REGISTRO_DO_ESTADO[novo_estado]: Registro(por, em)})
    validar_ou_falhar(novo)
    return novo


def nova_revisao(m: ManifestoCaso) -> ManifestoCaso:
    """Rascunho da revisão seguinte do mesmo caso, sem registros nem commit (os arquivos e as
    grandezas são mantidos para edição; os hashes precisam ser conferidos de novo)."""
    return replace(m, revisao=m.revisao + 1, estado=RASCUNHO, executado=None, conferido=None, aceito=None,
                   revisao_repositorio=None)


def motivos_sem_paridade(m: ManifestoCaso) -> list[str]:
    """Por que este manifesto **não** declara paridade (lista vazia = paridade declarada).

    Paridade declarada (PROTOCOLO-TQS, seção 7) vale só para as grandezas deste manifesto, nesta
    revisão, nesta versão/build do TQS e neste perfil; nunca para o programa em geral.
    """
    motivos = [str(x) for x in validar(m)]
    if m.estado != ACEITO:
        motivos.append(f"estado {m.estado!r}; paridade só em 'aceito'")
    if m.papel != PRINCIPAL:
        motivos.append(f"papel {m.papel!r}; versão complementar não declara paridade sozinha (PLANEJAMENTO D-06)")
    if m.compatibilizacao != COMPATIBILIZADO:
        motivos.append("comparação de idealizações não é paridade (PLANEJAMENTO 19.1)")
    if any(l.afeta_conclusao for l in m.limitacoes):
        motivos.append("há limitação que afeta a conclusão")
    return motivos


def paridade_declarada(m: ManifestoCaso) -> bool:
    return not motivos_sem_paridade(m)


def nome_arquivo(m: ManifestoCaso) -> str:
    """Nome padrão do manifesto no repositório privado (D-15, hipótese 5): CT-01-r01.manifesto.json."""
    return f"{m.id_caso}-r{m.revisao:02d}{EXTENSAO}"


# --------------------------------------------------------------------------------------------
# JSON estrito
# --------------------------------------------------------------------------------------------

class _Leitor:
    """Converte o dicionário lido em dataclasses, acumulando erros de tipo com o caminho."""

    def __init__(self) -> None:
        self.erros: list[ErroCampo] = []

    def erro(self, caminho: str, mensagem: str) -> None:
        self.erros.append(ErroCampo(caminho, mensagem))

    def objeto(self, dados: Any, caminho: str, campos: dict[str, Callable[[Any, str], Any]]) -> dict[str, Any] | None:
        if not isinstance(dados, dict):
            self.erro(caminho or "$", "esperado objeto")
            return None

        def sub(chave: str) -> str:
            return f"{caminho}.{chave}" if caminho else chave
        for chave in dados:
            if chave not in campos:
                self.erro(sub(chave), "campo desconhecido")
        saida: dict[str, Any] = {}
        ok = True
        for chave, conv in campos.items():
            if chave not in dados:
                self.erro(sub(chave), "campo ausente")
                ok = False
                continue
            n = len(self.erros)
            saida[chave] = conv(dados[chave], sub(chave))
            ok = ok and len(self.erros) == n
        return saida if ok else None

    def texto(self, v: Any, c: str) -> str:
        if not isinstance(v, str):
            self.erro(c, "esperado texto")
            return ""
        return v

    def texto_ou_nulo(self, v: Any, c: str) -> str | None:
        return None if v is None else self.texto(v, c)

    def inteiro(self, v: Any, c: str) -> int:
        if isinstance(v, bool) or not isinstance(v, int):
            self.erro(c, "esperado inteiro")
            return 0
        return v

    def logico(self, v: Any, c: str) -> bool:
        if not isinstance(v, bool):
            self.erro(c, "esperado true ou false")
            return False
        return v

    def lista(self, item: Callable[[Any, str], Any]) -> Callable[[Any, str], tuple]:
        def conv(v: Any, c: str) -> tuple:
            if not isinstance(v, list):
                self.erro(c, "esperada lista")
                return ()
            return tuple(item(x, f"{c}[{k}]") for k, x in enumerate(v))
        return conv

    def classe(self, cls: type, campos: dict[str, Callable[[Any, str], Any]]) -> Callable[[Any, str], Any]:
        def conv(v: Any, c: str) -> Any:
            d = self.objeto(v, c, campos)
            return None if d is None else cls(**d)
        return conv

    def nulo_ou(self, conv: Callable[[Any, str], Any]) -> Callable[[Any, str], Any]:
        return lambda v, c: None if v is None else conv(v, c)


def _campos_caso(L: _Leitor) -> dict[str, Callable[[Any, str], Any]]:
    t, tn = L.texto, L.texto_ou_nulo
    parametro = L.classe(ParametroTQS, {"nome_tqs": t, "valor": t, "local": t, "equivalente_estructo": t})
    arquivo = L.classe(ArquivoBaseline, {"id": t, "caminho": t, "sha256": t, "tipo": t, "descricao": t})
    grandeza = L.classe(GrandezaComparada, {"id": t, "descricao": t, "nivel": t, "grandeza": t, "unidade": t,
                                            "fonte": tn, "tolerancia_ref": tn, "local": t, "combinacao": t})
    limitacao = L.classe(Limitacao, {"descricao": t, "afeta_conclusao": L.logico})
    registro = L.nulo_ou(L.classe(Registro, {"por": t, "em": t}))
    return {
        "id_caso": t, "revisao": L.inteiro, "titulo": t, "versao_tqs": t, "build_tqs": t,
        "modulos_tqs": L.lista(t), "papel": t, "norma_tqs": t, "perfil_norma_estructo": t, "modelo": t,
        "modelo_descricao": t, "compatibilizacao": t, "criterios": L.lista(parametro),
        "parametros_calibracao": L.lista(parametro), "arquivos": L.lista(arquivo), "revisao_repositorio": tn,
        "grandezas": L.lista(grandeza), "limitacoes": L.lista(limitacao), "estado": t,
        "executado": registro, "conferido": registro, "aceito": registro, "roteiro": t, "observacoes": t,
    }


def de_dicionario(dados: Any) -> ManifestoCaso:
    """Manifesto a partir do dicionário JSON. Erros de formato, tipo e conteúdo saem juntos."""
    L = _Leitor()
    topo = L.objeto(dados, "", {"formato": L.texto, "versao_formato": L.inteiro, "caso": lambda v, c: v})
    if topo is None:
        raise ManifestoInvalido(L.erros)
    if topo["formato"] != FORMATO:
        raise ManifestoInvalido([ErroCampo("formato", f"esperado {FORMATO!r}, lido {topo['formato']!r}")])
    if topo["versao_formato"] != VERSAO_FORMATO:
        raise ManifestoInvalido([ErroCampo("versao_formato", f"versão {topo['versao_formato']} não suportada "
                                                             f"(este Estructo lê a {VERSAO_FORMATO})")])
    caso = L.objeto(topo["caso"], "caso", _campos_caso(L))
    if caso is None or L.erros:
        raise ManifestoInvalido(L.erros)
    m = ManifestoCaso(**caso)
    validar_ou_falhar(m)
    return m


def para_dicionario(m: ManifestoCaso) -> dict[str, Any]:
    caso = asdict(m)
    return {"formato": FORMATO, "versao_formato": VERSAO_FORMATO, "caso": _listas(caso)}


def _listas(v: Any) -> Any:
    if isinstance(v, dict):
        return {k: _listas(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [_listas(x) for x in v]
    return v


def _sem_duplicadas(pares: list[tuple[str, Any]]) -> dict[str, Any]:
    d: dict[str, Any] = {}
    for k, v in pares:
        if k in d:
            raise ManifestoInvalido([ErroCampo(k, "chave repetida no JSON")])
        d[k] = v
    return d


def _constante_proibida(nome: str) -> Any:
    raise ManifestoInvalido([ErroCampo("$", f"{nome} não é JSON válido")])


def de_json(texto: str) -> ManifestoCaso:
    try:
        dados = json.loads(texto, object_pairs_hook=_sem_duplicadas, parse_constant=_constante_proibida)
    except json.JSONDecodeError as exc:
        raise ManifestoInvalido([ErroCampo("$", f"JSON inválido na linha {exc.lineno}, coluna {exc.colno}: "
                                                f"{exc.msg}")]) from None
    return de_dicionario(dados)


def para_json(m: ManifestoCaso) -> str:
    """JSON canônico (UTF-8, indentação 2, ordem fixa dos campos, LF, linha final). Valida antes."""
    validar_ou_falhar(m)
    return json.dumps(para_dicionario(m), ensure_ascii=False, indent=2, allow_nan=False) + "\n"


def ler(caminho: str | os.PathLike) -> ManifestoCaso:
    """Lê um manifesto. UTF-8, com ou sem BOM (o PowerShell 5.1 grava BOM)."""
    dados = Path(caminho).read_bytes()
    try:
        texto = dados.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise ManifestoInvalido([ErroCampo("$", f"arquivo não está em UTF-8 (byte {exc.start})")]) from None
    return de_json(texto)


def gravar(m: ManifestoCaso, caminho: str | os.PathLike) -> None:
    """Grava de forma atômica (arquivo temporário na mesma pasta e troca). Não grava manifesto inválido."""
    conteudo = para_json(m).encode("utf-8")
    destino = Path(caminho)
    fd, tmp = tempfile.mkstemp(prefix=".manifesto-", suffix=".tmp", dir=destino.parent)
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(conteudo)
        os.replace(tmp, destino)
    except BaseException:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise


# --------------------------------------------------------------------------------------------
# Conferência dos arquivos num clone local do estructo-baselines
# --------------------------------------------------------------------------------------------

def sha256_arquivo(caminho: str | os.PathLike) -> str:
    """SHA-256 dos bytes (mesmo valor de `Get-FileHash -Algorithm SHA256`, em minúsculas)."""
    h = hashlib.sha256()
    with open(caminho, "rb") as f:
        for bloco in iter(lambda: f.read(1 << 20), b""):
            h.update(bloco)
    return h.hexdigest()


def verificar_arquivos(m: ManifestoCaso, raiz_baselines: str | os.PathLike) -> list[ErroCampo]:
    """Confere existência e SHA-256 de cada arquivo do manifesto num clone local do repositório
    privado. Não lê nem guarda o conteúdo além do hash."""
    raiz = Path(raiz_baselines).resolve()
    erros: list[ErroCampo] = []
    for k, a in enumerate(m.arquivos):
        c = f"caso.arquivos[{k}]"
        if validar_caminho_relativo(a.caminho):
            erros.append(ErroCampo(f"{c}.caminho", "caminho inválido"))
            continue
        alvo = (raiz / a.caminho).resolve()
        if raiz not in alvo.parents:
            erros.append(ErroCampo(f"{c}.caminho", "fora da raiz do estructo-baselines"))
        elif not alvo.is_file():
            erros.append(ErroCampo(f"{c}.caminho", f"arquivo não encontrado: {a.caminho}"))
        elif sha256_arquivo(alvo) != a.sha256:
            erros.append(ErroCampo(f"{c}.sha256", f"hash não confere com {a.caminho} (arquivo alterado; baselines "
                                                  "são imutáveis: PLANEJAMENTO 19.2)"))
    return erros


def main(argv: list[str] | None = None) -> int:
    """`python -m estructo.validacao.manifesto <manifesto.json> [--baselines <pasta>]`.

    Valida o manifesto e, com `--baselines`, confere os hashes no clone local do repositório
    privado. Saída 0 se tudo confere, 1 se há erro.
    """
    args = list(sys.argv[1:] if argv is None else argv)
    raiz = None
    if "--baselines" in args:
        i = args.index("--baselines")
        if i + 1 >= len(args):
            print("uso: python -m estructo.validacao.manifesto <manifesto.json> [--baselines <pasta>]")
            return 2
        raiz = args[i + 1]
        del args[i:i + 2]
    if len(args) != 1:
        print("uso: python -m estructo.validacao.manifesto <manifesto.json> [--baselines <pasta>]")
        return 2
    try:
        m = ler(args[0])
    except ManifestoInvalido as exc:
        print(exc)
        return 1
    erros = verificar_arquivos(m, raiz) if raiz else []
    for erro in erros:
        print(f"- {erro}")
    if erros:
        return 1
    situacao = "paridade declarada" if paridade_declarada(m) else "sem paridade declarada"
    print(f"{m.id_caso} r{m.revisao:02d}: manifesto válido, estado {m.estado!r}, {situacao}"
          + ("; arquivos conferem" if raiz else ""))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
