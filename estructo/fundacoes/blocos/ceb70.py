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
- limite Tm = k/γc·(1 − c2/(5·d))·b2·h2·√fck (6.3.2): o fator k e as unidades da tradução são ambíguos (25, 0,25 ou
  0,12; kgf/cm² ou MPa): D-248. Até a resposta, o limite NÃO é calculado e a S2 sai com a demanda e a geometria,
  marcada como pendente. Não se aplica a blocos sobre duas estacas (6.4, último parágrafo).

Um pilar só, estacas verticais. As reações vêm do R2 (bloco rígido) se não forem dadas; Md = momento já de cálculo
(a combinação ELU vem pronta).
"""
from __future__ import annotations

from dataclasses import dataclass, field

from estructo.fundacoes.blocos.bielas import d_linha_padrao
from estructo.fundacoes.blocos.contrato import Bloco, Carregamento
from estructo.fundacoes.blocos.geometria import integrais, recortar
from estructo.fundacoes.blocos.reacoes import ForaDoDominio, ResultadoReacoes, rigido_6gl

FRACAO_S1 = 0.15            # item 3.1: S1 a 0,15·a para dentro da face
LIMITE_D = 1.5              # itens 3.1 e 6.2.1: altura útil ≤ 1,5·c
TRANSVERSAL = 0.2           # item 3.2: 1/5
ALONGADO = 1.5              # item 6.2.2: c > 1,5·b'
CAMPO_MIN, CAMPO_MAX = 0.5, 2.0     # item 1, figs. 1 e 2: ht/2 ≤ c ≤ 2·ht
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
    limite: float | None = None         # Tm (kN); None enquanto a D-248 não for respondida
    pendente: str = "limite Tm pendente da D-248 (fator e unidades da tradução do CEB-70)"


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
    w = bloco.gama * bloco.altura * i.a * carga.fator_peso_proprio
    return w, w * (u[0] * cx + u[1] * cy - s)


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
        perto = any(s + e.diametro / 2 > face + 1e-9 and s - e.diametro / 2 < face + d / 2 - 1e-9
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
        s2s.append(SecaoS2(lado, s2, s2 == face, motivo, ids2, t_est - w2, b2, h2, dd1))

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
    if s2s:
        avisos.append("S2: limite do cortante pendente da D-248; a demanda T2 está calculada")
    return ResultadoCEB70(carga.nome, d, tuple(s1s), tuple(s2s), as_x, as_y, as_x_calc, as_y_calc, tuple(avisos))
