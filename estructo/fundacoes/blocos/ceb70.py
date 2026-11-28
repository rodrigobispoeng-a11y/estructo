"""Q.5b: B2, bloco sobre estacas pelo CEB-70 (seções de referência S1 e S2). Sem Qt; kN, m; armaduras em cm².

Fonte: CEB-FIP, *Bulletin d'Information* n.º 73 (1970), Apêndice 4, "Recomendações especiais para o projeto e execução
de lajes de fundação" (tradução livre de T. A. Macedo, 2023). Os itens citados abaixo são os do apêndice.

Campo de aplicação (item 1, figs. 1 e 2): c = distância da face do pilar ao eixo da estaca mais afastada, por lado.
c < ht/2 em todas as direções: bloco volumétrico, fora do método (recusa). c > 2·ht em algum lado: o bloco se comporta
como viga ou placa (aviso; usar o R3 ou o R4 e a flexão de placa).

S1, armadura inferior (itens 3.1 e 3.2), em cada direção e lado:
- plano vertical a 0,15·a para dentro da face do pilar (a = dimensão do pilar normal à seção), com toda a largura do
  bloco cortada por ele (b1);
- M1 = Σ Ri·(si − s1) das estacas cujo eixo fica além de S1, menos o momento do peso próprio da parte além de S1
  quando as reações o incluem (item 3.2, deduzir o peso do bloco);
- altura útil d1 = min(d, 1,5·c), com c medido da FACE do pilar à estaca mais afastada (item 3.1, fig. 7). A leitura
  da face é a conservadora (c menor que o medido de S1); hipótese marcada;
- As pela flexão simples de viga (NBR 6118:2023, 17.2.2, por `vigas.flexao.dimensionar_md`), largura b1, altura d1;
- a armadura de cada direção vale para o bloco todo (item 4.1, estendida sem redução): a maior dos dois lados;
- armadura de uma direção ≥ 1/5 da outra (item 3.2);
- M1 < 0: armadura superior (item 3.2, fig. 9), apontada como aviso.

S2, força cortante (itens 6.1 a 6.3.2), em cada direção e lado:
- plano vertical a d/2 além da face do pilar; na face se alguma estaca, total ou parcialmente, fica a menos de d/2 da
  face (6.2.3) ou se o bloco é alongado, c > 1,5·b' com b' a largura do bloco na face (6.2.2);
- T2 = Σ Ri das estacas além de S2, menos o peso próprio da parte além de S2 (6.1, componente normal da resultante);
- b2 = b + d (b = dimensão do pilar paralela à seção), limitada à largura do bloco na seção; h2 = min(d, 1,5·d1),
  d1 = distância de S2 ao eixo da estaca mais afastada (6.2.1);
- limite (6.3.2) Tm = 0,25/γc·(1 − c/(5·d))·b2·h2·√fck, fck em MPa, b2 e h2 em m, Tm em MN (× 1000 para kN);
  γc = 1,5, o γb do próprio CEB-FIP 1970 (a NBR 6118:2023, 12.4.1, usa 1,4; 1,5 dá limite menor). Hipótese da
  D-248, a mais conservadora das leituras encontradas: o tradutor do apêndice (Macedo, 2022, dissertação, eq. 6.25, p. 62) escreve o fator como 0,25 com resistência em MPa e resultado
  em MN, mas sob a raiz põe fcd (= fck/γc); aqui o γc fica fora da raiz, como no texto do CEB (25/γb·√R'bk), o que dá
  limite menor. c é a distância da FACE do pilar ao eixo da estaca mais afastada (o texto mede da S2; da face é maior
  e reduz o fator) e d a altura útil. Fator 1 − c/(5·d) ≥ 0. Não se aplica a blocos sobre duas estacas (6.4, último
  parágrafo).
- cortante local junto à estaca (6.4): seção a h1/2 da face da estaca, b2' = h1 + φ da estaca, h2' = h1 = d (altura
  útil, bloco de altura constante). Hipótese conservadora (D-248, pergunta 3; a tradução não dá a direção da seção):
  b2' centrada na estaca e cortada pela borda mais próxima do bloco, b2' = (h1 + φ)/2 + min((h1 + φ)/2, e), com e a
  menor distância do eixo da estaca à borda; R da estaca ≤ Rm = 0,12/γb·b2'·h2'·√fck, nas mesmas unidades e com o mesmo γb = 1,5
  fora da raiz do Tm (a leitura que o Eng. Rodrigo confirmou para o Tm em 15/11/2026, estendida ao Rm pela mesma
  forma da expressão). Verificado em todas as estacas
  (o texto cita as de canto como exemplo). Não se aplica a blocos sobre duas estacas.

Um pilar só, estacas verticais. As reações vêm do R2 (bloco rígido) se não forem dadas; Md = momento já de cálculo
(a combinação ELU vem pronta).
"""
from __future__ import annotations

