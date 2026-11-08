"""Manifesto de caso de validação contra o TQS (item E.5; PLANEJAMENTO 19.1, 19.1A e 19.2). Sem Qt.

Cada caso CT ou CT-C rodado no TQS tem um manifesto em JSON. Ele diz o que foi rodado (versão do
TQS, modelo IV/VI, perfil normativo, critérios fora do padrão), de onde vieram os números (arquivos de
saída, com hash), em que unidades eles estão e em que estado está a conferência. O manifesto e os
arquivos do TQS ficam no repositório privado `estructo-baselines`; aqui fica só o esquema, que é
testado com manifestos fictícios. O protocolo está em `docs/validacao/PROTOCOLO-TQS.md`.

Regras que o esquema impõe:
- baseline imutável: cada fonte tem SHA-256, e o hash do manifesto muda se qualquer campo mudar;
- versão do TQS define a família da baseline (19.2: versão nova do TQS cria família nova);
- dimensionamento, detalhamento, estabilidade e documentação (VAL-04 a VAL-07) só no perfil
  NBR 6118:2014, porque é nele que se prova a paridade (19.1A);
- conferência e aceite são de uma pessoa, com data; o aceite exige a referência das tolerâncias
  aprovadas (19.2) e não pode haver limitação pendente sem justificativa;
- unidades de origem declaradas por grandeza de `estructo.unidades` (ADR-0001); quem usa tf ou kgf
  registra o fator tf→kN do TQS no caso (DUVIDAS D-17).
"""
from __future__ import annotations

import hashlib
import json
import re
from dataclasses import asdict, dataclass, field
from datetime import date
from pathlib import Path, PurePosixPath

from estructo.modelo import PERFIS_NORMA
from estructo.unidades import GRANDEZAS

FORMATO = 1
REPOSITORIO = "estructo-baselines"

NIVEIS = ("VAL-00", "VAL-01", "VAL-02", "VAL-03", "VAL-04", "VAL-05", "VAL-06", "VAL-07")
NIVEIS_SO_PERFIL_2014 = ("VAL-04", "VAL-05", "VAL-06", "VAL-07")
VERSOES_TQS = ("V22", "V23", "V25")
LICENCAS_TQS = ("plena", "estudante")
MODELOS_TQS = ("IV", "VI")
ESTADOS = ("rascunho", "executado", "conferido", "aceito")
TIPOS_FONTE = ("listagem", "relatorio", "dxf", "exportacao", "transcricao", "captura")
FATORES_TF_KN = (9.80665, 10.0)  # D-17: g padrão (ADR-0001) ou 10, como nos apps da família

PERFIL_2014 = PERFIS_NORMA[1]
_CASO = re.compile(r"^CT-(C\d+|\d{2}[a-z]?)$")
_SHA = re.compile(r"^[0-9a-f]{64}$")
_CAMINHO_PROIBIDO = re.compile(r"(^|/)(LAYERST\.DAT)$", re.IGNORECASE)


class ManifestoInvalido(ValueError):
    def __init__(self, problemas: list[str]):
        super().__init__("; ".join(problemas))
        self.problemas = problemas


@dataclass(frozen=True)
class Fonte:
    """Um arquivo de saída do TQS (ou transcrição conferida) de onde saem os números do caso."""
    arquivo: str            # caminho relativo dentro do repositório privado, com '/'
    tipo: str               # um de TIPOS_FONTE
    sha256: str
    descricao: str = ""


@dataclass(frozen=True)
class Assinatura:
    por: str
    data: str               # AAAA-MM-DD


