"""Leitura das RPUs do Editor de Lajes Protendidas do TQS (EAGLPRO) nos binários do pavimento.

Arquivos do pavimento ``<nnnn>`` (número da planta de fôrmas):
- ``FOR<nnnn>.RPP``: índice do editor. Lista as RPUs pelo número (1, 2, 3…), cada uma com direção, eixo, largura,
  marca de apagada e o PONTEIRO para o registro vivo no ``RPU-<nnnn>.DAT``; antes delas, os polígonos das RTE
  e, depois, as linhas de distribuição desenhadas em planta;
- ``RPU-<nnnn>.DAT``: registros das RPUs (geometria, cabos, força) com o bloco de 43 vetores por ponto do perfil
  (x, excentricidade, diagramas, tensões, P0, P∞, altura, largura, CG). O editor ACRESCENTA registros a cada edição:
  o arquivo guarda cópias antigas e apagadas, e só o ``.RPP`` diz qual é a viva;
- ``RPU2``/``RPU4``/``RPU5<nnnn>.DAT``: 8, 4 e 10 vetores por ponto, só das RPUs vivas; ``RPU3``: 1 valor por RPU
  viva. Significado ainda em hipótese (D-1261); o leitor só os entrega como números.

Só leitura (CLAUDE.md, decisão do Eng. Rodrigo em 22/11/2026: binário só onde o texto não cobre, conferido contra o
texto). Formato registrado em ``docs/inventario/TQS-RPU-DAT.md``; os testes usam arquivos sintéticos.

Conferências do formato (TQS V26, 07/12/2026, OBRA-4: 8 plantas protendidas, 127 RPUs vivas):
- as RPUs vivas apontadas pelo ``.RPP`` são exatamente as que têm listagem ``Perdas-<num>.LST`` nas 8 plantas;
- vetores x e excentricidade do registro vivo iguais ao perfil da listagem de perdas (até 0,05 cm) em 127 de 127;
- vetor P0 igual à última tabela da listagem (0,2 %) em 126 de 127 (a que difere tem a listagem mais antiga que o
  registro);
- tamanhos dos ``RPU2``/``RPU4``/``RPU5`` = 8, 4 e 10 × a soma dos pontos das RPUs vivas, e ``RPU3`` = 1 + nº de vivas,
  nas 8 plantas.

Unidades: as do TQS: cm para coordenadas e dimensões, tf para forças.
"""
from __future__ import annotations

import math
import statistics
import struct
from dataclasses import dataclass, field
from pathlib import Path

MAGICO = 1234567
"""Inteiro que abre cada registro de RPU no ``RPU-<nnnn>.DAT``."""

NUM_VETORES = 43
"""Vetores por ponto do perfil no bloco do registro (armazenados vetor a vetor)."""

# Vetores do bloco do perfil cujo significado foi conferido (os demais ficam em ``vetores``; D-1261).
V_X, V_EXCENTRICIDADE = 0, 1
V_P0, V_PINF = 33, 35
V_ALTURA, V_LARGURA, V_YCG = 36, 37, 40
V_NERVURAS, V_MESA = 38, 39
"""Seção T da RPU no ponto (VI.10d5c, D-1512): soma das larguras das nervuras na faixa (0 = maciça) e espessura da
MESA (não a altura da nervura; nervura = altura − mesa), cm."""
V_MCAB_PINF, V_MCAB_P0 = 13, 34
"""Mcab por metro (tf·m/m) com P∞ e com P0 (D-1512, 127/127 RPUs da OBRA-4): ``mcab_por_metro``."""

# Diagramas por metro da grelha na faixa (VI.10d5c, D-1511): cada par é (mínimo, máximo) de M/b nas barras da grelha
# de lajes que cruzam o corte dentro da largura da RPU (b = largura da SEÇÃO da barra; tf·m/m, positivo traciona
# embaixo). Ato, quase permanente, frequente, rara e o caso «Hiperestático de protensão» da grelha ELU.
V_ATO = (3, 4)
V_QP = (5, 6)
V_FREQUENTE = (7, 8)
V_RARA = (9, 10)
V_HIPERESTATICO = (11, 12)


class ErroRPU(ValueError):
    """Arquivo que não é um RPU-<nnnn>.DAT/FOR<nnnn>.RPP legível por este leitor."""


