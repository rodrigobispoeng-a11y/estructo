"""P.6h3: detalhe padrão da cortina de estacas em balanço, do resultado do dimensionamento (P.6h2, motor do MuroCalc).
Sem Qt.

Três documentos por trecho da linha da cortina, no padrão de detalhe do MuroCalc (`murocalc/cortina/dxf_cortina.py`,
item 8.25 do app: corte, estaca no padrão do FundaCalc, seção da viga de coroamento), com as regras de desenho da
casa (Romans, contorno e ferros 0,35 mm pelas camadas, textos afastados das linhas, sem tabela na tela):

1. CORTE TÍPICO (1:50, `parte = "corte"`): a viga de coroamento e a estaca em verdadeira grandeza, do topo ao pé; o solo
   contido à direita (hachura de solo em Γ junto à estaca e sob a linha do terreno) e a escavação à esquerda (hachura
   em Γ sob o fundo da escavação); os níveis em cota absoluta do edifício (topo, fundo da escavação, pé e NA); as cotas
   da escavação H, da ficha, da viga e do diâmetro. Só forma: os ferros vão nos outros dois.
2. ESTACAS (1:50, `parte = "estaca"`): o detalhe do FundaCalc (D-254 do Estructo, D-124 do app), com a armadura que o
   dimensionamento da cortina deu (não a mínima do FundaCalc); arrasamento na face inferior da viga, níveis absolutos.
   N1 a N5 do FundaCalc, «só na relação» (a tabela é a geral da folha).
3. VIGA DE COROAMENTO (`parte = "viga"`): pelo detalhador de vigas (`viga_desenho`, prancha 028 do escritório; pedido do
   Eng. Rodrigo, 27/11/2026, em vez da seção do MuroCalc): elevação com as estacas como apoios, barras rebatidas,
   distribuição dos estribos, «Corte A» e a forma do estribo; a armação é a do motor (`viga_de_coroamento`).

Coordenadas em m. Corte: x na horizontal da seção (0 = eixo da estaca, solo contido para x > 0), y = cota absoluta.
"""
from __future__ import annotations

from estructo.desenho.titulos import TITULO_DETALHE_MM
import math
from types import SimpleNamespace

from estructo.aplicacoes import muro_desenho as md
from estructo.aplicacoes import sapata_desenho as sd
from estructo.aplicacoes import viga_desenho as vd
from estructo.aplicacoes.sapata_desenho import N_COTA, N_SECAO, N_TITULO, TEXTO_MM, VAO
from estructo.desenho import documento as dd
from estructo.vigas import armacao as am
from estructo.vigas import entrada as en
from estructo.modelo.elementos import DesenhoPlanta

N_HACHURA, N_TERRENO, N_NIVEL, N_REF_NIVEL = md.N_HACHURA, md.N_TERRENO, md.N_NIVEL, md.N_REF_NIVEL
NIVEIS_CORTE = ((N_SECAO, "Forma no corte"), (N_HACHURA, "Hachura do concreto"), (N_TERRENO, "Terreno e solo"),
                (N_NIVEL, "Níveis"), (N_REF_NIVEL, "Referência dos níveis"), (N_COTA, "Cotas e rótulos"),
                (N_TITULO, "Título"))
ESCALA_CORTE = 50
ESCALA_ESTACA = 50
ACO = "50A"                       # CA-50 (o motor fixa o CA-50)
FAIXA_SOLO = 0.60                 # m, largura da faixa de hachura de solo no corte
RESERVA = 2.4                     # m, quanto as linhas do terreno passam da peça no corte
COR_SOLO = md.COR_SOLO
COR_CONCRETO = md.COR_CONCRETO


def _br(v: float, casas: int = 2) -> str:
    return f"{v:.{casas}f}".replace(".", ",")


def _cm_br(v_m: float) -> str:
    """Medida em cm com vírgula, uma casa no máximo (600; 696,7)."""
    return sd.texto_cm(v_m).replace(".", ",")


def _cota_abs(v: float) -> str:
    return f"{v:+.2f}".replace(".", ",").replace("-0,00", "+0,00")


def _bitola(phi: float) -> str:
    return f"{phi:g}".replace(".", ",")


def _armadas(d: dict) -> int:
    """Estacas armadas do trecho: todas, ou só as secundárias na secante (P.6h5; documentos antigos sem o campo: todas)."""
    return int(d.get("n_armadas") or d["n_estacas"])


def nome_trecho(cortina, k: int, n: int) -> str:
    return cortina.nome if n == 1 else f"{cortina.nome}-T{k + 1}"


# ------------------------------------------------------------------------------------------------- dados


