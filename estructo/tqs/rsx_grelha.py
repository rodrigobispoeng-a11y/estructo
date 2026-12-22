"""Leitura dos resultados da grelha do TQS no binário ``FOR<nnnn>M.RSX``, ligados à topologia do ``FOR<nnnn>M.GRE``.

Dispensa ligar a listagem de esforços nas barras no CRITGRE (linhas 23 e 24) nas rodadas da ponte TQS × Estructo.
Só leitura (CLAUDE.md, decisão do Eng. Rodrigo em 22/11/2026: binário só onde o texto não cobre, conferido contra o
texto). Formato registrado em ``docs/inventario/TQS-GRELHA-RSX.md``; os testes usam arquivos sintéticos.

Conferências do formato (TQS V26, 29/11/2026):
- barras: Exemplo 3D, Tipo (FOR0004M), 3072 barras × 6 valores × 9 casos contra «ESFORCOS NAS BARRAS (tf m)» da
  listagem, diferença máxima 0,005 (meia unidade da 2.ª casa impressa);
- apoios: EST-TESTE-VALIDACAO, Tipo (FOR0006M, 47 apoios) e Piso 1 (FOR0003M, 32 apoios), 9 casos contra «REACOES DOS
  APOIOS (tf m)» da listagem, diferença máxima 0,005, na ordem das RESTRICOES do .GRE;
- nós: rotação X e rotação Y (rad) e translação Z (m; a listagem imprime em cm), conferidos pela ponte no Exemplo 3D
  (FOR0004M, 9 casos, os ~1000 nós que a listagem imprime) contra «DESLOCAMENTOS», até 0,00005.

Unidades: as do cabeçalho do .GRE (``GRELHA TF M``): tf, tf·m, m; valores característicos por caso, sem γf. A
conversão para kN passa pelo fator explícito do caso (D-17, 9,80665), nunca escondido.
"""
from __future__ import annotations

import re
import struct
from dataclasses import dataclass, field
from pathlib import Path

from estructo.tqs import texto_de_bytes, validar_fator

_TAM_CABECALHO = 60
_TAM_NO, _TAM_BARRA, _TAM_APOIO = 24, 48, 24
# VI.11d2c (D-2404, TQS V26.8.42, EST-OP-TRANS-5 em modelo VI): a grelha com 6 graus de liberdade por nó grava registros
# de 6/12/6 doubles: nó (dx, dy, dz, rx, ry, rz), barra (Fx, Fy, Fz, Mx, My, Mz) da ponta i e depois da f, apoio
# (Fx, Fy, Fz, Mx, My, Mz); o índice 5 do cabeçalho é 0 (1 no formato de 3 graus). O formato de 3 graus é o subconjunto
# {Mx, My, Fz} (nó: rot X, rot Y, desl Z), nas posições abaixo. Ordem deduzida no arquivo inteiro (5709 barras):
# Fx_i = −Fx_f, Mx_i = −Mx_f; My_i + My_f + Fz_i·L = 0 e Mz_i + Mz_f − Fy_i·L = 0 nas barras sem carga (resíduo
# ≤ 3,4e−6); apoio 1 = as 6 primeiras posições da barra que nasce nele, como no formato de 3 graus (força de
# extremidade, mesmo sinal); a soma vertical dos apoios de PP + Perm. + Acid. dá a do caso 1 (186,2 × 186,6 tf).
_TAM_6GL = (48, 96, 48)
_POS_NO_6GL, _POS_BARRA_6GL, _POS_APOIO_6GL = (3, 4, 2), (3, 4, 2, 9, 10, 8), (3, 4, 2)


class ErroRSX(ValueError):
    """Arquivo que não é um RSX de grelha legível por este leitor, ou .GRE que não bate com ele."""