@dataclass(frozen=True)
class RegistroRPU:
    """Um registro do ``RPU-<nnnn>.DAT`` (vivo ou não), na posição ``posicao`` do arquivo."""

    posicao: int
    numero: int
    laje: int
    direcao: int
    """1 = principal, 2 = secundária (como no .RPP)."""
    cantos: tuple[tuple[float, float], ...]
    """Os 4 cantos do retângulo da faixa (cm), na ordem gravada."""
    comprimento: float
    largura: float
    altura: float
    cordoalhas_por_cabo: int
    num_cabos: int
    forca_total: float
    """Força de protensão total da RPU em tf (soma dos cabos; P∞ por cordoalha × cordoalhas × cabos)."""
    lado_ativo: int
    """−1 ou +1: o mesmo campo que abre a listagem Perdas-<num>.LST: −1 = ativa no fim do perfil (x = L), +1 = no início
    (D-1268, conferido na listagem e nas pranchas de cabos)."""
    vetores: tuple[tuple[float, ...], ...] = field(repr=False)
    """Os 43 vetores do perfil, cada um com um valor por ponto (vazio se o registro não tem perfil)."""

    @property
    def num_pontos(self) -> int:
        return len(self.vetores[0]) if self.vetores else 0

    def vetor(self, indice: int) -> tuple[float, ...]:
        return self.vetores[indice] if self.vetores else ()

    @property
    def x(self) -> tuple[float, ...]:
        return self.vetor(V_X)

    @property
    def excentricidade(self) -> tuple[float, ...]:
        """Cota do cabo medida do CG da seção (cm, negativa abaixo), como o perfil da listagem de perdas."""
        return self.vetor(V_EXCENTRICIDADE)

    @property
    def p0(self) -> tuple[float, ...]:
        """Força após as perdas imediatas, por ponto (tf), como a listagem de perdas: a da RPU inteira (todos os cabos;
        VI.10d5c, conferido pelo Mcab nas RPUs de 2 a 11 cabos)."""
        return self.vetor(V_P0)

    @property
    def p_infinito(self) -> tuple[float, ...]:
        return self.vetor(V_PINF)


@dataclass(frozen=True)
class EntradaRPP:
    """Uma RPU do índice ``FOR<nnnn>.RPP`` (o número é a posição na lista, a partir de 1)."""

    numero: int
    direcao: int
    eixo: tuple[tuple[float, float], ...]
    """Pontos do eixo da RPU em planta (cm): as pontas e os desvios clicados."""
    largura: float
    apagada: bool
    ponteiro: int
    """Posição do registro vivo no ``RPU-<nnnn>.DAT`` (posição do mágico − 4), ou −1."""
    pontos_extra: tuple[tuple[float, float], ...]
    """Pontos gravados depois do ponteiro (posição de textos/setas em planta; hipótese, D-1261)."""
    nas_regioes: tuple[float, ...]
    """Um valor por polígono (RTE) do índice: a fração dos esforços da RTE que a RPU absorve (1,0 = 100 %)."""

    @property
    def posicao_registro(self) -> int | None:
        """Posição do mágico do registro vivo, ou None se a RPU não tem registro ou está apagada."""
        return None if self.apagada or self.ponteiro < 0 else self.ponteiro + 4


@dataclass(frozen=True)
class PoligonoRPP:
    """RTE gravada antes das RPUs no ``.RPP``: contorno (cm), tipo (2 na OBRA-4) e marca (1 = apagada, hipótese
    D-1261)."""

    pontos: tuple[tuple[float, float], ...]
    tipo: int
    marca: int


@dataclass(frozen=True)
class IndiceRPP:
    poligonos: tuple[PoligonoRPP, ...]
    rpus: tuple[EntradaRPP, ...]
    linhas: tuple[tuple[int, tuple[tuple[float, float], tuple[float, float]]], ...]
    """Linhas de distribuição desenhadas em planta: (direção, (ponto inicial, ponto final))."""


class _Leitor:
    def __init__(self, dados: bytes, nome: str):
        self.d, self.o, self.nome = dados, 0, nome

    def ler(self, fmt: str):
        try:
            v = struct.unpack_from("<" + fmt, self.d, self.o)
        except struct.error as exc:
            raise ErroRPU(f"{self.nome}: fim inesperado do arquivo na posição {self.o}") from exc
        self.o += struct.calcsize("<" + fmt)
        return v

    def pontos(self, n: int) -> tuple[tuple[float, float], ...]:
        if not 0 <= n <= 100_000:
            raise ErroRPU(f"{self.nome}: contagem de pontos inválida ({n}) na posição {self.o}")
        v = self.ler(f"{2 * n}d")
        return tuple((v[2 * k], v[2 * k + 1]) for k in range(n))


