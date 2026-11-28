"""Punção do pilar sob laje lisa do modelo pelo motor do CalcPunc (P.6d1, fatia 1 de punção, 22/11/2026). Sem Qt.

Só traduz (ordem de 15/11/2026: reusar o motor da família; pedido de 22/11/2026: «utilize o punçãoCalc e
detalhamentos que ele já gera»): monta a `calcpunc.calculo.Entrada` a partir do modelo e das reações da grelha do
pavimento, roda `calculo.calcular` e `detalhamento.detalhar` sem mudar nada do app.

Tradução (hipóteses na D-490, adotadas pela regra de não parar):
- pilares: os que apoiam a planta (lance da planta de baixo), retangular alinhado aos eixos (ângulo múltiplo de 90°)
  ou circular, sob uma laje maciça e sem viga chegando a ele (laje lisa). O sistema do CalcPunc é o do pilar: origem
  no centroide da seção, x e y globais, b em x e h em y;
- posição (seletor 3 × 3 do CalcPunc): uma face é borda livre quando o ponto a 2d dela, no meio da face, não está em
  laje maciça da planta (o CalcPunc trata o pilar faceado com a borda; laje que passa menos de 2d além da face fica
  como borda, a hipótese conservadora: o contorno C′ a 2d seria cortado de qualquer jeito);
- esforços (19.5.2): por combinação de ELU da grelha, FSd = Σ RZ dos apoios do pilar (nó comum no centroide com o G11
  desligado, ou um apoio por barra de laje com o G11 ligado) e o momento desbalanceado pela resultante das reações em
  relação ao centroide do pilar, com os momentos das molas: Mx,tot = Σ (y − yc)·RZ + RX e My,tot = Σ −(x − xc)·RZ + RY.
  Na convenção do CalcPunc, o momento «na direção x» (Myk, desloca a reação ao longo de x) é F·ex = −My,tot e o «na
  direção y» (Mxk) é F·ey = Mx,tot; na borda, positivo quando a resultante vai para dentro da laje (calculo.py,
  19.5.2.3), por isso o sinal troca quando a borda livre é a direita ou a superior. Os valores já são de cálculo: entram
  como carregamentos com γf = 1,0 e kN → tf pelo fator 10 do próprio app (ida e volta exatas);
- colapso progressivo (19.5.4): o CalcPunc aplica γf = 1,2 ao F do carregamento, aqui o FSd do ELU: As,ccp sai maior
  (conservador). A armadura positiva da laje lisa ainda não é dimensionada: o resultado dá a As,ccp necessária e fica
  «não verificado» até a fatia do positivo;
- laje: h e cobrimento do edifício (os da fatia de lajes), fck da planta, d pela regra do CalcPunc (`projeto.alturas_
  uteis`, camada externa em x, estribo entre a face e as barras) com a bitola do negativo dos critérios; ρ da armadura
  de flexão: a dos critérios, ou a mínima da Tabela 17.3 (a menor que a laje pode ter: τRd1 por baixo, conservador);
- aberturas da laje a menos de 10d do pilar entram como furos do CalcPunc pelo retângulo envolvente (a abertura
  maior, conservador);
- critérios do CalcPunc: os padrões do app (`parametros.Criterios`, as decisões aprovadas dele), com a armadura e a
  bitola dos critérios do Estructo.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from estructo import criterios as cr
from estructo.geometria import poligonos as pg
from estructo.puncao.calcpunc import calculo as calc
from estructo.puncao.calcpunc import detalhamento as dt
from estructo.puncao.calcpunc import geometria as geo
from estructo.puncao.calcpunc import parametros as pm

KN_POR_TF = 10.0
ARMADURAS = {"Estribos fechados": (pm.ESTRIBO, pm.FECHADO), "Pente": (pm.ESTRIBO, pm.PENTE),
             "Conectores tipo stud": (pm.STUD, pm.FECHADO)}
FUROS_ATE_D = 10.0
COLAPSO_NAO_VERIFICADO = "Colapso progressivo (19.5.4) não verificado"          # aberturas a menos de 10d do pilar entram no cálculo


class ErroPuncao(ValueError):
    """O pilar não entra na punção desta fatia (o texto diz o motivo)."""


@dataclass
class EsforcoPilar:
    combinacao: str
    f: float                 # kN, FSd (positivo = compressão no pilar)
    m_dir_x: float           # kN·m, momento desbalanceado na direção x (F·ex), sistema global
    m_dir_y: float           # kN·m, na direção y (F·ey)


@dataclass
class PuncaoPilar:
    pilar_id: str
    nome: str
    pavimento_id: str
    laje_id: str
    posicao: str
    centro: tuple[float, float]          # m, centroide da seção (origem do sistema do CalcPunc)
    entrada: calc.Entrada
    esforcos: list[EsforcoPilar]
    resultado: calc.Resultado | None = None
    detalhamento: dt.Detalhamento | None = None
    avisos: list[str] = field(default_factory=list)
    erros_capitel: list[str] = field(default_factory=list)     # L.10n4: C″ fora do capitel da nervurada

    @property
    def erros(self) -> list[str]:
        """Os erros do CalcPunc sem o do colapso progressivo não verificado (vai para os avisos, D-490), mais o do
        capitel que não cobre o último contorno (L.10n4)."""
        r = self.resultado
        return ([] if r is None else [e for e in r.erros if not e.startswith(COLAPSO_NAO_VERIFICADO)]) + \
            list(self.erros_capitel)

    @property
    def ok(self) -> bool:
        """Punção atendida (contornos C, C′, C″ e armadura). O colapso progressivo sem a armadura positiva informada
        não reprova aqui: fica «a verificar» com a As,ccp necessária nos avisos (D-490)."""
        r = self.resultado
        if r is None:
            return False
        colapso_ok = r.colapso is None or not r.colapso.verificado or r.colapso.ok
        return (not self.erros and r.c.ok and (not r.precisa_armadura or (r.armadura is not None and r.armadura.ok))
                and colapso_ok)


def _crit(projeto, edificio, chave, pavimento_id=None):
    return cr.valor_efetivo(chave, getattr(projeto, "criterios", ()) or (), edificio.norma, edificio=edificio.id,
                            pavimento=pavimento_id).valor


# --- geometria -------------------------------------------------------------------------------------------------------
def secao_do_pilar(edificio, pavimento, pilar):
    """(polígono em planta, lance) do lance que chega à planta por baixo; None se o pilar não apoia a planta."""
    from estructo.geometria.solidos import contorno_do_pilar
    from estructo.modelo.elementos import lances_no_nivel
    if lances_no_nivel(edificio, pilar, pavimento.id)[0] is None:       # D-590: o lance da planta é o que chega
        return None
    lance = pilar.lance(pavimento.id)
    if lance is None:
        return None
    return list(contorno_do_pilar(pilar, lance)), lance


def _caixa(poli):
    xs, ys = [p[0] for p in poli], [p[1] for p in poli]
    return min(xs), max(xs), min(ys), max(ys)


def pilar_calcpunc(pilar, poli, lance) -> tuple[calc.Pilar, tuple[float, float]]:
    """(pilar do CalcPunc sem a posição, centroide em m). ErroPuncao fora do escopo da fatia."""
    if pilar.forma == "Circular":
        x0, x1, y0, y1 = _caixa(poli)
        c = ((x0 + x1) / 2.0, (y0 + y1) / 2.0)
        d = round(lance.b * 100.0, 6)
        return calc.Pilar(pilar.nome, d, d, d, "interno"), c
    if pilar.forma != "Retangular" or lance.poligono:
        raise ErroPuncao(f"{pilar.nome}: seção {pilar.forma.lower()} fica para a fatia seguinte da punção")
    x0, x1, y0, y1 = _caixa(poli)
    alinhado = len(poli) == 4 and all(min(abs(x - x0), abs(x - x1)) < 1e-6 and min(abs(y - y0), abs(y - y1)) < 1e-6
                                      for x, y in poli)
    if not alinhado:
        raise ErroPuncao(f"{pilar.nome}: pilar girado fora de 0° e 90° fica para a fatia seguinte da punção")
    c = ((x0 + x1) / 2.0, (y0 + y1) / 2.0)
    return calc.Pilar(pilar.nome, round((x1 - x0) * 100.0, 6), round((y1 - y0) * 100.0, 6), None, "interno"), c


def capiteis(laje) -> list:
    """Caixas (x0, x1, y0, y1) dos capitéis (regiões maciças) da laje nervurada; [] nas demais (L.10n4, D-503)."""
    if getattr(laje, "nervura", None) is None:
        return []
    return [_caixa(c) for c in (getattr(laje.nervura, "capiteis", None) or ()) if len(c) >= 3]


def _no_capitel(pavimento, ponto) -> bool:
    for laje in pavimento.lajes:
        if laje.nervura is None or len(laje.contorno) < 3:
            continue
        if any(x0 - 1e-9 <= ponto[0] <= x1 + 1e-9 and y0 - 1e-9 <= ponto[1] <= y1 + 1e-9
               for x0, x1, y0, y1 in capiteis(laje)):
            return True
    return False


def _em_nervurada(pavimento, ponto) -> bool:
    return any(laje.nervura is not None and len(laje.contorno) >= 3
               and pg.ponto_no_poligono(ponto, laje.contorno) != pg.FORA for laje in pavimento.lajes)


def _em_laje_macica(pavimento, ponto) -> bool:
    if _no_capitel(pavimento, ponto):                     # L.10n4: o capitel da nervurada é maciço
        return True
    for laje in pavimento.lajes:
        if laje.tipo != "Maciça" or laje.nervura is not None or len(laje.contorno) < 3:
            continue
        if pg.ponto_no_poligono(ponto, laje.contorno) == pg.FORA:
            continue
        if any(pg.ponto_no_poligono(ponto, f) == pg.DENTRO for f in laje.furos):
            continue
        return True
    return False


def laje_do_pilar(pavimento, poli):
    """A laje maciça que envolve o pilar (centroide ou um vértice no contorno dela), ou a nervurada com o centroide do
    pilar num capitel (L.10n4, D-503); None se não há."""
    c = pg.centroide(poli)
    for laje in sorted(pavimento.lajes, key=lambda x: x.nome):
        if any(x0 - 1e-9 <= c[0] <= x1 + 1e-9 and y0 - 1e-9 <= c[1] <= y1 + 1e-9 for x0, x1, y0, y1 in capiteis(laje)):
            return laje
        if laje.tipo != "Maciça" or laje.nervura is not None or len(laje.contorno) < 3:
            continue
        if pg.ponto_no_poligono(c, laje.contorno) != pg.FORA or \
                any(pg.ponto_no_poligono(p, laje.contorno) != pg.FORA for p in poli):
            return laje
    return None


def vigas_no_pilar(pavimento, poli) -> list:
    """Vigas da planta que chegam ao pilar (algum trecho do eixo toca o polígono)."""
    saida = []
    for v in pavimento.vigas:
        pts = list(getattr(v, "pontos", []) or [])
        if any(_toca(a, b, poli) for a, b in zip(pts, pts[1:])):
            saida.append(v)
    return saida


def _toca(a, b, poli) -> bool:
    if pg.ponto_no_poligono(a, poli) != pg.FORA or pg.ponto_no_poligono(b, poli) != pg.FORA:
        return True
    n = 20
    return any(pg.ponto_no_poligono((a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n), poli) != pg.FORA
               for k in range(1, n))


def posicao(pavimento, caixa_m, d_m: float) -> str:
    """Seletor 3 × 3 do CalcPunc pelas faces livres (ponto a 2d do meio da face fora de laje maciça)."""
    x0, x1, y0, y1 = caixa_m
    xm, ym, a = (x0 + x1) / 2.0, (y0 + y1) / 2.0, 2.0 * d_m
    pontos = ((pm.ESQUERDA, (x0 - a, ym)), (pm.DIREITA, (x1 + a, ym)), (pm.INFERIOR, (xm, y0 - a)),
              (pm.SUPERIOR, (xm, y1 + a)))
    livres = {nome for nome, p in pontos if not _em_laje_macica(pavimento, p)}
    # L.10n4 (D-503): o C′ a 2d da face cortaria as nervuras (cubetas): o capitel tem de cobri-lo
    curtas = [nome for nome, p in pontos if nome in livres and _em_nervurada(pavimento, p)]
    if curtas:
        raise ErroPuncao(f"capitel não cobre o contorno C′ a 2d = {a * 100:.0f} cm da face do pilar (lado "
                         f"{', '.join(curtas)}): aumente o capitel (19.5.1, D-503)")
    for nome, faces in pm.POSICOES.items():
        if faces == frozenset(livres):
            return nome
    raise ErroPuncao("faces livres opostas (laje estreita) não têm posição no CalcPunc: " + ", ".join(sorted(livres)))


def furos_perto(laje, centro, caixa_m, d_m: float) -> list[geo.Furo]:
    x0, x1, y0, y1 = caixa_m
    saida = []
    for f in laje.furos:
        fx0, fx1, fy0, fy1 = _caixa(f)
        dist = math.hypot(max(0.0, fx0 - x1, x0 - fx1), max(0.0, fy0 - y1, y0 - fy1))
        if dist <= FUROS_ATE_D * d_m:
            saida.append(geo.Furo(round(((fx0 + fx1) / 2.0 - centro[0]) * 100.0, 6),
                                  round(((fy0 + fy1) / 2.0 - centro[1]) * 100.0, 6),
                                  round((fx1 - fx0) * 100.0, 6), round((fy1 - fy0) * 100.0, 6)))
    return saida


# --- esforços --------------------------------------------------------------------------------------------------------
def nos_do_pilar(snap, pilar_id: str) -> list[str]:
    return sorted({v.no for v in snap.vinculos if any(o.elemento_id == pilar_id for o in v.origem)})


def esforcos_do_pilar(proc, pilar_id: str, centro) -> list[EsforcoPilar]:
    """Por combinação de ELU da grelha resolvida (`vigas.processamento.resolver_grelha`)."""
    from estructo.analitico import combinacoes as cm
    from estructo.fundacoes.blocos import cargas as cb
    snap = proc.snapshot
    nos = nos_do_pilar(snap, pilar_id)
    if not nos:
        raise ErroPuncao("o pilar não apoia a grelha da planta")
    xy = {n.id: (n.x, n.y) for n in snap.nos}
    saida = []
    for c in proc.combinacoes:
        if c.finalidade != cb.ELU:
            continue
        r = cm.combinar(proc.resultados, c).reacoes
        f = mx = my = 0.0
        for no in nos:
            rr = r.get(no)
            if rr is None:
                continue
            x, y = xy[no][0] - centro[0], xy[no][1] - centro[1]
            f += rr[2]
            mx += y * rr[2] + rr[3]
            my += -x * rr[2] + rr[4]
        saida.append(EsforcoPilar(c.nome, f, -my, mx))
    return saida


def carregamentos(esforcos: list[EsforcoPilar], livres: frozenset[str]) -> list[calc.Carregamento]:
    """Em tf e tf·m, convenção do CalcPunc (m["x"] = Myk, m["y"] = Mxk; na borda, positivo para dentro da laje)."""
    sx = -1.0 if pm.DIREITA in livres else 1.0
    sy = -1.0 if pm.SUPERIOR in livres else 1.0
    return [calc.Carregamento(e.combinacao, e.f / KN_POR_TF, sy * e.m_dir_y / KN_POR_TF, sx * e.m_dir_x / KN_POR_TF)
            for e in esforcos]


# --- entrada ---------------------------------------------------------------------------------------------------------
def alturas_uteis(h_cm: float, c_cm: float, phi_flexao_mm: float, phi_t_mm: float | None) -> tuple[float, float]:
    """(dx, dy) em cm pela regra do CalcPunc (`projeto.alturas_uteis`, camada externa em x)."""
    if phi_t_mm:
        c_cm += phi_t_mm / 10.0
    f = phi_flexao_mm / 10.0
    return h_cm - c_cm - f / 2.0, h_cm - c_cm - f - f / 2.0


def puncao_do_pilar(projeto, edificio, pavimento_id: str, pilar, proc) -> PuncaoPilar:
    """Monta a entrada, calcula e detalha. ErroPuncao quando o pilar não entra nesta fatia."""
    from estructo.lajes.processamento import cobrimento_da_laje
    from estructo.vigas.parametros import rho_min_tabela
    pav = next(p for p in edificio.pavimentos if p.id == pavimento_id)
    secao = secao_do_pilar(edificio, pav, pilar)
    if secao is None:
        raise ErroPuncao(f"{pilar.nome}: não apoia a planta")
    poli, lance = secao
    laje = laje_do_pilar(pav, poli)
    if laje is None:
        raise ErroPuncao(f"{pilar.nome}: sem laje maciça sobre o pilar")
    vigas = vigas_no_pilar(pav, poli)
    if vigas:
        raise ErroPuncao(f"{pilar.nome}: vigas chegando ao pilar ({', '.join(v.nome for v in vigas)}); punção só em "
                         "laje lisa nesta fatia")
    cp_pilar, centro = pilar_calcpunc(pilar, poli, lance)
    armadura = str(_crit(projeto, edificio, "puncao_armadura", pav.id))
    tipo, estilo = ARMADURAS[armadura]
    phi = float(_crit(projeto, edificio, "puncao_bitola", pav.id))
    if phi not in pm.BITOLAS_MM:
        raise ErroPuncao(f"bitola de punção {phi:g} mm fora da lista do CalcPunc")
    phi_f = float(_crit(projeto, edificio, "puncao_bitola_flexao", pav.id))
    rho = float(_crit(projeto, edificio, "puncao_rho_flexao", pav.id))
    fck = float(edificio.fck_do_pavimento(pav))
    h = round(laje.espessura * 100.0, 6)
    c = round(cobrimento_da_laje(edificio) * 100.0, 6)
    dx, dy = alturas_uteis(h, c, phi_f, phi if tipo == pm.ESTRIBO else None)
    avisos = []
    if rho <= 0.0:
        rho = rho_min_tabela(fck) * 100.0
        avisos.append(f"ρ da armadura de flexão = mínima da Tabela 17.3 ({rho:.3f} %), hipótese conservadora (D-490)")
    caixa = _caixa(poli)
    pos = posicao(pav, caixa, (dx + dy) / 200.0)
    if cp_pilar.circular and pos != "interno":
        raise ErroPuncao(f"{pilar.nome}: pilar circular só interno no CalcPunc")
    cp_pilar.posicao = pos
    esf = esforcos_do_pilar(proc, pilar.id, centro)
    if not esf:
        raise ErroPuncao("o processamento não tem combinação de ELU")
    crit = pm.Criterios(kn_por_tf=KN_POR_TF, gama_f=1.0, fyk=500.0, rho_das_barras=False, detalhe_estribo=estilo)
    lj = calc.Laje(h=h, dx=dx, dy=dy, fck=fck, rho_x=rho, rho_y=rho, cobrimento=c)
    entrada = calc.Entrada(cp_pilar, lj, carregamentos(esf, cp_pilar.livres), calc.ArmaduraPuncao(tipo, phi),
                           furos_perto(laje, centro, caixa, (dx + dy) / 200.0), crit)
    res = PuncaoPilar(pilar.id, pilar.nome, pav.id, laje.id, pos, centro, entrada, esf, avisos=avisos)
    res.resultado = calc.calcular(entrada)
    res.detalhamento = dt.detalhar(res.resultado)
    res.erros_capitel = contorno_fora_do_capitel(laje, caixa, res.resultado)
    if res.resultado.colapso is not None and not res.resultado.colapso.verificado:
        res.avisos.append(f"colapso progressivo (19.5.4): As,ccp ≥ {res.resultado.colapso.as_nec:.2f} cm² "
                          "na armadura positiva que cruza as faces do pilar; a conferir quando o positivo da laje "
                          "lisa for dimensionado (D-490)")
    return res


def contorno_fora_do_capitel(laje, caixa_pilar, resultado) -> list[str]:
    """L.10n4 (D-503): com armadura de punção, o contorno C″ (2d além da última linha, 19.5.3.2) fica dentro do
    capitel; fora dele o concreto entre as cubetas não é a laje maciça do cálculo. Sem armadura, o C′ (já exigido na
    posição). Erros por face (só as faces com laje do lado)."""
    caps = capiteis(laje)
    if not caps or resultado is None:
        return []
    x0, x1, y0, y1 = caixa_pilar
    cx, cy = (x0 + x1) / 2.0, (y0 + y1) / 2.0
    cap = next((c for c in caps if c[0] - 1e-9 <= cx <= c[1] + 1e-9 and c[2] - 1e-9 <= cy <= c[3] + 1e-9), None)
    if cap is None:
        return []
    a = resultado.armadura
    if not resultado.precisa_armadura or a is None:
        return []
    r = (a.distancia_linha(a.n_linhas) + 2.0 * resultado.d) / 100.0           # m, da face do pilar
    livres = resultado.entrada.pilar.livres
    folgas = {pm.ESQUERDA: x0 - cap[0], pm.DIREITA: cap[1] - x1, pm.INFERIOR: y0 - cap[2], pm.SUPERIOR: cap[3] - y1}
    curtas = [f"{nome} ({folga * 100:.0f} cm)" for nome, folga in folgas.items()
              if nome not in livres and folga < r - 1e-6]
    if not curtas:
        return []
    return [f"contorno C″ a {r * 100:.0f} cm da face sai do capitel: {', '.join(curtas)}; aumente o capitel "
            "(19.5.3.2, D-503)"]


def pilares_candidatos(edificio, pavimento) -> list:
    """Pilares que apoiam a planta sob laje maciça e sem viga chegando (ou com a punção obrigatória marcada)."""
    saida = []
    for p in sorted(edificio.pilares, key=lambda x: x.nome):
        secao = secao_do_pilar(edificio, pavimento, p)
        if secao is None or laje_do_pilar(pavimento, secao[0]) is None:
            continue
        if vigas_no_pilar(pavimento, secao[0]) and not p.puncao_obrigatoria:
            continue
        saida.append(p)
    return saida


def processar_pavimento(projeto, edificio, pavimento_id: str, proc=None) -> tuple[list[PuncaoPilar], list[str]]:
    """Punção de todos os pilares candidatos da planta: (resultados, avisos dos que não entraram)."""
    from estructo.vigas import processamento as vp
    pav = next(p for p in edificio.pavimentos if p.id == pavimento_id)
    candidatos = pilares_candidatos(edificio, pav)
    if not candidatos:
        return [], []
    if proc is None:
        proc = vp.resolver_grelha(projeto, edificio, pavimento_id)
    saida, avisos = [], []
    for p in candidatos:
        try:
            saida.append(puncao_do_pilar(projeto, edificio, pavimento_id, p, proc))
        except ErroPuncao as erro:
            avisos.append(f"{pav.nome}: {erro}")
    return saida, avisos