@dataclass(frozen=True)
class Manifesto:
    caso: str
    titulo: str
    niveis: tuple[str, ...]
    versao_tqs: str
    revisao_tqs: str
    licenca_tqs: str
    modelo: str
    perfil_normativo: str
    estado: str = "rascunho"
    modulos: tuple[str, ...] = ()
    criterios: dict[str, str] = field(default_factory=dict)       # só os fora do padrão do perfil
    unidades_origem: dict[str, str] = field(default_factory=dict)  # grandeza → unidade da fonte
    fator_tf_kn: float | None = None
    fontes: tuple[Fonte, ...] = ()
    entrada_estructo: Fonte | None = None
    extrator: str = ""                                            # módulo de estructo/tqs (E.9)
    tolerancias: str = ""                                         # referência das tolerâncias aprovadas (E.7)
    limitacoes: tuple[str, ...] = ()
    conferencia: Assinatura | None = None
    aceite: Assinatura | None = None
    repositorio: str = REPOSITORIO
    formato: int = FORMATO

    @property
    def familia(self) -> str:
        """Família da baseline: uma por versão do TQS (19.2)."""
        return f"TQS {self.versao_tqs}"


def _data_valida(texto: str) -> bool:
    try:
        date.fromisoformat(texto)
    except (TypeError, ValueError):
        return False
    return bool(re.fullmatch(r"\d{4}-\d{2}-\d{2}", texto))


def _caminho_valido(caminho: str) -> bool:
    if not caminho or "\\" in caminho or ":" in caminho:
        return False
    partes = caminho.split("/")
    return all(parte not in ("", ".", "..") for parte in partes)


def _problemas_fonte(f: Fonte, rotulo: str) -> list[str]:
    erros = []
    if not _caminho_valido(f.arquivo):
        erros.append(f"{rotulo}: caminho deve ser relativo ao repositório privado, com '/', sem '..' ({f.arquivo!r})")
    elif _CAMINHO_PROIBIDO.search(f.arquivo):
        erros.append(f"{rotulo}: o LAYERST.DAT do escritório não entra em baseline")
    if f.tipo not in TIPOS_FONTE:
        erros.append(f"{rotulo}: tipo {f.tipo!r} desconhecido")
    if not _SHA.match(f.sha256 or ""):
        erros.append(f"{rotulo}: SHA-256 deve ter 64 dígitos hexadecimais minúsculos")
    return erros