def ler_rpp(dados: bytes) -> IndiceRPP:
    """Lê o índice ``FOR<nnnn>.RPP`` do editor de lajes protendidas."""
    r = _Leitor(dados, "RPP")
    _, n_rpu, _, n_pol = r.ler("didi")
    if not (0 <= n_rpu <= 100_000 and 0 <= n_pol <= 100_000):
        raise ErroRPU("RPP: cabeçalho inválido")
    poligonos = []
    for _ in range(n_pol):
        n, tipo, marca = r.ler("3i")
        pts = r.pontos(n)
        r.ler("4idii")  # 4 zeros, 1,0 e 2 zeros (sem uso conhecido)
        poligonos.append(PoligonoRPP(pts, tipo, marca))
    rpus = []
    for numero in range(1, n_rpu + 1):
        direcao, n = r.ler("2i")
        eixo = r.pontos(n)
        largura, _ = r.ler("2d")
        _, apagada, ponteiro, m = r.ler("4i")
        extra = r.pontos(m)
        regioes = r.ler(f"{n_pol}d") if n_pol else ()
        r.ler("i")
        rpus.append(EntradaRPP(numero, direcao, eixo, largura, bool(apagada), ponteiro, extra, tuple(regioes)))
    (n_lin,) = r.ler("i")
    if not 0 <= n_lin <= 1_000_000:
        raise ErroRPU("RPP: contagem de linhas inválida")
    segs = []
    for _ in range(n_lin):
        r.ler("i")
        a, b = r.pontos(2)
        segs.append((a, b))
    direcoes = r.ler(f"{n_lin}i") if n_lin else ()
    return IndiceRPP(tuple(poligonos), tuple(rpus), tuple(zip(direcoes, segs)))


def ler_registro(dados: bytes, posicao: int) -> RegistroRPU:
    """Lê o registro de RPU que começa (no mágico) em ``posicao`` do ``RPU-<nnnn>.DAT``."""
    if posicao < 0 or posicao + 248 > len(dados):
        raise ErroRPU(f"RPU-DAT: registro fora do arquivo ({posicao})")
    (magico,) = struct.unpack_from("<i", dados, posicao)
    if magico != MAGICO:
        raise ErroRPU(f"RPU-DAT: posição {posicao} não abre um registro de RPU")
    numero, laje = struct.unpack_from("<2i", dados, posicao + 8)
    (direcao,) = struct.unpack_from("<i", dados, posicao + 28)
    c = struct.unpack_from("<8d", dados, posicao + 32)
    comprimento, largura, altura = struct.unpack_from("<3d", dados, posicao + 96)
    bloco, tamanho, _, npts = struct.unpack_from("<4i", dados, posicao + 144)
    # ``tamanho`` é o espaço reservado: pode sobrar quando a RPU perdeu pontos numa edição (passo = npts mesmo assim).
    (forca,) = struct.unpack_from("<d", dados, posicao + 164)
    (cordoalhas,) = struct.unpack_from("<i", dados, posicao + 180)
    (cabos,) = struct.unpack_from("<i", dados, posicao + 188)
    (lado,) = struct.unpack_from("<i", dados, posicao + 240)
    vetores: tuple[tuple[float, ...], ...] = ()
    if npts > 0:
        if tamanho < NUM_VETORES * 8 * npts or bloco < 0 or bloco + NUM_VETORES * 8 * npts > len(dados):
            raise ErroRPU(f"RPU-DAT: bloco do perfil inválido no registro da RPU {numero} ({posicao})")
        v = struct.unpack_from(f"<{NUM_VETORES * npts}d", dados, bloco)
        vetores = tuple(tuple(v[k * npts:(k + 1) * npts]) for k in range(NUM_VETORES))
    cantos = tuple((c[2 * k], c[2 * k + 1]) for k in range(4))
    return RegistroRPU(posicao, numero, laje, direcao, cantos, comprimento, largura, altura, cordoalhas, cabos,
                       forca, lado, vetores)


def registros(dados: bytes) -> list[RegistroRPU]:
    """Todos os registros do arquivo, na ordem gravada (inclui cópias antigas; use ``rpus_vivas`` para o modelo)."""
    alvo = struct.pack("<i", MAGICO)
    out, k = [], dados.find(alvo)
    while k >= 0:
        if k % 4 == 0:
            out.append(ler_registro(dados, k))
        k = dados.find(alvo, k + 1)
    return out


