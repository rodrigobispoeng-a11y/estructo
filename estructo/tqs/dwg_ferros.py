"""Leitura do DWG nativo do TQS (desenho de armação) com os objetos «Ferro Inteligente».

Fase T, T.5 (armadura pelo arquivo do próprio TQS, decisão do Eng. Rodrigo em 23/11/2026: «a partir dos DWG nativo do
TQS, sem ser em DXF»). Só leitura; o arquivo nunca é gravado. Formato estudado e registrado em
``docs/inventario/TQS-DWG-FERROS.md``; os testes usam arquivos sintéticos montados pelo próprio teste.

O DWG do TQS é um DWG versão R10 (``AC1006``). A seção de entidades tem entidades comuns (linha, texto, polilinha,
vértice, fim de sequência, inserção) e entidades próprias do TQS com o tipo 22 e o nome da aplicação no cabeçalho:
``IPOFER`` (Ferro Inteligente TQS) e ``IPOCOT`` (cotagem associativa). Cada entidade própria tem um cabeçalho de 264
bytes seguido de um bloco de dados (tamanho em int32 + bytes). Dentro do bloco do IPOFER os registros são encadeados
por ``[próximo deslocamento int32][tamanho int32][dados]``; os campos lidos aqui foram conferidos nas 10 vigas do
edifício-exemplo Mod-Padrão (V22) contra a listagem RELGER e o desenho; o registro de 160 bytes da faixa do V26 foi
conferido nas lajes do EST-TESTE-VALIDACAO (ARN0006 e ARN0003, 29/11/2026).

Unidades: as coordenadas do desenho e os comprimentos dos ferros estão em cm (convenção do CAD/AGC do TQS); a altura dos
textos do ferro está em cm de plotagem; ângulos dos textos do ferro em graus e dos textos comuns em radianos.
"""

from __future__ import annotations

import math
import struct
from dataclasses import dataclass, field
from pathlib import Path

ASSINATURA_R10 = b"AC1006"

# Tipos de entidade do DWG R10 usados aqui (numeração do formato anterior ao R13).
_LINHA, _TEXTO, _INSERCAO, _FIM_SEQ, _POLILINHA, _VERTICE, _PROPRIA = 1, 7, 14, 17, 19, 20, 22
_CIRCULO = 3  # R10: x, y, raio (letras dos blocos de enchimento nas plantas ARP; OBRA-3 R02)
_TAM_CABECALHO_PROPRIO = 264