def problemas(m: Manifesto) -> list[str]:
    """Lista de problemas do manifesto; vazia quando ele é válido para o estado declarado."""
    erros: list[str] = []
    if m.formato != FORMATO:
        erros.append(f"formato {m.formato} não suportado (esperado {FORMATO})")
    if m.repositorio != REPOSITORIO:
        erros.append(f"baselines ficam no repositório privado {REPOSITORIO}")
    if not _CASO.match(m.caso or ""):
        erros.append(f"caso {m.caso!r} fora do padrão CT-nn, CT-nnx ou CT-Cn")
    if not (m.titulo or "").strip():
        erros.append("título vazio")
    if not m.niveis:
        erros.append("informe ao menos um nível de comparação (VAL-00 a VAL-07)")
    for n in m.niveis:
        if n not in NIVEIS:
            erros.append(f"nível {n!r} desconhecido")
    if len(set(m.niveis)) != len(m.niveis):
        erros.append("nível repetido")
    if m.versao_tqs not in VERSOES_TQS:
        erros.append(f"versão do TQS {m.versao_tqs!r} desconhecida")
    if not (m.revisao_tqs or "").strip():
        erros.append("revisão/build do TQS vazia")
    if m.licenca_tqs not in LICENCAS_TQS:
        erros.append(f"licença do TQS {m.licenca_tqs!r} desconhecida")
    if m.modelo not in MODELOS_TQS:
        erros.append(f"modelo {m.modelo!r} desconhecido (IV ou VI)")
    if m.perfil_normativo not in PERFIS_NORMA:
        erros.append(f"perfil normativo {m.perfil_normativo!r} desconhecido")
    elif m.perfil_normativo != PERFIL_2014 and any(n in NIVEIS_SO_PERFIL_2014 for n in m.niveis):
        erros.append("VAL-04 a VAL-07 só se comparam no perfil NBR 6118:2014 (PLANEJAMENTO 19.1A)")
    if m.estado not in ESTADOS:
        erros.append(f"estado {m.estado!r} desconhecido")
        return erros

    for chave, valor in m.criterios.items():
        if not str(chave).strip() or not isinstance(valor, str):
            erros.append(f"critério {chave!r}: chave e valor em texto, como no TQS")
    for g, u in m.unidades_origem.items():
        if g not in GRANDEZAS:
            erros.append(f"unidade de origem: grandeza {g!r} desconhecida")
        elif u not in GRANDEZAS[g].fatores:
            erros.append(f"unidade de origem: {u!r} não serve para {g}")
    if m.fator_tf_kn is not None and m.fator_tf_kn not in FATORES_TF_KN:
        erros.append(f"fator tf→kN {m.fator_tf_kn} não previsto (D-17: {FATORES_TF_KN})")

    for i, f in enumerate(m.fontes, 1):
        erros += _problemas_fonte(f, f"fonte {i}")
    arquivos = [f.arquivo for f in m.fontes]
    if len(set(arquivos)) != len(arquivos):
        erros.append("fonte repetida")
    if m.entrada_estructo is not None:
        erros += _problemas_fonte(m.entrada_estructo, "entrada do Estructo")
    for a, rotulo in ((m.conferencia, "conferência"), (m.aceite, "aceite")):
        if a is not None and (not a.por.strip() or not _data_valida(a.data)):
            erros.append(f"{rotulo}: informe quem e a data AAAA-MM-DD")

    ordem = ESTADOS.index(m.estado)
    if ordem >= 1:  # executado
        if not m.fontes:
            erros.append("caso executado precisa de ao menos uma fonte com hash")
        if not m.unidades_origem:
            erros.append("caso executado precisa declarar as unidades de origem")
    if ordem >= 2:  # conferido
        if m.conferencia is None:
            erros.append("caso conferido precisa de quem conferiu e quando")
        if not m.extrator and any(f.tipo in ("listagem", "exportacao") for f in m.fontes):
            erros.append("fonte em listagem ou exportação precisa do extrator usado (E.9)")
        usa_tf = any(u.startswith(("tf", "kgf")) for u in m.unidades_origem.values())
        if usa_tf and m.fator_tf_kn is None:
            erros.append("fonte em tf ou kgf precisa do fator tf→kN do TQS conferido (D-17)")
    if ordem >= 3:  # aceito
        if m.aceite is None:
            erros.append("caso aceito precisa do aceite do Eng. Rodrigo com data")
        if not m.tolerancias.strip():
            erros.append("caso aceito precisa da referência das tolerâncias aprovadas (19.2)")
        if m.entrada_estructo is None:
            erros.append("caso aceito precisa da entrada do Estructo com hash")
        if m.conferencia and m.aceite and _data_valida(m.conferencia.data) and _data_valida(m.aceite.data) \
                and m.aceite.data < m.conferencia.data:
            erros.append("aceite anterior à conferência")
        if any(not lim.startswith("Justificada:") for lim in m.limitacoes):
            erros.append("limitação sem justificativa aceita impede o aceite (19.1): use 'Justificada: ...'")
    elif m.aceite is not None:
        erros.append("aceite registrado em caso que não está 'aceito'")
    return erros


def validar(m: Manifesto) -> Manifesto:
    erros = problemas(m)
    if erros:
        raise ManifestoInvalido(erros)
    return m


# ---------------------------------------------------------------- JSON

def para_dict(m: Manifesto) -> dict:
    d = asdict(m)
    for chave in ("niveis", "modulos", "limitacoes"):
        d[chave] = list(d[chave])
    d["fontes"] = [dict(f) for f in d["fontes"]]
    return d


def _fonte(d, rotulo: str) -> Fonte:
    if not isinstance(d, dict):
        raise ManifestoInvalido([f"{rotulo}: esperado um objeto"])
    faltam = {"arquivo", "tipo", "sha256"} - set(d)
    if faltam:
        raise ManifestoInvalido([f"{rotulo}: faltam {sorted(faltam)}"])
    extras = set(d) - {"arquivo", "tipo", "sha256", "descricao"}
    if extras:
        raise ManifestoInvalido([f"{rotulo}: campos desconhecidos {sorted(extras)}"])
    return Fonte(**d)


