"""Resultados dos lances de pilar guardados entre processamentos (G3 do 2º diagnóstico de desempenho, 12/12/2026).

O dimensionamento de um lance (`calculadora.dimensionar_lance`) é uma função pura das entradas: os dados do pilar
(`DadosPilar`: forma, dimensões, fck, cobrimento, método, opções dos critérios), o lance (`LancePilar`: comprimento,
ℓe, seção com o concreto) e os esforços de ELU. Num 2º processamento, os lances que a edição não tocou dão a mesma
conta; aqui o resultado fica guardado em disco, fora do projeto (o arquivo `.estr` não cresce), e volta igual.

Regras para nunca devolver um resultado de outra conta (nenhum acerto falso):
- a chave é o SHA-256 do pickle das entradas inteiras (valores e tipos exatos) mais a impressão do código: o conteúdo de
  todos os módulos do pacote `estructo`, o arquivo do núcleo compilado e as versões do Python, do numpy e do SciPy.
  Qualquer mudança de entrada, critério, material ou programa muda a chave;
- na dúvida, recalcula: entrada que não se deixa imprimir (uma função de restrição, como a da uniformização), código
  sem os fontes (impressão desconhecida), arquivo ilegível ou de outro formato, resultado que não volta igual do
  pickle (o `repr` de ida e de volta é comparado antes de gravar);
- gravação atômica (arquivo temporário + troca de nome), segura com vários processos de trabalho.

Pasta: `ESTRUCTO_MEMORIA_LANCES` no ambiente (vazio desliga); sem ela, %LOCALAPPDATA%\\EstructoCalc\\Estructo\\
memoria-lances no Windows e ~/.cache/estructo/memoria-lances nos demais. A pasta é aparada para os mais recentes
(`LIMITE_BYTES`).
"""
from __future__ import annotations

import hashlib
import os
import pickle
import sys
import zlib
from pathlib import Path

FORMATO = b"estructo-lance-2\n"          # + zlib do pickle (o resultado de um lance cai ~8×)
LIMITE_BYTES = 1_000_000_000          # 1 GB; acima disso os mais antigos saem
_IMPRESSAO: object = ...
_APARADA: set = set()


def pasta() -> Path | None:
    """Pasta da memória, ou None quando desligada."""
    v = os.environ.get("ESTRUCTO_MEMORIA_LANCES")
    if v is not None:
        return Path(v) if v.strip() else None
    if sys.platform == "win32" and os.environ.get("LOCALAPPDATA"):
        return Path(os.environ["LOCALAPPDATA"]) / "EstructoCalc" / "Estructo" / "memoria-lances"
    return Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache") / "estructo" / "memoria-lances"


def impressao_do_codigo() -> bytes | None:
    """SHA-256 dos fontes do pacote `estructo` (caminho relativo e conteúdo, em ordem), do núcleo compilado e das
    versões do Python, numpy e SciPy; None sem os fontes (então nada é guardado nem lido)."""
    global _IMPRESSAO
    if _IMPRESSAO is ...:
        _IMPRESSAO = None
        try:
            import numpy
            import scipy

            import estructo
            raiz = Path(estructo.__file__).resolve().parent
            arquivos = sorted(raiz.rglob("*.py"))
            if not arquivos:
                return None
            h = hashlib.sha256(FORMATO)
            for a in arquivos:
                h.update(a.relative_to(raiz).as_posix().encode() + b"\0")
                h.update(a.read_bytes() + b"\0")
            from estructo.geometria import nucleo
            m = nucleo.modulo()
            if m is not None:
                h.update(Path(m.__file__).read_bytes())
            h.update(repr((sys.version, sys.platform, numpy.__version__, scipy.__version__,
                           nucleo.DISPONIVEL)).encode())
            _IMPRESSAO = h.digest()
        except Exception:            # noqa: BLE001 — sem fontes ou sem leitura: não guarda
            _IMPRESSAO = None
    return _IMPRESSAO