# Campos do cabeçalho do Ferro Inteligente (deslocamentos dentro do bloco de dados).
_POS_POSICAO = 0x54  # conferido na V1/V8 do Mod-Padrão contra o desenho do TQS
_POS_TIPO = 0x50
_POS_ORDEM = 0x4C  # ordem de criação no desenho
_POS_QUANTIDADE = 0x58
_POS_MULTIPLICADOR = 0x5C
_POS_BITOLA = 0x60
_POS_DOBRA_PARA_BAIXO = 0x90
_POS_COMPRIMENTO = 0x94
_POS_DOBRA_INICIO = 0x9C
_POS_DOBRA_FIM = 0xA4
# 2ª dobra, paralela ao reto, na ponta da dobra do início e do fim (cm, com sinal ao longo de x). Hipótese D-1012
# (T.5N2d): só a V202 N4 do Guilherme-Anna tem −15 em 0xB4 (U ø12,5 9 + 43 + 43, C=110 na tabela do TQS = 95 + 15)
_POS_PONTA_INICIO = 0xAC
_POS_PONTA_FIM = 0xB4
_POS_COBRIMENTO = 0x108  # 2,5 no Mod-Padrão: o estribo 14/35 sai 9 × 30 no desenho do TQS
_POS_ESTRIBO_B = 0x120
_POS_ESTRIBO_H = 0x128
# estribo: 0 = 2 ramos, 1 = 4 ramos (dois estribos entrelaçados por posição). Hipótese D-1011 (T.5N2d): só a V212 do
# Guilherme-Anna (45/30) tem 1, e a tabela de ferros do TQS dá 2 peças por posição (56 = 2 × 28) com C = 121, o C dos
# estribos de 4 ramos do Estructo (D-406, largura 27 de 40); as 35 outras faixas de estribo de 2 ramos têm 0
_POS_ESTRIBO_4_RAMOS = 0x11C
# estribo: 1 = fechado com o lado de cima sobreposto (as duas pontas junto do canto de cima). Hipótese D-1018 (T.10e): nos
# três edifícios do aceite só as 17 posições com 1 dão na tabela do TQS o C do estribo comum + a largura interna (Yara
# V202 N8 ø8 19/30: 82 + 18 + 15 = 115; V123 N3 ø8 14/55: 112 + 18 + 10 = 150; Rangel V114 N5 ø5 14/40: 92 + 15 + 10 =
# 117), com os desenhos do TQS mostrando as pontas em cima; as 352 com 0 dão o C do estribo comum
_POS_ESTRIBO_FECHADO = 0x114
_POS_NUM_VARIAVEIS = 0x1B8  # ferro de comprimento variável: quantidade de comprimentos (doubles) antes das faixas
_POS_NUM_FAIXAS = 0x1BC     # sem comprimentos variáveis; com eles, 8 bytes adiante por comprimento
_POS_ESPACAMENTO_FERRO = 0x68  # espaçamento do ferro distribuído (laje: N3 16 ø6,3 c/20 na ARP0003H do Mod-Padrão)
# grampo: +1 com o grampo no começo da viga (vão à direita) e −1 no fim (vão à esquerda); 0 sem trecho reto. Conferido
# nos 7 grampos do Guilherme-Anna (T.5N2d, 29/11/2026): C= do TQS = 2·⌈reto⌉ + dobra nos dois sinais (V202 N8 +1
# 75/25 → 175; V202 N9 −1 37/26 → 100; V204 N9 −1 75,5/14 → 166; V216 N11 −1 60,5/14 → 136)
_POS_GRAMPO_N = 0x178
_POS_GRAMPO_RETO = 0x17C
_POS_GRAMPO_GANCHO = 0x184
# O espaçamento fica 0x88 bytes antes do fim do registro da faixa: na viga (4 textos na faixa) cai em +0x134 do início;
# na faixa do pilar (5 textos, registro maior que os 156 declarados) só a conta pelo fim acerta (T.5N3, 24/11/2026).
_ESPACAMENTO_ANTES_DO_FIM = 0x88
_MARCA_POLIGONO = (220, -1, -1)  # antes da lista de vértices do ferro poligonal (código 4)
_TAM_VERTICE = 36
_TAM_FAIXA = 156
# TQS V26 (29/11/2026): a faixa declara 160 bytes. Os 4 bytes a mais são um int32 = 0 logo antes do «próximo» (os dois
# últimos int32 são (0, N) no V22 em 609/609 faixas e (N, 0) no V26 em 867/867, comparação da ponte): o começo não
# muda e, contado do fim, tudo anda 4, então o espaçamento fica em «próximo − 0x8C». Na laje e no bloco do V26 esse
# campo é 0 e o espaçamento é o do ferro (0x68); no estribo de viga e de pilar o 0x68 é 0 e vale o da faixa
# (V1 do EST-ENC-CANTOS: c/18, c/28, c/28 como no ESTRIB.LST). docs/inventario/TQS-DWG-FERROS.md.
_TAM_FAIXA_V26 = 160
_ESPACAMENTO_ANTES_DO_FIM_V26 = 0x8C
_TAM_LINHA = 68
_TAM_TEXTO = 36

# Códigos de tipo vistos no Mod-Padrão; os demais ficam como «outro» com o código (D-524).
TIPOS_FERRO = {0: "reto", 2: "estribo", 3: "grampo", 4: "poligonal", 5: "distribuicao"}