def _assinatura(d, rotulo: str) -> Assinatura | None:
    if d is None:
        return None
    if not isinstance(d, dict) or set(d) != {"por", "data"}:
        raise ManifestoInvalido([f"{rotulo}: esperado {{'por', 'data'}}"])
    return Assinatura(**d)


_OBRIGATORIOS = ("caso", "titulo", "niveis", "versao_tqs", "revisao_tqs", "licenca_tqs", "modelo", "perfil_normativo")
_CAMPOS = set(Manifesto.__dataclass_fields__)


def de_dict(d: dict) -> Manifesto:
    """Monta e valida o manifesto. Campo desconhecido é erro, para não perder dado em silêncio."""
    if not isinstance(d, dict):
        raise ManifestoInvalido(["o manifesto deve ser um objeto JSON"])
    erros = [f"falta o campo {c!r}" for c in _OBRIGATORIOS if c not in d]
    erros += [f"campo desconhecido {c!r}" for c in sorted(set(d) - _CAMPOS)]
    if erros:
        raise ManifestoInvalido(erros)
    dados = dict(d)
    for chave in ("niveis", "modulos", "limitacoes"):
        if chave in dados:
            if not isinstance(dados[chave], list):
                raise ManifestoInvalido([f"{chave}: esperado uma lista"])
            dados[chave] = tuple(dados[chave])
    for chave in ("criterios", "unidades_origem"):
        if chave in dados and not isinstance(dados[chave], dict):
            raise ManifestoInvalido([f"{chave}: esperado um objeto"])
    dados["fontes"] = tuple(_fonte(f, f"fonte {i}") for i, f in enumerate(dados.get("fontes", []), 1))
    if dados.get("entrada_estructo") is not None:
        dados["entrada_estructo"] = _fonte(dados["entrada_estructo"], "entrada do Estructo")
    dados["conferencia"] = _assinatura(dados.get("conferencia"), "conferência")
    dados["aceite"] = _assinatura(dados.get("aceite"), "aceite")
    return validar(Manifesto(**dados))


def texto_canonico(m: Manifesto) -> str:
    return json.dumps(para_dict(m), ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def hash_manifesto(m: Manifesto) -> str:
    """SHA-256 do conteúdo canônico: qualquer mudança no manifesto muda o hash (baseline imutável)."""
    return hashlib.sha256(texto_canonico(m).encode("utf-8")).hexdigest()


def ler(caminho: str | Path) -> Manifesto:
    with open(caminho, encoding="utf-8") as fh:
        return de_dict(json.load(fh))


def gravar(m: Manifesto, caminho: str | Path) -> None:
    validar(m)
    Path(caminho).write_text(json.dumps(para_dict(m), ensure_ascii=False, indent=2, sort_keys=True) + "\n",
                             encoding="utf-8")


def sha256_arquivo(caminho: str | Path) -> str:
    h = hashlib.sha256()
    with open(caminho, "rb") as fh:
        for bloco in iter(lambda: fh.read(1 << 16), b""):
            h.update(bloco)
    return h.hexdigest()


def conferir_fontes(m: Manifesto, raiz: str | Path) -> list[str]:
    """Confere cada fonte (e a entrada do Estructo) contra os arquivos em `raiz`, a pasta do
    repositório privado. Devolve as divergências: arquivo ausente ou hash diferente."""
    raiz = Path(raiz)
    divergencias = []
    fontes = list(m.fontes) + ([m.entrada_estructo] if m.entrada_estructo else [])
    for f in fontes:
        p = raiz.joinpath(*PurePosixPath(f.arquivo).parts)
        if not p.is_file():
            divergencias.append(f"{f.arquivo}: arquivo ausente")
        elif sha256_arquivo(p) != f.sha256:
            divergencias.append(f"{f.arquivo}: hash diferente do registrado (baseline alterada)")
    return divergencias
