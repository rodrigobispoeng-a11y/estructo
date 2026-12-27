"""Grupo «Visualizar» do editor de armaduras de lajes (pedidos do Eng. Rodrigo, 22/11/2026, como o editor de lajes do
TQS): ligar e desligar as armaduras (na treliçada, as vigotas da planta positiva), as faixas de esforços e os
diagramas de momento fletor sobre as barras da grelha. Sem Qt; m do modelo (as plantas de lajes estão nele).

Só vista: nada aqui muda o documento nem o modelo.

Diagramas: cada barra de laje da grelha na direção escolhida, com o momento por metro m = M/b (b a largura tributária,
M > 0 tracionando embaixo, a mesma convenção de `lajes.esforcos`) na envoltória de ELU: em cada estação, o valor de
maior módulo entre as combinações. O trecho com m < 0 sai em vermelho, o com m > 0 em ciano; as barras de um alinhamento são
encadeadas e cada trecho de mesmo sinal recebe o valor de maior módulo dele, como no TQS.
"""
from __future__ import annotations

from dataclasses import dataclass, field

COR_POSITIVO, COR_NEGATIVO = "#00FFFF", "#FF0000"          # ciano e vermelho, como no TQS
# faixa editada em AZUL, padronizada com a RPU editada das lajes protendidas (Eng. Rodrigo, 06/12/2026 21h07 UTC: «podemos
# padronizar e deixar uma cor azul também»; era magenta desde 22/11); verde = gerada no processamento
COR_FAIXA, COR_FAIXA_EDITADA, COR_TEXTO = "#00C000", "#2F8CFF", "#00FF00"
ALTURA_TEXTO_MM = 1.6


@dataclass
class Sobreposicao:
    """O que a vista desenha por cima do documento: linhas [(pontos, cor)] ou [(pontos, cor, largura em px)] e textos [(texto, ponto, ângulo rad, altura
    mm, cor)] (ponto = centro da base do texto)."""
    linhas: list = field(default_factory=list)
    textos: list = field(default_factory=list)
    cena: object = None              # faixas: a `planta_faixas.CenaFaixas` (escolher a faixa no clique)


def niveis_das_armaduras(doc) -> set[int]:
    """Os níveis que «Armaduras» liga e desliga: o dos ferros e, na planta de montagem da treliçada, as vigotas e os
    tipos delas (pedido de 22/11/2026: na treliçada o botão liga e desliga as vigotas da laje positiva)."""
    from estructo.aplicacoes import laje_desenho as ld
    from estructo.aplicacoes import trelicada_desenho as td
    niveis = {ld.N_FERRO}
    a = doc.aplicacao if isinstance(doc.aplicacao, dict) else {}
    if a.get("formato") == "montagem":
        niveis |= {td.N_VIGOTA, td.N_TIPO_VIGOTA}
    return niveis


def e_armadura(doc, o) -> bool:
    """O objeto sai com «Armaduras» desligado: todo ferro e os objetos dos níveis de `niveis_das_armaduras`."""
    return o.ferro is not None or o.nivel in niveis_das_armaduras(doc)


def face_do_documento(doc) -> str:
    """"M+" (planta positiva, montagem da treliçada) ou "M-" (planta negativa)."""
    from estructo.lajes import dimensionamento as dm
    from estructo.lajes import planta_faixas as pf
    a = doc.aplicacao if isinstance(doc.aplicacao, dict) else {}
    return pf.NEGATIVOS if a.get("face") == dm.SUPERIOR else pf.POSITIVOS


def faixas(edificio, pavimento, processamento, tipo: str, direcao: str, malha: float = 0.0,
           conv=lambda m: m, unidade: str = "kN·m") -> Sobreposicao:
    """As faixas de esforços (`planta_faixas.cena`) do `tipo` e da `direcao`: o retângulo (verde do processamento,
    azul a editada) e o rótulo do TQS no meio, ao longo das barras."""
    import math

    from estructo.lajes import faixas as fx
    from estructo.lajes import planta_faixas as pf
    c = pf.cena(edificio, pavimento, processamento, tipo, direcao, malha)
    s = Sobreposicao(cena=c)
    for r in c.faixas:
        x0, y0, x1, y1 = r.retangulo
        cor = COR_FAIXA_EDITADA if getattr(r, "editada", False) else COR_FAIXA
        s.linhas.append(([(x0, y0), (x1, y0), (x1, y1), (x0, y1), (x0, y0)], cor))
        texto = fx.rotulo(r, conv, unidade)
        ang = 0.0 if x1 - x0 >= y1 - y0 else math.pi / 2          # ao longo do lado maior da faixa
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        s.textos.append((texto, (cx, cy), ang, ALTURA_TEXTO_MM, cor))
    return s


