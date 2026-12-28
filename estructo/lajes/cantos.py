"""L.7c5 (D-1140): armadura de canto da laje maciça apoiada em vigas. Sem Qt; m na planta, cm nos trechos.

No canto formado por duas bordas sem continuidade (apoiadas nas vigas, sem laje vizinha), os momentos volventes
tendem a levantar o canto, que a viga impede: a face de cima fissura na diagonal. A NBR 6118 (19.3.3.2 e 20.1) só
diz que esses esforços pedem armadura; a quantidade e a extensão vêm da prática brasileira:

- Pinheiro, Muzardo e Santos, «Lajes maciças», USP-EESC (2003), cap. 11, item 11.10 e figura 9: no canto entre
  duas bordas simplesmente apoiadas, malha ortogonal de cima com, em cada direção, pelo menos metade da armadura do
  centro da laje na direção mais armada (as,x / 2), estendida até lx/5 a partir das faces dos apoios (lx = menor
  vão); a de baixo não precisa de reforço porque os positivos correm constantes até os apoios;
- Bastos, «Lajes de concreto», UNESP (2015), item 3.8.4 e figura 25 (a partir de Leonhardt e Mönnig): o mesmo
  arranjo, ancorado com segurança.

Regras (hipóteses da D-1140):
1. só os cantos entre dois lados com viga e sem continuidade (nem laje vizinha, nem borda livre);
2. As,canto = `fracao` × a maior armadura positiva adotada (cm²/m), em cada direção (padrão 0,5, Pinheiro);
3. região: um quadrado de lado `extensao` × lx (padrão 0,20) a partir das faces das duas vigas do canto;
4. a armadura de cima que já passa na região conta (o negativo de borda chega ao canto nas duas direções): só se
   acrescenta o que falta, com barras intercaladas no meio do espaço entre as barras de cima que já existem, a partir
   do canto; sem barra de cima na região, uma faixa com o espaçamento máximo de 19.3.3.2 (2h e 20 cm) ou menor;
5. a barra nova tem a forma do negativo de borda (dobra na viga, reta, dobra na laje) e passa ℓb (9.4.2.4) além da
   região; o comprimento sobe para o submúltiplo da barra de usina como o negativo de borda;
6. a bitola é a do negativo de borda da mesma direção (ou a menor da lista) e sobe só quando os espaços entre as
   barras existentes não bastam.

FR.5c2 (procedimento França 9501, D-1240): junto a cortina, muro de arrimo ou pilar-parede (`lajes.volvente`) o canto
pede «o As do Mpos máximo, cobrindo ℓx/3, com ℓx/3 de trecho reto, sem contar a tela». Mesmas regras 4 a 6, com:
1. o canto entra mesmo com continuidade num dos lados (a armadura de cima que já passa conta, regra 4); só a borda livre
   fica de fora;
2. As,canto = `fracao_rigido` × a maior armadura positiva adotada (padrão 1,0);
3. região de `extensao_rigido` × ℓx (padrão 1/3) a partir das faces; a barra passa ℓb além dela, então o trecho reto
   dentro da laje passa de ℓx/3;
4. a laje maciça não tem tela: nada a descontar (a tela da treliçada e da nervurada não entra aqui).
No canto que é das duas regras vale a do procedimento França (maior As e maior região).
"""
from __future__ import annotations

import math

from estructo.desenho import distribuicao as ds
from estructo.lajes import armacao as am
from estructo.lajes import dimensionamento as dm
from estructo.lajes import furos
from estructo.lajes.painel import lados_na_viga

PAPEL_CANTO = "armadura de canto"
FRACAO_AS = 0.5
EXTENSAO_LX = 0.20
TOL = 1e-6


def _area(phi_mm: float) -> float:
    return dm.area_barra(phi_mm)


def posicoes_na_faixa(faixa, direcao: str) -> list[float]:
    """Coordenadas transversais (m) das barras da faixa, igualmente espaçadas de `inicio` a `fim`."""
    k = 1 if direcao == "x" else 0
    a, b = faixa.inicio[k], faixa.fim[k]
    n = faixa.quantidade
    if n <= 1:
        return [a] if n == 1 else []
    return [a + i * (b - a) / (n - 1) for i in range(n)]


def _vao_da_barra(faixa, direcao: str) -> tuple[float, float]:
    k = 0 if direcao == "x" else 1
    us = [p[k] for p in faixa.eixo]
    return min(us), max(us)


