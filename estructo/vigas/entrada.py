"""V.1: entrada da viga (vãos face a face, apoios, vão efetivo, mesa colaborante e furos) a partir do elemento do
modelo. Sem Qt. Medidas em m, ao longo do eixo da viga a partir do primeiro ponto (`s`).

- Apoio em pilar: o trecho do eixo dentro do contorno do pilar que chega ao nível da viga (passa ou morre), como na
  planta (`planta.figuras_da_planta`). Apoio em viga: o encontro definido na planta (`planta.apoios_da_viga`), com a
  largura da viga que recebe medida ao longo do eixo, b/|sen θ|.
- Vão livre ℓ0 entre as faces; vão efetivo ℓef = ℓ0 + a1 + a2, ai = mín(ti/2; 0,3·h) (NBR 6118:2023, 14.6.2.4).
  No balanço, só o lado do apoio entra (a = 0 na ponta livre).
- Mesa colaborante (NBR 6118:2023, 14.6.2.2): b1 ≤ 0,5·b2 e ≤ 0,10·a (laje até a viga vizinha), b3 ≤ b4 e ≤ 0,10·a
  (laje em balanço); a = 1,00ℓ (simplesmente apoiado), 0,75ℓ (momento em uma só extremidade), 0,60ℓ (momentos nas
  duas) e 2,00ℓ (balanço). Mesma regra de `flexao.largura_colaborante` do VigaCalc.
"""
from __future__ import annotations

import dataclasses
import math
import re
from dataclasses import dataclass, field
from typing import Sequence
from estructo.modelo import elementos as el

Ponto = tuple[float, float]
TOL = 1e-6

PILAR, VIGA = "pilar", "viga"
# 14.6.2.2: distância a entre pontos de momento nulo, pela situação do tramo
FATOR_A = {"biapoiado": 1.00, "uma_extremidade": 0.75, "duas_extremidades": 0.60, "balanco": 2.00}
SEM_LAJE, LAJE_INTERNA, LAJE_BALANCO = "sem_laje", "interna", "balanco"


class ErroEntradaViga(ValueError):
    """Viga que não dá entrada para o cálculo (sem eixo, sem apoio, vão nulo)."""


@dataclass(frozen=True)
class ApoioViga:
    nome: str
    tipo: str                 # PILAR ou VIGA
    s0: float                 # m, face de entrada (ao longo do eixo)
    s1: float                 # m, face de saída
    # pilar que continua no pavimento de cima com a mesma seção (condição do K144 do TQS para grampos no negativo do
    # apoio extremo, docs.tqs.com.br id 2037714091; D-414)
    continua: bool = False
    # D-2624: a viga termina nesta viga e os esforços se leem no eixo dela, onde fica o nó do pórtico (`com_extremos_no_eixo`)
    no_eixo: bool = False

    def recuo(self, h: float) -> float:
        """Distância (m) da face ao ponto de leitura dos esforços: o eixo efetivo, mín(t/2; 0,3·h) (NBR 6118:2023,
        14.6.2.4); com `no_eixo`, o eixo do apoio, t/2."""
        return 0.5 * self.largura if self.no_eixo else min(0.5 * self.largura, 0.3 * h)

    @property
    def largura(self) -> float:
        """t: largura do apoio na direção da viga (m)."""
        return self.s1 - self.s0

    @property
    def centro(self) -> float:
        return 0.5 * (self.s0 + self.s1)


@dataclass(frozen=True)
class VaoViga:
    indice: int               # 1, 2, ... da esquerda (primeiro ponto) para a direita
    s0: float                 # m, face do apoio da esquerda (ou ponta livre)
    s1: float                 # m, face do apoio da direita (ou ponta livre)
    apoio_esq: ApoioViga | None
    apoio_dir: ApoioViga | None

    @property
    def balanco(self) -> bool:
        return self.apoio_esq is None or self.apoio_dir is None

    @property
    def livre(self) -> float:
        """ℓ0, vão livre entre as faces (m)."""
        return self.s1 - self.s0

    def efetivo(self, h: float) -> float:
        """ℓef = ℓ0 + a1 + a2, ai = mín(ti/2; 0,3·h) (NBR 6118:2023, 14.6.2.4); ponta livre: a = 0."""
        def a(apoio: ApoioViga | None) -> float:
            return 0.0 if apoio is None else min(apoio.largura / 2.0, 0.3 * h)
        return self.livre + a(self.apoio_esq) + a(self.apoio_dir)


@dataclass(frozen=True)
class FuroNaViga:
    nome: str
    s: float                  # m, centro ao longo do eixo
    largura: float            # m, ao longo da viga (diâmetro no circular)
    altura: float             # m
    topo: float               # m, do topo da viga ao topo do furo
    circular: bool = False


@dataclass(frozen=True)
class Mesa:
    a: float                  # m, distância entre pontos de momento nulo
    b_esq: float              # m, aba à esquerda (b1 ou b3)
    b_dir: float
    bf: float                 # m, bw + abas


@dataclass(frozen=True)
class SecaoDaPeca:
    """PRE.6d (D-2923): a seção que resiste na viga pré-moldada, a menor de todos os trechos, em m. `VigaEntrada.b` e `secoes`
    ficam com a caixa da peça (até o topo da capa), que é a do desenho."""
    bw: float | None          # alma; None = a peça é a própria caixa
    b_fundo: float            # largura para as barras de baixo
    b_topo: float             # e para as de cima
    w_inf: float              # m³, módulo de resistência da seção bruta
    w_sup: float
    area: float               # m²
    fck_topo: float = 0.0     # MPa, do concreto do local na mesa comprimida; 0 = o da peça
    fck_capa: float = 0.0     # idem, em volta das barras de cima, quando há capa
    acima: float = 0.0        # m, da capa acima do topo da peça
    mesa_fundo: float = 0.0   # m, espessura da mesa de baixo com a largura inteira
    envolve_fundo: float = 0.0  # m, espessura do concreto em volta das barras, na largura da face
    envolve_topo: float = 0.0
    paredes: int = 1          # 2 na calha: `bw` é a soma delas