def dados_do_trecho(cortina, trecho, seg: dict, cota_planta: float) -> dict:
    """O que os desenhos do trecho pedem, num dicionário serializável (vai em `aplicacao["dados"]`): geometria, níveis,
    armadura e as posições da viga do motor."""
    c = seg["cortina"]
    topo = float(cota_planta) - float(cortina.dfs)
    H = float(c["H"])
    viga = c["viga"]
    pos_viga = [p for p in trecho.detalhe["posicoes"] if p.get("elemento") == "viga"]
    return {
        "cortina_id": cortina.id, "nome": cortina.nome, "trecho": trecho.nome, "tipologia": cortina.tipologia,
        "tipo_estaca": cortina.tipo_estaca, "D": float(c["D"]), "s": float(trecho.s_real), "H": H,
        "n_estacas": int(trecho.n_estacas), "comprimento_trecho": float(trecho.comprimento),
        # P.6h5: na secante só as secundárias são armadas (o motor, `resumo["n_armadas"]`); as primárias, de Dp, só concreto
        "n_armadas": int(trecho.analise["resumo"].get("n_armadas") or trecho.n_estacas),
        "Dp": float(c.get("D_primaria") or c["D"]),
        "topo": topo, "fundo": topo - H, "arrasamento": topo - float(viga["h"]),
        "pe": float(trecho.cota_pe), "ficha": float(trecho.ficha), "comprimento_estaca": float(trecho.comprimento_estaca),
        "na_contido": c.get("na_contido"), "na_escavado": c.get("na_escavado"),
        "viga": {"b": float(viga["b"]), "h": float(viga["h"]), "cobrimento": float(viga["cobrimento"]),
                 "long_sup": dict(viga["long_sup"]), "long_inf": dict(viga["long_inf"]), "pele": dict(viga["pele"]),
                 "estribo": dict(viga["estribo"])},
        "armadura": {"n": int(trecho.armadura["n"]), "diameter": float(trecho.armadura["diameter"]),
                     "espiral": dict(trecho.armadura["espiral"]), "cobrimento": float(trecho.armadura["cobrimento"])},
        "fck": float(seg["materials"]["fck"]),
        "tirantes": _tirantes_do_trecho(seg, float(trecho.comprimento)),
        "posicoes_viga": [{k: p[k] for k in ("N", "papel", "descricao", "phi", "quantidade", "comprimento", "espacamento")}
                          | {"perfil": (p.get("colocacao") or {}).get("perfil"),
                             "raios": (p.get("colocacao") or {}).get("raios"),
                             "dimensoes_cm": p["forma"]["dimensoes_cm"]} for p in pos_viga],
    }


def _tirantes_do_trecho(seg: dict, L: float) -> list[dict]:
    """P.6h8c: as linhas de tirantes do trecho como peças (`tirantes.pecas_linhas` do app, item 8.47i: n tirantes a
    L/n, longarina na linha abaixo da viga), com a pré-carga e o caráter da linha."""
    from estructo.fundacoes.cortinas.motor.cortina import tirantes as mti
    linhas = seg["cortina"].get("linhas_tirante") or []
    if not linhas:
        return []
    saida = []
    for x in mti.pecas_linhas(seg, L)["linhas"]:
        fonte = linhas[x["linha"] - 1]
        lg = x["longarina"]
        saida.append(dict(linha=x["linha"], z=x["z"], alpha=x["alpha"], n=x["n"], espacamento=x["espacamento"],
                          L_l=x["L_l"], L_b=x["L_b"], D_b=x["D_b"], P0=float(fonte["P0"]),
                          carater=fonte["carater"], longarina=None if lg is None else dict(b=lg["b"], h=lg["h"])))
    return saida


# ------------------------------------------------------------------------------------------------- corte típico


def _nivel(f: sd._Folha, x: float, y: float, texto: str, rotulo: str | None = None) -> None:
    md._marca_nivel(f, x, y, texto)
    if rotulo:
        w = md._largura(f, texto)
        f.texto(N_NIVEL, rotulo, (x + 0.6 * f.t + w / 2 + 0.5 * f.t, y + 0.87 * 1.2 * f.t - 1.0 * f.t))


def _solo(f: sd._Folha, contorno: list) -> None:
    f.objetos.append(dd.ObjetoDesenho(nivel=N_TERRENO, anotacao=DesenhoPlanta(
        tipo="Hachura", pontos=contorno, padrao_hachura="Solo", cor=COR_SOLO)))


def _concreto(f: sd._Folha, poligono: list) -> None:
    f.prim(N_SECAO, "Polilinha", poligono, fechada=True)
    f.objetos.append(dd.ObjetoDesenho(nivel=N_HACHURA, anotacao=DesenhoPlanta(
        tipo="Hachura", pontos=[tuple(p) for p in poligono], padrao_hachura="Sólida", cor=COR_CONCRETO,
        opacidade=0.55)))