def cantos_apoiados(painel) -> list[tuple[str, str]]:
    """Os cantos (lado em x, lado em y) entre duas bordas com viga, sem laje vizinha nem borda livre (regra 1)."""
    def apoiado(lado):
        ap = painel.apoios.get(lado)
        return ap is not None and not ap.livre and not ap.vizinha_id and ap.viga_id
    return [(lx, ly) for lx in ("x0", "x1") for ly in ("y0", "y1") if apoiado(lx) and apoiado(ly)]


def _regiao(painel, canto, a: float) -> dict:
    """{direção: (u0, u1)}: o quadrado do canto, de face da viga até `a` para dentro, em cada direção."""
    reg = {}
    for d, lado in (("x", canto[0]), ("y", canto[1])):
        f0, f1 = painel.faces(d)
        reg[d] = (f0, f0 + a) if lado.endswith("0") else (f1 - a, f1)
    return reg


def _dentro_do_contorno(reg: dict, canto, limites: dict) -> dict:
    """D-4176: a região do canto da laje recortada até o outro lado do contorno, na linha a 5 cm do canto (a perna da laje pode ser
    mais estreita que a região). `limites`: direção → (linha t → (_, menor, maior, _), onde as barras têm de parar, ou None na linha que
    não sai da viga do canto)."""
    novo = {}
    for d, lado_t in (("x", canto[1]), ("y", canto[0])):
        t0, t1 = reg["y" if d == "x" else "x"]
        lim = limites[d](t0 + 0.05 if lado_t.endswith("0") else t1 - 0.05)
        novo[d] = reg[d] if lim is None else (max(reg[d][0], lim[1] + 0.01), min(reg[d][1], lim[2] - 0.01))
    return novo


def _na_viga(limites, faixa_t: tuple, do_canto_1: bool) -> tuple:
    """A largura da região, a partir do canto, em que as barras saem da viga dele: o lado do canto pode acabar antes (D-4176)."""
    t0, t1 = faixa_t
    n = max(int(round((t1 - t0) / 0.01)), 1)
    k = 0
    while k < n and limites((t1 - (k + 1) * 0.01) if do_canto_1 else (t0 + (k + 1) * 0.01)) is not None:
        k += 1
    if k == n:
        return faixa_t
    return (t1 - k * 0.01, t1) if do_canto_1 else (t0, t0 + k * 0.01)


def existentes(posicoes, direcao: str, reg: dict) -> list[tuple[float, float]]:
    """(coordenada transversal, área cm²) das barras de cima na `direcao` que atravessam a região inteira."""
    outra = "y" if direcao == "x" else "x"
    u0, u1 = reg[direcao]
    t0, t1 = reg[outra]
    achadas = []
    for pos in posicoes:
        if pos.face != dm.SUPERIOR:
            continue
        for f in pos.faixas:
            d = f.direcao or pos.direcao
            if d != direcao:
                continue
            a, b = _vao_da_barra(f, d)
            barras = [(t, min(p, q), max(p, q)) for t, p, q in f.barras] or [(t, a, b) for t in posicoes_na_faixa(f, d)]
            achadas += [(t, _area(pos.bitola)) for t, p, q in barras
                        if t0 - TOL <= t <= t1 + TOL and p <= u0 + TOL and q >= u1 - TOL]
    return sorted(achadas)


def _bitola_do_negativo(posicoes, direcao: str, lado: str, bitolas) -> float:
    for pos in posicoes:
        if pos.papel == dm.NEGATIVA_BORDA and any((f.direcao or pos.direcao) == direcao and f.lado == lado
                                                  for f in pos.faixas):
            return pos.bitola
    return min(bitolas)


def _novas_posicoes(exist, reg_t, falta_cm2_m: float, largura: float, bitolas, phi0: float, s_max: float):
    """Bitola e coordenadas transversais das barras acrescentadas (regras 4 e 6). Devolve (phi, [t], atende)."""
    t0, _t1 = reg_t                            # o canto fica em t0 (o chamador espelha o canto em t1)
    ts = [t for t, _ in exist]
    falta = falta_cm2_m * largura              # cm² na largura da região
    candidatas = sorted(bitolas)
    candidatas = [b for b in candidatas if b >= phi0 - TOL] or [max(candidatas)]
    if len(ts) >= 2:
        meios = sorted((ts[i] + ts[i + 1]) / 2 for i in range(len(ts) - 1))      # a partir do canto
        for phi in candidatas:
            n = math.ceil(falta / _area(phi) - 1e-9)
            if n <= len(meios):
                return phi, meios[:n], True
        return max(candidatas), meios, False
    # sem barra de cima na região: faixa própria com s ≤ s_max (19.3.3.2)
    for phi in candidatas:
        s = math.floor(min(s_max, _area(phi) / falta_cm2_m) * 100 + 1e-9) / 100 if falta_cm2_m > 0 else s_max
        if s < 0.05 - TOL:
            continue
        n = ds.quantidade(max(largura - s, 0.0), s)
        return phi, [t0 + s / 2 + i * s for i in range(n)], True
    return max(candidatas), [], False