@dataclass(frozen=True)
class VigaEntrada:
    viga_id: str
    nome: str
    b: float                  # m, bw
    h: float                  # m
    comprimento: float        # m, eixo inteiro
    apoios: tuple[ApoioViga, ...]
    vaos: tuple[VaoViga, ...]
    furos: tuple[FuroNaViga, ...] = ()
    protendida: bool = False
    avisos: tuple[str, ...] = field(default_factory=tuple)
    eixo: tuple = ()          # pontos do eixo em planta (m), para o leitor do solver (V.1c)
    # D-411: ((s de início, b, h), ...) ao longo do eixo; vazio = b × h na viga toda (b e h são a seção predominante)
    secoes: tuple = ()
    # viga inclinada (rampa, exemplo VR3 do escritório, 18/11/2026): ângulo do eixo com a horizontal (rad, positivo
    # subindo do primeiro para o último ponto); as abscissas s já estão em verdadeira grandeza (`em_verdadeira_grandeza`)
    inclinacao: float = 0.0
    # «Adicionar corte» do editor de armaduras (Eng. Rodrigo, 23/11/2026): ((s em m na elevação do detalhe, nome), ...)
    # dos cortes pedidos além dos automáticos
    cortes_extras: tuple = ()
    # (m, ≥ 0) quanto a viga passa das pontas do eixo até a face de fora de outra viga que está na ponta sem ser apoio
    # (canto em L, viga que nasce na ponta do balanço): o TQS desenha a viga até essa face (OBRA-5: V201 até a
    # face de fora da V213, V204 até a da V220; o Estructo parava no eixo, 6 cm antes, e as barras do TQS passavam da
    # viga, Eng. Rodrigo, 29/11/2026)
    pontas: tuple = (0.0, 0.0)
    # D-798 (fatia T.4f2, 29/11/2026): ((s de início, dfs em m, positivo para baixo), ...) ao longo do eixo quando o
    # desnível do topo muda por trecho (V209 da OBRA-5: S1 19/30 com DFS 20 no balanço); vazio = topo alinhado.
    # A mudança fica na face do pilar do lado do trecho alterado, como a da seção (D-411)
    desniveis: tuple = ()
    # FR.3a (procedimento França 9074, D-1163): (tipo, inversão em m) da ação local na borda (balancim, gancho de
    # fachada, impacto de veículo; `vigas.acao_local`); vazio = nenhuma
    acao_local: tuple = ()
    # FR.4c2 (procedimento França 9504, D-1167): ((s em m, m_d em kN·m/m), ...) do negativo da laje junto da viga de
    # desnível entre duas lajes (`vigas.desnivel_laje`); vazio = viga sem desnível de laje
    desnivel_laje: tuple = ()
    desnivel_laje_minima: bool = False         # critério `vigas_desnivel_laje_minima` (D-1167, D-1733)
    # OBRA-3 R02 (cartão do Eng. Rodrigo, 09/12/2026): ((nome, título do TQS), ...) dos apoios, das vigas apoiadas e
    # dos pilares que nascem com título próprio no TQS ('PB4' do P904): o detalhe mostra o título (`rotulo`)
    rotulos: tuple = ()
    # VT.1 (D-1630, 10/12/2026): mesa colaborante das lajes (NBR 6118:2023, 14.6.2.2) ao longo do eixo, a mesma da
    # grelha do pavimento (a T das barras de viga, que o pórtico calcula, K.3d7a): ((s0, s1, b_esq, hf_esq, b_dir,
    # hf_dir), ...) em m; vazio = seção retangular (critério `vigas_secao_t` desligado ou viga sem laje ao lado)
    mesas: tuple = ()
    # VT.1b (Eng. Rodrigo, 10/12/2026: «em seções T, o TQS representa a mesa no corte da viga»; entregas da OBRA-2):
    # as lajes encostadas na viga, para o corte: ((s0, s1, lado, topo, espessura), ...) em m, lado "esq"/"dir" do
    # sentido do eixo, topo = quanto o topo da laje fica abaixo do topo da viga (negativo: acima); a espessura é a da
    # laje maciça ou a capa da nervurada/treliçada, como o TQS desenha. Só desenho: o cálculo usa `mesas`
    lajes_lado: tuple = ()
    peca: SecaoDaPeca | None = None           # PRE.6d
    # D-2988: m, o pedaço livre de até este comprimento além do pilar da ponta não conta como balanço na mesa (`vao_extremo`)
    ponta_curta: float = 0.0
    # D-3153: a mesa de baixo da viga invertida (laje maciça no fundo), no formato de `mesas`; vazio = não há
    mesas_inf: tuple = ()

    def alma(self, b: float) -> float:
        """m, a largura que resiste: a caixa `b` ou a alma da peça pré-moldada."""
        return b if self.peca is None or self.peca.bw is None else min(b, self.peca.bw)

    def envolvimento(self, b: float, embaixo: bool) -> tuple[float, float]:
        """(m além da alma, m de espessura) do concreto que envolve as barras da face tracionada (17.3.3.2)."""
        if self.peca is None or self.peca.bw is None:
            return 0.0, 0.0
        return self.largura_das_barras(b, embaixo) - self.alma(b), self.peca.envolve_fundo if embaixo else self.peca.envolve_topo

    def largura_das_barras(self, b: float, embaixo: bool) -> float:
        """m, a largura em que cabem as barras da face."""
        if self.peca is None or self.peca.bw is None:
            return b
        return min(b, self.peca.b_fundo if embaixo else self.peca.b_topo)

    def lajes_em(self, s: float) -> tuple[tuple[str, float, float], ...]:
        """((lado, topo, espessura), ...) em m das lajes encostadas no trecho que contém s (o mais perto, se s cai fora
        de todos, como no corte do apoio)."""
        if not self.lajes_lado:
            return ()
        trechos = sorted({(t[0], t[1]) for t in self.lajes_lado})
        s0, s1 = min(trechos, key=lambda t: 0.0 if t[0] - 1e-9 <= s <= t[1] + 1e-9
                     else min(abs(s - t[0]), abs(s - t[1])))
        return tuple((t[2], t[3], t[4]) for t in self.lajes_lado if (t[0], t[1]) == (s0, s1))

    # RR.29 (16/12/2026): `mesa_em` e `mesa_vao` lidas uma vez por abscissa e por vão. A armação e a fissuração as
    # pedem milhões de vezes (06-LAZER da OBRA-7 refeita com o pórtico: 3,1 milhões de `mesa_em`, cada uma varrendo as
    # ~70 mesas da viga, ~75 % dos 54 s). Mesma conta, guardada; fica fora da cópia e do pickle (`__getstate__`).
    def _memo(self) -> dict:
        m = self.__dict__.get("_memo_mesas")
        if m is None:
            m = {}
            object.__setattr__(self, "_memo_mesas", m)
        return m

    def __getstate__(self):
        estado = dict(self.__dict__)
        estado.pop("_memo_mesas", None)
        return estado

    def mesa_em(self, s: float) -> tuple[float, float, float] | None:
        """(abas, hf, maior aba) em m da mesa no trecho que contém s (o mais perto, se s cai fora de todos): abas = soma das duas
        abas; hf = a menor espessura das abas que existem (HIPÓTESE CONSERVADORA da D-1630: a seção do motor tem uma
        só hf). None sem mesa."""
        if not self.mesas:
            return None
        memo = self._memo()
        chave = ("em", s)
        if chave not in memo:
            memo[chave] = self._mesa_em(s)
        return memo[chave]

    def _mesa_em(self, s: float, mesas: tuple | None = None) -> tuple[float, float, float] | None:
        t = min(self.mesas if mesas is None else mesas, key=lambda m: 0.0 if m[0] - 1e-9 <= s <= m[1] + 1e-9 else min(abs(s - m[0]), abs(s - m[1])))
        _s0, _s1, be, he, bd, hd = t
        abas = [(b, hf) for b, hf in ((be, he), (bd, hd)) if b > 1e-9 and hf > 1e-9]
        if not abas:
            return None
        return sum(b for b, _hf in abas), min(hf for _b, hf in abas), max(b for b, _hf in abas)

    def mesa_vao(self, v) -> tuple[float, float, float] | None:
        """(abas, hf, maior aba) do vão `v`: a menor soma das abas e a menor hf dos trechos do vão livre (a favor da segurança;
        14.6.2.2: a largura do trecho de positivos onde ela é mínima). Um trecho sem mesa no vão: None (retangular)."""
        if not self.mesas:
            return None
        memo = self._memo()
        chave = ("vao", v.s0, v.s1)
        if chave not in memo:
            memo[chave] = self._mesa_vao(v)
        return memo[chave]

    def _mesa_vao(self, v) -> tuple[float, float, float] | None:
        dentro = [m for m in self.mesas if m[1] > v.s0 + 1e-6 and m[0] < v.s1 - 1e-6]
        if not dentro:
            return self.mesa_em(0.5 * (v.s0 + v.s1))
        lidas = [self.mesa_em(0.5 * (max(m[0], v.s0) + min(m[1], v.s1))) for m in dentro]
        if any(x is None for x in lidas):
            return None
        abas = min(x[0] for x in lidas)                       # a maior aba vai para a ligação mesa-alma (18.3.7):
        return abas, min(x[1] for x in lidas), min(abas, max(x[2] for x in lidas))      # a maior, a favor da segurança

    def mesa_inf_vao(self, v) -> tuple[float, float, float] | None:
        """D-3153: (abas, hf, maior aba) da mesa de baixo do vão `v`: a menor dos trechos e a maior aba (18.3.7); None se um deles não a tem."""
        if not self.mesas_inf:
            return None
        lidas = [self._mesa_em(0.5 * (max(m[0], v.s0) + min(m[1], v.s1)), self.mesas_inf) for m in self.mesas_inf
                 if m[1] > v.s0 + 1e-6 and m[0] < v.s1 - 1e-6]
        if not lidas or any(x is None for x in lidas):
            return None
        return min(x[0] for x in lidas), min(x[1] for x in lidas), max(x[2] for x in lidas)

    def vao_em(self, s: float):
        """O vão ou balanço em `s`; dentro de um apoio, o do lado do centro em que `s` está."""
        ap = next((a for a in self.apoios if a.s0 - 1e-9 <= s <= a.s1 + 1e-9), None)
        if ap is not None:
            esq, dir_ = (next((v for v in self.vaos if x(v) is ap), None) for x in (lambda v: v.apoio_dir, lambda v: v.apoio_esq))
            v = (esq or dir_) if s <= 0.5 * (ap.s0 + ap.s1) else (dir_ or esq)
            if v is not None:
                return v
        return min(self.vaos, key=lambda v: 0.0 if v.s0 - 1e-9 <= s <= v.s1 + 1e-9 else min(abs(s - v.s0), abs(s - v.s1)))

    def e_ponta_curta(self, v) -> bool:
        """D-2988: o balanço `v` é só o pedaço da viga além do pilar da ponta (até `ponta_curta`)?"""
        return v.balanco and (v.apoio_esq or v.apoio_dir).tipo == PILAR and v.s1 - v.s0 <= self.ponta_curta + 1e-9

    def vao_extremo(self, ap):
        """O único vão (não balanço) que chega ao apoio `ap`, se ele for apoio extremo (sem vão nem balanço do outro
        lado, fora a ponta curta da D-2988); None nos apoios intermediários."""
        vizinhos = [v for v in self.vaos if (v.apoio_esq is ap or v.apoio_dir is ap) and not self.e_ponta_curta(v)]
        if len(vizinhos) != 1 or vizinhos[0].balanco:
            return None
        return vizinhos[0]

    def mesa_apoio_extremo(self, ap, a: float) -> tuple[float, float, float] | None:
        """VI.11k (D-2305): (abas, hf, maior aba) sobre o apoio extremo `ap` com cada aba do vão limitada a 0,1·a
        (14.6.2.2), `a` = o comprimento da zona de negativos dado pelo chamador. As abas de partida são as do trecho do
        vão de menor soma (`mesa_vao`). None sem mesa ou se `ap` não é extremo."""
        v = self.vao_extremo(ap)
        if v is None or self.mesa_vao(v) is None:
            return None
        dentro = [m for m in self.mesas if m[1] > v.s0 + 1e-6 and m[0] < v.s1 - 1e-6] or \
            [min(self.mesas, key=lambda m: min(abs(0.5 * (v.s0 + v.s1) - m[0]), abs(0.5 * (v.s0 + v.s1) - m[1])))]
        _s0, _s1, be, he, bd, hd = min(dentro, key=lambda m: (m[2] if m[3] > 1e-9 else 0.0)
                                       + (m[4] if m[5] > 1e-9 else 0.0))
        lim = max(0.0, 0.1 * a)
        abas = [(min(b, lim), hf) for b, hf in ((be, he), (bd, hd)) if b > 1e-9 and hf > 1e-9]
        if not abas or sum(b for b, _hf in abas) <= 1e-9:
            return None
        return sum(b for b, _hf in abas), min(hf for _b, hf in abas), max(b for b, _hf in abas)

    def mesa_apoio(self, ap) -> tuple[float, float, float] | None:
        """(abas, hf, maior aba) sobre o apoio: a do vão vizinho de MAIOR mesa (D-1631, conferido no TQS da OBRA-2: o
        RELGER dá a cada ponta de vão a mínima do negativo com a T do próprio vão, e a barra do apoio cobre a maior; no
        negativo a mesa fica tracionada e só pesa na armadura mínima, 17.3.5.2.1, onde a maior é a favor da
        segurança). None: nenhum vizinho com mesa."""
        vizinhos = [v for v in self.vaos if v.apoio_esq is ap or v.apoio_dir is ap]
        lidas = [x for x in (self.mesa_vao(v) for v in vizinhos) if x is not None]
        return max(lidas, key=lambda x: (x[0], x[1])) if lidas else None

    def rotulo(self, nome: str) -> str:
        """O nome que o detalhe mostra para o apoio/viga/pilar `nome` (o título do TQS, se houver)."""
        return dict(self.rotulos).get(nome, nome)

    def desnivel(self, s: float) -> float:
        """m (≥ 0) do topo em s abaixo do topo mais alto da viga (D-798); 0 com o topo alinhado."""
        if not self.desniveis:
            return 0.0
        d = self.desniveis[0][1]
        for s0, dd in self.desniveis:
            if s >= s0 - 1e-9:
                d = dd
        return d - min(dd for _s, dd in self.desniveis)

    @property
    def degraus(self) -> list[tuple[float, float, float]]:
        """D-798: [(s, desnível à esquerda, desnível à direita), ...] (m, relativos ao topo mais alto) onde o topo
        muda."""
        if not self.desniveis:
            return []
        base = min(dd for _s, dd in self.desniveis)
        return [(s1, d0 - base, d1 - base) for (_s0, d0), (s1, d1) in zip(self.desniveis, self.desniveis[1:])
                if abs(d1 - d0) > 1e-9]

    def secao(self, s: float) -> tuple[float, float]:
        """(b, h) em m na abscissa s (na mudança, a seção que começa ali)."""
        if not self.secoes:
            return self.b, self.h
        b, h = self.secoes[0][1], self.secoes[0][2]
        for s0, bb, hh in self.secoes:
            if s >= s0 - 1e-9:
                b, h = bb, hh
        return b, h

    def secao_vao(self, v) -> tuple[float, float]:
        """(b, h) do vão: a seção do vão livre; se a mudança cai dentro do vão (fora de apoio), a menor largura e a
        menor altura do vão (hipótese conservadora da D-411)."""
        dentro = [self.secao(v.s0 + 1e-6)] + [(b, h) for s0, b, h in self.secoes if v.s0 < s0 < v.s1]
        return min(b for b, _h in dentro), min(h for _b, h in dentro)

    def secao_apoio(self, ap) -> tuple[float, float]:
        """(b, h) para a seção de flexão sobre o apoio: a menor largura e a menor altura dos dois lados (hipótese
        conservadora da D-411; o TQS dimensiona a seção de cada ponto, docs id 712461834)."""
        (b0, h0), (b1, h1) = self.secao(ap.s0 - 1e-6), self.secao(ap.s1 + 1e-6)
        return min(b0, b1), min(h0, h1)

    @property
    def menor_altura(self) -> float:
        """m, a menor altura entre as seções da viga."""
        return min((h for _s, _b, h in self.secoes), default=self.h)

    def faces_efetivas(self, s: float) -> tuple[float, float, float]:
        """D-4453: (b, topo, fundo) em m do concreto que resiste na abscissa s, o topo e o fundo medidos para baixo do topo
        mais alto da viga. Junto de uma mudança brusca fora dos apoios só resiste o concreto comum aos dois lados, que abre
        1:2 em cada face a partir do degrau (14.6.2.3, Figura 14.4): com o topo e o fundo descendo juntos, o comum é menor
        que qualquer das duas alturas. Na mudança dentro de um apoio, o pilar ou a viga de apoio completam o concreto
        (HIPÓTESE, D-4453). Largura: 1:2 na soma das duas faces (HIPÓTESE CONSERVADORA)."""
        def faces(x: float) -> tuple[float, float, float]:
            b_, h_ = self.secao(x)
            return b_, self.desnivel(x), self.desnivel(x) + h_

        b, topo, fundo = faces(s)
        for c in sorted({x for x, *_r in self.secoes[1:]} | {x for x, _d in self.desniveis[1:]}):
            if any(ap.s0 - 1e-3 <= c <= ap.s1 + 1e-3 for ap in self.apoios):
                continue
            (b0, t0, f0), (b1, t1, f1) = faces(c - 1e-6), faces(c + 1e-6)
            abre = 0.5 * abs(s - c)
            b, topo, fundo = min(b, min(b0, b1) + abre), max(topo, max(t0, t1) - abre), min(fundo, min(f0, f1) + abre)
        return b, topo, fundo

    def secao_efetiva(self, s: float) -> tuple[float, float]:
        """D-4453: (b, h) em m que resistem na abscissa s, das `faces_efetivas`."""
        b, topo, fundo = self.faces_efetivas(s)
        return b, max(0.0, fundo - topo)

    def subtrechos(self, v) -> list[tuple[float, float, float, float]]:
        """(s0, s1, b, h) dos trechos do vão `v` entre as mudanças de seção que caem dentro dele (fora de apoio); sem
        mudança, um trecho só com a seção do vão (exemplo V40 do escritório, 18/11/2026: a largura muda no meio do vão
        e os estribos trocam ali)."""
        cortes = [s0 for s0, _b, _h in self.secoes if v.s0 + 1e-6 < s0 < v.s1 - 1e-6]
        if not cortes:
            b, h = self.secao_vao(v)
            return [(v.s0, v.s1, b, h)]
        xs = [v.s0] + cortes + [v.s1]
        return [(a, b, *self.secao(0.5 * (a + b))) for a, b in zip(xs, xs[1:])]

    @property
    def variavel(self) -> bool:
        return len({(b, h) for _s, b, h in self.secoes}) > 1

    @property
    def s_inicio(self) -> float:
        """Face externa do primeiro apoio (≤ 0) ou a ponta do eixo: começo da viga desenhada e das barras."""
        return min([-self.pontas[0]] + [a.s0 for a in self.apoios])

    @property
    def s_fim(self) -> float:
        return max([self.comprimento + self.pontas[1]] + [a.s1 for a in self.apoios])