# P.6h8c (D-687): o tirante no corte, interrompido (decisão do Eng. Rodrigo de 28/11/2026), no jeito do GEO5 (Sheeting
# Check): trecho livre em linha, bulbo como faixa cheia do Ø dele, texto girado na inclinação e cotas alinhadas
LIVRE_VISTO = 1.00                # m de livre desenhado além da faixa de solo, antes da interrupção (no mínimo)
INTERRUPCAO = 0.35                # m (ao longo do tirante) entre os dois traços da interrupção
LIVRE_ANTES_BULBO = 0.40          # m de livre desenhado depois da interrupção, até o bulbo
BULBO_VISTO = 0.70                # m de bulbo de cada lado da interrupção dele
PLACA = 0.30                      # m, largura da placa de apoio da cabeça no desenho
BULBO_MIN_MM = 2.0                # mm de papel: o Ø do bulbo desenhado nunca menor que isso


def _interrupcao(f: sd._Folha, nivel: int, centro, u, meia: float) -> None:
    """Traço de interrupção (zigue-zague) atravessando o tirante em `centro`, perpendicular a `u`, de ±`meia`."""
    nx, ny = -u[1], u[0]
    a = meia / 3.0
    pts = [(-meia, 0.0), (-a, 0.0), (-a / 2, a), (a / 2, -a), (a, 0.0), (meia, 0.0)]
    f.prim(nivel, "Polilinha", [(centro[0] + nx * v + u[0] * w, centro[1] + ny * v + u[1] * w) for v, w in pts])


def _faixa(p0, p1, meia: float) -> list:
    dx, dy = p1[0] - p0[0], p1[1] - p0[1]
    L = math.hypot(dx, dy)
    nx, ny = -dy / L * meia, dx / L * meia
    return [(p0[0] + nx, p0[1] + ny), (p1[0] + nx, p1[1] + ny), (p1[0] - nx, p1[1] - ny), (p0[0] - nx, p0[1] - ny)]


def _tirante_no_corte(f: sd._Folha, tir: dict, topo: float, x_face: float, x_solo: float) -> float:
    """Desenha uma linha de tirantes; devolve o x mais à direita ocupado."""
    t = f.t
    al = math.radians(tir["alpha"])
    u = (math.cos(al), -math.sin(al))
    y = topo - tir["z"]
    lg = tir.get("longarina")
    if lg:                                    # longarina: do eixo das estacas para a escavação, centrada na linha
        _concreto(f, [(-lg["b"], y - lg["h"] / 2), (0.0, y - lg["h"] / 2), (0.0, y + lg["h"] / 2),
                      (-lg["b"], y + lg["h"] / 2)])
        x_face = -lg["b"]
    h = (x_face, y)
    # cabeça: placa de apoio na face, perpendicular ao tirante
    nx, ny = -u[1], u[0]
    e = 0.06
    f.prim(N_SECAO, "Polilinha", [(h[0] + nx * PLACA / 2, h[1] + ny * PLACA / 2),
                                  (h[0] - nx * PLACA / 2, h[1] - ny * PLACA / 2),
                                  (h[0] - nx * PLACA / 2 - u[0] * e, h[1] - ny * PLACA / 2 - u[1] * e),
                                  (h[0] + nx * PLACA / 2 - u[0] * e, h[1] + ny * PLACA / 2 - u[1] * e)], fechada=True)
    ponto = lambda s_: (h[0] + u[0] * s_, h[1] + u[1] * s_)
    carater = "PERMANENTE" if tir["carater"] == "permanente" else "PROVISÓRIO"
    linhas = (f"T{tir['linha']}: {tir['n']} TIRANTES c/{_cm_br(tir['espacamento'])} INCL. {_br(tir['alpha'], 0)}°",
              f"P0={_br(tir['P0'] / 9.80665, 1)} tf ({carater})")
    s0 = (x_solo - h[0]) / u[0] + 0.5 * t                        # a chamada começa na saída da faixa de solo
    larg = max(md._largura(f, x) for x in linhas)
    s1 = max((x_solo + LIVRE_VISTO - h[0]) / u[0], s0 + larg + 1.5 * t)   # primeira interrupção, depois da chamada
    s2 = s1 + INTERRUPCAO
    sb = s2 + LIVRE_ANTES_BULBO                                  # início do bulbo
    sb1 = sb + BULBO_VISTO
    sb2 = sb1 + INTERRUPCAO
    sb3 = sb2 + BULBO_VISTO                                      # fim do bulbo
    meia = max(tir["D_b"], BULBO_MIN_MM * f.mm) / 2
    f.prim(N_SECAO, "Linha", [ponto(-e), ponto(s1)])
    f.prim(N_SECAO, "Linha", [ponto(s2), ponto(sb)])
    for a_, b_ in ((sb, sb1), (sb2, sb3)):
        _concreto(f, _faixa(ponto(a_), ponto(b_), meia))
    _interrupcao(f, N_SECAO, ponto((s1 + s2) / 2), u, 1.2 * t)
    _interrupcao(f, N_SECAO, ponto((sb1 + sb2) / 2), u, meia + 1.0 * t)
    # cotas alinhadas acima do tirante, com os comprimentos reais (a interrupção encurta o desenho)
    cima = (nx, ny) if ny > 0 else (-nx, -ny)
    f.cota(ponto(0.0), ponto(sb), cima, 2.0 * t, tir["L_l"], texto=_cm_br(tir["L_l"]))
    f.cota(ponto(sb), ponto(sb3), cima, 2.0 * t, tir["L_b"], texto=_cm_br(tir["L_b"]))
    # chamada abaixo do livre, girada na inclinação (GEO5: o texto segue o tirante), em duas linhas a partir da saída da
    # faixa de solo; o Ø do bulbo abaixo dele (só caracteres da Romans: sem α nem ponto médio)
    baixo = (-cima[0], -cima[1])
    for k, txt in enumerate(linhas):
        q = ponto(s0)
        d_ = (1.6 + 1.7 * k) * t
        f.texto(N_COTA, txt, (q[0] + baixo[0] * d_, q[1] + baixo[1] * d_), angulo=-al, alinhar="esquerda")
    q = ponto(sb)
    d_ = meia + 1.6 * t
    f.texto(N_COTA, f"BULBO ø{sd.texto_cm(tir['D_b'])}", (q[0] + baixo[0] * d_, q[1] + baixo[1] * d_), angulo=-al,
            alinhar="esquerda")
    return max(ponto(sb3)[0] + meia, x_solo)