def armar(lp, fck: float, fyk: float, fracao: float = FRACAO_AS, extensao: float = EXTENSAO_LX,
          bitolas=(6.3, 8.0, 10.0, 12.5), dobra_viga_cm: int = 15, dobra_no_vao: bool = True,
          submultiplo: bool = True, minimo_cm: int = 100, cobrimento: float = 0.025, apoiados: bool = True,
          rigidos: dict | None = None, fracao_rigido: float = 1.0, extensao_rigido: float = 1 / 3) -> list:
    """Acrescenta à armação da laje maciça as barras de canto que faltam. Devolve os avisos. `apoiados`: os cantos
    entre bordas apoiadas sem continuidade (L.7c5, critério `lajes_canto_armadura`); `rigidos`: {canto: motivo} dos
    cantos junto a cortina ou pilar rígido (FR.5c2, `lajes.volvente.cantos_rigidos`)."""
    from estructo.concreto import ancoragem as anc
    arm, painel = lp.armacao, lp.painel
    avisos = []
    rigidos = {c: m for c, m in (rigidos or {}).items()
               if not any(painel.apoios[lado].livre for lado in c)}
    cantos = sorted(set(cantos_apoiados(painel) if apoiados else []) | set(rigidos))
    if not cantos:
        return avisos
    positivas = [c.as_efetiva for c in lp.dimensionamento.camadas if c.face == dm.INFERIOR]
    if not positivas:
        return avisos
    regra = {c: ((fracao_rigido * max(positivas), extensao_rigido * painel.lx, fracao_rigido,
                  f"momento volvente junto a {rigidos[c]}; procedimento França 9501, D-1240") if c in rigidos
                 else (fracao * max(positivas), extensao * painel.lx, fracao,
                       "momentos volventes; Pinheiro 11.10; D-1140")) for c in cantos}
    h = painel.h
    s_max = min(2 * h, 0.20)
    dobra = am._cm(h - 2 * cobrimento)
    aco = "CA-60" if fyk >= 600 else "CA-50"
    novas = []
    por_canto: dict = {}
    limites = getattr(lp, "limites", None)
    regioes = {}
    for canto in cantos:
        if any(set(canto) <= set(lados_na_viga(painel, f)) for f in painel.furos):
            avisos.append(f"canto {canto[0]}/{canto[1]}: o furo ocupa o canto, sem armadura de canto (D-2732)")
            continue
        req, a, fr, origem = regra[canto]
        reg = regioes[canto] = _regiao(painel, canto, a) if limites is None else _dentro_do_contorno(_regiao(painel, canto, a), canto, limites)
        if min(u1 - u0 for u0, u1 in reg.values()) < 0.10:
            avisos.append(f"canto {canto[0]}/{canto[1]}: menos de 10 cm até o outro lado da laje, sem armadura de canto (D-4176)")
            continue
        for d, lado in (("x", canto[0]), ("y", canto[1])):
            outra = "y" if d == "x" else "x"
            lado_t = canto[1] if d == "x" else canto[0]
            t0, t1 = reg[outra] if limites is None else _na_viga(limites[d], reg[outra], lado_t.endswith("1"))
            larga = t1 - t0
            if larga < 0.10:
                avisos.append(f"canto {canto[0]}/{canto[1]}: a viga acaba a menos de 10 cm do canto, sem armadura de canto em {d} (D-4176)")
                continue
            ex = existentes(arm.posicoes, d, {d: reg[d], outra: (t0, t1)})
            tem = sum(ar for _t, ar in ex) / larga
            if tem >= req - 1e-6:
                continue
            if lado_t.endswith("1"):               # o canto fica em t1: espelhado, a busca começa por lá
                ex_ord, reg_t = [(2 * t1 - t, ar) for t, ar in ex], (t1, 2 * t1 - t0)
            else:
                ex_ord, reg_t = ex, (t0, t1)
            phi0 = _bitola_do_negativo(arm.posicoes, d, lado, bitolas)
            phi, ts, atende = _novas_posicoes(sorted(ex_ord), reg_t, req - tem, larga, bitolas, phi0, s_max)
            if limites is not None and len(ex) < 2 and ts and ts[-1] > reg_t[1] - TOL:   # D-4176: nenhuma barra além da região cortada
                ts = [ts[0] + i * (reg_t[1] - ts[0]) / max(len(ts) - 1, 1) for i in range(len(ts))]
            if lado_t.endswith("1"):
                ts = sorted(2 * t1 - t for t in ts)
            if not ts:
                continue
            ap = painel.apoios[lado]
            e0, e1 = painel.eixos(d)
            lb = anc.lb(fck, phi, aco, True) / 1000.0
            u0, u1 = reg[d]
            if lado.endswith("0"):
                pa, pb = e0 - (ap.b / 2 - ap.cobrimento), u1 + lb
            else:
                pa, pb = u0 - lb, e1 + (ap.b / 2 - ap.cobrimento)
            reta = am._cm(pb - pa)
            dobra_v = max(dobra, int(dobra_viga_cm))
            dobra_l = dobra if dobra_no_vao else 0
            if submultiplo:
                total = dobra_v + dobra_l + reta
                reta += am.submultiplo_usina(total, minimo_cm) - total
            if lado.endswith("0"):
                pb = pa + reta / 100
            else:
                pa = pb - reta / 100
            barras = [(t, pa, pb) for t in ts]
            if limites is not None:                # D-4176: a barra não passa do outro lado do contorno
                barras = [(t, max(pa, menor), min(pb, maior)) for t in ts for _d, menor, maior, _t in [limites[d](t) or (0.0, pa, pb, None)]]
            # a barra representativa: a mais longe do canto (a chamada do lado da viga paralela cabe entre as duas)
            tm = max(ts, key=lambda t: abs(t - (t1 if lado_t.endswith("1") else t0)))

            def pt(u, v, d=d):
                return (u, v) if d == "x" else (v, u)
            um = 0.5 * (pa + pb)
            faixa = am.Faixa([pt(pa, tm), pt(pb, tm)], pt(um, ts[0]), pt(um, ts[-1]), len(ts), lado, d,
                             chave=f"canto {canto[0]}{canto[1]}", parcial=True)
            if any(q[1:] != (pa, pb) for q in barras):
                from estructo.lajes.macica_recortada import _na_faixa
                faixa, reta = _na_faixa(d, barras, 0.5, 0.5, faixa.chave, lado)
                tm = faixa.eixo[0][1 if d == "x" else 0]
            faixa.canto = canto
            por_canto.setdefault(canto, {})[d] = (faixa, tm)
            s = round(ts[1] - ts[0], 3) if len(ts) > 1 else s_max
            novas.append(am.PosicaoLaje(0, PAPEL_CANTO, dm.SUPERIOR, d, phi, s, [dobra_v, reta, dobra_l],
                                        [faixa]))
            total_cm2_m = tem + len(ts) * _area(phi) / larga
            aviso = (f"canto {canto[0]}/{canto[1]}: armadura de canto em {d} (em cima) {len(ts)} ø {_phi(phi)} C="
                     f"{dobra_v + reta + dobra_l}, {_br(total_cm2_m)} cm²/m na região de {_medida({**reg, outra: (t0, t1)})} cm "
                     f"para {_br(req)} cm²/m = {_br(fr)} × As+ ({origem})")
            if not atende:
                aviso += " — NÃO atende: não cabem mais barras entre as existentes"
            avisos.append(aviso)
    # onde a barra da outra direção do mesmo canto cruza esta (a chamada começa depois do cruzamento)
    for canto, fs in por_canto.items():
        for d, (faixa, _tm) in fs.items():
            outra = "y" if d == "x" else "x"
            u0, u1 = regioes[canto][d]
            faixa.cruza = fs[outra][1] if outra in fs else (u0 if canto[0 if d == "x" else 1].endswith("0") else u1)
    for furo in painel.furos:                      # D-2732: a barra de canto também para no furo
        novas = furos.interromper(novas, painel, furo, cobrimento, painel, int(dobra_viga_cm))[0]
    # posições iguais (bitola e trechos) dividem a marca, nas duas direções e nos quatro cantos
    for p in novas:
        igual = next((q for q in arm.posicoes if q.papel == PAPEL_CANTO and q.bitola == p.bitola
                      and q.trechos == p.trechos
                      and q.espacamento == p.espacamento), None)
        if igual is not None:
            igual.faixas += p.faixas
            continue
        p.marca = len(arm.posicoes) + 1
        arm.posicoes.append(p)
    return avisos


def _medida(reg: dict) -> str:
    x, y = (f"{(b - a) * 100:.0f}" for a, b in (reg["x"], reg["y"]))
    return x if x == y else f"{x} x {y}"


def _br(v: float) -> str:
    return f"{v:.2f}".replace(".", ",")


def _phi(v: float) -> str:
    return f"{v:g}".replace(".", ",")