class ErroDWGTQS(ValueError):
    """Arquivo que não é um DWG do TQS legível por este leitor."""


@dataclass(frozen=True)
class TextoFerro:
    """Posição de um texto que o TQS gera para o ferro (número, bitola, comprimento, dobra)."""

    x: float
    y: float
    altura: float
    angulo: float  # graus


@dataclass(frozen=True)
class FaixaFerro:
    """Faixa de distribuição (estribos, grampos): reta de (x1, y1) a (x2, y2) com espaçamento em cm."""

    x1: float
    y1: float
    x2: float
    y2: float
    espacamento: float
    textos: tuple[TextoFerro, ...] = ()

    @property
    def comprimento(self) -> float:
        return math.hypot(self.x2 - self.x1, self.y2 - self.y1)


@dataclass(frozen=True)
class LinhaFerro:
    """Onde o ferro é desenhado: ponto inicial, ângulo e escala da representação."""

    x: float
    y: float
    angulo: float
    escala: float


@dataclass(frozen=True)
class FerroTQS:
    """Uma posição (N1, N2...) do Ferro Inteligente do TQS."""

    posicao: int
    tipo: str
    codigo_tipo: int
    quantidade: int
    multiplicador: int
    bitola: float  # mm
    comprimento_reto: float  # cm, trecho reto
    dobra_inicio: float  # cm
    dobra_fim: float  # cm
    dobras_para_baixo: bool
    estribo_b: float | None  # cm, só estribo
    estribo_h: float | None
    cobrimento: float | None = None  # cm
    estribo_ramos: int | None = None  # 2 ou 4 (D-1011); None no ferro que não é estribo ou com código desconhecido
    estribo_fechado: bool = False  # lado de cima sobreposto (D-1018)
    ponta_inicio: float = 0.0  # cm, 2ª dobra na ponta da dobra do início (D-1012)
    ponta_fim: float = 0.0
    grampo_sentido: int = 0  # +1 grampo no começo da viga (vão à direita), −1 no fim (T.5N2d)
    grampo_reto: float | None = None  # cm, trecho reto do grampo (ex.: 63 na costela 4x1 ø8 da V8)
    grampo_dobra: float | None = None  # cm
    faixas: tuple[FaixaFerro, ...] = ()
    linhas: tuple[LinhaFerro, ...] = ()
    textos: tuple[TextoFerro, ...] = ()
    # ferro poligonal (código 4, estribo e grampo do pilar): vértices em cm no referencial da seção; o vão dos
    # vértices é a medida externa (P1 20/50 do Mod-Padrão, c = 2,5: 45 × 15 o estribo e 15 o grampo)
    poligono: tuple[tuple[float, float], ...] = ()
    # ferro de comprimento variável (laje e bloco não retangular): o reto de cada barra, cm
    comprimentos: tuple[float, ...] = ()
    espacamento: float | None = None  # cm, do ferro distribuído (0x68); None = não informado

    @property
    def comprimento_total(self) -> float:
        """Reto mais as dobras, como o C= da chamada de ferro reto com dobras ortogonais (conferido na V1/V8).

        Estribo e grampo: o C= do TQS inclui ganchos por fórmula própria ainda não conferida (D-524); o comprimento
        desses fica para o editor do Estructo calcular pela NBR 6118, e aqui só o reto é usado.
        """
        return self.comprimento_reto + self.dobra_inicio + self.dobra_fim + abs(self.ponta_inicio) + abs(self.ponta_fim)

    @property
    def numero_de_barras(self) -> int:
        return self.quantidade * max(1, self.multiplicador)


@dataclass(frozen=True)
class TextoDWG:
    x: float
    y: float
    altura: float
    texto: str
    angulo: float = 0.0  # radianos


@dataclass(frozen=True)
class LinhaDWG:
    x1: float
    y1: float
    x2: float
    y2: float