def documento_corte(d: dict, nome: str) -> dd.DocumentoDesenho:
    """CORTE TÍPICO do trecho (1:50), sem título (vai no documento das estacas, `documento_corte_e_estacas`)."""
    f = sd._Folha(ESCALA_CORTE)
    t = f.t
    D, b, h = d["D"], d["viga"]["b"], d["viga"]["h"]
    topo, fundo, arr, pe = d["topo"], d["fundo"], d["arrasamento"], d["pe"]
    rv, re_ = b / 2, D / 2
    _concreto(f, [(-rv, arr), (rv, arr), (rv, topo), (-rv, topo)])
    _concreto(f, [(-re_, pe), (re_, pe), (re_, arr), (-re_, arr)])
    w = FAIXA_SOLO
    # P.6h8c: os tirantes, antes do terreno, para o terreno e as cotas passarem do fim do bulbo
    x_fim = rv
    for tir in d.get("tirantes") or ():
        x_fim = max(x_fim, _tirante_no_corte(f, tir, topo, -rv if tir["z"] < h - 1e-9 else -re_, re_ + w))
    # solo contido (direita): linha do terreno no topo e faixa em Γ junto à estaca até o pé
    xt = max(rv + RESERVA, x_fim + 0.6)
    if d.get("tirantes"):                     # P.6h8c: a profundidade das linhas, encadeada do topo, do lado escavado
        x_ref = min([-rv] + [-(x["longarina"] or {}).get("b", 0.0) for x in d["tirantes"]])
        ys = [topo] + sorted((topo - x["z"] for x in d["tirantes"]), reverse=True)
        for y0, y1 in zip(ys, ys[1:]):
            f.cota((x_ref, y1), (x_ref, y0), (-1.0, 0.0), 4.0 * t, y0 - y1, texto=_cm_br(y0 - y1))
    f.prim(N_TERRENO, "Linha", [(rv, topo), (xt, topo)])
    _solo(f, [(re_, pe), (re_ + w, pe), (re_ + w, topo - w), (xt, topo - w), (xt, topo), (rv, topo), (rv, arr),
              (re_, arr)])
    f.texto(N_TERRENO, "SOLO CONTIDO", (xt - md._largura(f, "SOLO CONTIDO") / 2, topo + 1.2 * t))
    # escavação (esquerda): linha do fundo e faixa em Γ sob ela, junto à estaca até o pé
    xe = -re_ - RESERVA
    f.prim(N_TERRENO, "Linha", [(xe, fundo), (-re_, fundo)])
    _solo(f, [(-re_, pe), (-re_ - w, pe), (-re_ - w, fundo - w), (xe, fundo - w), (xe, fundo), (-re_, fundo)])
    f.texto(N_TERRENO, "ESCAVAÇÃO", (xe + md._largura(f, "ESCAVAÇÃO") / 2, fundo + 1.2 * t))
    # níveis (cotas absolutas do edifício)
    _nivel(f, rv + 1.2 * t, topo, _cota_abs(topo))
    _nivel(f, xe + md._largura(f, "ESCAVAÇÃO") + 3.0 * t, fundo, _cota_abs(fundo))
    x_pe = -re_ - w - 2.0 * t
    md._pontilhada(f, N_REF_NIVEL, x_pe - 1.0 * t, -re_, pe)
    _nivel(f, x_pe - 6.0 * t - md._largura(f, _cota_abs(pe)), pe, _cota_abs(pe))
    f.texto(N_NIVEL, "PÉ DA ESTACA", (x_pe - 5.0 * t - md._largura(f, _cota_abs(pe)) / 2, pe - 1.4 * t))
    for chave, lado in (("na_contido", 1.0), ("na_escavado", -1.0)):
        v = d.get(chave)
        if v is not None and pe < float(v) <= topo + 1e-9:
            x = (re_ + w + 1.5 * t) if lado > 0 else (-re_ - w - 9.0 * t)
            _nivel(f, x, float(v), f"NA {_cota_abs(float(v))}")
    # cotas: à direita, além da hachura, H e ficha encadeadas e o total; em cima a viga; embaixo o diâmetro
    xd = xt
    f.cota((xd, fundo), (xd, topo), (1.0, 0.0), 2.5 * t, topo - fundo, texto=_cm_br(topo - fundo))
    f.cota((xd, pe), (xd, fundo), (1.0, 0.0), 2.5 * t, fundo - pe, texto=_cm_br(fundo - pe))
    f.cota((xd, pe), (xd, topo), (1.0, 0.0), 5.0 * t, topo - pe, texto=_cm_br(topo - pe))
    f.cota((-rv, arr), (-rv, topo), (-1.0, 0.0), 2.5 * t, h)
    f.cota((-rv, topo), (rv, topo), (0.0, 1.0), 2.5 * t, b)
    f.cota((-re_, pe), (re_, pe), (0.0, -1.0), 2.5 * t, D, texto=f"ø{sd.texto_cm(D)}")
    # rótulos das partes (sem linha de chamada: dentro da peça, girado na estaca)
    meio = (arr + max(fundo, pe)) / 2
    tirs = sorted((topo - x["z"] for x in d.get("tirantes") or ()), reverse=True)
    texto_est = f"ESTACA {d['tipo_estaca'].upper()} ø{sd.texto_cm(D)}"
    texto_L = f"L={_cm_br(d['comprimento_estaca'])} cm"
    y_L = (pe + fundo) / 2
    if tirs:                                  # P.6h8c: os rótulos no maior vão entre as linhas de tirantes e o pé
        folga = 1.5 * t                       # a linha do tirante desce um pouco até o eixo da estaca
        cortes = [arr] + tirs + [pe]
        a0, a1 = max(zip(cortes, cortes[1:]), key=lambda ab: ab[0] - ab[1])
        w_e, w_l = md._largura(f, texto_est), md._largura(f, texto_L)
        meio = (a0 - folga + a1) / 2 + (w_l + t) / 2
        y_L = meio - w_e / 2 - t - w_l / 2
    f.texto(N_COTA, texto_est, (0.0, meio), angulo=math.pi / 2)
    f.texto(N_COTA, texto_L, (0.0, y_L), angulo=math.pi / 2)
    return dd.DocumentoDesenho(tipo="armadura_fundacao", nome=f"{nome} CORTE", escala=ESCALA_CORTE,
                               niveis=[dd.NivelDesenho(n, x) for n, x in NIVEIS_CORTE], objetos=list(f.objetos))