# ---------------------------------------------------------------- geometria
def _comprimentos(eixo: Sequence[Ponto]) -> list[float]:
    return [math.dist(a, b) for a, b in zip(eixo, eixo[1:])]


def _dentro(p: Ponto, poligono: Sequence[Ponto]) -> bool:
    """Ponto no polígono (regra do raio; borda conta como dentro pela tolerância de quem chama)."""
    x, y = p
    dentro = False
    n = len(poligono)
    for i in range(n):
        (x1, y1), (x2, y2) = poligono[i], poligono[(i + 1) % n]
        if (y1 > y) != (y2 > y):
            xc = x1 + (y - y1) * (x2 - x1) / (y2 - y1)
            if xc > x:
                dentro = not dentro
    return dentro


def _parametros_de_corte(a: Ponto, b: Ponto, poligono: Sequence[Ponto]) -> list[float]:
    """t ∈ [0, 1] onde o segmento ab cruza as arestas do polígono."""
    ts = []
    dx, dy = b[0] - a[0], b[1] - a[1]
    n = len(poligono)
    for i in range(n):
        p, q = poligono[i], poligono[(i + 1) % n]
        ex, ey = q[0] - p[0], q[1] - p[1]
        den = dx * ey - dy * ex
        if abs(den) < 1e-14:
            continue
        t = ((p[0] - a[0]) * ey - (p[1] - a[1]) * ex) / den
        u = ((p[0] - a[0]) * dy - (p[1] - a[1]) * dx) / den
        if -1e-12 <= t <= 1 + 1e-12 and -1e-12 <= u <= 1 + 1e-12:
            ts.append(min(1.0, max(0.0, t)))
    return ts


def trechos_dentro(eixo: Sequence[Ponto], poligono: Sequence[Ponto]) -> list[tuple[float, float]]:
    """Intervalos (s0, s1) do eixo que ficam dentro do polígono, com os trechos encostados unidos."""
    trechos: list[tuple[float, float]] = []
    acumulado = 0.0
    for (a, b), comp in zip(zip(eixo, eixo[1:]), _comprimentos(eixo)):
        if comp <= TOL:
            continue
        ts = sorted({0.0, 1.0, *_parametros_de_corte(a, b, poligono)})
        for t0, t1 in zip(ts, ts[1:]):
            if t1 - t0 <= 1e-12:
                continue
            tm = 0.5 * (t0 + t1)
            m = (a[0] + (b[0] - a[0]) * tm, a[1] + (b[1] - a[1]) * tm)
            if _dentro(m, poligono):
                s0, s1 = acumulado + t0 * comp, acumulado + t1 * comp
                if trechos and abs(trechos[-1][1] - s0) <= TOL:
                    trechos[-1] = (trechos[-1][0], s1)
                else:
                    trechos.append((s0, s1))
        acumulado += comp
    return trechos