@dataclass
class DesenhoTQS:
    """Conteúdo de um DWG do TQS: ferros inteligentes e as entidades comuns que interessam."""

    ferros: list[FerroTQS] = field(default_factory=list)
    textos: list[TextoDWG] = field(default_factory=list)
    linhas: list[LinhaDWG] = field(default_factory=list)
    polilinhas: list[tuple[tuple[float, float], ...]] = field(default_factory=list)
    circulos: list[tuple[float, float, float]] = field(default_factory=list)   # (x, y, raio)
    cotagens: int = 0
    avisos: list[str] = field(default_factory=list)


def _i32(b: bytes, o: int) -> int:
    if o < 0 or o + 4 > len(b):
        raise ErroDWGTQS(f"leitura fora do bloco em {o}")
    return struct.unpack_from("<i", b, o)[0]


def _f64(b: bytes, o: int) -> float:
    if o < 0 or o + 8 > len(b):
        raise ErroDWGTQS(f"leitura fora do bloco em {o}")
    return struct.unpack_from("<d", b, o)[0]


def _registro(b: bytes, o: int, tamanho: int | tuple[int, ...]) -> int:
    """Confere um registro ``[próximo][tamanho]`` e devolve o próximo deslocamento (``tamanho``: um ou os aceitos)."""
    prox, tam = _i32(b, o), _i32(b, o + 4)
    aceitos = tamanho if isinstance(tamanho, tuple) else (tamanho,)
    if tam not in aceitos or not (o < prox <= len(b)):
        raise ErroDWGTQS(f"registro inesperado em {o}: tamanho {tam}, próximo {prox}")
    return prox


def _textos(b: bytes, o: int) -> tuple[tuple[TextoFerro, ...], int]:
    """Lista de textos: ``[próximo][4][quantidade]`` e os registros de 36 bytes. Devolve os textos e o fim."""
    fim = _registro(b, o, 4)
    n = _i32(b, o + 8)
    if n < 0 or n > 1000:
        raise ErroDWGTQS(f"quantidade de textos inválida em {o}: {n}")
    q, textos = o + 12, []
    for _ in range(n):
        prox = _registro(b, q, _TAM_TEXTO)
        textos.append(TextoFerro(_f64(b, q + 8), _f64(b, q + 16), _f64(b, q + 24), _f64(b, q + 32)))
        q = prox
    return tuple(textos), fim


def _poligono(b: bytes, inicio: int) -> tuple[tuple[float, float], ...]:
    """Vértices do ferro poligonal: depois da marca ``220, −1, −1`` vem a quantidade e os registros de 36 bytes
    ``[próximo][36][x][y]...``, encadeados um atrás do outro; vale a primeira marca cuja lista confere."""
    o = inicio
    while o + 16 <= len(b):
        if struct.unpack_from("<3i", b, o) == _MARCA_POLIGONO:
            n = _i32(b, o + 12)
            if 1 <= n <= 200:
                q, pts = o + 16, []
                try:
                    for _ in range(n):
                        prox = _registro(b, q, _TAM_VERTICE)
                        if prox != q + 8 + _TAM_VERTICE:
                            raise ErroDWGTQS("vértice fora de sequência")
                        pts.append((_f64(b, q + 8), _f64(b, q + 16)))
                        q = prox
                    return tuple(pts)
                except ErroDWGTQS:
                    pass
        o += 1          # o bloco nem sempre é alinhado em 4 (a faixa do pilar tem registros de tamanho ímpar)
    return ()