# ------------------------------------------------------------------------------------------------- estacas


TIPO_FUNDACALC = {"Hélice contínua": "helice", "Escavada": "escavada_seco", "Raiz": "raiz"}


def documento_estacas(d: dict, nome: str) -> dd.DocumentoDesenho:
    """ESTACAS: o detalhe do FundaCalc com a armadura da cortina (`fundacoes.estacas.detalhe.documento_de_resultado`)."""
    from estructo.fundacoes.estacas import detalhe as de
    from estructo.fundacoes.estacas.fundacalc import armadura as arm
    from estructo.fundacoes.estacas.fundacalc import calculo as calc
    from estructo.fundacoes.estacas.fundacalc import parametros as pm
    par = pm.Parametros()
    est = calc.Estaca(TIPO_FUNDACALC[d["tipo_estaca"]], round(d["D"] * 100, 6), float(d["comprimento_estaca"]),
                      fck=float(d["fck"]))
    geo = calc.geometria(est)
    avisos: list[str] = []
    estr = calc.estrutural(est, geo, par, avisos)
    tracao = calc.ResultadoTracao(0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, "estrutural")
    res = calc.Resultado(est, geo, [], None, None, estr, None, estr.padm, estr.padm, "estrutural", None, 0.0, tracao,
                         avisos)
    a = d["armadura"]
    armadura = arm.Armadura(n_barras=int(a["n"]), phi_l_mm=float(a["diameter"]),
                            phi_t_mm=float(a["espiral"]["diameter"]), s_cm=round(float(a["espiral"]["passo"]) * 100, 6),
                            cobrimento_cm=round(float(a["cobrimento"]) * 100, 6),
                            comprimento_m=float(d["comprimento_estaca"]))
    ra = arm.verificar(res, armadura, par, arm.Cargas())
    doc = de.documento_de_resultado(res, ra, par, _armadas(d), f"{nome} ESTACAS", ESCALA_ESTACA,
                                    apoio="VIGA", cota_topo=float(d["arrasamento"]), titulos=False)
    return doc