def posicao_no_eixo(eixo: Sequence[Ponto], p: Ponto) -> tuple[float, float]:
    """(s do ponto do eixo mais perto de p, ângulo do trecho em rad)."""
    melhor, resp, ang, acumulado = math.inf, 0.0, 0.0, 0.0
    for (a, b), comp in zip(zip(eixo, eixo[1:]), _comprimentos(eixo)):
        if comp > TOL:
            t = max(0.0, min(comp, ((p[0] - a[0]) * (b[0] - a[0]) + (p[1] - a[1]) * (b[1] - a[1])) / comp))
            q = (a[0] + (b[0] - a[0]) * t / comp, a[1] + (b[1] - a[1]) * t / comp)
            d = math.dist(q, p)
            if d < melhor - 1e-12:
                melhor, resp, ang = d, acumulado + t, math.atan2(b[1] - a[1], b[0] - a[0])
        acumulado += comp
    return resp, ang


# ---------------------------------------------------------------- apoios e vãos
EXTENSAO = 10.0          # m, prolongamento do eixo nas pontas para achar a face externa do pilar da ponta
TOL_FACE = 1e-3          # m, ponta do eixo encostada na face do pilar (pedido de 10/11/2026 09h17, como a planta)


def _prolongado(eixo: Sequence[Ponto], d: float) -> list[Ponto]:
    """Eixo com o primeiro e o último trecho prolongados de d (m) nas pontas."""
    pts = [tuple(p) for p in eixo]
    def fora(a: Ponto, b: Ponto) -> Ponto:
        c = math.dist(a, b)
        return (a[0] + (a[0] - b[0]) / c * d, a[1] + (a[1] - b[1]) / c * d)
    return [fora(pts[0], pts[1]), *pts, fora(pts[-1], pts[-2])]


def apoios_no_eixo(eixo: Sequence[Ponto], pilares: Sequence[tuple[str, Sequence[Ponto]]] = (),
                   vigas: Sequence[tuple[str, Ponto, float, float]] = (),
                   declarados: dict[str, float] | None = None) -> list[ApoioViga]:
    """Apoios ao longo do eixo, ordenados por s.

    declarados: {pilar: m da ponta do eixo à face} dos escolhidos como apoio em que o eixo prolongado entra
    (`_pilares_alem_da_ponta`): a viga apoia neles, e a viga encontrada na mesma ponta não é apoio (D-3132).

    pilares: (nome, contorno) dos pilares que chegam ao nível da viga; o eixo é prolongado nas pontas para que o
    apoio da ponta tenha a largura inteira do pilar (a face externa fica em s < 0 ou s > comprimento, como o x = 0 na
    face externa do apoio do VigaCalc); vigas: (nome, ponto do encontro, largura b da
    viga que recebe em m, ângulo do eixo dela em graus). No apoio em viga, t = b/|sen θ| (θ entre os eixos), limitado ao
    eixo."""
    comprimento = sum(_comprimentos(eixo))
    saida: list[ApoioViga] = []
    longo = _prolongado(eixo, EXTENSAO)
    pontas: list[float] = []                           # D-3132: pontas que seguem até o pilar escolhido
    for nome, contorno in pilares:
        for s0, s1 in trechos_dentro(longo, contorno):
            s0, s1 = s0 - EXTENSAO, s1 - EXTENSAO
            if s1 >= -TOL_FACE and s0 <= comprimento + TOL_FACE:     # o pilar toca o eixo (ou a ponta na face)
                saida.append(ApoioViga(nome, PILAR, s0, s1))
            elif declarados and nome in declarados and abs(max(-s1, s0 - comprimento) - declarados[nome]) <= TOL_FACE:
                saida.append(ApoioViga(nome, PILAR, s0, s1))
                pontas.append(0.0 if s1 < 0.0 else comprimento)
    for nome, ponto, largura, angulo_graus in vigas:
        s, ang = posicao_no_eixo(eixo, ponto)
        if any(abs(s - p) <= TOL_FACE for p in pontas):
            continue
        seno = abs(math.sin(math.radians(angulo_graus) - ang))
        if seno < 1e-3:
            continue                                   # vigas paralelas: não há apoio definido
        t = largura / seno                             # largura inteira, centrada no encontro: no T da ponta a
        saida.append(ApoioViga(nome, VIGA, s - t / 2, s + t / 2))   # face externa fica além do eixo, como no pilar
    return sorted(saida, key=chave_do_apoio)


def _natural(nome: str) -> tuple:
    """Chave de ordem natural do nome («P9» antes de «P10»)."""
    return tuple((0, int(t), "") if t.isdigit() else (1, 0, t) for t in re.findall(r"\d+|\D+", nome))


def chave_do_apoio(a: ApoioViga) -> tuple:
    """D-2190 (12/12/2026): ordem fixa dos apoios ao longo do eixo, pela geometria e pelo nome, nunca pela ordem de
    chegada nem por hash: face de entrada, face de saída, pilar antes de viga e o nome em ordem natural."""
    return (round(a.s0, 6), round(a.s1, 6), a.tipo != PILAR, _natural(a.nome), a.nome)


TOL_COINCIDENTE = 1e-4   # m: apoios com as duas faces a menos disto ocupam o mesmo trecho do eixo (D-2190)


def unir_coincidentes(apoios: Sequence[ApoioViga]) -> tuple[list[ApoioViga], list[str]]:
    """D-2190 (12/12/2026, V313 da 03-COBERTURA da OBRA-3 R02 sobre o P108 e o P801 no mesmo lugar): dois apoios com
    as mesmas faces no eixo são um apoio só. Antes, um ficava com os vãos (`vaos_da_viga` pega o primeiro) e o outro
    sobrava sem vão vizinho, com a seção do negativo retangular (As,mín menor), e a seção mostrada dependia da ordem
    de um conjunto (PYTHONHASHSEED). Fica o primeiro pela `chave_do_apoio` (pilar antes de viga, nome em ordem
    natural); `continua` vale se valer para algum deles. HIPÓTESE (sem referência do TQS): a mesa e as armaduras do
    apoio são as dos vãos vizinhos, a favor da segurança em relação à seção retangular que sobrava."""
    saida: list[ApoioViga] = []
    avisos: list[str] = []
    for a in sorted(apoios, key=chave_do_apoio):
        igual = next((k for k, b in enumerate(saida) if abs(a.s0 - b.s0) <= TOL_COINCIDENTE
                      and abs(a.s1 - b.s1) <= TOL_COINCIDENTE), None)
        if igual is None:
            saida.append(a)
            continue
        b = saida[igual]
        if a.continua and not b.continua:
            saida[igual] = dataclasses.replace(b, continua=True)
        avisos.append(f"{a.nome} no mesmo trecho do eixo que {b.nome}: um apoio só, {b.nome} (D-2190).")
    return saida, avisos


def sem_apoios_contidos(apoios: Sequence[ApoioViga]) -> list[ApoioViga]:
    """D-1763 (OBRA-15, 17/12/2026: 8 vigas protendidas sem detalhe): o apoio cuja largura está toda dentro da de outro
    apoio (o pilar da ponta dentro da viga transversal que cruza a mesma ponta, ou a viga transversal dentro da face
    do pilar) não é um apoio a mais: ficava sem vão de nenhum lado (`max()` vazio na armação) ou, ordenado pela face,
    dava um tramo de centro a centro nulo ou negativo ao VigaCalc. Fica o apoio maior; pilar dentro de viga vira o
    apoio, com a largura da viga (o pilar é o apoio rígido; hipótese)."""
    ficam: list[ApoioViga] = []
    for a in sorted(apoios, key=lambda x: (-x.largura, chave_do_apoio(x))):        # o maior primeiro
        k = next((i for i, b in enumerate(ficam) if b.s0 - TOL_FACE <= a.s0 and a.s1 <= b.s1 + TOL_FACE), None)
        if k is None:
            ficam.append(a)
        elif a.tipo == PILAR and ficam[k].tipo == VIGA:
            ficam[k] = dataclasses.replace(a, s0=ficam[k].s0, s1=ficam[k].s1)
    return sorted(ficam, key=chave_do_apoio)


def vaos_da_viga(comprimento: float, apoios: Sequence[ApoioViga]) -> list[VaoViga]:
    """Vãos entre as faces dos apoios; trecho além do primeiro ou do último apoio vira balanço."""
    if not apoios:
        raise ErroEntradaViga("A viga não tem apoio.")
    vaos: list[VaoViga] = []
    if apoios[0].s0 > TOL_FACE:
        vaos.append(VaoViga(0, 0.0, apoios[0].s0, None, apoios[0]))
    ultimo = apoios[0]                                # apoio com a maior face já vista (apoios sobrepostos)
    for d in apoios[1:]:
        if d.s0 - ultimo.s1 > TOL:
            vaos.append(VaoViga(0, ultimo.s1, d.s0, ultimo, d))
        if d.s1 > ultimo.s1:
            ultimo = d
    if comprimento - ultimo.s1 > TOL_FACE:
        vaos.append(VaoViga(0, ultimo.s1, comprimento, ultimo, None))
    if not vaos:
        raise ErroEntradaViga("A viga não tem vão entre os apoios.")
    return [VaoViga(i, v.s0, v.s1, v.apoio_esq, v.apoio_dir) for i, v in enumerate(vaos, start=1)]