from dataclasses import dataclass, field

from estructo.fundacoes.blocos.bielas import d_linha_padrao
from estructo.fundacoes.blocos.contrato import Bloco, Carregamento, fator_do_peso
from estructo.fundacoes.blocos.geometria import integrais, recortar
from estructo.fundacoes.blocos.reacoes import ForaDoDominio, ResultadoReacoes, rigido_6gl

FRACAO_S1 = 0.15            # item 3.1: S1 a 0,15·a para dentro da face
LIMITE_D = 1.5              # itens 3.1 e 6.2.1: altura útil ≤ 1,5·c
TRANSVERSAL = 0.2           # item 3.2: 1/5
ALONGADO = 1.5              # item 6.2.2: c > 1,5·b'
CAMPO_MIN, CAMPO_MAX = 0.5, 2.0     # item 1, figs. 1 e 2: ht/2 ≤ c ≤ 2·ht
FATOR_TM = 0.25             # item 6.3.2, com fck em MPa e Tm em MN (hipótese da D-248)
FATOR_RM = 0.12             # item 6.4, mesmas unidades
GAMA_C = 1.5                # γb do CEB-FIP 1970 (hipótese conservadora da D-248; NBR 6118:2023, 12.4.1: 1,4)
HIPOTESE_TM = ("Tm na leitura da D-248 confirmada em 15/11/2026 (0,25/1,5·√fck em MPa, c da face do pilar); b2 "
               "limitado ao bloco e o c do bloco alongado ainda são hipóteses (D-248, pergunta 3)")
HIPOTESE_RM = ("Rm (6.4) na mesma leitura do Tm (0,12/1,5·√fck em MPa), com b2' cortada pela borda mais próxima do "
               "bloco: hipótese conservadora da D-248, pergunta 3")
LADOS = (("+x", (1.0, 0.0)), ("−x", (-1.0, 0.0)), ("+y", (0.0, 1.0)), ("−y", (0.0, -1.0)))


@dataclass(frozen=True)
class SecaoS1:
    lado: str
    posicao: float              # coordenada da seção ao longo da direção do lado (m)
    estacas: tuple[str, ...]    # estacas além da seção
    c: float                    # face do pilar → eixo da estaca mais afastada (m)
    largura: float              # b1 (m)
    d: float                    # altura útil adotada (m)
    d_limitada: bool
    momento: float              # M1 de cálculo (kN·m)
    momento_peso: float         # parcela deduzida do peso próprio (kN·m)
    as_calc: float              # cm²