def _ferro(b: bytes) -> FerroTQS:
    codigo = _i32(b, _POS_TIPO)
    estribo = codigo == 2
    # o registro [próximo = +12][4] de 0x1A8 anda quando o ferro tem um texto próprio antes dele (ARN0003V N6, «...M
    # DUPLA», 15 bytes adiante): os campos daí em diante andam junto
    desl = next((o - 0x1A8 for o in range(0x1A8, min(len(b) - 8, 0x1A8 + 256))
                 if _i32(b, o) == o + 12 and _i32(b, o + 4) == 4), 0)
    n_var = _i32(b, _POS_NUM_VARIAVEIS + desl)
    if n_var < 0 or n_var > 1000:
        raise ErroDWGTQS(f"quantidade de comprimentos variáveis inválida: {n_var}")
    comprimentos = tuple(_f64(b, _POS_NUM_FAIXAS + desl + 8 * k) for k in range(n_var))
    pos_faixas = _POS_NUM_FAIXAS + desl + 8 * n_var
    n_faixas = _i32(b, pos_faixas)
    if n_faixas < 0 or n_faixas > 1000:
        raise ErroDWGTQS(f"quantidade de faixas inválida: {n_faixas}")
    espacamento_ferro = _f64(b, _POS_ESPACAMENTO_FERRO)
    q, faixas = pos_faixas + 4, []
    for _ in range(n_faixas):
        prox = _registro(b, q, (_TAM_FAIXA, _TAM_FAIXA_V26))
        textos, _fim = _textos(b, q + 8 + 48)  # 6 coordenadas e a lista de textos dentro do registro
        if _i32(b, q + 4) == _TAM_FAIXA_V26:
            esp = _f64(b, prox - _ESPACAMENTO_ANTES_DO_FIM_V26) or espacamento_ferro
        else:
            esp = _f64(b, prox - _ESPACAMENTO_ANTES_DO_FIM)
        faixas.append(FaixaFerro(_f64(b, q + 8), _f64(b, q + 16), _f64(b, q + 24), _f64(b, q + 32), esp, textos))
        q = prox
    n_linhas = _i32(b, q)
    if n_linhas < 0 or n_linhas > 1000:
        raise ErroDWGTQS(f"quantidade de linhas de ferro inválida: {n_linhas}")
    q += 4
    linhas = []
    for _ in range(n_linhas):
        prox = _registro(b, q, _TAM_LINHA)
        linhas.append(LinhaFerro(_f64(b, q + 8), _f64(b, q + 16), _f64(b, q + 24), _f64(b, q + 40)))
        q = prox
    # Depois das linhas: 4 campos soltos (16 bytes) e a lista dos textos da chamada.
    textos: tuple[TextoFerro, ...] = ()
    if n_linhas and q + 16 + 12 <= len(b):
        try:
            textos, _fim = _textos(b, q + 16)
        except ErroDWGTQS:
            textos = ()
    sentido = _i32(b, _POS_GRAMPO_N) if codigo == 3 else 0
    sentido = sentido if sentido in (1, -1) else 0
    return FerroTQS(
        poligono=_poligono(b, q) if codigo == 4 else (), comprimentos=comprimentos,
        espacamento=espacamento_ferro or None,
        posicao=_i32(b, _POS_POSICAO), tipo=TIPOS_FERRO.get(codigo, "outro"), codigo_tipo=codigo,
        quantidade=_i32(b, _POS_QUANTIDADE), multiplicador=_i32(b, _POS_MULTIPLICADOR),
        bitola=round(_f64(b, _POS_BITOLA), 3), comprimento_reto=_f64(b, _POS_COMPRIMENTO),
        dobra_inicio=_f64(b, _POS_DOBRA_INICIO), dobra_fim=_f64(b, _POS_DOBRA_FIM),
        dobras_para_baixo=_i32(b, _POS_DOBRA_PARA_BAIXO) == 1,
        ponta_inicio=_f64(b, _POS_PONTA_INICIO) if codigo == 0 else 0.0,
        ponta_fim=_f64(b, _POS_PONTA_FIM) if codigo == 0 else 0.0,
        estribo_b=_f64(b, _POS_ESTRIBO_B) if estribo else None,
        estribo_h=_f64(b, _POS_ESTRIBO_H) if estribo else None,
        cobrimento=_f64(b, _POS_COBRIMENTO),
        estribo_ramos={0: 2, 1: 4}.get(_i32(b, _POS_ESTRIBO_4_RAMOS)) if estribo else None,
        estribo_fechado=bool(estribo and _i32(b, _POS_ESTRIBO_FECHADO) == 1),
        grampo_sentido=sentido,
        grampo_reto=_f64(b, _POS_GRAMPO_RETO) if sentido else None,
        grampo_dobra=_f64(b, _POS_GRAMPO_GANCHO) if sentido else None,
        faixas=tuple(faixas), linhas=tuple(linhas), textos=textos,
    )