def largura_colaborante(bw: float, vao: float, situacao: str,
                        lados: tuple[tuple[str, float], tuple[str, float]]) -> Mesa:
    """bf = bw + abas (NBR 6118:2023, 14.6.2.2, figura 14.2). vao = ℓ do tramo (m); situacao em FATOR_A; lados:
    (tipo, b2 ou b4 em m) à esquerda e à direita. Mísulas não consideradas (como no VigaCalc)."""
    if vao <= 0:
        raise ErroEntradaViga("Vão do tramo nulo.")
    a = FATOR_A[situacao] * vao

    def aba(tipo: str, valor: float) -> float:
        if valor < 0:
            raise ErroEntradaViga("As distâncias b2 e b4 não podem ser negativas.")
        if tipo == LAJE_INTERNA:
            return min(0.5 * valor, 0.10 * a)
        if tipo == LAJE_BALANCO:
            return min(valor, 0.10 * a)
        return 0.0

    (te, ve), (td, vd) = lados
    b1, b2 = aba(te, ve), aba(td, vd)
    return Mesa(a=a, b_esq=b1, b_dir=b2, bf=bw + b1 + b2)


def situacao_do_tramo(vao: VaoViga, continuo_esq: bool, continuo_dir: bool) -> str:
    """Situação do tramo para a da 14.6.2.2: balanço; momento nas duas, numa ou em nenhuma extremidade (apoio
    interno de viga contínua ou engaste conta como momento)."""
    if vao.balanco:
        return "balanco"
    n = int(continuo_esq) + int(continuo_dir)
    return ("biapoiado", "uma_extremidade", "duas_extremidades")[n]


def montar_entrada(viga_id: str, nome: str, b: float, h: float, eixo: Sequence[Ponto],
                   pilares: Sequence[tuple[str, Sequence[Ponto]]] = (),
                   vigas: Sequence[tuple[str, Ponto, float, float]] = (),
                   furos: Sequence[FuroNaViga] = (), protendida: bool = False,
                   secoes: Sequence[tuple[float, float, float]] = (),
                   continuam: Sequence[str] = (),
                   desniveis: Sequence[tuple[float, float]] = (), dfs: float = 0.0,
                   declarados: dict[str, float] | None = None) -> VigaEntrada:
    """Entrada da viga pela geometria (sem o edifício): usada pelo adaptador do modelo e pelos testes."""
    if len(eixo) < 2 or sum(_comprimentos(eixo)) <= TOL:
        raise ErroEntradaViga(f"{nome}: eixo sem comprimento.")
    if b <= 0 or h <= 0:
        raise ErroEntradaViga(f"{nome}: seção com dimensão nula.")
    comprimento = sum(_comprimentos(eixo))
    apoios = apoios_no_eixo(eixo, pilares, vigas, declarados)
    if continuam:
        import dataclasses
        apoios = [dataclasses.replace(a, continua=True) if a.tipo == PILAR and a.nome in continuam else a
                  for a in apoios]
    apoios, avisos = unir_coincidentes(apoios)
    apoios = sem_apoios_contidos(apoios)              # D-1763, depois dos coincidentes (D-2190), que ficam com o aviso
    vaos = vaos_da_viga(comprimento, apoios)
    for f in furos:
        if not 0.0 <= f.s <= comprimento:
            avisos.append(f"{f.nome}: fora do eixo da viga.")
    if any(bb <= 0 or hh <= 0 for _s, bb, hh in secoes):
        raise ErroEntradaViga(f"{nome}: trecho com dimensão nula.")
    # a mudança de seção num apoio fica na face do pilar do lado do trecho alterado (pedido do Eng. Rodrigo,
    # 18/11/2026), não no eixo: o apoio fica com a seção da viga; se os dois lados são alterados, a face direita
    if secoes:
        lista = [tuple(secoes[0])]
        for k, (s0, bb, hh) in enumerate(list(secoes)[1:], start=1):
            a = next((a for a in apoios if a.s0 - 1e-3 <= s0 <= a.s1 + 1e-3), None)
            if a is not None:
                _s, b_esq, h_esq = secoes[k - 1]
                volta = abs(bb - b) < 1e-9 and abs(hh - h) < 1e-9 and not (abs(b_esq - b) < 1e-9 and abs(h_esq - h) < 1e-9)
                s0 = a.s0 if volta else a.s1                # volta à seção da viga: o alterado é o da esquerda
            lista.append((s0, bb, hh))
        secoes = lista
    for s0, _b, _h in list(secoes)[1:]:
        if not any(a.s0 - 1e-3 <= s0 <= a.s1 + 1e-3 for a in apoios):
            avisos.append(f"mudança de seção em s = {s0:.2f} m fora de apoio: a flexão do vão é calculada com a "
                          "menor seção dele (hipótese conservadora, D-411); os estribos, por trecho.")
    # D-798: o degrau do topo num apoio vai para a face do pilar do lado do trecho alterado, como a seção (o trecho
    # alterado é o de desnível diferente do da viga, `dfs`); V209: o balanço rebaixado acaba na face esquerda do P18
    lista_d: list[tuple[float, float]] = []
    for k, (s0, dd) in enumerate(desniveis):
        if lista_d and abs(dd - lista_d[-1][1]) < 1e-9:
            continue
        if lista_d:
            a = next((a for a in apoios if a.s0 - 1e-3 <= s0 <= a.s1 + 1e-3), None)
            if a is not None:
                volta = abs(dd - dfs) < 1e-9 and abs(lista_d[-1][1] - dfs) > 1e-9
                s0 = a.s0 if volta else a.s1
            else:
                avisos.append(f"degrau do topo em s = {s0:.2f} m fora de apoio (D-798).")
        lista_d.append((float(s0), float(dd)))
    return VigaEntrada(viga_id, nome, b, h, comprimento, tuple(apoios), tuple(vaos), tuple(furos), protendida,
                       tuple(avisos), tuple(tuple(p) for p in eixo),
                       tuple(tuple(x) for x in secoes) if len(secoes) > 1 else (),
                       desniveis=tuple(lista_d) if len(lista_d) > 1 else ())


# ---------------------------------------------------------------- adaptador do modelo
def _apoios_na_planta(edificio, pavimento_id: str) -> list[tuple[str, list[Ponto]]]:
    """IP.1 (D-1370): (nome, contorno) dos apoios elásticos na planta (fundação fictícia do TQS, sem lance e fora da
    planta de fôrmas): a viga apoia neles como num pilar que morre no nível, como o TQS detalha a V301 do ático."""
    from estructo.geometria.solidos import caixa_do_pilar
    saida = []
    for p in edificio.pilares:
        if getattr(p, "apoio_na_planta", False) and p.nasce_pavimento_id == pavimento_id:
            lance = p.lance(pavimento_id)
            if lance is not None:
                saida.append((p.nome, [tuple(q) for q in caixa_do_pilar(p, lance)]))
    return saida


def figuras_ativas(edificio, pavimento_id: str) -> list:
    """As figuras do pavimento ativo da planta (`planta.figuras_da_planta` sem os vizinhos, que a entrada não usa: as
    do ativo não dependem deles). PG.23 (10/12/2026): quem processa as vigas de uma planta calcula uma vez e passa a
    `entrada_da_viga`; antes, refeitas a cada viga (OBRA-4: ~270 s de processador no global)."""
    from estructo import planta as pl
    return [f for f in pl.figuras_da_planta(edificio, pavimento_id, "Nenhum") if f.camada == "ativo"]


LARGURA_FORA_DO_EIXO = 0.10          # m: largura do apoio no pilar escolhido fora do eixo (D-3854, RELGER do TQS)
SOBREPOSICAO_MINIMA_PILAR = 0.01   # m, D-1694 = D-1525 da grelha: a largura da viga cobre o pilar ao menos isto


def _vigas_escolhidas_sob_pilar_que_nasce(viga, pavimento, pilares, ja: set[str]) -> list:
    """D-1694 (OBRA-9 R02, VPROT206/207 do TQS apoiadas na VPROT203 e na VPROT201): a viga escolhida como apoio
    (`Viga.apoios`, do LDF) cujo encontro cai num pilar que só NASCE ali (P204) ficava fora: a planta não põe apoio
    de viga dentro de pilar. Sem pilar que passa ou morre no ponto, o apoio na viga escolhida vale."""
    from estructo import planta as pl
    saida = []
    eixo = [tuple(p) for p in viga.pontos]
    for oid in getattr(viga, "apoios", None) or ():
        outra = next((v for v in pavimento.vigas if v.id == oid and v.id != viga.id and len(v.pontos) > 1), None)
        if outra is None or outra.nome in ja:
            continue
        eixo_o = [tuple(p) for p in outra.pontos]
        achado = pl.ponto_de_encontro(eixo, eixo_o)
        if achado is None or any(pl._dentro(achado[0], c) for _n, c in pilares):
            continue
        saida.append((outra.nome, achado[0], outra.b, pl._angulo_no_ponto(eixo_o, achado[0])))
    return saida