@dataclass(frozen=True)
class SecaoS2:
    lado: str
    posicao: float
    na_face: bool
    motivo: str                 # "d/2 da face", "estaca a menos de d/2 da face", "bloco alongado"
    estacas: tuple[str, ...]
    cortante: float             # T2 de cálculo (kN)
    b2: float                   # m
    h2: float                   # m
    d1: float                   # S2 → estaca mais afastada (m)
    c: float = 0.0              # face do pilar → eixo da estaca mais afastada (m), usado no fator de Tm
    limite: float = 0.0         # Tm (kN), hipótese da D-248
    hipotese: str = HIPOTESE_TM

    @property
    def taxa(self) -> float:
        if self.limite > 0:
            return self.cortante / self.limite
        return 0.0 if self.cortante <= 1e-9 else float("inf")

    @property
    def atende(self) -> bool:
        return self.cortante <= self.limite + 1e-9


@dataclass(frozen=True)
class CortanteLocal:
    estaca: str
    reacao: float               # R de cálculo da estaca (kN)
    b2: float                   # b2' = h1 + φ (m)
    h2: float                   # h2' = h1 (m)
    limite: float               # Rm (kN)

    @property
    def taxa(self) -> float:
        return self.reacao / self.limite

    @property
    def atende(self) -> bool:
        return self.reacao <= self.limite + 1e-9


@dataclass(frozen=True)
class ResultadoCEB70:
    carregamento: str
    d: float                                    # altura útil do bloco (m)
    s1: tuple[SecaoS1, ...]
    s2: tuple[SecaoS2, ...]                     # vazio em bloco de duas estacas
    as_x: float                                 # cm², barras paralelas a x (seções S1 dos lados ±x)
    as_y: float
    as_x_calc: float
    as_y_calc: float
    avisos: tuple[str, ...] = field(default_factory=tuple)
    local: tuple[CortanteLocal, ...] = ()         # 6.4, vazio em bloco de duas estacas


def _n(v: float, casas: int = 2) -> str:
    return f"{v:.{casas}f}".replace(".", ",")


def _corda(poligono, u, s: float) -> float:
    """Comprimento da reta u·p = s dentro do polígono (soma dos trechos internos)."""
    ts = []
    t = (-u[1], u[0])
    n = len(poligono)
    for k in range(n):
        p, q = poligono[k], poligono[(k + 1) % n]
        fp, fq = u[0] * p[0] + u[1] * p[1] - s, u[0] * q[0] + u[1] * q[1] - s
        if (fp < 0 <= fq) or (fq < 0 <= fp):
            a = fp / (fp - fq)
            x, y = p[0] + a * (q[0] - p[0]), p[1] + a * (q[1] - p[1])
            ts.append(t[0] * x + t[1] * y)
    ts.sort()
    return sum(ts[i + 1] - ts[i] for i in range(0, len(ts) - 1, 2))


def _peso_alem(bloco: Bloco, carga: Carregamento, u, s: float) -> tuple[float, float]:
    """Peso de cálculo da parte do bloco com u·p ≥ s e o seu momento em relação à seção (kN, kN·m)."""
    if not carga.com_peso_proprio:
        return 0.0, 0.0
    parte = recortar(list(bloco.contorno), -u[0], -u[1], -s)
    if len(parte) < 3:
        return 0.0, 0.0
    i = integrais(parte)
    if i.a <= 0:
        return 0.0, 0.0
    cx, cy = i.centroide
    w = bloco.peso_por_volume * bloco.altura * i.a * fator_do_peso(bloco, carga)
    return w, w * (u[0] * cx + u[1] * cy - s)


def limite_tm(b2: float, h2: float, c: float, d: float, fck: float, gama_c: float = GAMA_C) -> float:
    """Tm (kN) do item 6.3.2 na leitura da D-248: 0,25/γc·(1 − c/(5·d))·b2·h2·√fck, fck em MPa, medidas em m."""
    fator = max(0.0, 1.0 - c / (5.0 * d))
    return 1000.0 * FATOR_TM / gama_c * fator * b2 * h2 * fck ** 0.5