@dataclass(frozen=True)
class EsforcoBarra:
    """As 6 colunas de «ESFORCOS NAS BARRAS (tf m)»: nó inicial (i) e final (f) como no .GRE.

    Mx é a torção, My a flexão e Fz o cortante (tf e tf·m). Momento fletor ao longo da barra: M(noi) = My_i e
    M(nof) = −My_f, positivo tracionando embaixo (convenção deduzida pela ponte na continuidade dos nós, 29/11/2026).
    """

    mx_i: float
    my_i: float
    fz_i: float
    mx_f: float
    my_f: float
    fz_f: float

    @property
    def momento_inicio(self) -> float:
        return self.my_i

    @property
    def momento_fim(self) -> float:
        return -self.my_f

    def em_kn(self, fator_tf_kn: float) -> "EsforcoBarra":
        k = validar_fator(fator_tf_kn)
        return EsforcoBarra(*(k * v for v in (self.mx_i, self.my_i, self.fz_i, self.mx_f, self.my_f, self.fz_f)))


@dataclass(frozen=True)
class ReacaoApoio:
    """MX, MY (tf·m) e FZ (tf) de «REACOES DOS APOIOS», no sistema que a listagem imprime."""

    mx: float
    my: float
    fz: float

    def em_kn(self, fator_tf_kn: float) -> "ReacaoApoio":
        k = validar_fator(fator_tf_kn)
        return ReacaoApoio(k * self.mx, k * self.my, k * self.fz)


@dataclass(frozen=True)
class CasoRSX:
    """Um caso gravado no RSX, na ordem da listagem (NC1…NCn e depois CB1…CBm)."""

    nos: tuple[tuple[float, float, float], ...]  # (rot X rad, rot Y rad, desl Z m), nó id i em nos[i - 1]
    barras: tuple[EsforcoBarra, ...]  # barras[i - 1] é a barra id i do .GRE
    apoios: tuple[ReacaoApoio, ...]  # na ordem das RESTRICOES do .GRE


@dataclass(frozen=True)
class ResultadosRSX:
    cabecalho: tuple[int, ...]
    n_nos: int
    n_barras: int
    n_apoios: int
    casos: tuple[CasoRSX, ...]
    graus: int = 3                   # graus de liberdade por nó da grelha gravada (6 em modelo VI, D-2404)