DIST_PILAR_DA_VIGA_APOIADA = 1.0   # m, D-1694: pilar da viga apoiada perto do encontro (hipótese)


def _vigas_sob_ponta_no_pilar_que_nasce(edificio, viga, pavimento, pilares, ja: set[str]) -> list:
    """D-2562 (EST-OP-TRANS-5, V6 e V8 da Transição): a viga que TERMINA sobre o meio de outra (T, D-30) no ponto em que
    um pilar nasce em viga apoia na outra, mesmo sem a escolha gravada em `Viga.apoios`: a planta não põe apoio de viga
    dentro de pilar e o vão virava balanço. Mesma regra do pórtico (D-2442). Sem efeito se há pilar que passa ou morre no
    ponto, ou se a outra foi declarada apoiada nesta."""
    from estructo import planta as pl
    from estructo.geometria.solidos import caixa_do_pilar
    nascem = [[tuple(q) for q in caixa_do_pilar(p, p.lances[0])] for p in edificio.pilares
              if p.nasce_em == "Viga" and p.lances and p.nasce_pavimento_id == pavimento.id]
    eixo = [tuple(p) for p in viga.pontos]
    if not nascem or len(eixo) < 2:
        return []
    saida = []
    for ponta in (eixo[0], eixo[-1]):
        if not any(pl._dentro(ponta, c) for c in nascem) or any(pl._dentro(ponta, c) for _n, c in pilares):
            continue
        for outra in pavimento.vigas:
            eixo_o = [tuple(p) for p in outra.pontos]
            if (outra.id == viga.id or outra.nome in ja or len(eixo_o) < 2 or viga.id in (outra.apoios or ())
                    or min(math.dist(ponta, eixo_o[0]), math.dist(ponta, eixo_o[-1])) <= TOL_FACE
                    or not _encosta(eixo_o, ponta)):
                continue
            saida.append((outra.nome, ponta, outra.b, pl._angulo_no_ponto(eixo_o, ponta)))
    return saida


def _toca_laje(viga, pavimento) -> bool:
    """Alguma laje da planta chega ao corpo da viga (a até 5 cm da face, no meio ou nos quartos do eixo)."""
    from estructo.geometria import poligonos as pg
    eixo = [tuple(p) for p in viga.pontos]
    aneis = [[tuple(q) for q in la.contorno] for la in pavimento.lajes if len(la.contorno) > 2]
    limite = float(viga.b) / 2 + 0.05
    for t in (0.25, 0.5, 0.75):
        p = _faixa_no_eixo(eixo, t * sum(_comprimentos(eixo)), t * sum(_comprimentos(eixo)), 0.0)[0]
        for anel in aneis:
            if _dentro(p, anel) or min(pg.distancia_ponto_segmento(p, a, b) for a, b in zip(anel, anel[1:] + anel[:1])) <= limite:
                return True
    return False


def _vigas_nos_cantos(edificio, viga, pavimento, pilares) -> list:
    """D-2708 (V142 da OBRA-2, 14/35 com 21,75 m na ponta do beiral): viga sem pilar e sem viga que a receba, apoiada só
    na laje; as vigas dos cantos é que se apoiam nela (ou o canto não tem escolha). O detalhe vai de um canto ao outro:
    as vigas que passam pelas pontas do eixo entram como apoio, só para os vãos, as faces e a ancoragem. Os esforços são os
    do pórtico, em que a viga continua apoiada na laje. Só a viga de concreto armado moldada no local, encostada em
    laje, com viga não paralela nas duas pontas e sem pilar no corpo; as outras continuam recusadas («A viga não tem
    apoio.»): com uma ponta só, o detalhe sairia como balanço, sem o negativo do vão."""
    from estructo import planta as pl
    from estructo.modelo.pre_moldado import e_misto, e_pre_moldado
    peca = not viga.moldada_no_local if e_misto(edificio) else e_pre_moldado(edificio)            # D-4611
    if el.viga_protendida(viga) or peca or not _toca_laje(viga, pavimento):
        return []
    eixo = [tuple(p) for p in viga.pontos]
    if len(eixo) < 2 or _pilares_no_corpo(viga, pilares):
        return []
    saida, ja = [], set()
    for ponta, vizinho in ((eixo[0], eixo[1]), (eixo[-1], eixo[-2])):
        angulo = math.atan2(vizinho[1] - ponta[1], vizinho[0] - ponta[0])
        achou = False
        for outra in pavimento.vigas:
            eixo_o = [tuple(p) for p in outra.pontos]
            if outra.id == viga.id or outra.id in ja or len(eixo_o) < 2 or not _encosta(eixo_o, ponta):
                continue
            graus = pl._angulo_no_ponto(eixo_o, ponta)
            if abs(math.sin(math.radians(graus) - angulo)) < 1e-3:                      # em prolongamento: não define canto
                continue
            ja.add(outra.id)
            achou = True
            saida.append((outra.nome, ponta, outra.b, graus))
        if not achou:
            return []
    return saida


def _vigas_apoiadas_junto_de_pilar(viga, pavimento, pilares, ja: set[str]) -> list:
    """D-1694 (OBRA-9 R02, VPROT203 do TQS entre a V216 e o P15): a protendida com um apoio só, cruzada por uma viga
    que se apoia nela (escolha do LDF) e que tem um pilar a até `DIST_PILAR_DA_VIGA_APOIADA` do encontro (V216 no P14,
    a 0,27 m): o nó do cruzamento é praticamente fixo e o TQS desenha a outra viga como apoio na elevação dos cabos.
    O encontro vira apoio em viga (hipótese; a grelha do pavimento não muda)."""
    from estructo import planta as pl
    eixo = [tuple(p) for p in viga.pontos]
    saida = []
    for outra in pavimento.vigas:
        if (outra.id == viga.id or outra.nome in ja or len(outra.pontos) < 2
                or viga.id not in (getattr(outra, "apoios", None) or ())):
            continue
        eixo_o = [tuple(p) for p in outra.pontos]
        achado = pl.ponto_de_encontro(eixo, eixo_o)
        if achado is None:
            continue
        s_enc, _ang = posicao_no_eixo(eixo_o, achado[0])
        perto = False
        for _n, c in pilares:
            for s0, s1 in trechos_dentro(eixo_o, c):
                if min(abs(s0 - s_enc), abs(s1 - s_enc)) <= DIST_PILAR_DA_VIGA_APOIADA or s0 <= s_enc <= s1:
                    perto = True
        if perto:
            saida.append((outra.nome, achado[0], outra.b, pl._angulo_no_ponto(eixo_o, achado[0])))
    return saida


def _pilares_no_corpo(viga, pilares) -> list:
    """D-1694 (OBRA-9 R02, VPROT204 do TQS em P23, P9 e P6): pilar que não toca o eixo da viga protendida mas que a
    largura dela cobre pelo menos `SOBREPOSICAO_MINIMA_PILAR` (P9 com a face 1 cm fora do eixo) é apoio, com a mesma
    regra da grelha (D-1525: o pórtico liga a viga ao pilar por trecho rígido na projeção do centro). O apoio vai de
    uma ponta à outra da projeção do pilar no eixo, que contém a estação da grelha (o salto do cortante é a reação).
    Só nas protendidas; a D-286 continua para as vigas de concreto armado."""
    from estructo.geometria import poligonos as pg
    eixo = [tuple(p) for p in viga.pontos]
    if len(eixo) < 2:
        return []
    comprimento = sum(_comprimentos(eixo))
    longo = _prolongado(eixo, EXTENSAO)
    saida = []
    for nome, contorno in pilares:
        if any(s1 - EXTENSAO >= -TOL_FACE and s0 - EXTENSAO <= comprimento + TOL_FACE
               for s0, s1 in trechos_dentro(longo, contorno)):
            continue                                       # já é apoio pelo eixo
        poli = [tuple(q) for q in contorno]
        d = min(pg.distancia_ponto_segmento(q, a, b) for q in poli for a, b in zip(eixo, eixo[1:]))
        if d > float(viga.b) / 2 - SOBREPOSICAO_MINIMA_PILAR:
            continue
        cx, cy = sum(q[0] for q in poli) / len(poli), sum(q[1] for q in poli) / len(poli)
        sc, _ = posicao_no_eixo(eixo, (cx, cy))
        if sc <= TOL_FACE and math.dist((cx, cy), eixo[0]) > float(viga.b) or (
                sc >= comprimento - TOL_FACE and math.dist((cx, cy), eixo[-1]) > float(viga.b)):
            continue                                       # centro além da ponta: pilar só encostado na ponta
        ss = [posicao_no_eixo(longo, q)[0] - EXTENSAO for q in poli]
        s0, s1 = max(min(ss), -EXTENSAO), min(max(ss), comprimento + EXTENSAO)
        if s1 - s0 > TOL:
            saida.append((nome, _faixa_no_eixo(longo, s0 + EXTENSAO, s1 + EXTENSAO)))
    return saida


