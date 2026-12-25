"""K.9d3b: as barras das escadas especiais (forma, quantidade, comprimento), a partir do cálculo
(`escadas_especiais.dimensionamento.Resultado`). Sem Qt. Hipóteses na D-2727.

Arranjo:
- cada trecho (lance, patamar) leva a armadura dele inteira e a ancora além da ligação: nenhuma emenda na seção mais carregada;
- nas quinas com o vértice para dentro do concreto a barra acompanha a face; nas quinas reentrantes (a de baixo no topo do 1º
  lance, a de cima no pé do 2º), a barra tracionada segue reta até a outra face e só ali dobra (NBR 6118:2023, 18.2.3);
- ancoragem ℓb inteiro (9.4.2.4), contado da quina ou da face do apoio, sem descontar o aço que sobra; o que não cabe na reta vai na
  perna;
- armadura de cima dos lances: as barras que correm e, nas pontas, as curtas, até o corte do cálculo mais aℓ + ℓb (D-2728);
- transversais dos lances: estribos fechados. Patamar: as barras da direção 2 por fora das da direção 1;
- borda livre: gancho até a outra face;
- comprimentos: soma dos trechos arredondados para cima (rotina de escadas do escritório).

Corte de cada lance em (s, z): s em projeção a partir do primeiro espelho do lance, z a partir do piso de saída dele.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from estructo.aplicacoes import escada_lisa as el
from estructo.aplicacoes.escada_plissada import _comp_estribo
from estructo.escadas_especiais import analise as an
from estructo.escadas_especiais import dimensionamento as di

RECUO_ESTRIBO = 0.05             # m, do primeiro estribo à ligação
BARRA_COMERCIAL = 12.0           # m


class SemArranjo(ValueError):
    """O cálculo não atende ou a barra não cabe; a mensagem vai para a tela."""


@dataclass(frozen=True)
class Apoio:
    """O apoio de uma ponta, no sentido do lance. O padrão é o da janela: a face na ponta e o topo no piso dela. No modelo
    (K.9d5) a viga pode entrar no lance (`dentro`: a ponta no eixo da viga) e ter o topo abaixo do piso (`rebaixo`)."""
    largura: float               # m; na laje, o que há dela para fora da ponta
    altura: float                # m
    dentro: float = 0.0          # m do apoio dentro do lance
    rebaixo: float = 0.0         # m, do piso da ponta ao topo do apoio
    laje: bool = False
    nome: str = ""
    corta: bool = False          # pilar e muro: seguem abaixo do que o corte mostra


APOIO_LAJE, APOIO_VIGA = Apoio(0.30, 0.60), Apoio(0.40, 0.90)


@dataclass
class Barra:
    marca: int
    familia: str
    vista: str                   # "Lance 1", "Lance 2", "Lance", "Patamar", "Viga", "Degrau"
    face: str                    # "inferior", "superior", "" (estribos)
    direcao: int
    bitola: float
    espacamento: float           # m; 0 = avulsas (barras a mais nas bordas)
    quantidade: int
    comprimento_cm: int
    pontos: tuple                # m, a forma no corte
    posicoes: tuple = ()         # m, onde ficam ao longo da distribuição (0 = eixo do lance; no patamar, x ou y da planta)
    grupos: int = 1
    faixa_cm: tuple = ()         # helicoidal: o menor e o maior comprimento


@dataclass
class Armacao:
    escada: an.EscadaEspecial
    resultado: di.Resultado
    apoio: Apoio                 # o do pé; o do topo é o mesmo quando `apoio_topo` não vem
    barras: list[Barra] = field(default_factory=list)
    avisos: list[str] = field(default_factory=list)
    apoio_topo: Apoio | None = None
    direita: bool = False        # o giro: o cálculo é feito com ele para a esquerda e a planta sai espelhada

    def apoios(self, ln: Lance) -> tuple[Apoio | None, Apoio | None]:
        """(no começo, no fim) do lance; None onde há patamar."""
        return (None if ln.patamar_antes else self.apoio, None if ln.patamar_depois else self.apoio_topo or self.apoio)

    def dentro(self, ln: Lance) -> tuple[float, float]:
        """m, em planta, do lance dentro dos apoios do começo e do fim."""
        return tuple(a.dentro if a else 0.0 for a in self.apoios(ln))

    def nova(self, familia, vista, face, direcao, bitola, espacamento, pontos, posicoes, *, quantidade=None, comprimento=None,
             grupos=1, faixa_cm=()) -> Barra | None:
        q = len(posicoes) * grupos if quantidade is None else quantidade
        if not q:
            return None
        pts = tuple((round(x, 6), round(z, 6)) for x, z in pontos)
        c = int(sum(el._trechos(pts)) if comprimento is None else comprimento)
        b = Barra(len(self.barras) + 1, familia, vista, face, direcao, bitola, espacamento, q, c, pts, tuple(posicoes), grupos, faixa_cm)
        self.barras.append(b)
        if max((c, *faixa_cm)) > 100 * BARRA_COMERCIAL:
            self.avisos.append(f"N{b.marca}: mais comprida que a barra de 12 m; preveja a emenda por traspasse fora dos engastes")
        return b

    def da_vista(self, *vistas) -> list[Barra]:
        return [b for b in self.barras if b.vista in vistas]


# ------------------------------------------------------------------------------------------------------- lances em laje
@dataclass(frozen=True)
class Lance:
    """O corte de um lance: degraus, espessura e o que há em cada ponta."""
    nome: str
    n: int
    piso: float
    espelho: float
    h: float
    patamar_antes: float = 0.0   # m, comprimento no sentido do lance; 0 = apoio
    patamar_depois: float = 0.0
    h_patamar: float = 0.0       # m; 0 = `h`
    no_patamar: float = 0.0      # m do fim do lance (o último piso) que já são o patamar (D-3000)

    @property
    def hp(self) -> float:
        return self.h_patamar or self.h

    @property
    def L(self) -> float:
        return self.n * self.piso

    @property
    def H(self) -> float:
        return self.n * self.espelho

    @property
    def tg(self) -> float:
        return self.espelho / self.piso

    @property
    def u(self) -> float:        # 1/cos α
        return math.hypot(1.0, self.tg)

    @property
    def quina(self) -> float:
        """Quanto a quina de baixo fica depois da de cima (m); negativo com o patamar bem mais espesso que o lance."""
        return (self.h * self.u - self.hp) / self.tg


def lances(e: an.EscadaEspecial) -> list[Lance]:
    if e.tipo == "Helicoidal":
        return [Lance("Lance", e.degraus, e.piso, e.espelho, e.espessura)]
    # com `degrau_no_patamar`, o último piso do 1º lance é o começo do patamar e o do 2º entra na chegada: o corte tem n pisos
    dentro, hp = e.piso if e.degrau_no_patamar else 0.0, e.espessura_de("Patamar")
    return [Lance("Lance 1", e.degraus, e.piso, e.espelho, e.espessura, patamar_depois=e.patamar_x - dentro, h_patamar=hp, no_patamar=dentro),
            Lance("Lance 2", e.degraus_2, e.piso, e.espelho, e.espessura, patamar_antes=e.patamar if e.tipo == "Em U" else e.patamar_y,
                  h_patamar=hp)]


def perfil(ln: Lance) -> list[tuple[float, float]]:
    """O concreto do lance com o patamar da ponta, sem os apoios."""
    p, e, h, L, H, q = ln.piso, ln.espelho, ln.h, ln.L, ln.H, ln.quina
    topo = [pt for k in range(ln.n) for pt in ((k * p, k * e), (k * p, (k + 1) * e))] + [(L, H)]
    if ln.patamar_antes:
        topo.insert(0, (-ln.patamar_antes, 0.0))
        fundo_ini = [(q, -ln.hp), (-ln.patamar_antes, -ln.hp)]
    else:
        fundo_ini = [(0.0, -h * ln.u)]
    if ln.patamar_depois:
        fim = [(L + ln.patamar_depois, H), (L + ln.patamar_depois, H - ln.hp), (L + q, H - ln.hp)]
    else:
        fim = [(L, H - h * ln.u)]
    return topo + fim + fundo_ini


def _lb(fck: float, fi: float, alta: bool) -> float:
    """m; `alta`: barra de cima em peça de mais de 30 cm, má aderência (9.3.1)."""
    return el.lb_cm(fck, fi) / 100.0 / (0.7 if alta else 1.0)


def _ma_aderencia(z: float, topo: float, altura: float) -> bool:
    """Trecho horizontal na cota `z` de uma peça com o topo em `topo`, 9.3.1: má fora dos 30 cm de baixo nas peças de menos de
    60 cm, e nos 30 cm de cima nas outras."""
    return z - (topo - altura) > 0.30 + 1e-9 if altura < 0.60 else topo - z < 0.30 - 1e-9


def _no_apoio(ln_pt, sinal: int, piso: float, ap: Apoio, c: float, comp: float, fi: float, recuo: float, nome: str,
              andado: float = 0.0) -> list:
    """Da face do apoio (s, z) para dentro: reta na horizontal e a perna, para baixo se couber, senão para cima. `comp`: ℓb com
    boa aderência; na má, a reta vale 0,7 e a perna, vertical, vale inteira (9.3.1 e 9.3.2.1). `andado`: m em planta que a barra
    já andou da face até `ln_pt`, contados como a reta."""
    s, z = ln_pt
    reto = ap.largura - c - fi / 2000 - recuo - andado
    perna = max(comp - (reto + andado) * (0.7 if _ma_aderencia(z, piso, ap.altura) else 1.0), 10 * fi / 1000)
    x = s + sinal * reto
    if reto > 0 and piso - ap.altura + c + fi / 2000 - 1e-9 <= z <= piso - c:
        if z - perna >= piso - ap.altura + c:
            return [(x, z), (x, z - perna)]
        if z + perna <= piso - c:
            return [(x, z), (x, z + perna)]
    raise SemArranjo(f"{nome}: a ancoragem da barra ø{fi:g} não cabe no apoio de {100 * ap.largura:g} × {100 * ap.altura:g} cm; "
                     "aumente o apoio")


def _resto(comp: float, limite: float, lado: float, fi: float, nome: str, lugar: str = "patamar") -> tuple[float, float]:
    """(reta, perna) de um trecho horizontal com `limite` m até a borda livre; `lado`: a perna máxima. Perna de pelo menos 10·φ,
    se couber."""
    reta = min(comp, limite)
    falta = comp - reta
    if falta > lado + 1e-9:
        raise SemArranjo(f"{nome}: a barra ø{fi:g} não ancora " + ("na laje de apoio" if lugar != "patamar" else
                                                                  "no patamar; aumente o patamar"))
    return reta, min(lado, max(falta, 10 * fi / 1000)) if falta > 1e-9 else 0.0


def quina_da_laje(ln: Lance, ap: Apoio) -> float:
    """m, em planta, da ponta do lance até onde o fundo dele encontra o fundo da laje de apoio; negativo se a laje desce mais."""
    return (ln.h * ln.u - ap.altura - ap.rebaixo) / ln.tg


def barra_do_lance(ln: Lance, face: str, a: float, ap_: float, fi: float, lb: float, apoios: tuple, c: float,
                   alta: bool = False, lb_nec: tuple | None = None, usadas: list | None = None) -> list:
    """A barra do lance, a `a` da face no lance e a `ap_` no patamar. `apoios`: o do começo e o do fim (None: patamar). `lb`
    com boa aderência; `alta`: má no patamar. A laje de apoio recebe a barra como o patamar, com a espessura dela.
    `lb_nec`: o ℓb,nec (9.4.2.5) em cada apoio, usado só onde ℓb inteiro não cabe; `usadas` recebe o nome do apoio."""
    tg, u, h, L, H, q = ln.tg, ln.u, ln.h, ln.L, ln.H, ln.quina
    inf = face == "inferior"
    b0 = -(h - a) * u if inf else -a * u                   # a reta da barra: z = b0 + s·tg
    recuo = 0.0 if not inf else 0.03

    def ponta(pat: float, piso: float, sinal: int, s_face: float, ap: Apoio | None) -> list:
        try:
            return com(lb, pat, piso, sinal, s_face, ap)
        except SemArranjo:
            nec = lb_nec[0 if sinal < 0 else 1] if ap and lb_nec else lb
            if nec >= lb - 1e-9:
                raise
            saida = com(nec, pat, piso, sinal, s_face, ap)
            if usadas is not None:
                usadas.append(ap.nome or ("pé" if sinal < 0 else "topo"))
            return saida

    def na_vertical(lb: float, ap: Apoio, piso: float) -> list:
        """No pé: a barra desce a rampa até junto da face de fora e dobra para baixo dentro da viga; ℓb conta do topo dela."""
        x = max(ap.dentro - ap.largura, 0.0) + c + fi / 2000
        z = b0 + x * tg
        fim = min(z, piso - ap.rebaixo) - lb
        solto = -h * u + (x + c) * tg > -ap.rebaixo         # ali o fundo do lance já está acima do topo da viga
        if solto or x > ap.dentro - c - fi / 2000 or fim < piso - ap.rebaixo - ap.altura + c:
            raise SemArranjo(f"{ln.nome}: a barra ø{fi:g} passa por cima do apoio {ap.nome} de {100 * ap.largura:g} × "
                             f"{100 * ap.altura:g} cm; suba ou aumente o apoio")
        return [(x, fim), (x, z)]

    def com(lb: float, pat: float, piso: float, sinal: int, s_face: float, ap: Apoio | None) -> list:
        """Da ponta para dentro do lance (o último ponto é sobre a reta do lance)."""
        if not pat and not ap.laje:
            s = s_face - sinal * ap.dentro
            f, topo = (s, b0 + s * tg), piso - ap.rebaixo - c - fi / 2000
            andado, fundo = 0.0, piso - ap.rebaixo - ap.altura + c + fi / 2000
            if sinal > 0 and f[1] < fundo:                 # viga baixa no topo: a barra segue a rampa até entrar por cima do fundo dela
                andado = (fundo - f[1]) / tg
                f = (s + andado, fundo)
            if f[1] > topo:
                if sinal > 0:
                    raise SemArranjo(f"{ln.nome}: a armadura de cima passa por cima do apoio {ap.nome}; suba o apoio")
                andado = (f[1] - topo) / tg                # no pé, a rampa desce até caber embaixo do topo da viga
                f = (s - andado, topo)
                if f[0] < 0:                               # a rampa sairia do concreto antes de chegar à viga
                    return na_vertical(lb, ap, piso)
            try:
                return _no_apoio(f, sinal, piso - ap.rebaixo, ap, c, lb, fi, recuo, ln.nome, andado)[::-1] + [f]
            except SemArranjo:
                if sinal > 0 or not andado:
                    raise
                return na_vertical(lb, ap, piso)
        lugar, esp, dq = "patamar", ln.hp, q
        if not pat:                                        # no pé o lance não perde o canto de baixo: a quina é a ponta
            lugar, pat, esp, piso = "laje de apoio", ap.largura - ap.dentro, ap.altura, piso - ap.rebaixo
            dq = max(quina_da_laje(ln, ap), 0.0) if sinal > 0 else 0.0
        # no patamar: a face que a barra encontra. Reentrante embaixo no fim do lance e em cima no começo
        reentra = inf == (sinal > 0)
        z = piso - ap_ if inf == reentra else piso - esp + ap_
        s = (z - b0) / tg
        if ap and sinal < 0 and b0 > piso - (c + fi / 2000) * u + 1e-9:       # no pé, a laje rebaixada: a barra não cobre o canto dela
            raise SemArranjo(f"{ln.nome}: a barra ø{fi:g} passa por cima da laje de apoio {ap.nome}; suba a laje")
        if ap and sinal > 0 and z < H - h * u + c + fi / 2000 - 1e-9:   # no topo, por baixo do fundo do lance
            raise SemArranjo(f"{ln.nome}: a barra ø{fi:g} entra na laje de apoio {ap.nome} por baixo do lance; suba a laje")
        s_quina = s_face + (dq if inf else 0.0)
        andado = sinal * (s - s_quina) * u if reentra else 0.0
        if andado < 0:                                     # a dobra antes da quina: ℓb só conta dela em diante
            andado /= u
        falta = max(0.0, -sinal * (s - s_face)) if ap and not reentra else 0.0        # a dobra ainda no lance: ℓb conta da laje
        comp = max(lb / (0.7 if alta or esp > 0.30 else 1.0) - andado, 10 * fi / 1000) + falta
        limite = sinal * (s_face + sinal * (pat - c - fi / 2000) - s)
        if limite < 0:                                     # a dobra cairia fora do concreto
            raise SemArranjo(f"{ln.nome}: a barra ø{fi:g} não dobra dentro " + ("da laje de apoio" if lugar != "patamar" else
                                                                               "do patamar; aumente o patamar"))
        reta, perna = _resto(comp, limite, esp - 2 * ap_, fi, ln.nome, lugar)
        x = s + sinal * reta
        pts = [(s, z), (x, z)]
        if perna > 1e-6:
            pts.append((x, z + (-perna if z > piso - esp / 2 else perna)))
        return pts[::-1]
    return ponta(ln.patamar_antes, 0.0, -1, 0.0, apoios[0]) + ponta(ln.patamar_depois, H, 1, L, apoios[1])[::-1]


def barra_curta(pontos: list, no_pe: bool, comp: float) -> list:
    """A ponta do pé (ou do topo) de uma barra do lance, com `comp` m na horizontal desde o começo (ou o fim) do lance."""
    k = max(range(len(pontos) - 1), key=lambda i: math.dist(pontos[i], pontos[i + 1]))        # o trecho inclinado
    (s0, z0), (s1, z1) = pontos[k], pontos[k + 1]
    corte = (comp, z0 + (comp - s0) * (z1 - z0) / (s1 - s0))
    return [*pontos[:k + 1], corte] if no_pe else [corte, *pontos[k + 1:]]


def barra_do_patamar(ln: Lance, face: str, a: float, ap_: float, fi: float, lb: float, c: float) -> list:
    """A barra do patamar que entra no lance `ln`: gancho na borda livre, reta no patamar e ℓb depois da quina."""
    tg, u, h, hp, L, H, q = ln.tg, ln.u, ln.h, ln.hp, ln.L, ln.H, ln.quina
    inf = face == "inferior"
    pat, piso, sinal, s_face = (ln.patamar_depois, H, 1, L) if ln.patamar_depois else (ln.patamar_antes, 0.0, -1, 0.0)
    z = piso - hp + ap_ if inf else piso - ap_
    # a face do lance que a barra vai seguir: na quina reentrante, a oposta
    reentra = inf == (sinal > 0)
    segue_cima = (not inf) != reentra
    b0 = -a * u if segue_cima else -(h - a) * u
    s = (z - b0) / tg
    s_quina = s_face + (q if inf else 0.0)
    comp = max(lb - (abs(s - s_quina) if reentra else 0.0), 10 * fi / 1000) + ln.no_patamar * u      # ℓb conta da borda em planta
    s1 = s - sinal * comp / u
    if not c <= s1 <= L - c:
        raise SemArranjo(f"{ln.nome}: a barra ø{fi:g} do patamar não ancora no lance; aumente o lance")
    borda = s_face + sinal * (pat - c - fi / 2000)
    return [(borda, z + (1 if inf else -1) * (hp - 2 * ap_)), (borda, z), (s, z), (s1, b0 + s1 * tg)]


def _laje(arm: Armacao) -> None:
    e, r, par = arm.escada, arm.resultado, arm.resultado.parametros
    c, h, heli = par.cobrimento, e.espessura, e.tipo == "Helicoidal"
    reduzidas: list = []
    for ln in lances(e):
        b, vao = e.largura_de(ln.nome), e.planta_de(ln.nome)       # `vao`: o do cálculo, de que o corte das barras é fração (D-3000)
        trans = r.malha(ln.nome, 2, "inferior")
        ft = trans.bitola
        pat = "Patamar" if ln.patamar_antes or ln.patamar_depois else ""
        dir_pat = 2 if e.tipo == "Em L" and ln.nome == "Lance 2" else 1
        for face in ("inferior", "superior"):
            x = r.malha(ln.nome, 1, face)
            xs, mais = di.barras_da_malha(b, x, c + (ft + x.bitola / 2) / 1000, r.faixa)
            corre = di.corridas(xs, x.passo)
            for nome, fi, s, onde, curta in ((face, x.bitola, x.espacamento * x.passo, [v for v, q in zip(xs, corre) if q], False),
                                             (face, x.bitola, x.espacamento * x.passo, [v for v, q in zip(xs, corre) if not q], True),
                                             (f"{face} borda", x.bitola_extra, 0.0, sorted(mais), x.corte is not None)):
                if not onde:
                    continue
                a = c + (ft + fi / 2) / 1000
                ap_ = a
                if pat and dir_pat == 1:                   # por dentro da direção 2 do patamar
                    chega = "superior" if ln.patamar_depois else "inferior"          # a face do patamar em que a barra termina
                    ap_ = c + (max(ft, r.malha(pat, 2, chega).bitola) + fi / 2) / 1000
                elif pat:
                    ap_ = c + fi / 2000
                lb = _lb(e.fck, fi, False)
                pts = barra_do_lance(ln, face, a, ap_, fi, lb, arm.apoios(ln), c, alta=h > 0.30, usadas=reduzidas,
                                     lb_nec=_lb_nec(arm, ln, x, fi, lb, vao))
                # (nome, forma, o que passa do corte): inteira ou as duas pontas
                partes = [(nome, pts, 0.0)]
                if curta:
                    alem = di.comprimento_alem_do_corte(e, par, fi, ft)
                    vaos = ((True, x.corte[0]), (False, 1 - x.corte[1]))
                    partes = [(f"{nome} {'pé' if no_pe else 'topo'}", barra_curta(pts, no_pe, v * vao + alem / ln.u if no_pe
                                                                                 else vao - v * vao - alem / ln.u), alem)
                              for no_pe, v in vaos if v > 1e-9]
                for nome_, forma, alem in partes:
                    if not heli:
                        arm.nova(nome_, ln.nome, face, 1, fi, s, forma, onde)
                        continue
                    rampa = max(zip(forma, forma[1:]), key=lambda t: math.dist(*t))
                    fora = sum(el._trechos(forma)) - 100 * math.dist(*rampa) + 100 * alem   # as partes nos apoios e o que passa do corte
                    fracao = (rampa[1][0] - rampa[0][0] - alem / ln.u) / ln.L               # do lance, fora o que está nos apoios (K.9d6)
                    ang = e.degraus * e.piso / e.raio
                    comps = [math.ceil(fora + 100 * fracao * math.hypot((e.raio + y) * ang, ln.H) - 1e-6) for y in onde]
                    arm.nova(nome_, ln.nome, face, 1, fi, s, forma, onde, comprimento=math.ceil(sum(comps) / len(comps) - 1e-9),
                             faixa_cm=(min(comps), max(comps)))
        # estribos na perpendicular à rampa; na helicoidal, o espaçamento vale na borda de fora
        comp = math.hypot((e.raio + b / 2) * e.degraus * e.piso / e.raio, ln.H) if heli else ln.L * ln.u
        comp *= max(1 - sum(arm.dentro(ln)) / ln.L, 0.0)                       # os estribos ficam entre as faces dos apoios
        n = 1 + math.ceil((comp - 2 * RECUO_ESTRIBO) / trans.espacamento - 1e-6)
        _estribo(arm, ln.nome, ft, trans.espacamento, n, b - 2 * c, h - 2 * c)
    if reduzidas:
        arm.avisos.append(f"ancoragem em {', '.join(dict.fromkeys(reduzidas))} pela armadura necessária ali (9.4.2.5): a inteira não "
                          "cabe no apoio")
    if e.tipo != "Helicoidal":
        _patamar(arm)


def _lb_nec(arm: Armacao, ln: Lance, x: di.Malha, fi: float, lb: float, vao: float = 0.0) -> tuple | None:
    """ℓb,nec (9.4.2.5) da barra ø`fi` da malha `x` nos apoios do começo e do fim do lance; None sem as As por fila. `vao`: m em planta do
    lance no cálculo; 0 = o do desenho."""
    r = arm.resultado
    if (ln.nome, x.face) not in r.necessarias:
        return None
    return tuple(max(lb * min(1.0, di.as_no_apoio(r, ln.nome, x.face, k == 1, d / (vao or ln.L)) / x.area), 0.3 * lb, 10 * fi / 1000, 0.10)
                 for k, d in enumerate(arm.dentro(ln)))


def _estribo(arm: Armacao, vista: str, fi: float, s: float, n: int, bw: float, hw: float, grupos: int = 1) -> None:
    """Retângulo externo bw × hw (m)."""
    bw, hw = bw - fi / 1000, hw - fi / 1000
    arm.nova("estribo", vista, "", 2, fi, s, [(0.0, 0.0), (bw, 0.0), (bw, hw), (0.0, hw)], (), quantidade=n * grupos,
             comprimento=_comp_estribo(100 * bw, 100 * hw, fi), grupos=grupos)


def _patamar(arm: Armacao) -> None:
    e, r = arm.escada, arm.resultado
    c, b, h, faixa = r.parametros.cobrimento, e.largura, e.espessura_de("Patamar"), r.faixa_de("Patamar")
    l1, l2 = lances(e)
    em_u = e.tipo == "Em U"
    comp = {1: e.patamar_x, 2: e.patamar_y}                 # a planta do patamar: x e y
    for direcao in (1, 2):
        for face in ("inferior", "superior"):
            x = r.malha("Patamar", direcao, face)
            onde_ = comp[3 - direcao]
            xs, mais = di.barras_da_malha(onde_, x, c + x.bitola / 2000, faixa)
            for nome, fi, s, onde in ((face, x.bitola, x.espacamento, xs), (f"{face} borda", x.bitola_extra, 0.0, sorted(mais))):
                # a coordenada na planta: y do patamar começa em −b/2, x no fim do 1º lance
                onde = [v + onde_ / 2 + (-b / 2 if direcao == 1 else e.planta_1) for v in onde]
                if direcao == 1:
                    por_fora = [r.malha("Patamar", 2, face).bitola]
                    if not em_u and face == "inferior":    # em L, as do 2º lance ancoram embaixo, na mesma camada (K.9d6)
                        por_fora += [y.bitola for y in arm.da_vista("Lance 2") if y.familia != "estribo"]
                    ap_ = c + (max(por_fora) + fi / 2) / 1000
                else:
                    ap_ = c + fi / 2000
                lb = _lb(e.fck, fi, h > 0.30)

                def no_lance(ln):
                    a = c + (r.malha(ln.nome, 2, face).bitola + fi / 2) / 1000
                    return barra_do_patamar(ln, face, a, ap_, fi, lb, c)
                sg = 1 if face == "inferior" else -1
                z = -h + ap_ if face == "inferior" else -ap_
                m = comp[direcao] - 2 * c - fi / 1000
                livre = [(-m / 2, z + sg * (h - 2 * ap_)), (-m / 2, z), (m / 2, z), (m / 2, z + sg * (h - 2 * ap_))]
                if direcao == 2:
                    grupos = [(livre, onde, "")] if em_u else [(no_lance(l2), onde, "Lance 2")]
                elif not em_u:
                    grupos = [(no_lance(l1), onde, "Lance 1")]
                else:
                    lado = c + fi / 2000                    # só entra no lance a barra que tem cobrimento na borda dele
                    g1 = [v for v in onde if v <= b / 2 - lado + 1e-9]
                    g3 = [v for v in onde if v >= b / 2 + e.vao_central + lado - 1e-9]
                    grupos = [(no_lance(l1), g1, "Lance 1"), (livre, [v for v in onde if v not in g1 and v not in g3], ""),
                              (no_lance(l2), g3, "Lance 2")]
                for pts, vs, entra in grupos:
                    arm.nova(f"{nome} {entra}".strip(), "Patamar", face, direcao, fi, s, pts, vs)


# ------------------------------------------------------------------------------------------------------ escadas com viga
def topo_da_viga(e: an.EscadaEspecial, s: float) -> float:
    """O topo da viga passa pelo canto de trás das placas: por baixo delas na viga central, por cima no balanço."""
    return s * e.espelho / e.piso - (e.espessura if e.tipo == "Viga central" else 0.0)


def _com_viga(arm: Armacao) -> None:
    e, r, par = arm.escada, arm.resultado, arm.resultado.parametros
    v, dg, cv, c = r.viga, r.degrau, par.cobrimento_viga, par.cobrimento
    fe, hv, bv = v.estribos.phi, e.viga_h, e.viga_b
    tg, L, H = e.espelho / e.piso, e.degraus * e.piso, e.degraus * e.espelho
    u, z0 = math.hypot(1.0, tg), topo_da_viga(e, 0.0)
    ap = arm.apoio

    def corrida(prof: float, fi: float, recuo: float) -> list:
        f0, f1 = (0.0, z0 - prof * u), (L, z0 + L * tg - prof * u)
        lb = _lb(e.fck, fi, False)
        return (_no_apoio(f0, -1, 0.0, ap, cv, lb, fi, recuo, "Viga")[::-1] + [f0, f1]
                + _no_apoio(f1, 1, H, ap, cv, lb, fi, recuo, "Viga"))

    def ys(n: int, fi: float) -> list[float]:
        m = bv / 2 - cv - (fe + fi / 2) / 1000
        return [-m + 2 * m * i / (n - 1) for i in range(n)]
    ds, di_ = cv + (fe + v.bitola_sup / 2) / 1000, hv - cv - (fe + v.bitola_inf / 2) / 1000
    arm.nova("viga inferior", "Viga", "inferior", 1, v.bitola_inf, 0.0, corrida(di_, v.bitola_inf, 0.03), ys(v.n_inf, v.bitola_inf))
    arm.nova("viga superior", "Viga", "superior", 1, v.bitola_sup, 0.0, corrida(ds, v.bitola_sup, 0.0), ys(v.n_sup, v.bitola_sup))
    for i in range(v.n_lat):
        # uma posição por altura: as pernas nos apoios mudam pouco, mas mudam
        prof = ds + (di_ - ds) * (i + 1) / (v.n_lat + 1)
        arm.nova("viga lateral", "Viga", "", 1, v.bitola_lat, 0.0, corrida(prof, v.bitola_lat, 0.015), (-prof, prof))
    n = 1 + math.ceil((L * u - 2 * RECUO_ESTRIBO) / (v.estribos.s / 100) - 1e-6)
    _estribo(arm, "Viga", fe, v.estribos.s / 100, n, bv - 2 * cv, hv - 2 * cv)
    # degraus: vista no sentido da subida, x para a direita de quem sobe, z a partir do topo da placa
    p, l, h, nd = e.piso, di.vao_do_degrau(e), e.espessura, e.degraus
    a = c + (dg.bitola_estribo + dg.bitola / 2) / 1000
    m = p / 2 - c - (dg.bitola_estribo + dg.bitola / 2) / 1000
    onde = tuple(-m + 2 * m * i / (dg.n - 1) for i in range(dg.n))
    onde_i = tuple(-m + 2 * m * i / (dg.n_inf - 1) for i in range(dg.n_inf))
    zi = -h + c + (dg.bitola_estribo + dg.bitola_inf / 2) / 1000
    ponta = bv / 2 + l - c
    if e.tipo == "Balanço":
        # entra na viga até a face de trás, por dentro das barras longitudinais, e desce até ℓb abaixo do topo dela no lado mais
        # baixo do piso, no que couber; ℓb conta da face da viga, com a reta em má aderência
        long_ = max(v.bitola_sup, v.bitola_inf, v.bitola_lat if v.n_lat else 0.0)
        x0 = -bv / 2 + cv + (fe + long_ + dg.bitola / 2) / 1000
        lb = _lb(e.fck, dg.bitola, False)
        perna = min(e.espelho - a + lb, e.espelho + hv * u - cv - fe / 1000 - a - e.piso * tg)
        if perna < e.espelho - a + 10 * dg.bitola / 1000 or 0.7 * (bv / 2 - x0) + perna < lb:
            raise SemArranjo("Degrau: a armadura não ancora na altura da viga; aumente a viga")
        sup, inf = [(ponta, -a), (x0, -a), (x0, -a - perna)], [(x0, zi), (ponta, zi)]
        lados = 1
    else:
        sup, inf, lados = [(-ponta, -a), (ponta, -a)], [(-ponta, zi), (ponta, zi)], 2
    arm.nova("degrau superior", "Degrau", "superior", 2, dg.bitola, 0.0, sup, onde, grupos=nd)
    arm.nova("degrau inferior", "Degrau", "inferior", 2, dg.bitola_inf, 0.0, inf, onde_i, grupos=nd)
    n = 1 + math.ceil((l - RECUO_ESTRIBO - c) / dg.espacamento_estribo - 1e-6)
    _estribo(arm, "Degrau", dg.bitola_estribo, dg.espacamento_estribo, n * lados, p - 2 * c, h - 2 * c, nd)
    if e.tipo == "Viga central":
        _ligacao(arm)


def _ligacao(arm: Armacao) -> None:
    """Viga central: o degrau apoia na viga por uma cunha de concreto; U em volta das barras da viga, do topo da placa até ℓb
    dentro dela, como na espinha de peixe (D-2722): tombamento com a acidental de um lado ou os 2,5 kN na ponta, deslizamento
    com μ = 0,6 e a taxa mínima no comprimento da junta."""
    q = di.ligacao_do_degrau(arm.escada, arm.resultado.parametros)
    if q is None:
        raise SemArranjo("Degrau: a ligação com a viga não cabe; aumente a viga ou o degrau")
    e, par = arm.escada, arm.resultado.parametros
    n, fi, uso = q
    tg = e.espelho / e.piso
    u, larg = math.hypot(1.0, tg), e.viga_b - 2 * par.cobrimento_viga - fi / 1000
    alto = (e.espessura - par.cobrimento - fi / 2000 + e.espelho) / u          # do ramo de cima ao topo da viga, no lado baixo
    lb = _lb(e.fck, fi, False)
    entra = min(lb, e.viga_h - par.cobrimento_viga - fi / 2000 - e.espelho / u)        # todos iguais: limita o do lado alto do piso
    perna = alto + entra
    if entra < max(lb * uso, 0.3 * lb, 10 * fi / 1000, 0.10):                          # ℓb,nec (9.4.2.5)
        raise SemArranjo("Degrau: os U da ligação não ancoram na altura da viga; aumente a viga")
    arm.nova("degrau ligação", "Degrau", "", 2, fi, 0.0, [(-larg / 2, -perna), (-larg / 2, 0.0), (larg / 2, 0.0), (larg / 2, -perna)],
             (), quantidade=n * e.degraus, grupos=e.degraus)


def armar(r: di.Resultado, apoio: Apoio | None = None, apoio_topo: Apoio | None = None) -> Armacao:
    if not r.ok:
        raise SemArranjo("O cálculo não atende: " + "; ".join(r.recusas))
    com_viga = r.escada.tipo in an.COM_VIGA
    arm = Armacao(r.escada, r, apoio or (APOIO_VIGA if com_viga else APOIO_LAJE), apoio_topo=apoio_topo)
    (_com_viga if com_viga else _laje)(arm)
    return arm
