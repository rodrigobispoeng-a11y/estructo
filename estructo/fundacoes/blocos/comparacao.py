"""Q.3f: quadro comparativo das reações (R1 a R4) e convergência de malha da grelha e da placa. Sem Qt; kN, m.

Tolerâncias aprovadas pelo Eng. Rodrigo em 14/11/2026 (06h25):
- Convergência (R3 e R4): três malhas, passo h/2, h/4 e h/8. Convergida quando a reação de cada estaca muda no
  máximo 1 % da maior reação do bloco entre as duas mais finas. O quadro dá o valor extrapolado por Richardson
  (razão de malha 2: R∞ = R₃ + (R₃ − R₂)/(2^p − 1), com a ordem observada p = log₂(|R₂ − R₁|/|R₃ − R₂|) na norma
  máxima das estacas; Roache, *Verification and Validation in Computational Science and Engineering*, 1998, cap. 5).
  Sem convergência: aviso, e vale a malha mais fina.
- Diferença no bloco rígido (D-211): R3 e R4 contra o R2, por estaca, em relação à maior reação do bloco. Até 5 %,
  nada; de 5 % a 10 %, aviso de redistribuição; acima de 10 %, aviso de comportamento flexível (sugere R3 ou R4).
  Não bloqueiam (Central, BLO-15).
- A reação de projeto continua a do método do critério: o quadro só compara, nunca troca o método.

R1 entra só onde vale (estacas verticais iguais e articuladas); R3 e R4 só com a rigidez das estacas informada (D-207):
fora disso a coluna fica vazia com o motivo.

Q.8b2: armadura inferior lado a lado (`armadura_inferior`), sem cálculo novo: o B3 (bielas e tirantes, As = T/fyd
por tirante, `armacao.linhas_tirantes`) somado por direção, contra o B2 (CEB-70, `ceb70.calcular`, As da seção S1).
Os totais não são a mesma grandeza física em tudo: o B3 concentra a armadura nas linhas das estacas e o CEB-70 a
distribui na largura b1 do bloco; o quadro só põe os números lado a lado, a armadura de projeto continua a do
critério.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from estructo.fundacoes.blocos import ceb70
from estructo.fundacoes.blocos import grelha as gr
from estructo.fundacoes.blocos import placa as pl
from estructo.fundacoes.blocos import reacoes as rc
from estructo.fundacoes.blocos.contrato import Bloco, Carregamento

TOL_CONVERGENCIA = 0.01      # aprovado em 14/11/2026
TOL_AVISO = 0.05
TOL_FLEXIVEL = 0.10
DIVISORES = (2, 4, 8)        # passo = h/2, h/4, h/8


@dataclass(frozen=True)
class Convergencia:
    metodo: str
    passos: tuple[float, ...]
    reacoes: tuple[tuple[float, ...], ...]      # por malha, na ordem das estacas
    extrapolada: tuple[float, ...]
    ordem: float | None                         # p observado (None: sem variação, ou malha oscilando/divergindo)
    variacao: float                             # máx |R₃ − R₂| / máx |R|
    convergiu: bool


@dataclass(frozen=True)
class Quadro:
    carregamento: str
    estacas: tuple[str, ...]
    colunas: dict                               # "R1"... -> tuple de reações, ou None
    motivos: dict                               # "R1"... -> motivo da coluna vazia
    convergencia: dict                          # "R3"/"R4" -> Convergencia
    rigido: bool
    diferencas: dict                            # "R3"/"R4" -> máx |R − R2| / máx |R2|
    avisos: tuple[str, ...] = field(default_factory=tuple)


def _normais(res: rc.ResultadoReacoes) -> tuple[float, ...]:
    return tuple(e.normal for e in res.estacas)


def convergencia(calcular, metodo: str, bloco: Bloco, carga: Carregamento, **kw) -> Convergencia:
    """`calcular(bloco, carga, passo=..., **kw)` devolve um resultado com `.reacoes` (grelha.calcular ou
    placa.calcular)."""
    passos = tuple(bloco.altura / n for n in DIVISORES)
    rs = tuple(_normais(calcular(bloco, carga, passo=p, **kw).reacoes) for p in passos)
    escala = max(max(abs(v) for v in r) for r in rs) or 1.0
    d1 = max(abs(b - a) for a, b in zip(rs[0], rs[1]))
    d2 = max(abs(b - a) for a, b in zip(rs[1], rs[2]))
    ordem = None
    ext = rs[2]
    if d2 > 1e-12 * escala and d1 > d2:
        ordem = math.log2(d1 / d2)
        f = 2.0 ** ordem - 1.0
        ext = tuple(c + (c - b) / f for b, c in zip(rs[1], rs[2]))
    variacao = d2 / escala
    return Convergencia(metodo, passos, rs, ext, ordem, variacao, variacao <= TOL_CONVERGENCIA)


def rigido(bloco: Bloco) -> bool:
    """Bloco rígido pela D-211 (hipótese conservadora em aberto; `modelo.blocos.altura_rigida`)."""
    from estructo.modelo.blocos import altura_rigida
    return bloco.altura >= altura_rigida(bloco.estacas, [p.contorno() for p in bloco.pilares], list(bloco.contorno)) \
        - 1e-9


def quadro(bloco: Bloco, carga: Carregamento, sem_tracao: frozenset[str] | set[str] = frozenset()) -> Quadro:
    ids = tuple(e.id for e in bloco.estacas)
    colunas, motivos, conv = {}, {}, {}
    for nome, f in (("R1", lambda: rc.nokkentved(bloco, carga)),
                    ("R2", lambda: rc.rigido_6gl(bloco, carga, sem_tracao))):
        try:
            colunas[nome] = _normais(f())
        except (rc.ForaDoDominio, ValueError, RuntimeError) as erro:
            colunas[nome], motivos[nome] = None, str(erro)
    for nome, mod in (("R3", gr), ("R4", pl)):
        try:
            c = convergencia(mod.calcular, nome, bloco, carga, sem_tracao=sem_tracao)
            conv[nome] = c
            colunas[nome] = c.reacoes[-1]                # a malha mais fina (o extrapolado fica no quadro)
        except (rc.ForaDoDominio, ValueError, RuntimeError) as erro:
            colunas[nome], motivos[nome] = None, str(erro)
    e_rigido = rigido(bloco)
    avisos, dif = [], {}
    for nome, c in conv.items():
        if not c.convergiu:
            avisos.append(f"{nome}: malha não convergiu (variação {100 * c.variacao:.1f} % entre h/4 e h/8, acima de "
                          f"{100 * TOL_CONVERGENCIA:.0f} %); vale a malha h/8")
    r2 = colunas.get("R2")
    if r2 is not None:
        escala = max(abs(v) for v in r2) or 1.0
        for nome in ("R3", "R4"):
            if colunas.get(nome) is None:
                continue
            k, d = max(enumerate(abs(a - b) for a, b in zip(colunas[nome], r2)), key=lambda kv: kv[1])
            dif[nome] = d / escala
            if not e_rigido:
                continue
            if dif[nome] > TOL_FLEXIVEL:
                avisos.append(f"{nome} difere do R2 em {100 * dif[nome]:.1f} % na estaca {ids[k]} (acima de "
                              f"{100 * TOL_FLEXIVEL:.0f} %): o bloco classificado como rígido se comporta como "
                              "flexível; considerar o R3 ou o R4 no projeto")
            elif dif[nome] > TOL_AVISO:
                avisos.append(f"{nome} difere do R2 em {100 * dif[nome]:.1f} % na estaca {ids[k]} (entre "
                              f"{100 * TOL_AVISO:.0f} % e {100 * TOL_FLEXIVEL:.0f} %): redistribuição pela "
                              "flexibilidade do bloco")
    return Quadro(carga.nome, ids, colunas, motivos, conv, e_rigido, dif, tuple(avisos))


@dataclass(frozen=True)
class ArmaduraMetodo:
    metodo: str
    as_x: float | None          # cm², barras paralelas a x (None: método fora do domínio)
    as_y: float | None          # cm², barras paralelas a y
    motivo: str = ""            # por que o método não se aplica
    notas: tuple[str, ...] = ()


def armadura_inferior(bloco: Bloco, carga: Carregamento, trelica=None, reacoes: rc.ResultadoReacoes | None = None,
                      d_linha: float | None = None) -> tuple[ArmaduraMetodo, ArmaduraMetodo]:
    """(B3, B2): armadura inferior principal por direção. `trelica` é o `bielas.ResultadoBT` já resolvido (None:
    falhou, motivo genérico); `reacoes` e `d_linha` vão ao CEB-70. Para comparar só o modelo de flexão, passe a
    mesma base do B3: `carga` só com as cargas dos pilares (sem o peso próprio, como a treliça) e as reações dela.
    Com o peso próprio, o CEB-70 o deduz além de S1 (item 3.2) e a coluna B2 deixa de ter a base do B3."""
    from estructo.fundacoes.blocos.armacao import linhas_tirantes, secoes_uniformes
    if trelica is None:
        b3 = ArmaduraMetodo("B3 — bielas e tirantes", None, None, "a treliça não foi resolvida nesta combinação")
    else:
        # Q.5k5: por direção, a maior soma das componentes das áreas dos tirantes que atravessam um corte (a mesma
        # conta da malha uniforme, D-437; equilíbrio da seção da treliça). Os tirantes fora de x e de y (os radiais
        # da estaca central no 2-1-2) entram pela componente; antes ficavam fora e o B3 saía abaixo do TQS no CT-B2.
        linhas = linhas_tirantes(trelica)
        as_x, as_y = secoes_uniformes(trelica)
        notas = ("maior soma por corte das componentes dos tirantes (As·|cos θ|), como a malha uniforme (D-437)",)
        if any(d == "diagonal" for d, _p in linhas):
            notas += ("inclui a componente dos tirantes fora de x e de y",)
        b3 = ArmaduraMetodo(f"B3 — bielas e tirantes ({trelica.solucao})", float(as_x), float(as_y), notas=notas)
    try:
        r = ceb70.calcular(bloco, carga, reacoes=reacoes, d_linha=d_linha)
        notas = ["seção S1 na largura do bloco; inclui a regra de 1/5 (item 3.2)"]
        if r.s2:
            pior = max(r.s2, key=lambda t: t.taxa)
            notas.append("cortante na S2: T2/Tm = " + f"{pior.taxa:.2f}".replace(".", ",") + f" no lado {pior.lado} "
                         f"({'atende' if pior.atende else 'NÃO ATENDE'}; Tm na leitura da D-248)")
        if r.local:
            pior = max(r.local, key=lambda t: t.taxa)
            notas.append("cortante local (6.4): R/Rm = " + f"{pior.taxa:.2f}".replace(".", ",")
                         + f" na estaca {pior.estaca} ({'atende' if pior.atende else 'NÃO ATENDE'})")
        b2 = ArmaduraMetodo("B2 — CEB-70", r.as_x, r.as_y, notas=tuple(notas) + r.avisos)
    except (rc.ForaDoDominio, ValueError) as erro:
        b2 = ArmaduraMetodo("B2 — CEB-70", None, None, str(erro))
    return b3, b2


# ------------------------------------------------------------------------------------------ Q.5j1: B1 (Blévot)
TOL_ARRANJO = 0.01           # m e fração: pilar no centro das estacas e lados iguais
FAIXA_BLEVOT = (45.0, 55.0)  # graus; IBRACON v. 2 (2023), eq. 14.67, 14.74 e 14.86 (critério θ > 45° do TQS)
SECOES_PILAR = ("quadrado equivalente", "retangular", "nenhuma")


def _lado_pilar(bloco: Bloco, secao: str) -> tuple[float, float, float]:
    """(ap na direção x, ap na direção y, área do pilar). D-702 (confirmada na rodada F4 a F7 do TQS V26, 30/11/2026,
    pelos θ e As do CT-B3 nas três opções): «quadrado equivalente» é o quadrado de mesma área (√A); «retangular» usa a
    dimensão do pilar na direção do tirante; «nenhuma» é a carga pontual (ap = 0, o maior tirante)."""
    from estructo.fundacoes.blocos.contrato import area_centroide
    pts = bloco.pilares[0].contorno()
    area = area_centroide(pts)[0]
    if secao == "nenhuma":
        return 0.0, 0.0, area
    if secao == "retangular":
        xs, ys = [q[0] for q in pts], [q[1] for q in pts]
        ax, ay = max(xs) - min(xs), max(ys) - min(ys)
        if area >= 0.99 * ax * ay:
            return ax, ay, area
        # D-710 (hipótese conservadora): pilar que não é retângulo (L, U, circular, polígono) não tem «lado na direção
        # do tirante»; os lados do retângulo envolvente dariam ap maior que o real e tirante menor. Usa o quadrado
        # equivalente (√A), menor que o envolvente, até a rodada do TQS com pilar não retangular.
    return math.sqrt(area), math.sqrt(area), area


def armadura_blevot(bloco: Bloco, carga: Carregamento, reacoes: rc.ResultadoReacoes | None = None,
                    d_linha: float | None = None, secao: str = "retangular",
                    fator_2: float | None = None) -> ArmaduraMetodo:
    """B1: armadura dos tirantes pelo modelo clássico de Blévot e Frémy (1967) como no IBRACON, *Estruturas de concreto
    armado*, v. 2 (2023), 14.4.3 a 14.4.5 (eq. 14.67 a 14.94), via `bielas.blevot`: um pilar no centro de 2, 3 ou 4
    estacas verticais em arranjo regular (linha, triângulo equilátero, quadrado com lados em x e y). As = Zd/fyd
    por tirante; no bloco de 4 estacas, dois tirantes por direção.

    Com momento, o modelo centrado recebe Nd = n·Rmáx (a estaca mais carregada vale para todas), a força equivalente
    FEq do TQS (D-702, confirmada na listagem do TQS V26). Nas 2 estacas o tirante leva o fator 1,15 da eq. 14.67
    (`fator_2`; None = 1,15; 1,0 reproduz o equilíbrio puro e o exemplo numérico da p. 408). Seção do pilar padrão
    «retangular», o padrão do TQS e do critério `blocos_secao_pilar_b1` (D-702). θ fora de 45° a 55° não esconde a
    coluna: sai a nota «NÃO ATENDE», como o critério do TQS."""
    from estructo.fundacoes.blocos import bielas as bt
    nome = "B1 — Blévot (IBRACON)"
    if secao not in SECOES_PILAR:
        raise ValueError(f"seção do pilar no B1: {secao!r} (opções: {', '.join(SECOES_PILAR)})")
    est, n = bloco.estacas, len(bloco.estacas)
    if len(bloco.pilares) != 1:
        return ArmaduraMetodo(nome, None, None, "Blévot vale para um pilar só")
    if n not in (2, 3, 4):
        return ArmaduraMetodo(nome, None, None, f"Blévot vale para 2, 3 ou 4 estacas (este bloco tem {n})")
    if any(abs(e.inclinacao) > 1e-9 for e in est):
        return ArmaduraMetodo(nome, None, None, "Blévot supõe estacas verticais")
    cx, cy = sum(e.x for e in est) / n, sum(e.y for e in est) / n
    pil = bloco.pilares[0]
    if math.hypot(pil.x - cx, pil.y - cy) > TOL_ARRANJO:
        return ArmaduraMetodo(nome, None, None, "pilar fora do centro das estacas")
    lados = [math.hypot(est[k].x - est[(k + 1) % n].x, est[k].y - est[(k + 1) % n].y) for k in range(n)]
    if n == 3 or n == 4:
        ordem = sorted(est, key=lambda e: math.atan2(e.y - cy, e.x - cx))
        lados = [math.hypot(ordem[k].x - ordem[(k + 1) % n].x, ordem[k].y - ordem[(k + 1) % n].y) for k in range(n)]
        raios = [math.hypot(e.x - cx, e.y - cy) for e in est]
        if max(lados) - min(lados) > TOL_ARRANJO * max(lados) or max(raios) - min(raios) > TOL_ARRANJO * max(raios):
            return ArmaduraMetodo(nome, None, None, "arranjo de estacas não regular (Blévot pede triângulo "
                                  "equilátero ou quadrado)")
    else:
        ordem = list(est)
    ell = lados[0]
    # direções dos lados (tirantes) em planta
    direcoes = []
    for k in range(n if n > 2 else 1):
        a, b = ordem[k], ordem[(k + 1) % n]
        direcoes.append(math.degrees(math.atan2(b.y - a.y, b.x - a.x)) % 180.0)
    eixo = lambda ang: "x" if min(ang, 180 - ang) < 0.5 else ("y" if abs(ang - 90) < 0.5 else None)
    if n == 4 and any(eixo(a) is None for a in direcoes):
        return ArmaduraMetodo(nome, None, None, "quadrado de estacas girado: os tirantes não ficam em x e em y")
    if n == 2 and eixo(direcoes[0]) is None:
        return ArmaduraMetodo(nome, None, None, "linha das estacas fora de x e de y")
    reac = reacoes if reacoes is not None else rc.rigido_6gl(bloco, carga)
    normais = [r.normal for r in reac.estacas]
    nd = n * max(normais)
    notas = []
    if max(normais) - min(normais) > 1e-6 * max(abs(nd), 1.0):
        notas.append(f"com momento: Nd = {n}·Rmáx (a estaca mais carregada vale para todas; FEq do TQS, D-702)")
    dl = bt.d_linha_padrao(bloco) if d_linha is None else d_linha
    d = bloco.altura - dl
    apx, apy, area_p = _lado_pilar(bloco, secao)
    ae = math.pi * est[0].diametro ** 2 / 4 if est[0].secao is None else None
    if ae is None:
        from estructo.fundacoes.blocos.contrato import area_centroide
        ae = area_centroide(est[0].secao)[0]
    fyd = bloco.fyk / bt.GAMA_S / 10.0                       # kN/cm² (NBR 6118:2023, 12.4.1)
    as_ = {"x": 0.0, "y": 0.0}
    fora = []
    resultados = []
    for k, ang in enumerate(direcoes):
        e_ = eixo(ang)
        ap = (apx if e_ == "x" else apy) if e_ else min(apx, apy)       # 3 estacas, lado inclinado: o menor lado
        if n == 3 and secao == "retangular":
            ap = min(apx, apy)                               # D-702: o menor lado do pilar (maior tirante)
        ap_y = None
        if n == 4 and e_:
            ap_y = apy if e_ == "x" else apx                 # Q.5k8: θ pela diagonal do pilar retangular (TQS)
        r = bt.blevot(n, nd, ell, ap, d, area_p, ae, bloco.fck, ap_y=ap_y,
                      fator_2=bt.FATOR_BLEVOT_2 if fator_2 is None else fator_2)
        resultados.append(r)
        area = r.tirante_lado / fyd
        if e_ is None:
            fora.append(area)
        elif n == 4:
            as_[e_] = max(as_[e_], 2 * area)                 # dois tirantes paralelos por direção
        else:
            as_[e_] += area
    if fora:
        notas.append(f"tirantes fora de x e de y: {max(fora):.2f} cm² cada ({len(fora)}), não entram nas colunas"
                     .replace(".", ","))
    for r in {round(r.theta, 6): r for r in resultados}.values():
        tx = f"{r.theta:.1f}".replace(".", ",")
        if not FAIXA_BLEVOT[0] - 1e-9 <= r.theta <= FAIXA_BLEVOT[1] + 1e-9:
            notas.append(f"θ = {tx}° fora de 45° a 55° (IBRACON 14.4.3 a 14.4.5): NÃO ATENDE")
        else:
            notas.append(f"θ = {tx}°")
        for onde, sig, lim in (("pilar", r.sigma_pilar, r.limite_pilar), ("estaca", r.sigma_estaca, r.limite_estaca)):
            notas.append(f"biela junto ao {onde}: σ/limite = {sig / lim:.2f}".replace(".", ",")
                         + ("" if sig <= lim else " (NÃO ATENDE)"))
    notas.append(f"seção do pilar: {secao} (critério; D-702)")
    return ArmaduraMetodo(nome, as_["x"] if as_["x"] > 0 else None, as_["y"] if as_["y"] > 0 else None,
                          "" if as_["x"] > 0 or as_["y"] > 0 else "nenhum tirante em x ou em y",
                          tuple(dict.fromkeys(notas)))


# --------------------------------------------------------------------------------- Q.5j2: Fusco A e Fusco B (TQS)
def armadura_fusco(bloco: Bloco, carga: Carregamento, reacoes: rc.ResultadoReacoes | None = None,
                   secao: str = "quadrado equivalente", rho: float = 0.03, leitura: str = "TQS",
                   d_linha: float | None = None) -> tuple[ArmaduraMetodo, ArmaduraMetodo]:
    """(Fusco A, Fusco B): tirante do bloco de duas estacas por Fusco, *Técnica de armar as estruturas de concreto*,
    2ª ed. (2013), cap. 11 (`fusco.calcular`; o TQS aplica os dois só a 2 estacas, docs.tqs.com.br id 3870). A e B
    diferem na profundidade x (A: tabela da Fig. 11.2-c com a taxa ρ do pilar; B: 0,20·fcd na área ampliada).
    `secao`: a mesma opção do B1 (D-702), só no ap do ponto convencional (D-703). `leitura`: «TQS» (padrão, fórmulas
    da página id 3870 conferidas na rodada do CT-B3; d = h − d', `d_linha` como no B1) ou «livro» (D-703)."""
    from estructo.fundacoes.blocos import bielas as bt
    from estructo.fundacoes.blocos import fusco as fu
    from estructo.fundacoes.blocos.contrato import area_centroide
    nomes = ("Fusco A", "Fusco B")
    if secao not in SECOES_PILAR:
        raise ValueError(f"seção do pilar no Fusco: {secao!r} (opções: {', '.join(SECOES_PILAR)})")
    if leitura not in fu.LEITURAS:
        raise ValueError(f"leitura do Fusco: {leitura!r} (opções: {', '.join(fu.LEITURAS)})")
    est = bloco.estacas

    def fora(motivo):
        return tuple(ArmaduraMetodo(n, None, None, motivo) for n in nomes)
    if len(bloco.pilares) != 1:
        return fora("Fusco (TQS) vale para um pilar só")
    if len(est) != 2:
        return fora(f"Fusco A e B (TQS) valem para 2 estacas (este bloco tem {len(est)})")
    if any(abs(e.inclinacao) > 1e-9 for e in est):
        return fora("Fusco supõe estacas verticais")
    pil = bloco.pilares[0]
    if math.hypot(pil.x - (est[0].x + est[1].x) / 2, pil.y - (est[0].y + est[1].y) / 2) > TOL_ARRANJO:
        return fora("pilar fora do meio das duas estacas")
    dx, dy = est[1].x - est[0].x, est[1].y - est[0].y
    if abs(dy) <= TOL_ARRANJO * abs(dx):
        direcao = "x"
    elif abs(dx) <= TOL_ARRANJO * abs(dy):
        direcao = "y"
    else:
        return fora("linha das estacas fora de x e de y")
    e = math.hypot(dx, dy)
    apx, apy, area_p = _lado_pilar(bloco, secao)
    ap = apx if direcao == "x" else apy
    pts = pil.contorno()
    lx = max(q[0] for q in pts) - min(q[0] for q in pts)
    ly = max(q[1] for q in pts) - min(q[1] for q in pts)
    a_real = area_centroide(pts)[0]
    if est[0].secao is None:
        a_est, area_est = est[0].diametro, math.pi * est[0].diametro ** 2 / 4
    else:
        area_est = area_centroide(est[0].secao)[0]
        a_est = est[0].diametro
    reac = reacoes if reacoes is not None else rc.rigido_6gl(bloco, carga)
    normais = tuple(r.normal for r in reac.estacas)
    d_util = bloco.altura - (bt.d_linha_padrao(bloco) if d_linha is None else d_linha)
    bxs, bys = [q[0] for q in bloco.contorno], [q[1] for q in bloco.contorno]
    blx, bly = max(bxs) - min(bxs), max(bys) - min(bys)
    lados = (lx, ly, blx, bly) if direcao == "x" else (ly, lx, bly, blx)
    saida = []
    for nome, var in zip(nomes, ("A", "B")):
        try:
            r = fu.calcular(var, normais, e, ap, max(lx, ly), min(lx, ly), bloco.altura, a_est, area_est, a_real,
                            bloco.fck, bloco.fyk, rho, leitura=leitura, d=d_util, lados=lados)
        except ValueError as erro:
            saida.append(ArmaduraMetodo(nome, None, None, str(erro)))
            continue
        f = lambda v, k=2: f"{v:.{k}f}".replace(".", ",")
        if leitura == "TQS":
            notas = [f"x = {f(100 * r.x, 1)} cm" + (f" (fórmula do TQS, ρ = {f(100 * rho, 1)} %, θ1 ≤ arctg 2)"
                                                      if var == "A" else " (γn·Nd a 0,20·fcd, espraiamento a 45°)")
                     + f"; z = d − x/2 = {f(100 * r.z, 1)} cm (leitura do TQS)",
                     f"tirante Rs = R·c/z = {f(r.tirante, 1)} kN (c = {f(100 * r.c[0], 1)} cm); As sem γn = 1,2 "
                     "(D-704)"]
            if not math.degrees(math.atan(fu.TG_FAIXA_TQS[0])) - 1e-9 <= r.teta <= \
                    math.degrees(math.atan(fu.TG_FAIXA_TQS[1])) + 1e-9:
                notas.append(f"θ = {f(r.teta, 1)}° fora de 33,7° a 63,4°: NÃO ATENDE")
            else:
                notas.append(f"θ = {f(r.teta, 1)}°")
        else:
            notas = [f"x = {f(100 * r.x, 1)} cm" + (f" (tabela da Fig. 11.2-c, ρ = {f(100 * rho, 1)} %)"
                                                      if var == "A" else " (0,20·fcd na área ampliada)")
                     + f"; z = h − x − d' = {f(100 * r.z, 1)} cm; d' = 0,15·a_est",
                     f"tirante Rs = R·c/z = {f(r.tirante, 1)} kN (c = {f(100 * r.c[0], 1)} cm)"]
        if max(normais) - min(normais) > 1e-6 * max(abs(sum(normais)), 1.0):
            notas.append("com momento: vale o maior Rs das duas estacas (D-703)")
        if leitura == "livro" and r.c[0] > r.c_max + 1e-9:
            notas.append(f"c = {f(r.c[0])} m > 1,5·h = {f(r.c_max)} m (Fig. 11.1-b): NÃO ATENDE")
        for onde, sig, lim in (("plano x", r.sigma_x, r.limite_x), ("estaca", r.sigma_estaca, r.limite_estaca),
                               ("pilar", r.sigma_pilar, r.limite_pilar)):
            if onde == "plano x" and var == "B" and leitura == "livro":
                continue                                     # no B do livro, x sai desta condição
            if onde == "pilar" and leitura == "TQS":
                continue                                     # o TQS não verifica o pilar no Fusco
            notas.append(f"{onde}: σ/limite = {f(sig / lim)}" + ("" if sig <= lim * (1 + 1e-9) else " (NÃO ATENDE)"))
        notas.append(f"seção do pilar: {secao} (ap do ponto convencional; D-702, D-703)")
        saida.append(ArmaduraMetodo(nome, r.area if direcao == "x" else None, r.area if direcao == "y" else None,
                                    notas=tuple(notas)))
    return tuple(saida)


# ------------------------------------------------------------------------------------- Q.7c: R3 e R4 × R5 (sólido)
@dataclass(frozen=True)
class QuadroFlexivel:
    """Q.7c: as reações da grelha (R3) e da placa (R4) sobre molas contra as do sólido (R5, `solido`), que é o modelo
    de projeto do bloco flexível (D-650). R3 e R4 vêm da convergência de malha do Q.3f (h/2, h/4, h/8; vale a mais
    fina). Diferença: máx |R − R5| / máx |R5|, por modelo, com a estaca onde ela ocorre. Só compara: o projeto
    continua pelo sólido."""
    carregamento: str
    estacas: tuple[str, ...]
    colunas: dict                               # "R3"/"R4"/"R5" -> tuple de reações, ou None
    motivos: dict
    convergencia: dict
    diferencas: dict                            # "R3"/"R4" -> (máx |R − R5| / máx |R5|, estaca)


def quadro_flexivel(bloco: Bloco, carga: Carregamento, solido=None, passo: float | None = None,
                    sem_tracao: frozenset[str] | set[str] = frozenset()) -> QuadroFlexivel:
    """`solido`: o `solido.ResultadoSolido` já calculado da combinação (senão, calculado aqui com `passo`). A rigidez
    das estacas tem de estar informada, como no R3 e no R4 (no processamento, `com_rigidez_das_estacas`)."""
    from estructo.fundacoes.blocos import solido as so
    ids = tuple(e.id for e in bloco.estacas)
    colunas, motivos, conv = {}, {}, {}
    if solido is None:
        solido = so.calcular(bloco, carga, passo=passo)
    colunas["R5"] = tuple(float(solido.reacoes[i][2]) for i in ids)
    for nome, mod in (("R3", gr), ("R4", pl)):
        try:
            c = convergencia(mod.calcular, nome, bloco, carga, sem_tracao=sem_tracao)
            conv[nome] = c
            colunas[nome] = c.reacoes[-1]
        except (rc.ForaDoDominio, ValueError, RuntimeError) as erro:
            colunas[nome], motivos[nome] = None, str(erro)
    escala = max(abs(v) for v in colunas["R5"]) or 1.0
    dif = {}
    for nome in ("R3", "R4"):
        if colunas.get(nome) is None:
            continue
        k, d = max(enumerate(abs(a - b) for a, b in zip(colunas[nome], colunas["R5"])), key=lambda kv: kv[1])
        dif[nome] = (d / escala, ids[k])
    return QuadroFlexivel(carga.nome, ids, colunas, motivos, conv, dif)


# ------------------------------------------------------------------------- Q.5g2: B4 (sólido) ao lado do B3 e do B2
def armadura_integrada(bloco: Bloco, solido) -> ArmaduraMetodo:
    """B4: a maior tração do fundo do sólido por direção, na largura toda (`integracao.tirantes`, D-651), As = T/fyd;
    as notas dão a tração de cada faixa de linha de estacas."""
    from estructo.fundacoes.blocos import integracao as ig
    ts = ig.tirantes(solido, bloco)
    total = {t.eixo: t for t in ts if t.faixa is None}
    notas = []
    for t in ts:
        if t.faixa is not None and t.T > 0:
            notas.append(f"faixa da linha {t.eixo} em {t.linha:.2f} m: As = {1e4 * t.As:.2f} cm² (seção em "
                         f"{t.posicao:.2f} m)".replace(".", ","))     # sem T em kN: a tela mostra forças em tf
    faltam = [e for e in ("x", "y") if e not in total]
    if faltam:
        notas.append(f"sem seção longe dos pilares e das estacas em {', '.join(faltam)} (h/4, D-651)")
    as_ = {e: (1e4 * total[e].As if e in total else None) for e in ("x", "y")}
    return ArmaduraMetodo("B4 — integração das tensões do sólido", as_["x"], as_["y"],
                          "" if any(v is not None for v in as_.values()) else "nenhuma seção válida (D-651)",
                          tuple(notas))


def quadro_armaduras(bloco: Bloco, carga: Carregamento, solido) -> tuple[ArmaduraMetodo, ...]:
    """(B3, B2, B4) lado a lado. B3 e B2 na base da treliça (só as cargas dos pilares, reações do R2, como no Q.8b2);
    o B4 é o do sólido da combinação (que leva o peso próprio quando ela leva). Só compara: o projeto do bloco
    flexível continua pelas seções (Q.7, D-650)."""
    from dataclasses import replace

    from estructo.fundacoes.blocos import bielas as bt
    so_pilares = replace(carga, com_peso_proprio=False)
    reac = rc.rigido_6gl(bloco, so_pilares)
    motivo = ""
    try:
        tre = bt.resolver(bt.montar(bloco, so_pilares, reac), bloco)
    except (rc.ForaDoDominio, ValueError, RuntimeError) as erro:
        tre, motivo = None, f"a treliça não fecha: {erro}"
    b3, b2 = armadura_inferior(bloco, so_pilares, tre, reac)
    if motivo:
        b3 = replace(b3, motivo=motivo)
    return b3, b2, armadura_integrada(bloco, solido)


# ------------------------------------------------------------------------------- Q.5h3: CSFM 2D (Kaufmann et al.)
NOME_CSFM = "CSFM 2D (Kaufmann et al. 2020)"


def malha_csfm(bloco: Bloco) -> float:
    """Passo da malha do CSFM 2D: h/10 entre 4 e 10 cm. A carga última cai de 4 a 7 % a cada malha com metade do
    passo (estudo do Q.5h3, como o livro avisa no cap. 6): o quadro mostra a malha usada."""
    return min(0.10, max(0.04, bloco.altura / 10))


def armadura_csfm(bloco: Bloco, carga: Carregamento, reacoes: rc.ResultadoReacoes | None = None,
                  d_linha: float | None = None, h_malha: float | None = None,
                  referencias: tuple[ArmaduraMetodo, ...] = ()) -> ArmaduraMetodo:
    """Q.5h3: As do tirante pelo CSFM 2D na seção pelo eixo das 2 estacas (`csfm_bloco`): a menor As cuja carga
    última passa a carga de cálculo do pilar. Pilar de qualquer forma, centrado ou não, entra pela projeção no eixo.
    Com momento no plano da seção, a carga é a FEq = 2·Rmáx (D-702, como o B1). Nas notas, o λu (carga última do
    CSFM / carga de cálculo) com a As de cada método de `referencias` na mesma direção."""
    from estructo.fundacoes.blocos import bielas as bt
    from estructo.fundacoes.blocos import csfm_bloco as cb
    dl = bt.d_linha_padrao(bloco) if d_linha is None else d_linha
    h = malha_csfm(bloco) if h_malha is None else h_malha
    try:
        sec = cb.secao(bloco, dl)
    except cb.ForaDoDominioCSFM as erro:
        return ArmaduraMetodo(NOME_CSFM, None, None, str(erro))
    pil = bloco.pilares[0]
    esf = carga.esforcos.get(pil.id)
    if esf is None or esf.N <= 0:
        return ArmaduraMetodo(NOME_CSFM, None, None, "pilar sem compressão nesta combinação")
    notas = []
    momento = esf.My if sec.eixo == "x" else esf.Mx
    normal = esf.Mx if sec.eixo == "x" else esf.My
    if abs(normal) > 1e-9:
        notas.append("o momento normal à seção (fora do plano das estacas) não entra no CSFM 2D")
    if abs(momento) > 1e-9:
        reac = reacoes if reacoes is not None else rc.rigido_6gl(bloco, carga)
        nd = 2 * max(r.normal for r in reac.estacas)
        notas.append("com momento: Nd = 2·Rmáx (FEq, D-702, como o B1)")
    else:
        nd = esf.N
    r = cb.as_necessaria(sec, nd, bloco.fck, bloco.fyk, h)
    notas.append(f"seção pelo eixo das estacas ({sec.eixo}), espessura {sec.espessura:.2f} m, malha {h:.2f} m "
                 "(a carga última cai de 4 a 7 % a cada malha com metade do passo)")
    for ref in referencias:
        as_ref = ref.as_x if sec.eixo == "x" else ref.as_y
        if as_ref:
            pu = cb.carga_ultima(sec, 1e-4 * as_ref, bloco.fck, bloco.fyk, h).Pu
            notas.append(f"λu com a As do {ref.metodo.split(' — ')[0]} ({as_ref:.2f} cm²) = {pu / nd:.2f}")
    notas = [t.replace(".", ",") for t in notas]
    if r.As is None:
        return ArmaduraMetodo(NOME_CSFM, None, None,
                              f"o concreto rompe antes: carga última máxima {r.Pu:.0f} kN < Nd = {nd:.0f} kN"
                              .replace(".", ","), tuple(notas))
    as_cm2 = 1e4 * r.As
    return ArmaduraMetodo(NOME_CSFM, as_cm2 if sec.eixo == "x" else None, as_cm2 if sec.eixo == "y" else None,
                          notas=tuple(notas))


# ------------------------------------------------------------------------- Q.5h5: CSFM 3D no quadro de armaduras
NOME_CSFM_3D = "CSFM 3D (Kaufmann et al. 2020)"


def malha_csfm_3d(bloco: Bloco) -> float:
    """Passo da malha do CSFM 3D: h/8, no máximo 10 cm e no mínimo 5 cm. A carga última do 3D não converge com o
    refino (B20A1/1 de Miguel: 1 670, 1 610, 1 580 e 1 495 kN com h/6, h/7, h/8,6 e h/12; ensaio 1 512 kN): a h/8 é
    parte do modelo, calibrada contra os ensaios de 2, 3 e 4 estacas (D-711 decidida em 05/12/2026)."""
    return min(0.10, max(0.05, bloco.altura / 8))


def armadura_csfm_3d(bloco: Bloco, carga: Carregamento, d_linha: float | None = None, h_malha: float | None = None,
                     referencias: tuple[ArmaduraMetodo, ...] = (), aviso=None) -> ArmaduraMetodo:
    """Q.5h5: As do tirante pelo CSFM 3D do bloco inteiro (`csfm_bloco.modelo_3d`): a menor As cuja carga última
    passa a carga de cálculo, com TODOS os pilares carregados nas proporções da combinação (normais e momentos na
    placa de cada pilar; cortantes e torção fora) e controle pelo deslocamento generalizado. Tirantes: pelas filas
    de estacas em x e em y (razão As,x/As,y a do primeiro método de `referencias` que tiver as duas, senão 1) ou,
    com 3 estacas (polígono triangular), sobre os lados do triângulo. Leva minutos: `aviso(feitos, total, texto)` a cada
    carga última. Nas notas, o λu (carga última / carga de cálculo) com a As de cada referência."""
    from estructo.fundacoes.blocos import bielas as bt
    from estructo.fundacoes.blocos import csfm_bloco as cb
    if any(abs(e.inclinacao) > 1e-9 for e in bloco.estacas):
        return ArmaduraMetodo(NOME_CSFM_3D, None, None, "o CSFM 3D supõe estacas verticais")
    dl = bt.d_linha_padrao(bloco) if d_linha is None else d_linha
    h = malha_csfm_3d(bloco) if h_malha is None else h_malha
    esf = {p.id: carga.esforcos.get(p.id) for p in bloco.pilares}
    if any(e is None or e.N <= 0 for e in esf.values()):
        return ArmaduraMetodo(NOME_CSFM_3D, None, None, "pilar sem compressão nesta combinação (o CSFM 3D carrega "
                              "os pilares comprimidos)")
    nd = sum(e.N for e in esf.values())
    # 3 estacas (polígono triangular): tirante sobre os lados, como Miguel (2000) e o Blévot; senão, pelas filas
    lados = cb.lados_3d(bloco)
    lados = lados if len(lados) == 3 else ()
    tir = () if lados else cb.tirantes_3d(bloco)
    dirs = {t.direcao for t in tir}
    if not tir and not lados:
        return ArmaduraMetodo(NOME_CSFM_3D, None, None, "sem filas de estacas nem polígono de estacas para o tirante")
    razao = 1.0
    for ref in referencias:
        if ref.as_x and ref.as_y:
            razao = ref.as_x / ref.as_y
            break
    # um pilar só, sem momento: deslocamento imposto na placa (o caminho conferido com Delalibera e Miguel, mais
    # rápido); vários pilares ou momento: cargas proporcionais pelo deslocamento generalizado
    com_momento = any(abs(e.Mx) > 1e-9 or abs(e.My) > 1e-9 for e in esf.values())
    kw_esf = {"esforcos": esf} if len(bloco.pilares) > 1 or com_momento else {}
    n_aval = 0

    def pu(As_m2):
        nonlocal n_aval
        n_aval += 1
        if aviso is not None:
            aviso(n_aval, 0, f"CSFM 3D: carga última {n_aval} (As = {1e4 * As_m2:.2f} cm²".replace(".", ",")
                  + (" por lado)" if lados else ")"))
        if lados:
            return cb.carga_ultima_3d(bloco, 0.0, 0.0, dl, h, as_lado=As_m2, **kw_esf).Pu
        ax = As_m2 if "x" in dirs else 0.0
        ay = (As_m2 / razao if "x" in dirs else As_m2) if "y" in dirs else 0.0
        return cb.carga_ultima_3d(bloco, ax, ay, dl, h, **kw_esf).Pu

    # palpite: a As da primeira referência na direção procurada; senão o tirante com braço d e a biela no centro
    # da estaca mais longe do centro das cargas
    principal = "x" if "x" in dirs or lados else "y"
    palpite = None
    for ref in referencias:
        v = ref.as_x if principal == "x" else ref.as_y
        if v:
            palpite = 1e-4 * v
            break
    try:
        if palpite is None:
            fyd = bloco.fyk / 1.15 * 1000.0                       # kN/m² (NBR 6118:2023, 12.4.1)
            xc = sum(p.x * esf[p.id].N for p in bloco.pilares) / nd
            yc = sum(p.y * esf[p.id].N for p in bloco.pilares) / nd
            a = max(math.hypot(e.x - xc, e.y - yc) for e in bloco.estacas) / 2
            palpite = max(nd / len(bloco.estacas) * a / (bloco.altura - dl) / fyd * 2, 1e-5)
        r = cb.buscar_as(pu, nd, palpite, tol=0.05)
        lambdas = []
        for ref in referencias:
            v = ref.as_x if principal == "x" else ref.as_y
            if not v:
                continue
            lambdas.append((ref.metodo.split(" — ")[0], v, pu(1e-4 * v) / nd))
    except cb.ForaDoDominioCSFM as erro:
        return ArmaduraMetodo(NOME_CSFM_3D, None, None, str(erro))
    notas = [f"malha {h:.2f} m (h/8 no máximo; cada malha com metade do passo baixa a carga de 5 a 6 %), "
             f"{n_aval} cargas últimas"]
    if len(bloco.pilares) > 1:
        notas.append(f"{len(bloco.pilares)} pilares com as cargas proporcionais às da combinação (Nd = ΣN = "
                     f"{nd:.0f} kN)")
    if com_momento:
        notas.append("momentos dos pilares na placa (força linear nos nós)")
    if any(abs(e.Vx) > 1e-9 or abs(e.Vy) > 1e-9 or abs(e.T) > 1e-9 for e in esf.values()):
        notas.append("cortantes e torção dos pilares não entram no CSFM 3D")
    if lados:
        notas.append(f"tirante sobre os {len(lados)} lados do polígono das estacas; As por lado")
    elif dirs == {"x", "y"}:
        notas.append(f"As,y = As,x/{razao:.2f} (razão da referência)")
    notas.append(f"modelo 3D da D-711 (kc2 da maior tração, sem confinamento, critérios de parada do livro); a "
                 f"carga depende da malha: h/8 calibrada contra 27 ensaios, malha usada {100 * h:.1f} cm; ρef do "
                 f"tirante pela Fig. 3.3 do livro (D-713)")
    for nome, v, lam in lambdas:
        notas.append(f"λu com a As do {nome} ({v:.2f} cm²) = {lam:.2f}")
    notas = tuple(t.replace(".", ",") for t in notas)
    if r.As is None:
        return ArmaduraMetodo(NOME_CSFM_3D, None, None, f"o concreto rompe antes: carga última máxima {r.Pu:.0f} kN "
                              f"< Nd = {nd:.0f} kN".replace(".", ","), notas)
    as_cm2 = 1e4 * r.As
    if lados:
        as_ = {"x": 0.0, "y": 0.0}
        for a_, b_ in lados:
            ang = math.degrees(math.atan2(b_[1] - a_[1], b_[0] - a_[0])) % 180.0
            if min(ang, 180 - ang) < 0.5:
                as_["x"] += as_cm2
            elif abs(ang - 90) < 0.5:
                as_["y"] += as_cm2
        return ArmaduraMetodo(NOME_CSFM_3D, as_["x"] or None, as_["y"] or None,
                              "" if as_["x"] or as_["y"] else f"{as_cm2:.2f} cm² por lado, nenhum lado em x ou em y"
                              .replace(".", ","), notas)
    ax = as_cm2 if "x" in dirs else None
    ay = (as_cm2 / razao if "x" in dirs else as_cm2) if "y" in dirs else None
    return ArmaduraMetodo(NOME_CSFM_3D, ax, ay, notas=notas)
