"""Laje nervurada bidirecional moldada no local, com cubetas (fatia 6 de lajes, 22/11/2026). Sem Qt; kN, m (áreas em
cm²).

Cadeia (como a treliçada, `lajes.trelicada`): grelha do pavimento com as linhas nas nervuras (K.3d8b, D-99) →
`esforcos.momentos` (pico por alinhamento = por nervura) → `dimensionar` (nervuras das duas direções, negativos na
capa) → `armar_positivos` (barras por nervura). Hipóteses marcadas na D-500.

Nervura (D-500 itens 1 a 4), NBR 6118:2023:
- seção T da fôrma do catálogo com a capa (`formas_nervura.secao_da_nervura`): hf = capa, h = capa + altura da fôrma;
  alma bw = a menor largura da nervura (embaixo nas cubetas, conservador); largura colaborante 14.6.2.2: bf = bw + 2·b1,
  b1 ≤ 0,5·b2 (b2 = intereixo − bw) e b1 ≤ 0,10·a, com a = l, 0,75·l ou 0,60·l (l = vão entre eixos); bf ≤ intereixo;
- Md da nervura = m·b do alinhamento da grelha (m = M/b por metro, agrupado pelos %M1/%M2 do TQS, D-444; b = largura
  tributária da linha: o intereixo nas nervuras internas e a faixa até a viga nas da borda);
- flexão e mínima pelo motor de vigas (`vigas.flexao`, 17.2 e 17.3.5.2.1 na seção T), CA-50;
- barras por nervura: 1 ou 2 da lista de bitolas (critérios `lajes_nervurada_bitolas` e
  `lajes_nervurada_barras_por_nervura`), a de menor área que basta; duas lado a lado só se cabem na largura de baixo
  com o cobrimento dos dois lados e a folga horizontal de 18.3.2.2 (≥ 2 cm, ≥ φ, ≥ 1,2·dmáx = 2,28 cm com brita 1);
  senão uma sobre a outra, com a folga vertical (≥ 2 cm, ≥ φ, ≥ 0,5·dmáx), e d até o centro das duas;
- as barras da direção de cima apoiam nas da outra direção: d = h − c − φ da de baixo − φ/2 (a direção do menor vão
  fica embaixo, como na maciça);
- cortante, 13.2.4.2 (intereixo ≤ 65 cm: nervura verificada como laje) e 19.4.1: VRd1 = τRd·k·(1,2 + 40·ρ1)·bw·d;
  V da nervura = v·b (v o maior |V| por metro de ELU na face do apoio). V > VRd1: aviso de estribos, que ficam para a
  próxima fatia (D-500 item 5). Intereixo acima de 65 cm: aviso (13.2.4.2 b e c pedem a mesa e as nervuras como vigas).

Negativos (D-500 item 6): na capa, nas vigas de borda, como a treliçada (D-448): seção da nervura com a mesa
tracionada (bw de baixo × h, por intereixo), mínima da Tabela 19.1 com Ac da seção T por metro (0,67·ρmín na borda sem
continuidade), barras pelo motor da maciça.

Rótulo (D-500 item 7, TQS docs id 54330581 e 3898): a faixa conta as nervuras e o texto «C/NERV» substitui o
espaçamento; com duas barras por nervura, «2x8 N1 ø 10 C/NERV C=620» (8 nervuras com 2 barras), como o «2 x 25 P2 6.3
C/NERV C=500» do manual do TQS.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from estructo.lajes import armacao as am
from estructo.lajes import dimensionamento as dm
from estructo.lajes import trelicada as tl
from estructo.vigas import flexao as fx

BITOLAS_PADRAO = (6.3, 8.0, 10.0, 12.5, 16.0, 20.0)
INTEREIXO_LAJE = 0.65            # m, 13.2.4.2 a)
DESLOCAMENTO_VIZINHA = 0.3      # × bw: desenho da barra de uma nervura só junto da laje vizinha, deslocada DENTRO da
                                # nervura (pedido do Eng. Rodrigo, 22/11/2026 19h13 Cuiabá)
DMAX_BRITA = 0.019               # m, brita 1 (hipótese da D-500 item 3)


class ErroNervurada(ValueError):
    pass


@dataclass(frozen=True)
class Arranjo:
    """Barras de uma nervura: n de bitola φ (mm), lado a lado ou uma sobre a outra."""
    n: int
    phi: float
    empilhadas: bool = False

    @property
    def area(self) -> float:
        return self.n * dm.area_barra(self.phi) if self.n else 0.0

    def d_linha(self, cobrimento: float, phi_abaixo: float = 0.0) -> float:
        """m: da face de baixo ao centro das barras (a direção de cima apoia nas barras de baixo, φ_abaixo em mm)."""
        base = cobrimento + phi_abaixo / 1000.0
        if not self.empilhadas:
            return base + self.phi / 2000.0
        av = max(0.02, self.phi / 1000.0, 0.5 * DMAX_BRITA)
        return base + self.phi / 1000.0 + av / 2


def cabem_lado_a_lado(n: int, phi: float, bw: float, cobrimento: float) -> bool:
    """18.3.2.2: n barras de φ (mm) na largura bw (m) com o cobrimento dos dois lados e a folga horizontal
    ah ≥ máx(2 cm; φ; 1,2·dmáx)."""
    if n <= 1:
        return True
    ah = max(0.02, phi / 1000.0, 1.2 * DMAX_BRITA)
    return n * phi / 1000.0 + (n - 1) * ah <= bw - 2 * cobrimento + 1e-9


@dataclass(frozen=True)
class SecaoNervura:
    direcao: str           # da planta: direção das barras (a nervura corre nela)
    bw: float              # m, a menor largura da nervura (alma)
    bw_inferior: float     # m, embaixo
    h: float
    hf: float
    bf: float
    intereixo: float
    area_por_metro: float

    def como_vigota(self) -> tl.SecaoVigota:
        """Para os negativos pelo mesmo motor da treliçada (D-448)."""
        return tl.SecaoVigota(self.bw, self.bw_inferior, self.h, self.hf, self.bf, self.intereixo,
                              self.area_por_metro)


@dataclass
class NervuraDim:
    """Uma nervura (um alinhamento da grelha) da direção."""
    direcao: str
    coord: float           # m, coordenada transversal (y das nervuras em x)
    largura: float         # m, largura tributária da linha da grelha
    md: float              # kN·m na nervura
    combinacao: str
    v: float               # kN na nervura
    d: float               # m
    as_calc: float         # cm²
    as_min: float
    arranjo: Arranjo
    vrd1: float = 0.0
    avisos: list = field(default_factory=list)
    arranjo_detalhado: Arranjo | None = None   # o da faixa em que a nervura entrou (`_grupos`), quando maior

    @property
    def as_necessaria(self) -> float:
        return max(self.as_calc, self.as_min)

    @property
    def ok(self) -> bool:
        return self.arranjo.area >= self.as_necessaria - 1e-9 and self.v <= self.vrd1 + 1e-9


@dataclass
class DimensionamentoNervurada:
    painel: object
    secoes: dict           # direção → SecaoNervura
    nervuras: dict = field(default_factory=dict)       # direção → [NervuraDim] por coordenada
    negativos: list = field(default_factory=list)      # dm.Camada (por metro)
    ordem: tuple = ("x", "y")                          # direção de baixo primeiro
    avisos: list = field(default_factory=list)
    # armadura de mesa na capa (critério do escritório, Eng. Rodrigo, 22/11/2026: cubeta acima de 60 cm), em tela
    mesa: bool = False

    @property
    def ok(self) -> bool:
        return all(n.ok for ns in self.nervuras.values() for n in ns) and all(c.ok for c in self.negativos)


def direcao_da_forma(nervura, direcao: str) -> str:
    """A direção da fôrma das nervuras que correm na `direcao` da planta (fôrma girada 90°: trocam)."""
    girada = round(nervura.angulo / 90.0) % 2 == 1
    return ("y" if direcao == "x" else "x") if girada else direcao


def secao(nervura, painel, direcao: str, continuas: int = 0) -> SecaoNervura:
    """Seção T das nervuras que correm na `direcao` da planta. A fôrma chama de «x» as nervuras que correm em x (o
    intereixo delas é medido em y)."""
    from estructo.modelo.formas_nervura import secao_da_nervura
    s = secao_da_nervura(nervura.forma, direcao_da_forma(nervura, direcao), nervura.capa)
    if s is None:
        raise ErroNervurada(f"a fôrma {nervura.forma.nome} não tem nervura em {direcao}")
    l = painel.vao_x if direcao == "x" else painel.vao_y
    bw = min(s.bw_inferior, s.bw_superior)
    bf = tl.largura_colaborante(bw, s.largura_mesa, tl.distancia_a(l, continuas))
    return SecaoNervura(direcao, bw, s.bw_inferior, s.altura_total, nervura.capa, bf, s.largura_mesa,
                        s.area_por_metro)


def _as_para(md: float, sec: SecaoNervura, d_linha: float, fck: float, fyk: float) -> tuple[float, float]:
    r = fx.dimensionar_md(sec.bw, sec.h, d_linha, fck, max(md, 0.0), fyk, sec.bf, sec.hf)
    if r.armadura_dupla or not math.isfinite(r.as_calc):
        raise ErroNervurada(f"Md = {md:.2f} kN·m por nervura não cabe na seção T de h = {sec.h * 100:g} cm")
    return (float(r.as_calc) if md > 1e-9 else 0.0), float(r.as_min)


def escolher_arranjo(md: float, sec: SecaoNervura, fck: float, cobrimento: float, phi_abaixo: float = 0.0,
                     bitolas=BITOLAS_PADRAO, maximo: int = 2, fyk: float = 500.0) -> tuple[Arranjo, float, float, float]:
    """(arranjo, As calc, As mín, d) da nervura: o de menor área que atende As (calculada com o d do próprio arranjo);
    entre áreas iguais, menos barras."""
    candidatos = []
    for n in range(1, maximo + 1):
        for phi in sorted(bitolas):
            arr = Arranjo(n, phi, not cabem_lado_a_lado(n, phi, sec.bw_inferior, cobrimento))
            dl = arr.d_linha(cobrimento, phi_abaixo)
            if dl >= sec.h - sec.hf / 2:
                continue
            as_c, as_m = _as_para(md, sec, dl, fck, fyk)
            if arr.area >= max(as_c, as_m) - 1e-9:
                candidatos.append((arr.area, n, arr, as_c, as_m, sec.h - dl))
    if not candidatos:
        raise ErroNervurada(f"Md = {md:.2f} kN·m por nervura pede mais que {maximo} barras de até "
                            f"φ{max(bitolas):g}: aumente a altura da laje")
    _a, _n, arr, as_c, as_m, d = min(candidatos, key=lambda c: (round(c[0], 6), c[1]))
    return arr, as_c, as_m, d


def dimensionar(painel, mom, nervura, par: dm.ParametrosLaje, proc=None, continuas: dict | None = None,
                bitolas=BITOLAS_PADRAO, maximo: int = 2) -> DimensionamentoNervurada:
    """Nervuras das duas direções e negativos de borda. `mom`: `esforcos.momentos` da laje; `proc`: a grelha resolvida
    (cortante; None: sem verificação, com aviso). `continuas`: direção → pontas contínuas (largura colaborante)."""
    if nervura is None or nervura.forma.tipo != "bidirecional":
        raise ErroNervurada("só a nervurada bidirecional nesta versão")
    continuas = continuas or {}
    secoes = {d: secao(nervura, painel, d, continuas.get(d, 0)) for d in ("x", "y")}
    baixo = painel.direcao_principal
    res = DimensionamentoNervurada(painel, secoes, ordem=(baixo, "y" if baixo == "x" else "x"))
    for d, s in secoes.items():
        if s.intereixo > INTEREIXO_LAJE + 1e-9:
            res.avisos.append(f"intereixo de {s.intereixo * 100:g} cm em {d} acima de 65 cm: 13.2.4.2 pede a mesa "
                              "e as nervuras verificadas como vigas (fica para a próxima fatia)")
    if proc is None:
        res.avisos.append("cortante das nervuras não verificado (sem a grelha)")
    phi_abaixo = 0.0
    for d in res.ordem:
        sec = secoes[d]
        vs = tl.cortantes(proc, painel, d) if proc is not None else {}
        faixas = sorted(mom.faixas.get(d, []), key=lambda f: f.coord)
        f0, f1 = painel.faces("y" if d == "x" else "x")
        faixas = [f for f in faixas if f0 - 1e-6 < f.coord < f1 + 1e-6]
        g = mom.agrupamentos.get(d)
        zona = {id(f) for f in g.zona_max} if g is not None and g.faixas else None
        lista = []
        for f in faixas:
            m = max(f.m, 0.0) if zona is None else (g.md_zona_max if id(f) in zona else g.md_demais)
            md = m * f.largura
            arr, as_c, as_m, dd = escolher_arranjo(md, sec, par.fck, par.cobrimento, phi_abaixo, bitolas, maximo,
                                                   par.fyk)
            v = vs.get(round(f.coord, 4), 0.0) * f.largura
            n = NervuraDim(d, f.coord, f.largura, md, f.combinacao, v, dd, as_c, as_m, arr)
            n.vrd1 = tl.vrd1(sec.bw, dd, arr.area, par.fck)
            if n.v > n.vrd1 + 1e-9:
                n.avisos.append(f"cortante V = {n.v:.2f} kN > VRd1 = {n.vrd1:.2f} kN na nervura (19.4.1): precisa de "
                                "estribos (ficam para a próxima fatia) ou de mais altura")
            lista.append(n)
            res.avisos += [f"nervura em {d}, {'y' if d == 'x' else 'x'} = {f.coord:.2f} m: {a}" for a in n.avisos]
        if not lista:
            raise ErroNervurada(f"{painel.nome}: nenhuma nervura em {d} na grelha")
        res.nervuras[d] = lista
        phi_abaixo = max(n.arranjo.phi for n in lista)
    if par.negativo_de_borda:
        for d in ("x", "y"):
            for lado in painel.lados_da_direcao(d):
                if painel.apoios[lado].vizinha_id:
                    continue
                res.negativos.append(tl.negativo(painel, lado, d, mom.negativo.get(lado, 0.0),
                                                 secoes[d].como_vigota(), par, borda=True))
    for c in res.negativos:
        res.avisos += [f"{c.papel} {c.lado}: {a}" for a in c.avisos]
    return res


def _grupos(nervuras: list) -> list[list]:
    """Nervuras vizinhas com o mesmo arranjo formam uma faixa (a mesma barra em outra faixa divide a marca). A nervura
    sozinha numa ponta (a da borda, junto da viga) entra na faixa vizinha quando o arranjo dela tem área maior ou igual
    (homogeneização, como o TQS iguala faixas vizinhas; hipótese da D-500 item 9): o desenho não ganha uma faixa de uma
    nervura só e o aço cresce só nela."""
    saida: list = []
    for n in sorted(nervuras, key=lambda x: x.coord):
        if saida and saida[-1][-1].arranjo == n.arranjo:
            saida[-1].append(n)
        else:
            saida.append([n])
    for i in (0, -1):
        if len(saida) > 1 and len(saida[i]) == 1:
            viz = saida[1] if i == 0 else saida[-2]
            if viz[0].arranjo.area >= saida[i][0].arranjo.area - 1e-9:
                n = saida.pop(i)[0]
                n.arranjo_detalhado = viz[0].arranjo
                viz.insert(0 if i == 0 else len(viz), n)
    return saida


def armar_positivos(dim: DimensionamentoNervurada, cobrimento: float, dobra_extremo: bool = True) -> list:
    """`armacao.PosicaoLaje` dos positivos: barras retas de apoio a apoio em cada nervura, como a maciça (ponta na face
    externa da viga menos o cobrimento dela, dobra até o cobrimento de cima nos apoios extremos: a direção de baixo
    h − 2c, a de cima h − 2c − φ da de baixo). Uma faixa por grupo de nervuras vizinhas com o mesmo arranjo: começa
    e acaba nas nervuras das pontas, quantidade = nervuras, `por_nervura` = barras em cada uma. A barra representativa
    fica na nervura mais perto de 1/5 (direção de baixo) ou 4/5 (de cima) da faixa, para as chamadas não se cruzarem."""
    painel = dim.painel
    h = painel.h
    saida = []
    phi_baixo = 0.0
    for i, d in enumerate(dim.ordem):
        e0, e1 = painel.eixos(d)
        la, lb = painel.lados_da_direcao(d)
        apa, apb = painel.apoios[la], painel.apoios[lb]
        a, b = e0 - (apa.b / 2 - apa.cobrimento), e1 + (apb.b / 2 - apb.cobrimento)
        alto = am._cm(h - 2 * cobrimento) if i == 0 else int(math.floor((h - 2 * cobrimento) * 100 - phi_baixo / 10
                                                                       + 1e-6))
        pernas = tuple(alto if dobra_extremo and not painel.apoios[lado].vizinha_id else 0 for lado in (la, lb))
        trechos = [pernas[0], am._cm(b - a), pernas[1]]
        frac = 0.2 if i == 0 else 0.8
        for grupo in _grupos(dim.nervuras[d]):
            arr = max((n.arranjo for n in grupo), key=lambda a: a.area)
            c0, c1 = grupo[0].coord, grupo[-1].coord
            k = min(range(len(grupo)), key=lambda j: abs(grupo[j].coord - (c0 + frac * (c1 - c0))))
            rep = grupo[k].coord
            if apa.vizinha_id:
                # pedido do Eng. Rodrigo (22/11/2026 19h00 Cuiabá): a barra da laje vizinha chega pelo mesmo
                # alinhamento; esta vai para a nervura ao lado (ou, na faixa de uma nervura só, um pouco deslocada no
                # desenho), para as duas não parecerem um ferro único
                if len(grupo) > 1:
                    rep = grupo[k + 1 if k + 1 < len(grupo) else k - 1].coord
                else:
                    # 19h13: fica dentro da nervura, só levemente deslocada para não «emendar» com a vizinha
                    desl = DESLOCAMENTO_VIZINHA * dim.secoes[d].bw
                    rep += desl if rep < 0.5 * sum(painel.eixos("y" if d == "x" else "x")) else -desl

            def pt(u, v):
                return (u, v) if d == "x" else (v, u)
            faixa = am.Faixa([pt(a, rep), pt(b, rep)], pt(0.5 * (a + b), c0), pt(0.5 * (a + b), c1), len(grupo),
                             "", d, d)
            pos = am.PosicaoLaje(0, dm.INFERIOR, dm.INFERIOR, d, arr.phi, dim.secoes[d].intereixo, list(trechos),
                                 [faixa], por_nervura=arr.n)
            igual = next((q for q in saida if (q.direcao, q.bitola, q.trechos, q.por_nervura)
                          == (pos.direcao, pos.bitola, pos.trechos, pos.por_nervura)), None)
            if igual is not None:
                igual.faixas.append(faixa)
            else:
                saida.append(pos)
        phi_baixo = max(n.arranjo.phi for n in dim.nervuras[d])
    return saida