def diagramas(proc, lajes_ids, direcao: str, conv=lambda m: m, unidade: str = "kN·m",
              so_extremos: bool = False, cor_positivo: str = COR_POSITIVO, cor_negativo: str = COR_NEGATIVO,
              texto_pelo_sinal: bool = False, omitir_zero: bool = False, afastamento: float = 0.0,
              combinacoes=None) -> Sobreposicao:
    """As barras de laje da grelha resolvida `proc` (`vigas.processamento.ProcessamentoGrelha`) das lajes `lajes_ids`,
    na `direcao` ("x" ou "y"), coloridas pelo sinal do momento por metro e com o valor de maior módulo de cada trecho
    de mesmo sinal. `so_extremos` (botão «Máximo/mínimo», pedido do Eng. Rodrigo, 23/11/2026): só o máximo positivo e
    o mínimo negativo de cada barra da grelha (não do alinhamento: pedido de 23/11/2026 11h56).

    `cor_positivo`/`cor_negativo`: o editor de lajes protendidas usa verde no positivo e vermelho no negativo (Eng.
    Rodrigo, 05/12/2026 19h18); `texto_pelo_sinal` escreve cada valor na cor do sinal dele; `omitir_zero` não escreve
    o valor que arredonda a 0,00 na unidade da tela (só poluía a planta, LP.2); `afastamento` (m do modelo) afasta a
    base do texto da linha da barra, para o lado de cima da leitura (regra do Eng. Rodrigo de 22/11/2026: texto nunca
    colado na linha). `combinacoes`: as combinações da envoltória (padrão: as de ELU da grelha); o editor de lajes
    protendidas passa a «HIPER» (só o hiperestático de protensão, LP.4)."""
    from estructo.analitico import combinacoes as cm
    from estructo.fundacoes.blocos import cargas as cb
    from estructo.lajes.esforcos import _direcao
    snap = proc.snapshot
    ids = set(map(str, lajes_ids))
    barras = [b for b in snap.barras if b.tipo == "grelha_laje" and str(b.origem[0].elemento_id) in ids
              and _direcao(b) == direcao and (b.largura_tributaria or 0) > 0]
    elu = [c for c in proc.combinacoes if c.finalidade == cb.ELU] if combinacoes is None else list(combinacoes)
    s = Sobreposicao()
    if not barras or not elu:
        return s
    casos = sorted({caso for c in elu for caso, _f in c.parcelas})
    k = 0 if direcao == "x" else 1
    por_barra = []
    for b in barras:
        largura = float(b.largura_tributaria)
        pts, ms = [], []
        for e in cm.estacoes(snap, b.id):
            p = cm.ponto_da_estacao(snap, e)
            my = {caso: float(cm.esforcos_na_estacao(snap, proc.resultados[caso], e)[4]) for caso in casos}
            vals = [-sum(f * my[caso] for caso, f in c.parcelas) / largura for c in elu]
            pts.append((float(p[0]), float(p[1])))
            ms.append(max(vals, key=abs))
        if pts[0][k] > pts[-1][k]:
            pts, ms = pts[::-1], ms[::-1]
        por_barra.append((pts, ms))
    # as barras de um alinhamento encadeadas onde a ponta de uma é o início da outra (a viga interrompe a cadeia)
    por_barra.sort(key=lambda pm: (round(pm[0][0][1 - k], 4), pm[0][0][k]))
    cadeias: list = []
    for pts, ms in por_barra:
        if cadeias and _mesmo_ponto(cadeias[-1][0][-1], pts[0]):
            cadeias[-1][0].extend(pts)          # o nó repetido: cada barra com o seu momento nele
            cadeias[-1][1].extend(ms)
        else:
            cadeias.append((list(pts), list(ms)))
    import math
    ang = 0.0 if direcao == "x" else math.pi / 2

    def onde(p):
        return (p[0], p[1] + afastamento) if direcao == "x" else (p[0] - afastamento, p[1])

    def cor_do_texto(m: float) -> str:
        if not texto_pelo_sinal:
            return COR_TEXTO
        return cor_negativo if m < 0 else cor_positivo
    for pts, ms in cadeias:
        for trecho, sinal in trechos_por_sinal(pts, ms):
            s.linhas.append((trecho, cor_negativo if sinal < 0 else cor_positivo))
        if so_extremos:
            continue
        # um valor por trecho de mesmo sinal: o de maior módulo, escrito no ponto dele
        for j in [max(range(i0, i1 + 1), key=lambda i: abs(ms[i])) for i0, i1 in _faixas_de_sinal(ms)]:
            if omitir_zero and round(conv(ms[j]), 2) == 0:
                continue
            texto = f"{conv(ms[j]):.2f}".replace(".", ",") + f"{unidade}/m"
            s.textos.append((texto, onde(pts[j]), ang, ALTURA_TEXTO_MM, cor_do_texto(ms[j])))
    if so_extremos:                             # «cada barra da grelha» (Eng. Rodrigo, 23/11/2026 11h56)
        for pts, ms in por_barra:
            for j in indices_extremos(ms):
                if omitir_zero and round(conv(ms[j]), 2) == 0:
                    continue
                texto = f"{conv(ms[j]):.2f}".replace(".", ",") + f"{unidade}/m"
                s.textos.append((texto, onde(pts[j]), ang, ALTURA_TEXTO_MM, cor_do_texto(ms[j])))
    return s