def rpus_vivas(dados_dat: bytes, indice: IndiceRPP) -> list[RegistroRPU]:
    """Os registros vivos, na ordem dos números do índice; confere o número de cada registro com o do índice."""
    out = []
    for e in indice.rpus:
        pos = e.posicao_registro
        if pos is None:
            continue
        reg = ler_registro(dados_dat, pos)
        if reg.numero != e.numero:
            raise ErroRPU(f"RPP aponta a RPU {e.numero} para um registro da RPU {reg.numero} ({pos})")
        out.append(reg)
    return out


def planta_atual(pasta: str | Path) -> int | None:
    """O número nnnn do ``RPU-<nnnn>.DAT`` que vale na pasta do pavimento, ou None sem nenhum com dados (D-2663).

    Quando a planta muda de número (pavimento novo no edifício), o TQS deixa na pasta o ``RPU-<nnnn>.DAT`` do número antigo,
    vazio ou com as RPUs de antes, e às vezes o ``.RPP`` dele: na OBRA-7, 5 das 8 plantas protendidas têm dois. O atual é
    o do número da grelha da pasta (``FOR<nnnn>.GRE``/``FOR<nnnn>M.GRE``, regravada com o número novo); sem grelha, o que tem o
    índice ``.RPP``; no empate, o maior número."""
    nomes = {f.name.upper() for f in Path(pasta).iterdir() if f.is_file()}
    candidatos = [int(f.stem[4:]) for f in Path(pasta).glob("RPU-[0-9][0-9][0-9][0-9].DAT") if f.stat().st_size]
    return max(candidatos, default=None, key=lambda n: (
        f"FOR{n:04d}.GRE" in nomes or f"FOR{n:04d}M.GRE" in nomes, f"FOR{n:04d}.RPP" in nomes, n))


def ler_pavimento(pasta: str | Path, planta: int | None = None) -> tuple[IndiceRPP, list[RegistroRPU]]:
    """Lê o índice e as RPUs vivas da pasta do pavimento (``planta`` = número nnnn; descoberto se for único)."""
    pasta = Path(pasta)
    if planta is None:
        planta = planta_atual(pasta)
        if planta is None:
            raise ErroRPU(f"{pasta}: nenhum RPU-<nnnn>.DAT com dados")
    dat = (pasta / f"RPU-{planta:04d}.DAT").read_bytes()
    rpp = (pasta / f"FOR{planta:04d}.RPP").read_bytes()
    indice = ler_rpp(rpp)
    return indice, rpus_vivas(dat, indice)


def ler_auxiliar(dados: bytes) -> tuple[float, tuple[float, ...]]:
    """``RPU2``–``RPU5<nnnn>.DAT``: (primeiro valor, demais valores), todos double (D-1261)."""
    if len(dados) % 8 or not dados:
        raise ErroRPU("RPU auxiliar: tamanho não é múltiplo de 8")
    v = struct.unpack(f"<{len(dados) // 8}d", dados)
    return v[0], v[1:]


def secao_t(altura: float, largura: float, nervuras: float, mesa: float) -> tuple[float, float, float]:
    """(A cm², y do CG a partir do fundo cm, I cm⁴) da seção da RPU como o EAGLPRO grava: mesa ``mesa`` × ``largura``
    no topo e nervuras de largura somada ``nervuras`` com altura ``altura − mesa`` embaixo; ``nervuras`` 0 (ou ≥ a
    largura) = maciça. Steiner nos dois retângulos (Timoshenko & Gere, «Mechanics of Materials», 1972, cap. 6)."""
    if nervuras <= 0.0 or nervuras >= largura or mesa <= 0.0 or mesa >= altura:
        return largura * altura, altura / 2.0, largura * altura ** 3 / 12.0
    hn = altura - mesa
    a1, y1 = largura * mesa, hn + mesa / 2.0
    a2, y2 = nervuras * hn, hn / 2.0
    a = a1 + a2
    yc = (a1 * y1 + a2 * y2) / a
    i = largura * mesa ** 3 / 12.0 + a1 * (y1 - yc) ** 2 + nervuras * hn ** 3 / 12.0 + a2 * (y2 - yc) ** 2
    return a, yc, i