def _distancia_borda(poligono, x: float, y: float) -> float:
    """Menor distância do ponto (x, y) aos lados do polígono (m)."""
    menor = float("inf")
    n = len(poligono)
    for k in range(n):
        (ax, ay), (bx, by) = poligono[k], poligono[(k + 1) % n]
        dx, dy = bx - ax, by - ay
        L2 = dx * dx + dy * dy
        t = 0.0 if L2 == 0 else min(1.0, max(0.0, ((x - ax) * dx + (y - ay) * dy) / L2))
        menor = min(menor, ((x - ax - t * dx) ** 2 + (y - ay - t * dy) ** 2) ** 0.5)
    return menor


def limite_rm(b2: float, h2: float, fck: float, gama_c: float = GAMA_C) -> float:
    """Rm (kN) do item 6.4: 0,12/γb·b2'·h2'·√fck, fck em MPa, medidas em m (leitura da D-248)."""
    return 1000.0 * FATOR_RM / gama_c * b2 * h2 * fck ** 0.5


def _as_flexao(b: float, d: float, d_linha: float, md: float, fck: float, fyk: float) -> tuple[float, list[str]]:
    from estructo.vigas import flexao as fx
    if md <= 1e-9:
        return 0.0, []
    r = fx.dimensionar_md(b, d + d_linha, d_linha, fck, md, fyk)
    av = []
    if r.armadura_dupla:
        av.append("x/d acima do limite de ductilidade (14.6.4.3): armadura dupla na flexão do bloco")
    return r.as_calc + r.as_comp, av