def ler_dwg_tqs(origem: str | Path | bytes) -> DesenhoTQS:
    """Lê um DWG do TQS (só leitura). Aceita o caminho ou o conteúdo em bytes."""
    d = origem if isinstance(origem, bytes) else Path(origem).read_bytes()
    if d[:6] != ASSINATURA_R10:
        raise ErroDWGTQS(f"não é um DWG R10 do TQS (assinatura {d[:6]!r})")
    inicio, fim = struct.unpack_from("<ii", d, 0x14)
    if not (0 < inicio <= fim <= len(d)):
        raise ErroDWGTQS("seção de entidades fora do arquivo")
    des = DesenhoTQS()
    p, poli = inicio, None
    while p < fim:
        if p + 8 > fim:
            raise ErroDWGTQS(f"entidade incompleta em {p}")
        tipo, tam = d[p], struct.unpack_from("<H", d, p + 2)[0]
        if tam < 8 or p + tam > len(d):
            raise ErroDWGTQS(f"entidade de tamanho inválido em {p}")
        if tipo == _PROPRIA and tam == _TAM_CABECALHO_PROPRIO:
            nome = d[p + 8:p + 14]
            # T.10f (Rangel V108, FOR0003/0006/0007 do Ronaldo): com o bit 0x80 no 8º byte do cabeçalho, um prefixo de
            # u16 bytes (16 nos desenhos lidos: «02 00 10 00 dc 00 00 00 ...») antes do tamanho do bloco; sem pular
            # esse prefixo o tamanho lido (1 048 578) passava do fim e o desenho inteiro não era lido
            extra = struct.unpack_from("<H", d, p + tam + 2)[0] if d[p + 7] & 0x80 else 0
            tam += extra
            n = struct.unpack_from("<i", d, p + tam)[0]
            bloco = d[p + tam + 4:p + tam + 4 + n]
            if len(bloco) != n:
                raise ErroDWGTQS(f"bloco do {nome!r} incompleto em {p}")
            if nome == b"IPOFER":
                try:
                    des.ferros.append(_ferro(bloco))
                except ErroDWGTQS as e:
                    des.avisos.append(f"ferro inteligente em {p} não lido: {e}")
            elif nome == b"IPOCOT":
                des.cotagens += 1
            p += tam + 4 + n
            continue
        r = d[p:p + tam]
        if tipo == _LINHA and tam >= 40:
            des.linhas.append(LinhaDWG(*struct.unpack_from("<4d", r, 8)))
        elif tipo == _CIRCULO and tam >= 32:
            des.circulos.append(struct.unpack_from("<3d", r, 8))
        elif tipo == _TEXTO and tam >= 34:
            x, y, h = struct.unpack_from("<3d", r, 8)
            n = struct.unpack_from("<H", r, 32)[0]
            s = r[34:34 + n].split(b"\0")[0].decode("cp1252", "replace").replace("{", "ø")
            opcoes = struct.unpack_from("<H", r, 6)[0]
            ang = struct.unpack_from("<d", r, 34 + n)[0] if opcoes & 1 and tam >= 42 + n else 0.0
            des.textos.append(TextoDWG(x, y, h, s, ang))
        elif tipo == _POLILINHA:
            poli = []
        elif tipo == _VERTICE and poli is not None and tam >= 24:
            poli.append(struct.unpack_from("<2d", r, 8))
        elif tipo == _FIM_SEQ and poli is not None:
            des.polilinhas.append(tuple(poli))
            poli = None
        p += tam
    des.ferros.sort(key=lambda f: f.posicao)
    return des