def ler_rsx(origem: str | Path | bytes) -> ResultadosRSX:
    """Lê o FOR<nnnn>M.RSX (só leitura). Aceita o caminho ou o conteúdo em bytes."""
    d = origem if isinstance(origem, bytes) else Path(origem).read_bytes()
    if len(d) < _TAM_CABECALHO:
        raise ErroRSX("arquivo menor que o cabeçalho de 60 bytes")
    h = struct.unpack_from("<15i", d, 0)
    nn, nb, na = h[1], h[2], h[4]
    seis = h[7:10] == _TAM_6GL
    if min(nn, nb, na) < 0 or h[6] != _TAM_CABECALHO or not (seis or h[7:10] == (_TAM_NO, _TAM_BARRA, _TAM_APOIO)):
        raise ErroRSX(f"cabeçalho inesperado: {h}")
    tno, tba, tap = h[7:10]
    tn, tb, ta = nn * tno, nb * tba, na * tap
    if h[11:14] != (tn, tb, ta):
        raise ErroRSX(f"tamanhos dos blocos não batem com as quantidades: {h}")
    bloco = tn + tb + ta
    if bloco == 0:
        raise ErroRSX("grelha sem nós, barras nem apoios")
    corpo = len(d) - _TAM_CABECALHO
    if corpo % bloco:
        raise ErroRSX(f"arquivo truncado: {corpo % bloco} bytes sobrando depois de {corpo // bloco} casos")
    casos = []
    for c in range(corpo // bloco):
        o = _TAM_CABECALHO + c * bloco
        if seis:
            nos = tuple(tuple(v[k] for k in _POS_NO_6GL) for v in struct.iter_unpack("<6d", d[o:o + tn]))
            barras = tuple(EsforcoBarra(*(v[k] for k in _POS_BARRA_6GL))
                           for v in struct.iter_unpack("<12d", d[o + tn:o + tn + tb]))
            apoios = tuple(ReacaoApoio(*(v[k] for k in _POS_APOIO_6GL))
                           for v in struct.iter_unpack("<6d", d[o + tn + tb:o + bloco]))
        else:
            nos = tuple(struct.iter_unpack("<3d", d[o:o + tn]))
            barras = tuple(EsforcoBarra(*v) for v in struct.iter_unpack("<6d", d[o + tn:o + tn + tb]))
            apoios = tuple(ReacaoApoio(*v) for v in struct.iter_unpack("<3d", d[o + tn + tb:o + bloco]))
        casos.append(CasoRSX(nos, barras, apoios))
    return ResultadosRSX(h, nn, nb, na, tuple(casos), 6 if seis else 3)


@dataclass(frozen=True)
class BarraGRE:
    id: int
    no_i: int
    no_f: int
    secao: int


@dataclass
class TopologiaGRE:
    """O que o RSX precisa do .GRE (texto do TQS): nós, barras, apoios e o título de cada caso, na ordem."""

    unidades: tuple[str, str]
    nos: dict[int, tuple[float, float]] = field(default_factory=dict)  # m
    barras: dict[int, BarraGRE] = field(default_factory=dict)
    apoios: list[int] = field(default_factory=list)  # nós das RESTRICOES, na ordem
    casos: list[str] = field(default_factory=list)  # «NC1 título», …, «CB1 título», …


def _int_ou_erro(texto: str, onde: str) -> int:
    try:
        return int(texto)
    except ValueError:
        raise ErroRSX(f".GRE: número inteiro esperado em {onde}: {texto!r}") from None


def ler_gre(conteudo: bytes | str) -> TopologiaGRE:
    """Lê do FOR<nnnn>M.GRE só a topologia e os títulos dos casos (CASO e COMBIN, nessa ordem)."""
    linhas = texto_de_bytes(conteudo).split("\n")
    if linhas and linhas[0].startswith("MAXIMOS"):
        # D-2404 (TQS V26.8.42, grelha de 6 graus em modelo VI): «MAXIMOS» e «ESPAC» no topo; as unidades vêm na linha
        # «GERAIS  <casos>  0  TF  M  *», depois das RESTRICOES
        cab = next((l.split() for l in linhas if l.startswith("GERAIS")), [])
        unidades = (cab[3], cab[4]) if len(cab) >= 5 else ("", "")
    elif linhas and linhas[0].startswith("GRELHA"):
        cab = linhas[0].split()
        unidades = (cab[1], cab[2]) if len(cab) >= 3 else ("", "")
    else:
        raise ErroRSX(".GRE sem a linha GRELHA (ou MAXIMOS) no início")
    topo = TopologiaGRE(unidades)
    if topo.unidades != ("TF", "M"):
        raise ErroRSX(f".GRE em unidades não conferidas: {topo.unidades}")
    i, casos_nc, casos_cb = 0, [], []
    while i < len(linhas):
        partes = linhas[i].split()
        chave = partes[0] if partes else ""
        if chave in ("NOS", "BARRAS", "RESTRICOES") and len(partes) >= 2 and not linhas[i].startswith(" "):
            n = _int_ou_erro(partes[1], chave)
            bloco = [l.split() for l in linhas[i + 1:i + 1 + n]]
            if len(bloco) < n:
                raise ErroRSX(f".GRE: {chave} com menos linhas que {n}")
            for a in bloco:
                if chave == "NOS":
                    topo.nos[_int_ou_erro(a[0], chave)] = (float(a[1]), float(a[2]))
                elif chave == "BARRAS":
                    # D-2406: no .GRE de 6 graus (TQS V26, «id noi nof material seção ? 000000 …», FOR0006MSE.GRE da
                    # Cobertura do EST-OP-TRANS-5: RIGID 5728 «5728 1503 3280 2 14 1 000000») a seção é a 5.ª coluna
                    seis = len(a) > 6 and len(a[6]) == 6 and set(a[6]) <= set("01")
                    b = BarraGRE(*(_int_ou_erro(a[k], chave) for k in (0, 1, 2, 4 if seis else 5)))
                    topo.barras[b.id] = b
                else:            # «  965EEEEEE» no .GRE de 6 graus: o nó colado às restrições
                    topo.apoios.append(_int_ou_erro(re.match(r"\d*", a[0]).group(), chave))
            i += 1 + n
            continue
        if chave in ("CASO", "COMBIN") and not linhas[i].startswith(" ") and i + 1 < len(linhas):
            titulo = linhas[i + 1].split(None, 1)
            titulo = titulo[1].strip() if len(titulo) > 1 else ""
            (casos_nc if chave == "CASO" else casos_cb).append(titulo)
        i += 1
    topo.casos = [f"NC{k} {t}".strip() for k, t in enumerate(casos_nc, 1)]
    topo.casos += [f"CB{k} {t}".strip() for k, t in enumerate(casos_cb, 1)]
    return topo


@dataclass(frozen=True)
class GrelhaTQS:
    """RSX ligado ao .GRE: esforços por barra id e reações por nó, por caso nomeado."""

    topologia: TopologiaGRE
    resultados: ResultadosRSX

    def nomes_dos_casos(self) -> list[str]:
        return list(self.topologia.casos)

    def _caso(self, caso: int | str) -> CasoRSX:
        if isinstance(caso, str):
            nomes = [n.split()[0] for n in self.topologia.casos]
            if caso not in nomes:
                raise KeyError(f"caso {caso!r} não está no .GRE ({', '.join(nomes)})")
            caso = nomes.index(caso)
        return self.resultados.casos[caso]

    def esforcos_da_barra(self, barra_id: int, caso: int | str) -> EsforcoBarra:
        if barra_id not in self.topologia.barras:
            raise KeyError(f"barra {barra_id} não está no .GRE")
        return self._caso(caso).barras[barra_id - 1]

    def reacao_do_no(self, no: int, caso: int | str) -> ReacaoApoio:
        if no not in self.topologia.apoios:
            raise KeyError(f"nó {no} não é apoio no .GRE")
        return self._caso(caso).apoios[self.topologia.apoios.index(no)]


def ligar(rsx: ResultadosRSX, gre: TopologiaGRE) -> GrelhaTQS:
    """Confere que o RSX e o .GRE são da mesma rodada (quantidades e numeração) e devolve os dois ligados."""
    if len(gre.nos) != rsx.n_nos or len(gre.barras) != rsx.n_barras or len(gre.apoios) != rsx.n_apoios:
        raise ErroRSX(f"RSX ({rsx.n_nos} nós, {rsx.n_barras} barras, {rsx.n_apoios} apoios) não é da rodada do .GRE "
                      f"({len(gre.nos)}, {len(gre.barras)}, {len(gre.apoios)})")
    if set(gre.barras) != set(range(1, rsx.n_barras + 1)):
        raise ErroRSX(".GRE com lacunas na numeração das barras: a barra i do RSX deixa de ser o id i")
    if gre.casos and len(gre.casos) != len(rsx.casos):
        raise ErroRSX(f"RSX com {len(rsx.casos)} casos e .GRE com {len(gre.casos)} (CASO + COMBIN)")
    return GrelhaTQS(gre, rsx)


def ler_grelha_tqs(rsx: str | Path, gre: str | Path | None = None) -> GrelhaTQS:
    """Lê o FOR<nnnn>M.RSX e o .GRE de mesmo nome na mesma pasta (ou o informado)."""
    rsx = Path(rsx)
    gre = Path(gre) if gre is not None else rsx.with_suffix(".GRE")
    return ligar(ler_rsx(rsx), ler_gre(gre.read_bytes()))