def calcular(bloco: Bloco, carga: Carregamento, reacoes: ResultadoReacoes | None = None,
             d_linha: float | None = None) -> ResultadoCEB70:
    if len(bloco.pilares) != 1:
        raise ForaDoDominio("o CEB-70 trata um pilar só; com vários pilares use as bielas e tirantes (B3)")
    if any(abs(e.inclinacao) > 1e-9 for e in bloco.estacas):
        raise ForaDoDominio("o CEB-70 supõe estacas verticais; há estaca inclinada (use as bielas e tirantes, B3)")
    if reacoes is None:
        reacoes = rigido_6gl(bloco, carga)
    dl = d_linha_padrao(bloco) if d_linha is None else d_linha
    d = bloco.altura - dl
    ht = bloco.altura
    pilar = bloco.pilares[0].contorno()
    est = [(e, reacoes.reacao(e.id).normal) for e in bloco.estacas]
    cont = list(bloco.contorno)
    avisos: list[str] = []

    s1s, s2s, cs = [], [], {}
    for lado, u in LADOS:
        proj = [u[0] * x + u[1] * y for x, y in pilar]
        face, a = max(proj), max(proj) - min(proj)
        perp = [-u[1] * x + u[0] * y for x, y in pilar]
        b_pilar = max(perp) - min(perp)
        sp = [(e, r, u[0] * e.x + u[1] * e.y) for e, r in est]
        alem_face = [s - face for _e, _r, s in sp if s > face + 1e-9]
        c = max(alem_face, default=0.0)
        cs[lado] = c

        # S1 (itens 3.1 e 3.2)
        s1 = face - FRACAO_S1 * a
        ids1 = tuple(e.id for e, _r, s in sp if s > s1 + 1e-9)
        m_est = sum(r * (s - s1) for _e, r, s in sp if s > s1 + 1e-9)
        _w, m_peso = _peso_alem(bloco, carga, u, s1)
        m1 = m_est - m_peso
        d1 = min(d, LIMITE_D * c) if c > 0 else d
        b1 = _corda(cont, u, s1)
        as1, av = _as_flexao(b1, d1, dl, m1, bloco.fck, bloco.fyk) if d1 > 0 and b1 > 0 else (0.0, [])
        avisos += [f"S1 {lado}: {a_}" for a_ in av]
        if m1 < -1e-6:
            avisos.append(f"S1 {lado}: momento negativo ({_n(m1)} kN·m), armadura superior (CEB-70, 3.2)")
        s1s.append(SecaoS1(lado, s1, ids1, c, b1, d1, d1 < d - 1e-12, m1, m_peso, as1))

        # S2 (itens 6.1 a 6.2.3)
        if len(bloco.estacas) == 2:
            continue
        perto = any(s + e.extensao(u) > face + 1e-9 and s - e.extensao((-u[0], -u[1])) < face + d / 2 - 1e-9
                    for e, _r, s in sp)
        largura_face = _corda(cont, u, face)
        alongado = c > ALONGADO * largura_face
        if perto:
            s2, motivo = face, "estaca a menos de d/2 da face"
        elif alongado:
            s2, motivo = face, "bloco alongado"
        else:
            s2, motivo = face + d / 2, "d/2 da face"
        ids2 = tuple(e.id for e, _r, s in sp if s > s2 + 1e-9)
        t_est = sum(r for _e, r, s in sp if s > s2 + 1e-9)
        w2, _m = _peso_alem(bloco, carga, u, s2)
        dd1 = max((s - s2 for _e, _r, s in sp if s > s2 + 1e-9), default=0.0)
        b2 = min(b_pilar + d, _corda(cont, u, s2))
        h2 = min(d, LIMITE_D * dd1) if dd1 > 0 else d
        s2s.append(SecaoS2(lado, s2, s2 == face, motivo, ids2, t_est - w2, b2, h2, dd1, c,
                           limite_tm(b2, h2, c, d, bloco.fck)))

    # campo de aplicação (item 1)
    if max(cs.values()) < CAMPO_MIN * ht - 1e-9:
        raise ForaDoDominio(f"c < ht/2 em todas as direções (c máx. = {_n(max(cs.values()))} m, ht = {_n(ht)} m): "
                            "bloco volumétrico, fora do campo do CEB-70")
    for lado, c in cs.items():
        if c > CAMPO_MAX * ht + 1e-9:
            avisos.append(f"{lado}: c = {_n(c)} m > 2·ht = {_n(2 * ht)} m, fora do campo do CEB-70: o bloco se "
                          "comporta como viga ou placa (usar o R3 ou o R4)")

    as_x_calc = max(s.as_calc for s in s1s if s.lado in ("+x", "−x"))
    as_y_calc = max(s.as_calc for s in s1s if s.lado in ("+y", "−y"))
    as_x = max(as_x_calc, TRANSVERSAL * as_y_calc)
    as_y = max(as_y_calc, TRANSVERSAL * as_x_calc)
    if len(bloco.estacas) > 2 and any(e.secao is not None for e in bloco.estacas):
        avisos.append("estaca poligonal: no cortante local (6.4) entra a menor largura da seção no lugar de φ "
                      "(hipótese conservadora da D-251)")
    local = []
    if len(bloco.estacas) > 2:
        for e, r in est:
            meia = (d + e.largura_minima) / 2                # Q.5d2: φ, ou o lado da estaca poligonal (D-251)
            b2l = meia + min(meia, _distancia_borda(cont, e.x, e.y))
            cl = CortanteLocal(e.id, r, b2l, d, limite_rm(b2l, d, bloco.fck))
            local.append(cl)
            if not cl.atende:
                avisos.append(f"Estaca {e.id}: R = {_n(r, 1)} kN > Rm = {_n(cl.limite, 1)} kN (CEB-70, 6.4, cortante "
                              "local): aumentar a altura do bloco")
    if local:
        avisos.append("Cortante local: " + HIPOTESE_RM)
    for t in s2s:
        if not t.atende:
            avisos.append(f"S2 {t.lado}: T2 = {_n(t.cortante, 1)} kN > Tm = {_n(t.limite, 1)} kN (CEB-70, 6.3.2): "
                          "aumentar a altura do bloco")
    if s2s:
        avisos.append("S2: " + HIPOTESE_TM)
    return ResultadoCEB70(carga.nome, d, tuple(s1s), tuple(s2s), as_x, as_y, as_x_calc, as_y_calc, tuple(avisos),
                          tuple(local))