# ------------------------------------------------------------------------------------------------- títulos


# o padrão de título dos detalhes da prancha é o do detalhador de vigas (prancha 028 do escritório, aprovado): o nome a
# 6,8 mm e o complemento a 3 mm na mesma linha (pedido do Eng. Rodrigo, 27/11/2026: «compatibilize os tamanhos de texto
# dos títulos»; antes o corte tinha 2,5 mm, o cabeçalho do FundaCalc 4 mm e a viga 6,8 mm)
# pedido do Eng. Rodrigo, 27/11/2026 00h12 (Cuiabá): «diminua um pouco esses títulos (mesmo tamanho de títulos de detalhes
# de vigas e pilares)»: o título do detalhe de pilares (`pilar_detalhe.T_TITULO`, 4 mm); o complemento a 3 mm, o da seção
# «80/75» no título das vigas (`viga_desenho.T_SECAO`)
COMPLEMENTO_MM = 3.0
ACIMA_TITULO_MM = 10.0            # do alto do desenho à base do título (a linha de baixo do título cabe no meio), mm
ENTRE_VISTAS_MM = 20.0            # do corte típico ao detalhe das estacas, em mm de papel


def _largura_titulo(escala: int, nome: str, lado: str = "", abaixo: str = "") -> float:
    """Largura (m) do título de `_titulo`."""
    mm = escala / 1000.0
    w = _largura_romans(nome, TITULO_DETALHE_MM * mm)
    if lado:
        w += 4.0 * mm + _largura_romans(lado, COMPLEMENTO_MM * mm)
    return max(w, _largura_romans(abaixo, COMPLEMENTO_MM * mm) if abaixo else 0.0)


def _titulo(f: sd._Folha, x: float, y: float, nome: str, lado: str = "", abaixo: str = "") -> None:
    """Título com a base em (x, y): o nome (nível do título), o complemento ao lado na mesma base e, se houver, uma linha
    abaixo (nível dos textos, como o «80/75» da viga)."""
    h, hc = TITULO_DETALHE_MM * f.mm, COMPLEMENTO_MM * f.mm
    f.texto(N_TITULO, nome, (x, y + h / 2), altura_mm=TITULO_DETALHE_MM, alinhar="esquerda")
    if lado:
        f.texto(N_COTA, lado, (x + _largura_romans(nome, h) + 4.0 * f.mm, y + hc / 2), altura_mm=COMPLEMENTO_MM,
                alinhar="esquerda")
    if abaixo:
        f.texto(N_COTA, abaixo, (x, y - 2.0 * f.mm - hc / 2), altura_mm=COMPLEMENTO_MM, alinhar="esquerda")


def _largura_romans(texto: str, h: float) -> float:
    from estructo.aplicacoes import pilar_detalhe as pd
    return pd.largura(texto, h)


def y_nivel_do_arrasamento(doc_estacas: dd.DocumentoDesenho) -> float:
    """O y (m) da linha do nível do fundo da viga no detalhe do FundaCalc: o topo da armadura menos o arranque
    (`dxf_armadura.gerar_dxf`, em mm de papel × escala)."""
    from estructo.fundacoes.estacas.fundacalc import dxf_armadura as dx
    k = doc_estacas.escala / 1000.0
    return dx.Y_TOPO_ARMADURA * k - float(doc_estacas.aplicacao["dados"]["arranque"]) / 100.0


