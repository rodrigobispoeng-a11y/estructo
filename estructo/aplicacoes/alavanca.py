"""P.6a4d2a: posições da viga alavanca e da sapata de divisa, com as regras de detalhamento do SapataCalc
(`sapcalc/desenho_alavanca.armacao_viga`, repositório da família, só leitura). Sem Qt.

Geometria (Bastos, Sapatas de fundação, 2019, 1.10; SapataCalc `alavanca`): x ao longo da viga a partir da borda da
sapata 1 na divisa; o pilar P1 ocupa [f, f + bp1] e o eixo do P2 fica em x = f + bp1/2 + z; a viga vai até a face
de trás do P2 (xend = x_P2 + bp2/2), de altura constante hv e largura bw. A sapata 1 tem B1 na direção da viga, A1
na transversal, altura h1 junto à viga e h0 na borda (inclinada quando h0 < h1).

O arranjo é o do dimensionamento (barras do topo e do fundo, pele, área de costura, estribos dos dois trechos com os
ramos, armadura principal e de distribuição da sapata 1): aqui só o detalhamento, como na sapata (`sapata.py`).

Posições, na ordem do SapataCalc (N1, N2...): topo (pernas descendo até o fundo nas duas pontas: hv − 2c); fundo
(ganchos a 90° subindo, perna max(8ø + D/2 + ø; 10ø) limitada a hv − 2c, NBR 6118:2023 9.4.2.3); pele (as duas
faces, 17.3.5.2.3); costura 0,4·As no trecho da sapata (Bastos, Fig. 1.129: de c até B1 + ℓb, ℓb em má aderência,
9.4.2.4); estribos fechados (bw − 2c × hv − 2c, ganchos a 135°, 9.4.6.1) nos dois trechos; grampos (ramos além de
dois); na sapata 1, a principal paralela a A1 (pernas h0 − 2c na inclinada) e a distribuição paralela a B1.
Medidas externas em cm, cada trecho para cima em cm inteiros (`sapata.arred`).
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field, replace

from estructo.aplicacoes.sapata import (BARRA_COMERCIAL, BITOLAS, Malha, SapataDados, arred, br_num,
                                        gancho_estribo_cm, para_baixo, perna_minima_gancho)
from estructo.concreto import ancoragem as anc
from estructo.desenho.ferros import massa_linear
from estructo.fundacoes import placa_de_base as pb

ACO_ANCORAGEM = {"50A": "CA-50", "60A": "CA-60"}
DMAX_CM = 1.9                  # cm, agregado graúdo (brita 1) da folga livre das pontas (D-151, como o detector)


@dataclass(frozen=True)
class Pilar:
    id: str
    bx: float                      # m, na direção da viga
    by: float                      # m


@dataclass(frozen=True)
class EstribosTrecho:
    s: float                       # m
    ramos: int = 2


@dataclass(frozen=True)
class ArranjoBarras:
    phi: float                     # mm
    n: int
    s: float | None = None         # m (barras distribuídas da sapata 1)


@dataclass(frozen=True)
class AlavancaDados:
    nome: str
    f: float                       # m, da divisa (borda da sapata 1) à face do P1
    p1: Pilar
    p2: Pilar
    z: float                       # m, eixo do P1 ao eixo do P2
    B1: float                      # m, sapata 1 na direção da viga
    A1: float                      # m, transversal
    h1: float                      # m, junto à viga
    h0: float                      # m, na borda (h0 < h1: inclinada)
    bw: float                      # m
    hv: float                      # m
    cobrimento: float              # m
    aco: str = "50A"
    fck: float | None = None       # MPa (ℓb da costura)
    phi_l: float = 16.0            # mm, barras do topo e do fundo
    n_topo: int = 0
    n_fundo: int = 0
    pele: ArranjoBarras | None = None              # n por face
    costura: float = 0.0           # m², 0,4·As no trecho da sapata
    phi_costura: float = 10.0      # mm
    phi_t: float = 8.0             # mm, estribos e grampos
    estribos_sapata: EstribosTrecho | None = None
    estribos_vao: EstribosTrecho | None = None
    principal: ArranjoBarras | None = None
    distribuicao: ArranjoBarras | None = None
    # D-383: True volta às regras do SapataCalc (sem as recomendações adotadas em 15/11/2026)
    compativel_sapatacalc: bool = False
    # MET.20p (D-3556): só do pilar metálico, por nome dele, em m a partir do eixo do pilar (x ao longo da viga): o contorno dos perfis e a placa de base
    perfis: dict = field(default_factory=dict, hash=False)
    placas: dict = field(default_factory=dict, hash=False)
    alem: float = 0.0              # m, quanto a viga passa da face de trás do P2 (metálico: até a borda da sapata dele, embaixo da placa de base)

    def com_os_metalicos(self, outros: AlavancaDados | None) -> AlavancaDados:
        """Com os perfis e as placas de `outros` nos pilares de mesmo nome: a janela não os edita."""
        if outros is None or not outros.perfis:
            return self
        so = lambda dic: {n: v for n, v in dic.items() if n in (self.p1.id, self.p2.id)}  # noqa: E731
        return replace(self, perfis=so(outros.perfis), placas=so(outros.placas), alem=outros.alem if self.p2.id in outros.perfis else 0.0)

    def do_pilar(self, pilar: Pilar) -> tuple[list, list]:
        """(contornos dos perfis, placas) do pilar metálico, com x a partir da divisa; vazios no de concreto."""
        x = self.x_p1 if pilar is self.p1 else self.x_p2
        return ([[(u + x, v) for u, v in c] for c in self.perfis.get(pilar.id, ())],
                [q.levar(lambda c: (c[0] + x, c[1])) for q in self.placas.get(pilar.id, ())] if pilar.id in self.perfis else [])

    @property
    def x_p1(self) -> float:
        return self.f + self.p1.bx / 2

    @property
    def x_p2(self) -> float:
        return self.x_p1 + self.z

    @property
    def xend(self) -> float:
        return self.x_p2 + self.p2.bx / 2 + self.alem

    @property
    def inclinada(self) -> bool:
        return self.h0 < self.h1 - 1e-9


@dataclass
class PosicaoAlavanca:
    """Barras iguais de uma posição (cm, mm), como o SapataCalc."""
    nome: str
    elemento: str                  # "Viga alavanca" | "Sapata de divisa"
    tipo: str                      # topo | fundo | pele | costura | estribo | grampo | principal | distribuicao
    phi: float
    quantidade: int
    segmentos: list                # cm: [perna, reta, perna] | [reta] | [b, h] (estribo) | [h] (grampo)
    descricao: str
    espacamento: float | None = None
    gancho: int = 0                # cm, cada gancho do estribo e do grampo
    zonas: list | None = None      # estribos: [(n, s cm, x0, x1)]
    coordenadas: list | None = None

    @property
    def comprimento(self) -> int:
        if self.tipo == "estribo":
            b, h = self.segmentos
            return 2 * (b + h) + 2 * self.gancho
        if self.tipo == "grampo":
            return self.segmentos[0] + 2 * self.gancho
        return sum(self.segmentos)

    @property
    def massa(self) -> float:
        """kg, nominal (NBR 7480), sem perdas."""
        return self.quantidade * self.comprimento / 100.0 * massa_linear(self.phi)

    @property
    def rotulo(self) -> str:
        s = (f" C/{int(math.floor(self.espacamento + 1e-6))}"
             if self.espacamento and self.tipo in ("principal", "distribuicao") else "")
        return f"{self.quantidade} {self.nome} φ {br_num(self.phi, 1)}{s} C={self.comprimento}"


def _positivo(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) and v > 0


def _nominal(phi, aco) -> bool:
    return _positivo(phi) and any(abs(phi - b) < 1e-9 for b in BITOLAS.get(aco, ()))


def _inteiro(n, minimo=0) -> bool:
    return isinstance(n, int) and not isinstance(n, bool) and n >= minimo


def validar(d: AlavancaDados) -> list[str]:
    erros = []
    if not (isinstance(d.nome, str) and d.nome.strip()):
        erros.append("nome deve ser texto não vazio")
    for nome in ("z", "B1", "A1", "h1", "h0", "bw", "hv", "cobrimento"):
        if not _positivo(getattr(d, nome)):
            erros.append(f"{nome} deve ser positivo")
    if not (isinstance(d.f, (int, float)) and math.isfinite(d.f) and d.f >= 0):
        erros.append("f (da divisa à face do P1) deve ser zero ou positivo")
    for p in (d.p1, d.p2):
        if not (isinstance(p, Pilar) and isinstance(p.id, str) and p.id.strip() and _positivo(p.bx)
                and _positivo(p.by)):
            erros.append("pilares: nome e lados positivos")
    if d.aco not in BITOLAS:
        erros.append("aço deve ser 50A ou 60A")
    if not (isinstance(d.alem, (int, float)) and math.isfinite(d.alem) and d.alem >= 0):
        erros.append("a viga não pode acabar antes da face de trás do P2")
    if not {*d.perfis, *d.placas} <= {d.p1.id, d.p2.id}:
        erros.append("perfis e placas de base: só do P1 e do P2")
    if erros:
        return erros
    if d.h0 > d.h1:
        erros.append("h0 não pode passar de h1")
    if d.hv < d.h1 - 1e-9:
        erros.append("a viga tem de ter hv ≥ h1 (base no nível da base da sapata 1)")
    if d.f + d.p1.bx > d.B1 + 1e-9:
        erros.append("o P1 tem de caber em B1")
    if d.z <= d.B1 - d.x_p1:
        erros.append("o P2 tem de ficar além da sapata 1")
    if d.bw > d.A1:
        erros.append("bw não pode passar de A1")
    if 2 * d.cobrimento >= min(d.bw, d.h0):
        erros.append("cobrimento deve ser menor que a metade de bw e de h0")
    if not (_nominal(d.phi_l, d.aco) and _nominal(d.phi_t, d.aco) and _nominal(d.phi_costura, d.aco)):
        erros.append(f"bitolas da viga devem ser nominais do {d.aco} (NBR 7480)")
    if not (_inteiro(d.n_topo) and _inteiro(d.n_fundo)):
        erros.append("barras do topo e do fundo: quantidade inteira")
    if not (isinstance(d.costura, (int, float)) and math.isfinite(d.costura) and d.costura >= 0):
        erros.append("costura: área zero ou positiva (m²)")
    elif d.costura > 0 and not _positivo(d.fck):
        erros.append("costura: informe o fck (ℓb em má aderência, 9.4.2.4)")
    for nome in ("estribos_sapata", "estribos_vao"):
        e = getattr(d, nome)
        if not (isinstance(e, EstribosTrecho) and _positivo(e.s) and _inteiro(e.ramos, 2)):
            erros.append(f"{nome}: espaçamento positivo e 2 ramos ou mais")
        elif _positivo(d.phi_t) and e.s <= d.phi_t / 1000 + 1e-12:
            # limite físico, não de norma: a s ≤ ø os estribos se tocam (revisão do P.6a4d2a; o arquivo não pode
            # pedir milhões de estribos)
            erros.append(f"{nome}: espaçamento maior que a bitola do estribo (a {br_num(e.s * 100, 2)} cm eles se "
                         "tocam)")
    for nome, minimo in (("pele", 1), ("principal", 1), ("distribuicao", 1)):
        a = getattr(d, nome)
        if a is None:
            continue
        if not (isinstance(a, ArranjoBarras) and _nominal(a.phi, d.aco) and _inteiro(a.n, minimo)
                and (nome == "pele" or _positivo(a.s))):
            erros.append(f"{nome}: bitola nominal, quantidade inteira" + ("" if nome == "pele" else " e espaçamento"))
    if d.principal is not None and not erros:
        a = d.principal
        c, ult = d.cobrimento * 100, d.cobrimento * 100 + a.phi / 20 + (a.n - 1) * a.s * 100
        if ult + a.phi / 20 > d.B1 * 100 - c + 1e-6:
            erros.append("principal: as barras a s não cabem em B1")
    if d.distribuicao is not None and not erros:
        a = d.distribuicao
        if (a.n - 1) * a.s * 100 + a.phi / 10 > (d.A1 - 2 * d.cobrimento) * 100 + 1e-6:
            erros.append("distribuição: as barras a s não cabem em A1")
    return erros


def _zonas_estribos(d: AlavancaDados, s1: float, s2: float, phi_t: float, dentro: float = 0.0) -> tuple:
    """cm: (x do trecho da sapata, x além dela). No primeiro, de c + ø/2 a B1 com n1 = ⌈L1/s1⌉ + 1 redistribuídos;
    no segundo, de B1 (exclusive) a xend − c − ø/2 com n2 = ⌈L2/s2⌉ (SapataCalc _zonas_estribos). `dentro` (cm): o
    1º e o último estribo entram mais isso (D-383: por dentro das pernas do topo)."""
    c, B1, xend = d.cobrimento * 100, d.B1 * 100, d.xend * 100
    x0 = c + phi_t / 20 + dentro
    L1 = max(B1 - x0, 0.0)
    n1 = int(math.ceil(L1 / s1 - 1e-9)) + 1
    z1 = [x0 + i * L1 / (n1 - 1) for i in range(n1)] if n1 > 1 else [x0]
    x1 = xend - c - phi_t / 20 - dentro
    L2 = max(x1 - B1, 0.0)
    n2 = int(math.ceil(L2 / s2 - 1e-9)) if L2 > 1e-6 else 0
    z2 = [B1 + (i + 1) * L2 / n2 for i in range(n2)]
    return z1, z2


def lb_costura_cm(d: AlavancaDados, phi: float) -> float:
    """cm: ℓb básico (9.4.2.4) da costura em má aderência (a meia altura da viga; η2 = 0,7, 9.3.2.1)."""
    return anc.lb(d.fck, phi, ACO_ANCORAGEM[d.aco], boa_aderencia=False) / 10.0


@dataclass(frozen=True)
class Geometria:
    """D-383 (recomendações adotadas em 15/11/2026, aguardam o Eng. Rodrigo), cm:
    - `apoio`: a armadura da viga apoia na malha das sapatas (a maior espessura entre a malha da sapata de divisa,
      ø da principal + ø da distribuição, e a da sapata do P2, ø_x + o maior ø da 2ª camada): os estribos e o fundo
      sobem isso na viga inteira, e a altura útil cai o mesmo;
    - `ponta`: x (da face da ponta) onde começam o fundo, a pele e a costura, por dentro das pernas do topo com folga
      livre max(2 cm; ø_l; 1,2·dmax) (NBR 6118:2023 18.3.2.2): c + ø_l + folga;
    - `dentro`: o 1º e o último estribo entram além da dobra do gancho do topo (D-550, antes ø_l).
    No modo SapataCalc, tudo zero e `ponta` = c."""
    apoio: float = 0.0
    ponta: float = 0.0
    dentro: float = 0.0
    novo: bool = False


def geometria(d: AlavancaDados, d2=None, compativel_sapatacalc: bool | None = None) -> Geometria:
    compat = d.compativel_sapatacalc if compativel_sapatacalc is None else compativel_sapatacalc
    c = d.cobrimento * 100
    if compat:
        return Geometria(0.0, c, 0.0, False)
    t1 = (d.principal.phi + d.distribuicao.phi) / 10 if d.principal and d.distribuicao else (
        (d.principal or d.distribuicao).phi / 10 if (d.principal or d.distribuicao) else 0.0)
    t2 = 0.0
    if d2 is not None:
        ms = d2.malhas
        segunda = [ms["inferior_y"].phi] if "inferior_y" in ms else []
        segunda += [f.phi for f in d2.faixas.values()]
        t2 = ((ms["inferior_x"].phi if "inferior_x" in ms else 0.0) + max(segunda or [0.0])) / 10
    pl = d.phi_l / 10
    # D-550 (opção A do Eng. Rodrigo, 23/11/2026): o 1º e o último estribo saem da dobra do gancho do topo, para a
    # ponta do gancho de 135° do estribo não entrar nela: eixo do estribo além do fim do arco da dobra (eixo da perna
    # c + ø_l/2 mais o raio no eixo r = D/2 + ø_l/2, D da Tabela 9.2 da NBR 6118:2023) com o raio do envolvente do
    # estribo (1,15·øt/2, D-150). `dentro` conta a partir de c + øt/2.
    from estructo.desenho.barra import pino_minimo
    r = ((pino_minimo(d.phi_l, d.aco, "longitudinal") or 5.0 * d.phi_l) + d.phi_l) / 20.0
    x0 = c + d.phi_t / 20.0 + max(pl, pl / 2.0 + r + 1.15 * d.phi_t / 20.0 - d.phi_t / 20.0)
    dentro = math.ceil(x0 * 2.0 - 1e-9) / 2.0 - c - d.phi_t / 20.0     # posição do 1º estribo arredondada a 0,5 cm
    # folga livre horizontal max(2 cm; ø; 1,2·dmax) (NBR 6118:2023 18.3.2.2), dmax 19 mm (brita 1, D-151)
    return Geometria(max(t1, t2), c + pl + max(2.0, pl, 1.2 * DMAX_CM), dentro, True)


def costura_nos_vaos(base: float, altura: float, n_pele: int, nf: int, zmin: float) -> list | None:
    """Alturas da costura (unidade de `base`) nos vãos da pele, distribuída por igual e simétrica na altura (Eng.
    Rodrigo, 21/11/2026): os meios dos n_pele + 1 vãos, de cima para baixo, e o vão i = round((i + ½)·G/nf − ½).
    None se duas caem no mesmo vão ou alguma fica abaixo de `zmin` (a ponta da perna do fundo mais a folga)."""
    g = n_pele + 1
    meios = sorted((base + (k + 0.5) * altura / g for k in range(g)), reverse=True)
    if nf < 1 or nf > g:
        return None
    zs = {meios[min(g - 1, round((i + 0.5) * g / nf - 0.5))] for i in range(nf)}
    if len(zs) < nf or min(zs) < zmin - 1e-9:
        return None
    return sorted(zs)


def zmin_costura(base: float, phi_l: float, perna_fundo: float, phi_c: float) -> float:
    """m: menor altura da costura acima da ponta da perna do fundo (gancho na sapata de divisa): a ponta (base − øl/2 +
    perna), os raios das duas barras e a folga vertical da NBR 6118:2023 18.3.2.2 (`espacamento_minimo`)."""
    from estructo.colisao.ocorrencias import espacamento_minimo
    return (base - phi_l / 2000 + perna_fundo + (phi_l + phi_c) / 2000
            + espacamento_minimo(max(phi_l, phi_c), True))


def detalhar(d: AlavancaDados, d2=None, compativel_sapatacalc: bool | None = None) -> tuple[list, list]:
    """(posições, avisos). `d2`: a sapata do P2 (a malha dela entra no apoio da viga, D-383)."""
    erros = validar(d)
    if erros:
        raise ValueError("; ".join(erros))
    g = geometria(d, d2, compativel_sapatacalc)
    c = d.cobrimento * 100
    hv, bw, xend, B1, A1 = d.hv * 100, d.bw * 100, d.xend * 100, d.B1 * 100, d.A1 * 100
    pt = d.phi_t / 10
    out: list = []

    def novo(**kw):
        out.append(PosicaoAlavanca(nome=f"N{len(out) + 1}", **kw))

    reta = arred(xend - 2 * c)
    # D-383: o que fica por dentro das pernas do topo (fundo, pele, costura) começa em `ponta`, reta para baixo
    reta_dentro = para_baixo(xend - 2 * g.ponta) if g.novo else reta
    # D-383: entre o estribo de cima e o de baixo, este apoiado na malha das sapatas
    vertical = hv - 2 * c - (2 * pt + g.apoio if g.novo else 0.0)
    if d.n_topo:
        perna = para_baixo(vertical) if g.novo else arred(hv - 2 * c)
        novo(elemento="Viga alavanca", tipo="topo", phi=d.phi_l, quantidade=d.n_topo, segmentos=[perna, reta, perna],
             descricao=f"Barras do topo, da divisa ao {d.p2.id}, pernas descendo até o fundo nas duas pontas")
    if d.n_fundo:
        pm = perna_minima_gancho(d.phi_l, d.aco) or 0.0
        if g.novo:
            perna = arred(max(pm, d.phi_l))
            perna = perna if perna <= vertical + 1e-6 else para_baixo(vertical)
        else:
            perna = arred(min(max(pm, d.phi_l), hv - 2 * c))          # max(8ø + D/2 + ø; 10ø), ø em cm × 10 = phi mm
        novo(elemento="Viga alavanca", tipo="fundo", phi=d.phi_l, quantidade=d.n_fundo,
             segmentos=[perna, reta_dentro, perna], descricao="Barras do fundo, ganchos a 90° subindo")
        perna_fundo = perna / 100
    if d.pele is not None:
        novo(elemento="Viga alavanca", tipo="pele", phi=d.pele.phi, quantidade=2 * d.pele.n, segmentos=[reta_dentro],
             descricao=f"Armadura de pele, {d.pele.n} por face (17.3.5.2.3)")
    if d.costura > 0:
        def por_face(phi):
            return max(1, int(math.ceil(d.costura / 2 / (math.pi * (phi / 1000) ** 2 / 4) - 1e-9)))
        phi_c = d.phi_costura
        nf = por_face(phi_c)
        if g.novo and d.pele is not None and d.n_fundo:
            # Eng. Rodrigo (21/11/2026): costura simétrica nos vãos da pele; se a simétrica cai no gancho do fundo,
            # menos barras por face com bitola maior (área ≥ a de cálculo) até caber acima dele
            cm_, pt_, pl_ = d.cobrimento, d.phi_t / 1000, d.phi_l / 1000
            base = cm_ + g.apoio / 100 + pt_ + pl_
            altura = d.hv - cm_ - pt_ - pl_ - base
            if costura_nos_vaos(base, altura, d.pele.n, nf,
                                zmin_costura(base, d.phi_l, perna_fundo, phi_c)) is None:
                for k in range(nf - 1, 0, -1):
                    cand = [b for b in sorted(BITOLAS[d.aco]) if b >= phi_c - 1e-9 and por_face(b) <= k]
                    if cand and costura_nos_vaos(base, altura, d.pele.n, k,
                                                 zmin_costura(base, d.phi_l, perna_fundo, cand[0])) is not None:
                        phi_c, nf = cand[0], k
                        break
        if g.novo:
            comp = para_baixo(min(B1 + lb_costura_cm(d, phi_c), xend - g.ponta) - g.ponta)
        else:
            comp = arred(min(B1 + lb_costura_cm(d, phi_c), xend - c) - c)
        novo(elemento="Viga alavanca", tipo="costura", phi=phi_c, quantidade=2 * nf, segmentos=[comp],
             descricao=(f"Costura 0,4·As = {br_num(d.costura * 1e4, 2)} cm² no trecho da sapata de divisa (Bastos, "
                        f"Fig. 1.129), {nf} por face, de c até B1 + ℓb"))
    e1, e2 = d.estribos_sapata, d.estribos_vao
    z1, z2 = _zonas_estribos(d, e1.s * 100, e2.s * 100, d.phi_t, g.dentro)
    geo = g
    g = arred(gancho_estribo_cm(d.phi_t, d.aco))
    hb, hh = arred(bw - 2 * c), (para_baixo(hv - 2 * c - geo.apoio) if geo.novo else arred(hv - 2 * c))
    zonas = [(len(z1), e1.s * 100, z1[0], z1[-1])] + ([(len(z2), e2.s * 100, z2[0], z2[-1])] if z2 else [])
    novo(elemento="Viga alavanca", tipo="estribo", phi=d.phi_t, quantidade=len(z1) + len(z2), segmentos=[hb, hh],
         gancho=g, zonas=zonas, coordenadas=z1 + z2,
         descricao=(f"Estribos fechados: {len(z1)} c/ {br_num(e1.s * 100, 0)} em [0, B1] e {len(z2)} c/ "
                    f"{br_num(e2.s * 100, 0)} além da sapata"))
    ng = len(z1) * max(e1.ramos - 2, 0) + len(z2) * max(e2.ramos - 2, 0)
    if ng:
        novo(elemento="Viga alavanca", tipo="grampo", phi=d.phi_t, quantidade=ng, segmentos=[hh], gancho=g,
             descricao=(f"Grampos (ramos suplementares): {max(e1.ramos - 2, 0)} por estribo em [0, B1], "
                        f"{max(e2.ramos - 2, 0)} além"))
    if d.principal is not None:
        a = d.principal
        s = a.s * 100
        pk = (para_baixo if geo.novo else arred)((d.h0 if d.inclinada else d.h1) * 100 - 2 * c)   # D-382 e D-383
        novo(elemento="Sapata de divisa", tipo="principal", phi=a.phi, quantidade=a.n,
             segmentos=[pk, arred(A1 - 2 * c), pk], espacamento=s,
             coordenadas=[c + a.phi / 20 + i * s for i in range(a.n)],
             descricao="Armadura principal paralela a A1, distribuída em B1")
    if d.distribuicao is not None:
        a = d.distribuicao
        s = a.s * 100
        novo(elemento="Sapata de divisa", tipo="distribuicao", phi=a.phi, quantidade=a.n,
             segmentos=[arred(B1 - 2 * c)], espacamento=s,
             coordenadas=[-A1 / 2 + c + a.phi / 20 + i * s for i in range(a.n)],
             descricao="Armadura de distribuição paralela a B1, distribuída em A1")
    avisos = []
    if not (d.n_topo or d.n_fundo):
        avisos.append("Viga alavanca sem barras do topo nem do fundo: confira o dimensionamento.")
    if d.distribuicao is not None and d.principal is None:
        avisos.append("Sapata de divisa com a armadura de distribuição e sem a principal: confira o dimensionamento.")
    avisos += [f"{p.nome}: C = {p.comprimento} cm passa da barra comercial de 12 m; emendas por traspasse não "
              "detalhadas." for p in out if p.comprimento > BARRA_COMERCIAL + 1e-6]
    if geo.novo:
        avisos.append("Hipótese da D-383, aguardando o Eng. Rodrigo: fundo, pele, costura e o 1º estribo por dentro "
                      "das pernas do topo; perna do topo até o estribo de baixo; armadura da viga apoiada na malha das "
                      f"sapatas, {br_num(geo.apoio, 2)} cm acima do cobrimento (a altura útil cai o mesmo: confira o "
                      "dimensionamento).")
    return out, avisos


# P.6a4d2b: gravação no documento (aplicação "alavanca"), como `sapata.para_dict`
CAMPOS_DADOS = ("nome", "f", "z", "B1", "A1", "h1", "h0", "bw", "hv", "cobrimento", "aco", "fck", "phi_l", "n_topo",
                "n_fundo", "costura", "phi_costura", "phi_t")


def para_dict(d: AlavancaDados) -> dict:
    erros = validar(d)
    if erros:
        raise ValueError("; ".join(erros))

    def arranjo(a):
        return None if a is None else [a.phi, a.n] + ([] if a.s is None else [a.s])
    return {**{c: getattr(d, c) for c in CAMPOS_DADOS},
            "p1": [d.p1.id, d.p1.bx, d.p1.by], "p2": [d.p2.id, d.p2.bx, d.p2.by],
            "estribos_sapata": [d.estribos_sapata.s, d.estribos_sapata.ramos],
            "estribos_vao": [d.estribos_vao.s, d.estribos_vao.ramos],
            **{k: arranjo(getattr(d, k)) for k in ("pele", "principal", "distribuicao") if getattr(d, k) is not None},
            **({"compativel_sapatacalc": True} if d.compativel_sapatacalc else {}),
            **({"perfis": {n: [[list(p) for p in c] for c in cs] for n, cs in d.perfis.items()}} if d.perfis else {}),
            **({"placas": {n: [pb.para_dict(q) for q in ps] for n, ps in d.placas.items()}} if d.placas else {}),
            **({"alem": d.alem} if d.alem else {})}


def de_dict(dados: dict) -> AlavancaDados:
    if not isinstance(dados, dict):
        raise ValueError("dados da viga alavanca: esperado objeto")
    extras = {"p1", "p2", "estribos_sapata", "estribos_vao", "pele", "principal", "distribuicao",
              "compativel_sapatacalc", "perfis", "placas", "alem"}
    desconhecidos = set(dados) - set(CAMPOS_DADOS) - extras
    if desconhecidos:
        raise ValueError(f"dados da viga alavanca: campos desconhecidos {sorted(desconhecidos)}")
    try:
        p1, p2 = (Pilar(str(v[0]), v[1], v[2]) for v in (dados["p1"], dados["p2"]))
        est = {k: EstribosTrecho(dados[k][0], dados[k][1]) for k in ("estribos_sapata", "estribos_vao")}
        arr = {}
        for k in ("pele", "principal", "distribuicao"):
            v = dados.get(k)
            if v is not None:
                if not isinstance(v, list) or len(v) not in (2, 3):
                    raise ValueError(f"{k}: esperado [ø, n] ou [ø, n, s]")
                arr[k] = ArranjoBarras(v[0], v[1], v[2] if len(v) == 3 else None)
        metalicos = dict(perfis={str(n): [[(float(x), float(y)) for x, y in c] for c in cs] for n, cs in (dados.get("perfis") or {}).items()},
                         placas={str(n): [pb.de_dict(q) for q in ps] for n, ps in (dados.get("placas") or {}).items()}, alem=dados.get("alem", 0.0))
    except (KeyError, TypeError, ValueError, IndexError, AttributeError) as erro:
        raise ValueError(f"dados da viga alavanca: pilares, estribos ou barras inválidos ({erro})") from erro
    d = AlavancaDados(**{c: dados[c] for c in CAMPOS_DADOS if c in dados}, p1=p1, p2=p2, **est, **arr, **metalicos,
                      compativel_sapatacalc=dados.get("compativel_sapatacalc", False) is True)
    erros = validar(d)
    if erros:
        raise ValueError("; ".join(erros))
    return d


def dados_iniciais() -> AlavancaDados:
    """O caso de test_aplicacao_alavanca: P1 20 × 40 a 5 cm da divisa, P2 30 × 30 a 4,00 m, sapata de divisa
    1,40 × 2,60 (h 60/25), viga 30 × 80, CA-50, fck 25."""
    return AlavancaDados(
        nome="VA1", f=0.05, p1=Pilar("P1", 0.20, 0.40), p2=Pilar("P2", 0.30, 0.30), z=4.0, B1=1.40, A1=2.60,
        h1=0.60, h0=0.25, bw=0.30, hv=0.80, cobrimento=0.05, aco="50A", fck=25.0, phi_l=16.0, n_topo=4, n_fundo=2,
        pele=ArranjoBarras(10.0, 2), costura=2.0e-4, phi_costura=10.0, phi_t=8.0,
        estribos_sapata=EstribosTrecho(0.10, 2), estribos_vao=EstribosTrecho(0.20, 2),
        principal=ArranjoBarras(12.5, 9, 0.15), distribuicao=ArranjoBarras(8.0, 17, 0.15))


def sapata2_inicial(d: AlavancaDados) -> SapataDados:
    """Sapata do P2 nova: 1,20 × 1,20 × 0,50, ø10 a 15,6 nas duas direções, o P2 no centro."""
    s = (1.20 - 2 * d.cobrimento - 0.010) / 7
    return SapataDados(nome="S2", B=1.2, L=1.2, h=0.5, cobrimento=d.cobrimento, aco=d.aco, fck=d.fck,
                          pilares=[(d.p2.id, _ret(d.p2.bx, d.p2.by))],
                          malhas={"inferior_x": Malha(10.0, 8, s), "inferior_y": Malha(10.0, 8, s)})


def _ret(bx, by):
    return [(-bx / 2, -by / 2), (bx / 2, -by / 2), (bx / 2, by / 2), (-bx / 2, by / 2)]