def _faixa_no_eixo(eixo: Sequence[Ponto], s0: float, s1: float, meia: float = 1e-3) -> list[Ponto]:
    """Retângulo estreito em volta do eixo entre s0 e s1 (para `trechos_dentro` achar o mesmo intervalo)."""
    def ponto(s: float) -> tuple[Ponto, Ponto]:
        acum = 0.0
        pts = [tuple(p) for p in eixo]
        for a, b in zip(pts, pts[1:]):
            c = math.dist(a, b)
            if acum + c >= s - 1e-12 or b == pts[-1]:
                t = 0.0 if c <= 0 else (s - acum) / c
                q = (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)
                return q, (-(b[1] - a[1]) / (c or 1.0), (b[0] - a[0]) / (c or 1.0))
            acum += c
        return pts[-1], (0.0, 1.0)
    (p0, n0), (p1, n1) = ponto(s0), ponto(s1)
    return [(p0[0] - n0[0] * meia, p0[1] - n0[1] * meia), (p1[0] - n1[0] * meia, p1[1] - n1[1] * meia),
            (p1[0] + n1[0] * meia, p1[1] + n1[1] * meia), (p0[0] + n0[0] * meia, p0[1] + n0[1] * meia)]


def entrada_da_viga(edificio, pavimento_id: str, viga_id: str, figuras: list | None = None,
                    continuam: list | None = None, soltas: tuple[float, bool] | None = None) -> VigaEntrada:
    """Entrada da viga `viga_id` do pavimento: pilares que passam ou morrem no nível e que o EIXO da viga atravessa
    ou toca na ponta (hipótese da D-286: pilar que só toca o corpo da viga deslocada não é apoio) e os encontros com
    vigas da planta (`planta.apoios_da_viga`, escolhidos ou propostos, D-30). `figuras`: as de `figuras_ativas` do
    mesmo pavimento, já calculadas (PG.23), e `continuam` os `_pilares_que_continuam` delas; sem elas, calculadas aqui.
    `soltas` (D-3917, `vigas.processamento.regra_das_vigas_soltas`): (folga, desenhado) com que a análise solta as vigas que se cruzam; a que
    ela soltou não entra como apoio, declarada ou proposta. None: entram todas."""
    pavimento = next((p for p in edificio.pavimentos if p.id == pavimento_id), None)
    if pavimento is None:
        raise ErroEntradaViga("Pavimento não encontrado.")
    viga = next((v for v in pavimento.vigas if v.id == viga_id), None)
    if viga is None:
        raise ErroEntradaViga("Viga não encontrada no pavimento.")
    if figuras is None:
        figuras = figuras_ativas(edificio, pavimento_id)
    # D-3133: o pilar de compatibilização que morre na planta não é apoio da viga (nem da grelha), como no TQS
    # (D-3852: a não ser que uma viga da planta o declare como apoio)
    so_compatibilizam = {p.id for p in edificio.pilares if el.so_compatibiliza(pavimento, p)}
    # D-3853: o tirante e o pilar de tração apoiam a viga em que nascem e não a em que morrem
    from estructo.analitico.pilares_nascendo import pendurado_na_viga
    penduram = {p.id for p in edificio.pilares if el.pendura_a_viga(p)}
    so_compatibilizam |= {p.id for p in edificio.pilares if p.id in penduram and pendurado_na_viga(edificio, pavimento, p)}
    # VI.11c3j (22/12/2026, D-2497): com variação de seção, a viga apoia no lance que CHEGA (`contorno_abaixo`), como na
    # grelha e no pórtico; `contornos[0]` é a seção que sobe, desenhada por cima na planta
    pilares = [(f.nome, f.contorno_abaixo or f.contornos[0]) for f in figuras
               if f.tipo == "Pilar" and f.contornos
               and (f.situacao == "passa" or f.situacao == "morre" and f.elemento_id not in so_compatibilizam
                    or f.situacao == "nasce" and f.elemento_id in penduram)]
    pilares += _apoios_na_planta(edificio, pavimento_id)
    fig = next((f for f in figuras if f.tipo == "Viga" and f.elemento_id == viga_id), None)
    por_id = {v.id: v for v in pavimento.vigas}
    vigas = []
    fora = set()
    if soltas is not None:
        from estructo.analitico.pilares_nascendo import apoia_a_planta
        from estructo.analitico.portico import passa_solta
        pilar_de = {p.id: p for p in edificio.pilares}
        da_planta = [(f, f.contorno_abaixo or f.contornos[0]) for f in figuras if f.tipo == "Pilar" and f.contornos and f.elemento_id in pilar_de]
        apoiam = [c for f, c in da_planta
                  if apoia_a_planta(edificio, pavimento, pilar_de[f.elemento_id], f.situacao == "nasce", f.situacao == "morre")]
        nos_encontros = [q for tipo, q, _a in fig.apoios if tipo == "viga"] if fig is not None else []
        fora = {v.nome for v in pavimento.vigas if v.id != viga.id and len(v.pontos) > 1
                and (v.id in (viga.apoios or ()) or any(_encosta(v.pontos, q) for q in nos_encontros))
                and passa_solta(viga, v, soltas[1], soltas[0], [c for _f, c in da_planta], apoiam)}
    if fig is not None:
        for tipo, ponto, angulo in fig.apoios:
            if tipo != "viga":
                continue
            outra = next((v for v in pavimento.vigas if v.id != viga_id and len(v.pontos) > 1
                          and _encosta(v.pontos, ponto)), None)
            if outra is not None and outra.nome not in fora:
                vigas.append((por_id[outra.id].nome, ponto, outra.b, angulo))
    # D-1694 nas protendidas; CAL.3 (D-1738, 11/12/2026) em todas: a viga escolhida como apoio no LDF sob um pilar que
    # só nasce ali (V107/V116 da OBRA-2 na V802, sob o P102) ficava fora e a viga virava balanço de 6,4 m com o
    # positivo de 270 kN·m em reforço; o pórtico já apoiava a viga ali
    vigas += _vigas_escolhidas_sob_pilar_que_nasce(viga, pavimento, pilares, fora | {n for n, *_ in vigas})
    vigas += _vigas_sob_ponta_no_pilar_que_nasce(edificio, viga, pavimento, pilares, {n for n, *_ in vigas})  # D-2562
    declarados = _pilares_alem_da_ponta(edificio, viga, pilares)
    no_corpo = []
    fora_do_eixo = _pilares_declarados_fora_do_eixo(edificio, viga, pilares, declarados)                     # D-3854
    if el.viga_protendida(viga):
        pilares = [*pilares, *(no_corpo := _pilares_no_corpo(viga, pilares))]
        if len(apoios_no_eixo([tuple(p) for p in viga.pontos], pilares, vigas, declarados)) < 2:
            vigas += _vigas_apoiadas_junto_de_pilar(viga, pavimento, pilares, {n for n, *_ in vigas})
    pilares = [*pilares, *(x for x in fora_do_eixo if x[0] not in {n for n, _ in no_corpo})]
    so_na_laje = len(viga.pontos) > 1 and not apoios_no_eixo([tuple(p) for p in viga.pontos], pilares, vigas, declarados)
    if so_na_laje:                                                               # D-2708
        vigas = _vigas_nos_cantos(edificio, viga, pavimento, pilares)
    from estructo.modelo.elementos import secoes_ao_longo, trecho_em, trechos_ao_longo
    furos = []
    for f in getattr(pavimento, "furos_viga", []) or []:
        if f.viga_id == viga_id:
            h_furo = trecho_em(trechos_ao_longo(viga), f.posicao)[1]              # D-411: a altura do trecho do furo
            furos.append(FuroNaViga(f.nome, f.posicao, f.largura, f.altura_efetiva(), f.profundidade_topo(h_furo),
                                    f.formato == "Circular"))
    desniveis = [(s, d) for s, _b, _h, d in trechos_ao_longo(viga)] if el.tem_desnivel_por_trecho(viga) else []
    ent = montar_entrada(viga.id, viga.nome, viga.b, viga.h, [tuple(p) for p in viga.pontos], pilares, vigas,
                         furos, el.viga_protendida(viga), secoes_ao_longo(viga),
                         _pilares_que_continuam(edificio, pavimento_id, figuras) if continuam is None else continuam, desniveis, float(viga.dfs),
                         declarados)
    if so_na_laje:
        ent = dataclasses.replace(ent, avisos=(*ent.avisos, "sem apoio em pilar nem em viga: apoia só na laje. O detalhe "
                                               "vai de um canto ao outro, com os esforços do pórtico (D-2708)."))
    pontas = pontas_nas_vigas([tuple(p) for p in viga.pontos], ent,
                              [(tuple(map(tuple, v.pontos)), v.b) for v in pavimento.vigas
                               if v.id != viga_id and len(v.pontos) > 1])
    if pontas != (0.0, 0.0):
        ent = dataclasses.replace(ent, pontas=pontas)
    ent = em_verdadeira_grandeza(ent, inclinacao_da_viga(viga, ent.comprimento))
    rotulos = el.nomes_exibidos(edificio, pavimento)
    if rotulos:
        ent = dataclasses.replace(ent, rotulos=tuple(sorted(rotulos.items())))
    extras = tuple((float(c["s"]), str(c.get("nome") or "")) for c in getattr(viga, "cortes_extras", None) or ())
    if extras:
        ent = dataclasses.replace(ent, cortes_extras=extras)
    tipo_local = getattr(viga, "acao_local", "Nenhuma") or "Nenhuma"
    if tipo_local != "Nenhuma":                                                  # FR.3a (D-1163)
        ent = dataclasses.replace(ent, acao_local=(tipo_local, float(getattr(viga, "acao_local_inversao", 0.0) or 0.0)))
    return ent