def documento_corte_e_estacas(d: dict, nome: str) -> dd.DocumentoDesenho:
    """CORTE TÍPICO e ESTACAS num documento só, com os níveis alinhados (pedido do Eng. Rodrigo, 27/11/2026: «mantenha os
    níveis do detalhe alinhados»): o corte (y = cota absoluta) desce até a linha do fundo da viga dele cair na do detalhe
    do FundaCalc (as duas vistas a 1:50, em verdadeira grandeza na vertical) e fica à esquerda do detalhe; os dois
    títulos na mesma base, no padrão da viga."""
    from estructo.desenho import folha as fl
    est = documento_estacas(d, nome)
    corte = documento_corte(d, nome)
    dy = y_nivel_do_arrasamento(est) - float(d["arrasamento"])
    ce = fl.caixa_ocupada(est)
    cc = fl.caixa_ocupada(corte)
    k = est.escala / 1000.0
    D = d["D"]
    if d["tipologia"] == "Secante":
        # P.6h5: secundárias (armadas, ø D) e primárias (só concreto, ø Dp), alternadas, secundária nas pontas
        n_p = int(d["n_estacas"]) - _armadas(d)
        tipologia = (f"SECANTE - {_armadas(d)} SECUNDÁRIAS ø{sd.texto_cm(D)} + {n_p} PRIMÁRIAS "
                     f"ø{sd.texto_cm(d.get('Dp', D))} (SEM ARMADURA) C/{sd.texto_cm(d['s'])}")
        t_est = (f"{nome} ESTACAS SECUNDÁRIAS ø{sd.texto_cm(D)}", f"x{_armadas(d)}", f"(ESCALA 1:{est.escala})")
    else:
        tipologia = f"{d['tipologia'].upper()} - {d['n_estacas']} ESTACAS ø{sd.texto_cm(D)} C/{sd.texto_cm(d['s'])}"
        t_est = (f"{nome} ESTACAS ø{sd.texto_cm(D)}", f"x{d['n_estacas']}", f"(ESCALA 1:{est.escala})")
    t_corte = (f"{nome} CORTE TÍPICO", f"(ESCALA 1:{ESCALA_CORTE})", tipologia)
    # o corte à esquerda do detalhe, afastado o bastante para o título dele não chegar no das estacas
    dx = ce[0] - ENTRE_VISTAS_MM * k - max(cc[2], cc[0] + _largura_titulo(est.escala, *t_corte))
    sd._transladar(corte.objetos, dx, dy)
    f = sd._Folha(est.escala)
    y_t = max(ce[3], cc[3] + dy) + ACIMA_TITULO_MM * k
    _titulo(f, cc[0] + dx, y_t, *t_corte)
    _titulo(f, ce[0], y_t, *t_est)
    numeros = {n.numero for n in est.niveis}
    est.niveis = list(est.niveis) + [n for n in corte.niveis if n.numero not in numeros]
    est.objetos = list(est.objetos) + list(corte.objetos) + list(f.objetos)
    return est


# ------------------------------------------------------------------------------------------------- viga