def mcab_por_metro(reg: RegistroRPU, forca: int = V_PINF) -> tuple[float, ...]:
    """O Mcab por metro que o EAGLPRO grava nos vetores 13 (P∞) e 34 (P0), em tf·m/m, ponto a ponto (D-1512).

    Com P a força da RPU no ponto (vetor 35 ou 33: todos os cabos da RPU, conferido nas RPUs de 2 a 11 cabos), e a
    excentricidade (positiva acima do CG), b a largura da RPU e os núcleos centrais
    k_inf = I/(A·(h − yc)) (abaixo do CG) e k_sup = I/(A·yc) (acima): cabo acima do CG, P·(e + k_inf)/b (o negativo
    que zera a fibra superior, com o sinal do TQS); no CG ou abaixo, P·(e − k_sup)/b (o positivo que zera a inferior,
    negativo no TQS). É o ``ElevacaoRpu.mcab_do_cabo`` do Estructo com o sinal trocado. Conferido na OBRA-4: os
    8328 valores dos vetores 13 e 34 das 127 RPUs vivas, a 0,2 %."""
    saida = []
    v = reg.vetor
    for k in range(reg.num_pontos):
        a, yc, i = secao_t(v(V_ALTURA)[k], v(V_LARGURA)[k], v(V_NERVURAS)[k], v(V_MESA)[k])
        h, b, e, p = v(V_ALTURA)[k], v(V_LARGURA)[k], v(V_EXCENTRICIDADE)[k], v(forca)[k]
        k_inf, k_sup = i / (a * (h - yc)), i / (a * yc)
        braco = e + k_inf if e > 1e-9 else e - k_sup                       # cm
        saida.append(p * braco / b)                                         # tf·cm/cm = tf·m/m
    return tuple(saida)


# --- a leitura dos momentos na largura da RPU (D-2668) -----------------------------------------------------------------
SEPARACAO_LEITURAS = 0.25          # tf·m/m: ponto em que o extremo e a média na largura se distinguem
MOMENTO_PRESENTE = 0.20            # tf·m/m: ponto com momento de um sinal definido
RESIDUO_ACEITO = 0.5               # a leitura vale quando o resíduo dela é no máximo metade do da outra


def momento_na_qp(reg: RegistroRPU) -> tuple[float, ...]:
    """Momento por metro (tf·m/m) que o TQS usou nas tensões da quase permanente, tirado da fibra inferior (vetor 16):
    σinf = −P/A + (M + P·e)·yi/I, com P∞ (35), a excentricidade (1) e a seção T (36 a 40)."""
    saida = []
    for sigma, p, e, h, b, bn, hf in zip(*(reg.vetor(v) for v in (16, V_PINF, 1, 36, 37, 38, 39))):
        if b <= 0.0 or h <= 0.0:
            saida.append(math.nan)
            continue
        a, yc, inercia = secao_t(h, b, bn, hf)
        saida.append(((sigma + 1000.0 * p / a) * inercia / yc - 1000.0 * p * e) / b / 1000.0)
    return tuple(saida)


def leitura_dos_momentos(registros) -> dict[str, str]:
    """D-2668: como o TQS leu o momento na largura das RPUs ({"positivo": "Médio" | "Máximo", "negativo": …}), pelas
    tensões que ele gravou: o momento da quase permanente contra a média (29) e o extremo (6 no positivo, 5 no negativo),
    os dois com o hiperestático médio (32). O critério do EAGLPRO fica num arquivo cifrado, que não é lido. O sinal fica
    de fora quando nenhuma das leituras é claramente a melhor."""
    residuos: dict[str, list[tuple[float, float]]] = {"positivo": [], "negativo": []}
    for reg in registros:
        for m, media, menor, maior, hiper in list(zip(momento_na_qp(reg), *(reg.vetor(v) for v in (29, 5, 6, 32))))[1:-1]:
            sinal, extremo = ("positivo", maior) if media > 0.0 else ("negativo", menor)
            if math.isnan(m) or abs(media) <= MOMENTO_PRESENTE or abs(extremo - media) <= SEPARACAO_LEITURAS:
                continue
            residuos[sinal].append((abs(m - media - hiper), abs(m - extremo - hiper)))
    saida = {}
    for sinal, pares in residuos.items():
        if not pares:
            continue
        medio, maximo = (statistics.median(c) for c in zip(*pares))
        if min(medio, maximo) <= RESIDUO_ACEITO * max(medio, maximo):
            saida[sinal] = "Médio" if medio < maximo else "Máximo"
    return saida