def _pilares_alem_da_ponta(edificio, viga, pilares) -> dict[str, float]:
    """D-3132: {pilar: m da ponta do eixo à face} dos pilares escolhidos como apoio (`Viga.apoios`) que o eixo da viga só
    alcança prolongado, com a mesma regra do pórtico e da grelha."""
    from estructo.analitico.portico import entrada_no_pilar_declarado
    ids = {p.nome: p.id for p in edificio.pilares if p.id in (viga.apoios or ())}
    if not ids or len(viga.pontos) < 2:
        return {}
    eixo = [tuple(p) for p in viga.pontos]
    saida = {}
    for nome, contorno in pilares:
        for s in (0.0, sum(_comprimentos(eixo))):
            if nome in ids and (entra := entrada_no_pilar_declarado(viga, eixo, s, ids[nome], [tuple(q) for q in contorno])):
                saida[nome] = entra[0]
    return saida


def _pilares_declarados_fora_do_eixo(edificio, viga, pilares, alem_da_ponta) -> list:
    """D-3854: o pilar escolhido como apoio (`Viga.apoios`, «P<n>» do LDF) com a seção fora do eixo da viga, que o pórtico
    e a grelha já ligam a ela (D-1857), é apoio também no modelo da viga, com `LARGURA_FORA_DO_EIXO`. O centro do apoio é
    o vértice do eixo ao lado do pilar (o nó do LDF) ou, sem vértice ali, a projeção do centro do pilar. RELGER do TQS
    V25, OBRA-9: V211 (30 × 40, faces do P26 e do P12 a 3 cm e a 1 cm do eixo) com os vãos 0,32 (balanço), 6,75 e 2,10 m,
    e a V207 no P26, todos com largura de apoio 0,10. Sem a escolha, vale a D-286: não é apoio."""
    eixo = [tuple(p) for p in viga.pontos]
    ids = {p.nome for p in edificio.pilares if p.id in (viga.apoios or ())}
    if not ids or len(eixo) < 2:
        return []
    longo, saida = _prolongado(eixo, EXTENSAO), []
    for nome, contorno in pilares:
        if nome not in ids or nome in alem_da_ponta or trechos_dentro(eixo, contorno):
            continue
        poli = [tuple(q) for q in contorno]
        ss = [posicao_no_eixo(eixo, q)[0] for q in poli]
        centro = posicao_no_eixo(eixo, (sum(x for x, _ in poli) / len(poli), sum(y for _, y in poli) / len(poli)))[0]
        vertices = [s for q in eixo[1:-1] if min(ss) - TOL_FACE <= (s := posicao_no_eixo(eixo, q)[0]) <= max(ss) + TOL_FACE]
        s = EXTENSAO + min(vertices, key=lambda v: abs(v - centro), default=centro)
        saida.append((nome, _faixa_no_eixo(longo, s - LARGURA_FORA_DO_EIXO / 2, s + LARGURA_FORA_DO_EIXO / 2)))
    return saida


def pontas_nas_vigas(eixo: Sequence[Ponto], ent: VigaEntrada,
                     outras: Sequence[tuple[Sequence[Ponto], float]]) -> tuple[float, float]:
    """(início, fim) em m: quanto a viga passa de cada ponta do eixo até a face de fora de uma viga de `outras`
    ((eixo, b), ...) cujo corpo contém a ponta, com a ponta sem apoio (o apoio já leva a viga à face de fora dele). O
    TQS desenha a viga até essa face (canto em L, viga que nasce na ponta do balanço); geometria pura, no eixo da ponta."""
    saida = []
    for ponta, (p, q) in ((0, (eixo[0], eixo[1])), (1, (eixo[-1], eixo[-2]))):
        com_apoio = any(a.s0 <= TOL_FACE for a in ent.apoios) if ponta == 0 else \
            any(a.s1 >= ent.comprimento - TOL_FACE for a in ent.apoios)
        comp = math.dist(p, q)
        if com_apoio or comp <= TOL:
            saida.append(0.0)
            continue
        ux, uy = (p[0] - q[0]) / comp, (p[1] - q[1]) / comp           # para fora da viga, na ponta
        melhor = 0.0
        for pts, b in outras:
            for a, c in zip(pts, pts[1:]):
                lc = math.dist(a, c)
                if lc <= TOL:
                    continue
                tx, ty = (c[0] - a[0]) / lc, (c[1] - a[1]) / lc
                nx, ny = -ty, tx
                d = (p[0] - a[0]) * nx + (p[1] - a[1]) * ny            # distância (com sinal) da ponta ao eixo da outra
                t = (p[0] - a[0]) * tx + (p[1] - a[1]) * ty
                un = ux * nx + uy * ny
                if abs(d) > b / 2 + 1e-3 or not -1e-3 <= t <= lc + 1e-3 or abs(un) < 0.3:
                    continue
                ext = (math.copysign(b / 2, un) - d) / un              # até a face do lado de fora
                if 0.0 < ext <= b / abs(un) + 1e-6:
                    melhor = max(melhor, ext)
        saida.append(round(melhor, 4))
    return tuple(saida)


def inclinacao_da_viga(viga, comprimento_planta: float) -> float:
    """Ângulo do eixo (rad, positivo subindo para o último ponto) pelo desnível das pontas: dfs e dfs_fim são
    positivos para baixo, então o eixo sobe quando dfs_fim < dfs."""
    fim = getattr(viga, "dfs_fim", None)
    if fim is None or comprimento_planta <= 0.0:
        return 0.0
    return math.atan2(float(viga.dfs) - float(fim), comprimento_planta)


def em_verdadeira_grandeza(ent: VigaEntrada, alfa: float) -> VigaEntrada:
    """Viga inclinada (rampa, exemplo VR3 do escritório): as abscissas da planta multiplicadas por 1/cos α, para o
    detalhamento em verdadeira grandeza (a face do pilar vertical cortada pelo eixo inclinado também cresce, t/cos α).
    HIPÓTESE da D-417: os esforços vêm da grelha na projeção horizontal (o momento num ponto não muda; a cortante
    vertical ≥ a perpendicular ao eixo, a favor da segurança) e a força normal do trecho inclinado não é considerada
    (o TQS analisa a rampa no pórtico, com flexão composta, docs.tqs.com.br)."""
    if abs(alfa) < 1e-9:
        return ent
    k = 1.0 / math.cos(alfa)
    apoios = tuple(dataclasses.replace(a, s0=a.s0 * k, s1=a.s1 * k) for a in ent.apoios)
    comprimento = ent.comprimento * k
    aviso = (f"{ent.nome}: viga inclinada ({math.degrees(alfa):+.2f}°), detalhada em verdadeira grandeza; esforços da "
             "grelha na projeção horizontal, sem a força normal da rampa (hipótese da D-417).")
    return dataclasses.replace(
        ent, comprimento=comprimento, apoios=apoios, vaos=tuple(vaos_da_viga(comprimento, list(apoios))),
        furos=tuple(dataclasses.replace(f, s=f.s * k) for f in ent.furos),
        secoes=tuple((s0 * k, b, h) for s0, b, h in ent.secoes),
        desniveis=tuple((s0 * k, d) for s0, d in ent.desniveis), inclinacao=alfa, avisos=ent.avisos + (aviso,),
        mesas=tuple((m[0] * k, m[1] * k, *m[2:]) for m in ent.mesas),
        mesas_inf=tuple((m[0] * k, m[1] * k, *m[2:]) for m in ent.mesas_inf),
        lajes_lado=tuple((t[0] * k, t[1] * k, *t[2:]) for t in ent.lajes_lado),
        pontas=tuple(p * k for p in ent.pontas))


def _pilares_que_continuam(edificio, pavimento_id: str, figuras) -> list[str]:
    """Nomes dos pilares que passam pela planta com a mesma seção em cima e embaixo (K144, D-414)."""
    from estructo import planta as pl
    saida = []
    por_id = {p.id: p for p in edificio.pilares}
    for f in figuras:
        if f.tipo != "Pilar" or f.situacao != "passa" or f.elemento_id not in por_id:
            continue
        pilar = por_id[f.elemento_id]
        cima, baixo = pl._lance_que_sobe(edificio, pilar, pavimento_id), pl._lance_que_chega(edificio, pilar, pavimento_id)
        cima, baixo = (cima[1] if cima else None), (baixo[1] if baixo else None)      # D-590
        chave = lambda lc: (round(lc.b, 4), round(lc.h, 4), lc.poligono, lc.abas)
        if cima is not None and baixo is not None and chave(cima) == chave(baixo):
            saida.append(f.nome)
    return saida


def _encosta(eixo: Sequence[Ponto], p: Ponto, tol: float = 1e-3) -> bool:
    s, _ = posicao_no_eixo(eixo, p)
    acumulado = 0.0
    for (a, b), comp in zip(zip(eixo, eixo[1:]), _comprimentos(eixo)):
        if comp > TOL and s <= acumulado + comp + TOL:
            t = (s - acumulado) / comp
            q = (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)
            return math.dist(q, p) <= tol
        acumulado += comp
    return False
