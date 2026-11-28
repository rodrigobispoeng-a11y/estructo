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
    from estructo.fundacoes.blocos.armacao import linhas_tirantes
    if trelica is None:
        b3 = ArmaduraMetodo("B3 — bielas e tirantes", None, None, "a treliça não foi resolvida nesta combinação")
    else:
        linhas = linhas_tirantes(trelica)
        soma = {d: sum(a for (dd, _p), a in linhas.items() if dd == d) for d in ("x", "y", "diagonal")}
        notas = (f"soma das {sum(1 for d, _ in linhas if d != 'diagonal')} linhas de tirantes (a maior área de cada "
                 "linha)",)
        if soma["diagonal"] > 0:
            notas += (f"tirantes fora de x e de y: {soma['diagonal']:.2f} cm² (o maior deles) não entram nas colunas",)
        b3 = ArmaduraMetodo(f"B3 — bielas e tirantes ({trelica.solucao})", soma["x"], soma["y"], notas=notas)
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