def chave(nome: str, *entradas) -> str | None:
    """Chave da conta `nome` com estas entradas, ou None (não guardar)."""
    if pasta() is None:
        return None
    imp = impressao_do_codigo()
    if imp is None:
        return None
    try:
        corpo = pickle.dumps((nome, entradas), protocol=5)
    except Exception:                # noqa: BLE001 — entrada sem pickle (uma função): recalcula
        return None
    return hashlib.sha256(imp + corpo).hexdigest()


def _arquivo(k: str, raiz: Path | None = None) -> Path:
    return (pasta() if raiz is None else raiz) / k[:2] / (k + ".pk")


def ler(k: str | None):
    """(True, resultado) guardado, ou (False, None)."""
    return ler_em(None, k)


def ler_em(raiz: Path | None, k: str | None):
    """`ler` numa outra pasta (`raiz`; None = a dos lances). GD.9: a das grelhas do global."""
    if k is None:
        return False, None
    try:
        dados = _arquivo(k, raiz).read_bytes()
        if not dados.startswith(FORMATO):
            return False, None
        guardado_k, valor = pickle.loads(zlib.decompress(dados[len(FORMATO):]))
        if guardado_k != k:
            return False, None
        return True, valor
    except Exception:                # noqa: BLE001 — ausente, truncado ou ilegível: recalcula
        return False, None


def _igual_na_volta(valor, volta) -> bool:
    if isinstance(valor, BaseException):
        return (type(valor) is type(volta) and valor.args == volta.args
                and repr(getattr(valor, "__dict__", None)) == repr(getattr(volta, "__dict__", None)))
    return repr(valor) == repr(volta)


def gravar(k: str | None, valor) -> bool:
    """Guarda `valor` (resultado ou a exceção do lance) se ele voltar igual do pickle. False quando não guardou."""
    return gravar_em(None, k, valor)


def gravar_em(raiz: Path | None, k: str | None, valor, conferir: bool = True, limite: int = LIMITE_BYTES) -> bool:
    """`gravar` numa outra pasta (`raiz`; None = a dos lances), aparada até `limite`. `conferir=False` (GD.9: as
    grelhas do global, dezenas de MB) não compara o `repr` de ida e volta; o pickle de dataclasses e arrays do numpy
    volta igual."""
    if k is None:
        return False
    try:
        corpo = pickle.dumps((k, valor), protocol=5)
        if conferir and not _igual_na_volta(valor, pickle.loads(corpo)[1]):
            return False
        arq = _arquivo(k, raiz)
        arq.parent.mkdir(parents=True, exist_ok=True)
        tmp = arq.with_name(f"{arq.name}.{os.getpid()}.tmp")
        tmp.write_bytes(FORMATO + zlib.compress(corpo, 1))
        os.replace(tmp, arq)
        _aparar(arq.parent.parent, limite)
        return True
    except Exception:                # noqa: BLE001 — sem disco ou sem permissão: segue sem guardar
        return False


def _aparar(raiz: Path, limite: int = LIMITE_BYTES) -> None:
    """Uma vez por processo e pasta: mantém só os arquivos mais recentes até `limite`."""
    if raiz in _APARADA:
        return
    _APARADA.add(raiz)
    try:
        arqs = [(a.stat().st_mtime, a.stat().st_size, a) for a in raiz.glob("*/*.pk")]
    except OSError:
        return
    total = sum(t for _m, t, _a in arqs)
    for _m, t, a in sorted(arqs, key=lambda x: x[0]):
        if total <= limite:
            break
        try:
            a.unlink()
            total -= t
        except OSError:
            pass


def guardado(nome: str, funcao, *entradas):
    """`funcao(*entradas)` pela memória: o resultado guardado (ou a ValueError guardada, levantada de novo) quando a
    chave já existe; senão calcula, guarda e devolve. Só ValueError é guardada como resultado (as recusas do lance)."""
    k = chave(nome, *entradas)
    achou, valor = ler(k)
    if achou:
        if isinstance(valor, ValueError):
            raise valor
        return valor
    try:
        valor = funcao(*entradas)
    except ValueError as exc:
        gravar(k, exc)
        raise
    gravar(k, valor)
    return valor