def indices_extremos(ms) -> list[int]:
    """Índices do máximo positivo e do mínimo negativo da lista (o que existir)."""
    out = []
    jmax = max(range(len(ms)), key=lambda i: ms[i])
    if ms[jmax] > 1e-12:
        out.append(jmax)
    jmin = min(range(len(ms)), key=lambda i: ms[i])
    if ms[jmin] < -1e-12:
        out.append(jmin)
    return out


def _mesmo_ponto(p, q) -> bool:
    return abs(p[0] - q[0]) < 1e-6 and abs(p[1] - q[1]) < 1e-6


def _sinais(ms) -> list[int]:
    """+1 ou −1 em cada estação. O momento nulo segue o sinal da estação anterior; no começo da linha, o da primeira não nula."""
    s = next((-1 if m < 0 else 1 for m in ms if abs(m) > 1e-12), 1)
    out = []
    for m in ms:
        if abs(m) > 1e-12:
            s = -1 if m < 0 else 1
        out.append(s)
    return out


def _faixas_de_sinal(ms) -> list[tuple[int, int]]:
    """Índices (início, fim) das estações seguidas de mesmo sinal."""
    sinais = _sinais(ms)
    inicios = [0] + [i for i in range(1, len(ms)) if sinais[i] != sinais[i - 1]]
    return list(zip(inicios, [i - 1 for i in inicios[1:]] + [len(ms) - 1]))


def trechos_por_sinal(pts, ms) -> list[tuple[list, int]]:
    """Divide a barra (pontos e momentos nas estações, em ordem) onde o momento troca de sinal, pelo zero interpolado
    linearmente entre as duas estações, ou na própria estação de momento nulo: [(pontos do trecho, +1 ou −1)]."""
    if not pts:
        return []
    sinais = _sinais(ms)
    out, atual = [], [pts[0]]
    for i in range(1, len(pts)):
        if sinais[i] != sinais[i - 1]:
            t = ms[i - 1] / (ms[i - 1] - ms[i])
            z = (pts[i - 1][0] + t * (pts[i][0] - pts[i - 1][0]), pts[i - 1][1] + t * (pts[i][1] - pts[i - 1][1]))
            if t > 1e-9:
                atual.append(z)
            out.append((atual, sinais[i - 1]))
            atual = [z]
        atual.append(pts[i])
    out.append((atual, sinais[-1]))
    return [(t, sg) for t, sg in out if len(t) >= 2]


def plantas_do_pavimento(edificio, doc) -> list[tuple[str, str]]:
    """[(rótulo, id do documento)] das plantas do mesmo pavimento do `doc` que o seletor do editor alterna sem sair dele
    (pedido de 22/11/2026): armaduras positivas, negativas, de cisalhamento (D-2615), montagem e tabelas da treliçada e punção/cisalhamento de
    cada pilar. Vazio quando o `doc` não é planta de laje nem de punção."""
    from estructo.aplicacoes.laje_desenho import AMPLIADA, CISALHAMENTO, COMPLEMENTAR
    from estructo.lajes import dimensionamento as dm
    a = doc.aplicacao if isinstance(doc.aplicacao, dict) else {}
    pav = None
    if a.get("tipo") == "laje":
        ids = set(map(str, a.get("lajes") or ()))
        pav = next((p for p in edificio.pavimentos if any(la.id in ids for la in p.lajes)), None)
    elif a.get("tipo") == "puncao":
        pav = next((p for p in edificio.pavimentos if p.id == getattr(doc, "pavimento_id", None)), None)
    if pav is None:
        return []
    lajes = {la.id for la in pav.lajes}
    pilares = {p.id: p.nome for p in edificio.pilares}
    ordem = {dm.INFERIOR: 0, COMPLEMENTAR: 1, dm.SUPERIOR: 2, CISALHAMENTO: 3}
    saida = []
    for d in edificio.documentos:
        ad = d.aplicacao if isinstance(d.aplicacao, dict) else {}
        if ad.get("tipo") == "laje" and lajes & set(map(str, ad.get("lajes") or ())):
            if ad.get("formato") == "montagem":
                saida.append(((3, ""), "Montagem da treliçada", d.id))
            elif "face" in ad:
                rot = {dm.INFERIOR: "Armaduras positivas", COMPLEMENTAR: "Armaduras positivas complementares", CISALHAMENTO: "Armaduras de cisalhamento"}.get(
                    ad["face"], "Armaduras negativas")
                parte = ad.get(AMPLIADA, "")
                saida.append(((ordem.get(ad["face"], 4), parte), f"{rot} ({parte})" if parte else rot, d.id))
            else:
                saida.append(((4, d.nome), d.nome, d.id))
        elif ad.get("tipo") == "puncao" and getattr(d, "pavimento_id", None) == pav.id:
            nome = pilares.get(ad.get("pilar_id"), str(ad.get("pilar_id", "")))
            saida.append(((5, nome), f"Punção/cisalhamento {nome}", d.id))
    return [(r, i) for _k, r, i in sorted(saida, key=lambda s: s[0])]