def viga_de_coroamento(d: dict, nome: str | None = None):
    """A viga de coroamento como uma viga do detalhador de vigas (pedido do Eng. Rodrigo, 27/11/2026: «o desenho da viga
    de coroamento deve seguir o detalhamento de vigas já definido, e não o que vem do MuroCalc»).

    Devolve (res, arm) para `viga_desenho.documento`: a entrada com as estacas do trecho como apoios (centro a centro
    `s`, largura ø na direção da viga; na justaposta os apoios se tocam e os vãos ficam nulos), a viga de b/2 antes da
    primeira estaca a b/2 depois da última (a convenção do motor, `cortina.viga_coroamento`), e a armação do motor
    (longitudinais de cima e de baixo e pele corridas, retas, de cobrimento a cobrimento; estribos de `ramos` ramos no
    comprimento todo, na quantidade do motor). O motor dimensiona; o detalhador de vigas só desenha. O elemento da tabela
    é «<nome>-VC», para a marca N1 da viga não se confundir com a N1 da estaca do mesmo trecho."""
    elemento = f"{nome or d['nome']}-VC"
    v = d["viga"]
    b, h, cob = v["b"], v["h"], v["cobrimento"]
    L, s, D, n = d["comprimento_trecho"], d["s"], d["D"], d["n_estacas"]
    Lv = L + b
    apoios = [en.ApoioViga(f"E{k + 1}", en.PILAR, b / 2 + k * s - D / 2, b / 2 + k * s + D / 2) for k in range(n)]
    vaos = [en.VaoViga(k + 1, a0.s1, max(a1.s0, a0.s1), a0, a1) for k, (a0, a1) in enumerate(zip(apoios, apoios[1:]))]
    if not vaos:
        raise ValueError(f"{d['nome']}: o trecho tem uma estaca só; a viga de coroamento não tem vão")
    ent = en.VigaEntrada(elemento, elemento, b, h, Lv, tuple(apoios), tuple(vaos), eixo=((0.0, 0.0), (Lv, 0.0)))
    est = v["estribo"]
    phi_t = float(est["diameter"])
    par = SimpleNamespace(cobrimento=cob, phi_estribo=phi_t, phi_long=float(v["long_sup"]["diameter"]))
    meio = min(vaos, key=lambda x: abs(0.5 * (x.s0 + x.s1) - Lv / 2))
    flexao = (SimpleNamespace(rotulo=f"Vão {meio.indice}", s=0.5 * (meio.s0 + meio.s1)),)
    res = SimpleNamespace(entrada=ent, parametros=par, flexao=flexao, cortante=(), furos=())
    s0, s1 = cob, Lv - cob
    barras = [am.BarraViga(am.SUPERIOR, int(v["long_sup"]["n"]), float(v["long_sup"]["diameter"]), s0, s1, 0, 0,
                           "longitudinal superior da viga de coroamento", papel=am.PRINCIPAL),
              am.BarraViga(am.INFERIOR, int(v["long_inf"]["n"]), float(v["long_inf"]["diameter"]), s0, s1, 0, 0,
                           "longitudinal inferior da viga de coroamento", papel=am.PRINCIPAL)]
    if int(v["pele"].get("n", 0)) > 0:
        barras.append(am.BarraViga(am.PELE, 2 * int(v["pele"]["n"]), float(v["pele"]["diameter"]), s0, s1, 0, 0,
                                   "pele da viga de coroamento (2 faces)", papel=am.PELE))
    ramos = int(est.get("ramos", 2))
    q_motor = [int(p["quantidade"]) for p in d["posicoes_viga"] if p["papel"].startswith("viga_estribo")]
    q = max(q_motor) if q_motor else math.floor((s1 - s0) / float(est["spacing"]) + 1e-9) + 1
    b_ext, h_ext = (b - 2 * cob) * 100.0, (h - 2 * cob) * 100.0
    estribo = am.EstriboViga(1, q * max(1, ramos // 2), phi_t, ramos, float(est["spacing"]) * 100.0,
                             am.largura_estribo(b_ext, ramos, phi_t), h_ext, am.gancho_estribo(phi_t), s0, s1)
    arm = am.ArmacaoViga(elemento, barras, [estribo], [], [], [], ACO, ACO)
    arm.numerar()
    return res, arm


def documento_viga(d: dict, nome: str) -> dd.DocumentoDesenho:
    """VIGA DE COROAMENTO do trecho pelo detalhador de vigas (`viga_desenho.documento`, formato da prancha 028)."""
    res, arm = viga_de_coroamento(d, nome)
    titulo = f"{nome} VIGA DE COROAMENTO"
    return vd.documento(res, arm, titulo)      # título de 4 mm, o do detalhador de vigas (27/11/2026)


# ------------------------------------------------------------------------------------------------- documentos


def documentos(d: dict, nome: str) -> list[dd.DocumentoDesenho]:
    """Os dois documentos do trecho, com a aplicação «cortina» (`parte`: estaca, com o corte típico; viga) e os dados em
    `cortina`."""
    docs = []
    for parte, fn in (("estaca", documento_corte_e_estacas), ("viga", documento_viga)):
        doc = fn(d, nome)
        # tipo «cortina» nos dois (pasta Contenções da árvore, chave própria no Detalhar elementos: a viga não se
        # confunde com as do pavimento nem a estaca com as dos blocos); a estaca (FundaCalc) e a viga (vigas) levam o
        # resto da aplicação do detalhador delas (o 3D, as faixas de estribos, a inserção pela face)
        doc.aplicacao = dict(doc.aplicacao or {}, tipo="cortina", parte=parte, cortina=d,
                             objetos=[o.id for o in doc.objetos])
        docs.append(doc)
    return docs


def documentos_da_cortina(cortina, resultado, cota_planta: float) -> list[dd.DocumentoDesenho]:
    """Os documentos de todos os trechos da cortina dimensionada (`fundacoes.cortinas.dimensionamento`)."""
    n = len(resultado.trechos)
    docs = []
    for k, (t, seg) in enumerate(zip(resultado.trechos, resultado.projeto_app["segments"])):
        docs += documentos(dados_do_trecho(cortina, t, seg, cota_planta), nome_trecho(cortina, k, n))
    return docs


__all__ = ["documentos", "documentos_da_cortina", "dados_do_trecho", "viga_de_coroamento", "VAO", "TEXTO_MM"]
