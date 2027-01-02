"""AS.2z6: os detalhes típicos de fixação das telhas e dos painéis, um desenho por produto da obra, pelos manuais de instalação do fabricante
(`modelo.fixacoes_fechamento`): a fixação no apoio em perspectiva, o rufo com as dobras e o transpasse dele e, no Isofachada, o encaixe com o clipe, o pé, o topo,
o canto e a emenda, com o quadro dos itens e do consumo. Medidas em mm. Sem Qt."""
from __future__ import annotations

import math

import numpy as np

from estructo.aco.fixadores_telha import barras_da_telha
from estructo.aplicacoes import metalica_telha_detalhes as mt
from estructo.aplicacoes import metalica_viga_mista as vm
from estructo.aplicacoes import metalica_vistas as mv
from estructo.aplicacoes.metalica_folha import (
    COTA_1,
    COTA_2,
    LIGACOES,
    N_CHAPA,
    N_CONCRETO,
    N_FURO,
    N_OCULTA,
    N_PERFIL,
    N_QUADRO,
    _documento,
    _Folha,
    _mm,
)
from estructo.geometria import vista_de_solidos as vs
from estructo.modelo import arremates_fechamento as ar
from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo import fixacoes_fechamento as fx
from estructo.modelo import perfis_metalicos as pf
from estructo.modelo import produtos_fechamento as pr

NOME = "Fixações típicas"
ESCALA = 5
LARGURA_MM = 640.0           # no papel, antes de abrir outra fila
ENTRE_MM, ENTRE_FILAS_MM = 16.0, 16.0
PERFIL_DE_RESERVA = "Ue 150 × 60 × 20 × 2,00"
EM_X = np.array([[0.0, 0.0, 1.0], [1.0, 0.0, 0.0], [0.0, 1.0, 0.0]])                          # o contorno (y, z) levado ao longo de x
EM_Y = np.array([[1.0, 0.0, 0.0], [0.0, 0.0, 1.0], [0.0, 1.0, 0.0]])                          # o contorno (x, z) levado ao longo de y
ZERO = np.zeros(3)
NO_PISO = 0.05               # m: o pé do painel a menos disto do ponto mais baixo da estrutura está no piso
U_DO_PISO, SUSPENSO, TOPO = "PÉ DO PAINEL NO PISO", "PONTA DO PAINEL SUSPENSA", "TOPO DO PAINEL"
NO_APOIO, RUFO, UM_NO_OUTRO = "FIXAÇÃO NO APOIO", "RUFO NA LATERAL", "TRANSPASSE DOS RUFOS"
ENCAIXE, PAINEL, CANTO, EMENDA = "ENCAIXE DOS PAINÉIS, VISTO DE CIMA", "FIXAÇÃO DO PAINEL", "CANTO", "EMENDA DOS PAINÉIS"
COLUNAS = (("ITEM", 14), ("DESCRIÇÃO", 76), ("ONDE", 62), ("CONSUMO", 52))


# --- o que a obra tem -----------------------------------------------------------------------------------------------
def grupos(macros) -> list[list]:
    """As macros com telha ou Isofachada, juntas as do mesmo produto e espessura no mesmo lugar (cobertura ou parede)."""
    saida: dict[tuple, list] = {}
    for d in macros:
        if d.macro.tipo != cj.AREA and (mt.tem_onda(d) or fx.com_detalhe(d.p.produto, d.p.variante)):
            saida.setdefault((d.macro.tipo, d.p.produto.nome, d.p.variante.nome), []).append(d)
    return list(saida.values())


def nome(xs, todos) -> str:
    """«Fixações típicas - Trapezoidal 40/980, 0,50 mm», com a macro quando o mesmo produto está na cobertura e na parede."""
    d = xs[0]
    igual = sum((g[0].p.produto.nome, g[0].p.variante.nome) == (d.p.produto.nome, d.p.variante.nome) for g in todos) > 1
    return f"{NOME} - {d.p.produto.nome}, {d.p.variante.nome}" + ((", cobertura" if d.macro.tipo == cj.COBRIR else ", parede") if igual else "")


def _tem(xs, *tipos) -> bool:
    return any(x.tipo in tipos for d in xs for x, _m in d.arremates)


def _emendada(xs) -> bool:
    return any(c.fiada for d in xs for c in d.p.chapas)


def _do_apoio(o, *xs):
    """O perfil em que as telhas das macros se apoiam; havendo mais de um, o de mesa mais estreita."""
    achados = [pf.perfil(b.perfil) for d in xs for b in barras_da_telha(o.edificio, d.macro) if b.perfil]
    return min(achados, key=lambda p: p.b, default=None) or pf.perfil(PERFIL_DE_RESERVA)


def _no_piso(o, xs) -> bool:
    """O pé dos painéis está no ponto mais baixo da estrutura."""
    base = min((p[2] for b in o.edificio.barras_metalicas for p in (b.inicio, b.fim)), default=0.0)
    for c in o.cena.pecas:
        for corpo in c.corpos:
            base = min(base, float(corpo.caixa[0][2]) / 1000)
    return any(float(f.no_espaco(f.regiao.bounds[0], f.regiao.bounds[1], 0.0)[2]) < base + NO_PISO for d in xs for f in d.p.faces)


def titulos(o, xs) -> list[str]:
    """Os detalhes do produto, pelo que a obra tem."""
    d = xs[0]
    if fx.do_isofachada(d.p.produto):
        return [PAINEL, ENCAIXE, U_DO_PISO if _no_piso(o, xs) else SUSPENSO, TOPO, *([CANTO] if _tem(xs, ar.CANTOS) else []), *([EMENDA] if _emendada(xs) else [])]
    return [NO_APOIO, *([RUFO, UM_NO_OUTRO] if _tem(xs, ar.LATERAIS, ar.ALTO) else [])]


# --- o desenho ------------------------------------------------------------------------------------------------------
def documento(o, xs, titulo: str, tabela, ordem: int):
    f, d = _Folha(ESCALA), xs[0]
    f.sublinhado(f"{NOME.upper()} - {mt.caixa_alta(d)}", (0.0, 0.0), "", vm.TITULO_DETALHE_MM, vm.N_TITULO)
    x, y, fundo, itens = 0.0, -14.0 * f.mm, 0.0, []
    fazer = {NO_APOIO: _no_apoio, RUFO: _rufo, UM_NO_OUTRO: _um_no_outro, PAINEL: _painel, ENCAIXE: _encaixe, U_DO_PISO: _no_chao, SUSPENSO: _suspenso, TOPO: _topo,
             CANTO: _canto, EMENDA: _emenda}
    for t in titulos(o, xs):
        antes = len(f.objetos)

        def em(x0: float, y0: float, t=t, antes=antes) -> tuple:
            """O detalhe com a origem em (x0, y0). Devolve (caixa, k, itens)."""
            del f.objetos[antes:]
            k, dele = fazer[t](f, o, xs, x0, y0)
            f.em(0.0, 0.0)
            return f.caixa(f.objetos[antes:]), k, dele
        (x0, _y0, x1, y1), k, _i = em(0.0, 0.0)                # primeiro para medir
        largo = max(x1 - x0, mt._largura(t, mt.SUBTITULO_MM) * f.mm)
        if x and x + largo > LARGURA_MM * f.mm:
            x, y = 0.0, fundo - ENTRE_FILAS_MM * f.mm
        caixa, k, dele = em(x - x0, y - 14.0 * f.mm - y1)
        f.sublinhado(t, (x, y), f"1:{_mm(ESCALA / k)}")
        fundo, x = min(fundo, caixa[1]), x + largo + ENTRE_MM * f.mm
        itens += [i for i in dele if i not in itens]
    junto: dict[tuple, list[str]] = {}
    for texto, onde, consumo in itens:
        junto.setdefault((texto, consumo), []).append(onde)
    _d, fundo = tabela(f, 0.0, fundo - 14.0 * f.mm, "ITENS E CONSUMO", COLUNAS,
                       [[str(n), _frase(texto), "; ".join(dict.fromkeys(onde)), consumo] for n, ((texto, consumo), onde) in enumerate(junto.items(), 1)])
    from estructo.aplicacoes.metalica_telhamento import escrever_notas
    escrever_notas(f, notas(o, xs), 0.0, fundo - 8.0 * f.mm)
    return _documento(f, titulo, LIGACOES, ordem)


def notas(o, xs) -> list[str]:
    d = xs[0]
    mesa = _do_apoio(o, *xs).b
    p = d.p.produto
    saida = [f"Detalhes típicos pelo manual de instalação: {fonte}." if (fonte := fx.fonte(p)) else "Detalhes típicos de catálogo; conferir com o fabricante da telha.",
             "PFS: parafuso autoperfurante com arruela e neoprene. Os quadros não somam os fixadores da obra."]
    if fx.do_isofachada(p):
        saida += [f"Mesa da longarina: {fx.MESA_DO_PAINEL:.0f} mm ou mais; onde os painéis se emendam, {fx.MESA_NA_EMENDA:.0f} mm.",
                  f"Sem apoio na ponta, o painel passa no máximo {fx.ALEM_DO_PAINEL:.0f} mm da última longarina.",
                  "O desenho do encaixe é esquemático; a forma das bordas do painel é a do fabricante.", "O clipe fica escondido no encaixe: prender antes de montar o painel seguinte."
                  if not fx.rb(p) else "Aplicar três cordões de massa no encaixe antes de montar o painel seguinte."]
        pede = fx.MESA_NA_EMENDA if _emendada(xs) else fx.MESA_DO_PAINEL
        if mesa < pede - 0.1:
            saida.append(f"VERIFICAR: a mesa da longarina tem {_mm(mesa)} mm{' onde os painéis se emendam' if _emendada(xs) else ''}; o manual pede {pede:.0f} mm.")
        if _tem(xs, ar.CANTOS) and (aba := _aba_do_canto(xs)) > fx.CANTONEIRA + 1:
            saida.append(f"O manual usa cantoneira de {fx.CANTONEIRA:.0f} × {fx.CANTONEIRA:.0f} mm no canto; a da obra tem {aba:.0f} mm.")
        return saida
    n = mt.por_telha(d)
    saida.append(f"Mesa do apoio: {fx.MESA:.0f} mm ou mais" + (f"; no transpasse das telhas, {fx.MESA_NO_TRANSPASSE:.0f} mm." if fx.da_isotelha(p) else "."))
    pede = fx.MESA_NO_TRANSPASSE if fx.da_isotelha(p) and _emendada(xs) else fx.MESA
    if mesa < pede - 0.1:
        saida.append(f"VERIFICAR: a mesa do apoio tem {_mm(mesa)} mm{' no transpasse das telhas' if pede > fx.MESA else ''}; o manual pede {pede:.0f} mm.")
    if fx.fonte(p) == fx.TP40 and n != 3:
        saida.append(f"O manual usa 03 parafusos por telha em cada apoio; aqui são {n:02d}, os da conta da sucção do vento.")
    if d.macro.tipo == cj.COBRIR:
        saida.append("Montar do lado contrário ao do vento que mais sopra, do beiral para a cumeeira. Retirar as limalhas no fim de cada dia.")
    return saida


def _nota(f: _Folha, textos, alvo, onde, lado: float) -> None:
    """A chamada com a seta no alvo (mm do detalhe) e o texto a `onde` (mm de papel da origem do detalhe)."""
    mv.chamada(f, textos, f.p(alvo), (f.x0 + onde[0] * f.mm, f.y0 + onde[1] * f.mm), lado)


def _frase(texto: str) -> str:
    """Os nomes que as chamadas põem em maiúsculas, para o quadro."""
    for nome in ("FITA TACKY", "MASSA VEDANTE", "REBITE POP"):
        texto = texto.replace(nome, nome.capitalize())
    return texto.replace("Fita tacky", "Fita Tacky")


def _grossa(f: _Folha, nivel: int, pontos, e: float = 1.0) -> None:
    """A chapa dobrada com a espessura à vista, à esquerda de quem percorre os pontos."""
    from shapely.geometry import LineString
    for a in getattr(g := LineString(pontos).buffer(e / 2, cap_style="flat", join_style="mitre"), "geoms", [g]):
        f.anel(nivel, list(a.exterior.coords)[:-1])


def _massa(f: _Folha, q, r: float = 3.0) -> None:
    """O cordão de massa, cheio."""
    f.anel(N_OCULTA, [(q[0] + r * math.cos(k * math.pi / 4), q[1] + r * math.sin(k * math.pi / 4)) for k in range(8)])
    for v in (-0.5, 0.0, 0.5):
        m = r * math.sqrt(1 - v * v) * 0.9
        f.reta(N_OCULTA, (q[0] - m, q[1] + v * r), (q[0] + m, q[1] + v * r))


def _rebite(f: _Folha, q, fora) -> None:
    """O rebite pop com a cabeça em q, para o lado de `fora`, e o bulbo do outro."""
    n = np.asarray(fora, float)
    u = np.array([n[1], -n[0]])

    def p(a, b):
        return tuple(np.asarray(q, float) + a * u + b * n)
    f.anel(N_FURO, [p(-4, 0), p(4, 0), p(3, 1.8), p(-3, 1.8)])
    f.anel(N_FURO, [p(-2, 0), p(2, 0), p(2, -3), p(3.2, -5), p(2, -8), p(-2, -8), p(-3.2, -5), p(-2, -3)])


def _isolante(f: _Folha, x0: float, x1: float, y0: float, y1: float) -> None:
    """O símbolo do isolante: a onda ao longo do lado maior."""
    if min(x1 - x0, y1 - y0) < 3.0:
        return
    em_pe = y1 - y0 > x1 - x0
    (a, b), (c, d) = ((y0, y1), (x0, x1)) if em_pe else ((x0, x1), (y0, y1))
    passo = 0.55 * (d - c)
    n = max(1, int((b - a) / passo))
    pontos = []
    for k in range(16 * n + 1):
        s, v = a + (b - a) * k / (16 * n), (c + d) / 2 + 0.40 * (d - c) * math.sin(k * math.pi / 8)
        pontos.append(f.p((v, s) if em_pe else (s, v)))
    f.prim(N_OCULTA, "Polilinha", pontos)


def _painel_em_pe(f: _Folha, e: float, y0: float, y1: float, x0: float = 0.0, cortado=(False, True)) -> None:
    """O painel cortado ao longo, com a face de dentro em x0; interrompido nas pontas `cortado` (de baixo, de cima)."""
    for x in (x0, x0 + e):
        f.reta(N_CHAPA, (x, y0), (x, y1))
    for y, aberto in zip((y0, y1), cortado):
        if aberto:
            mt.quebra(f, (x0, y), (x0 + e, y))
        else:
            f.reta(N_CHAPA, (x0, y), (x0 + e, y))
    _isolante(f, x0 + 1, x0 + e - 1, y0 + 2, y1 - 2)


def _perspectiva(f: _Folha, corpos, k: float, x0: float, y0: float, niveis: dict, de_onde=(-58.0, 30.0)):
    """Os corpos com a origem em (x0, y0). Devolve a função do ponto no espaço para mm do detalhe e a caixa (mm)."""
    az, el = (math.radians(v) for v in de_onde)
    para = np.array([math.cos(el) * math.cos(az), math.cos(el) * math.sin(az), math.sin(el)])
    direita = np.array([-math.sin(az), math.cos(az), 0.0])
    cima = np.cross(para, direita)
    ls = vs.perspectiva(corpos, direita, cima)
    f.em(x0, y0, k)
    for v in ls:
        f.reta(niveis.get(v.corpo.tipo, N_CHAPA), v.a, v.b)
    xs, ys = zip(*(q for v in ls for q in (v.a, v.b)))
    return (lambda q: (float(np.asarray(q, float) @ direita), float(np.asarray(q, float) @ cima))), (min(xs), min(ys), max(xs), max(ys))


def _cilindro(cx: float, cy: float, d: float, z0: float, z1: float, R=None, T=None, lados: int = 8) -> vs.Corpo:
    return vs.prisma([(cx + d / 2 * math.cos(2 * math.pi * k / lados), cy + d / 2 * math.sin(2 * math.pi * k / lados)) for k in range(lados)], z0, z1, R, T, tipo="parafuso")


def _cabeca(x: float, y: float, z: float) -> list:
    """A cabeça do parafuso e a arruela, de pé em (x, y, z)."""
    return [_cilindro(x, y, 18.0, z, z + 3.0), _cilindro(x, y, 11.0, z + 3.0, z + 9.0, lados=6)]


# --- telhas ---------------------------------------------------------------------------------------------------------
def _no_apoio(f: _Folha, o, xs, x0: float, y0: float) -> tuple:
    """Uma telha inteira e a ponta da vizinha sobre o apoio, com os parafusos do apoio, os de costura e a fita à vista. 1:10."""
    d = xs[0]
    p, v, perfil = d.p.produto, d.p.variante, _do_apoio(o, *xs)
    ondas = max(1, round(p.util / p.passo))
    passo, util, e = 1000 * p.util / ondas, 1000 * p.util, 1000 * v.nucleo
    alem = max(0.0, (mt.largura_total(p) - util) / 2) or passo / 4
    compr, recuo, k = 800.0, 170.0, 0.5

    def chapa(a, b, y1, y2, sobe=0.0):
        linha = [(x, e + z + sobe) for x, z in mt.onda(p, a, b)]
        return vs.prisma([*linha, *([(b, sobe), (a, sobe)] if e else [(x, z + 2.0) for x, z in linha[::-1]])], y1, y2, EM_Y, ZERO, tipo="telha")
    viz = min(util + 0.6 * passo + 60.0, util + 330.0)
    corpos = [vs.prisma([(1000 * a + compr / 2, 1000 * b - perfil.h / 2 - 1.0) for a, b in pf.contorno(perfil)], -alem - 60.0, viz + 40.0, EM_X, ZERO, tipo="apoio"),
              chapa(-alem, util + alem, 0.0, compr)]
    h = e + 1000 * p.altura
    corpos.append(vs.prisma([(x, z + e + 2.5) for x, z in mt.onda(p, util - alem, viz)] + [(x, z + e + 4.5) for x, z in mt.onda(p, util - alem, viz)[::-1]], recuo, compr, EM_Y, ZERO, tipo="telha"))
    larga = 9.5
    corpos.append(vs.prisma([(util - larga / 2, h + 2.1), (util + larga / 2, h + 2.1), (util + larga / 2, h + 3.0), (util - larga / 2, h + 3.0)], 0.0, recuo, EM_Y, ZERO, tipo="fita"))
    pela_crista = fx.onde(p) == fx.ONDA_ALTA
    no_apoio = [((i + (0.0 if pela_crista else 0.5)) * passo, compr / 2, (h if pela_crista else e) + 2.1) for i in pr.nas_ondas(ondas, mt.por_telha(d))]
    de_costura = [(util, y, h + 4.6) for y in (recuo + 50.0, recuo + 50.0 + fx.CADA_COSTURA)]
    for q in no_apoio + de_costura:
        corpos += _cabeca(*q)
    em, (_a, baixo, direita, alto) = _perspectiva(f, corpos, k, x0, y0, {"apoio": N_PERFIL, "telha": N_CHAPA, "parafuso": N_FURO, "fita": N_OCULTA})
    u = k / ESCALA
    apoio = "TERÇA" if d.macro.tipo == cj.COBRIR else "LONGARINA"
    par = fx.no_apoio(p, v)
    consumo = f"{mt.por_telha(d):02d}x POR TELHA EM CADA {apoio}"
    alvo = em(no_apoio[0])
    _nota(f, [par.texto, f"NA {fx.onde(p).upper()}", consumo], (alvo[0], alvo[1] + 6), (em((-alem, 0, 0))[0] * u + 20.0, alto * u + 14.0), -1.0)
    _nota(f, [fx.COSTURA.texto, mt.DA_COSTURA], em(de_costura[1]), (direita * u + 4.0, em(de_costura[1])[1] * u + 8.0), 1.0)
    do_perfil = em((viz, compr / 2, -perfil.h))[1] * u - 2.0
    _nota(f, [fx.FITA_DA_COSTURA, "ENTRE AS TELHAS"], em((util, recuo / 3, h + 3.0)), (direita * u + 4.0, max(em((util, 0, h))[1] * u - 4.0, do_perfil + 9.0)), 1.0)
    _nota(f, [f"{apoio} {perfil.nome}"], em((viz + 40.0, compr / 2, -0.7 * perfil.h)), (direita * u + 4.0, do_perfil), 1.0)
    itens = [(f"{par.texto}, na {fx.onde(p)}", "Apoio", consumo.capitalize()), (fx.COSTURA.texto, "Costura lateral, na onda alta", "01x a cada 500 mm"),
             (fx.FITA_DA_COSTURA, "Costura lateral", "Ao longo da costura")]
    if _emendada(xs):
        itens += [(fx.COSTURA.texto, "Transpasse das telhas, na onda alta", f"{fx.costura_no_transpasse(p):02d}x por telha"), (fx.FITA_DO_TRANSPASSE, "Transpasse das telhas", "Largura da telha")]
    if _tem(xs, ar.CUMEEIRA):
        itens += [(fx.COSTURA.texto, "Cumeeira, na onda alta", f"{fx.costura_no_transpasse(p):02d}x por telha em cada aba"), (fx.FITA_DO_TRANSPASSE, "Cumeeira", "Ao longo de cada aba")]
    return k, itens


def _rufo(f: _Folha, o, xs, x0: float, y0: float) -> tuple:
    """A telha de través na lateral, a parede e o rufo com a pingadeira e as bainhas. 1:5."""
    d, x = next((d, x) for d in xs for x, _m in d.arremates if x.tipo in (ar.LATERAIS, ar.ALTO))
    p, e, aba = d.p.produto, 1000 * d.p.variante.nucleo, 1000 * x.aba
    passo = 1000 * p.util / max(1, round(p.util / p.passo))
    f.em(x0, y0)
    h = e + 1000 * p.altura
    esq = -max(aba + 70.0, 0.9 * passo)
    meia = 500 * p.crista
    linha = [(u, v + e) for u, v in mt.onda(p, esq, meia + 1000 * p.rampa)] if not e else [(u, v + e) for u, v in mt.onda(p, esq, meia)]
    f.prim(N_CHAPA, "Polilinha", [f.p(q) for q in linha])
    if e:
        f.prim(N_CHAPA, "Polilinha", [f.p(q) for q in ((esq, 0.0), (meia, 0.0), linha[-1])])
    mt.quebra(f, (esq, -6.0), (esq, h + 6.0))
    t, fora = h + 2.0, meia + 1000 * p.rampa + 6.0
    pe = t - aba
    g = fx.PINGADEIRA / math.sqrt(2)
    _grossa(f, N_CHAPA, [(fora - aba, t), (fora, t), (fora, pe), (fora + g, pe - g)])
    for a, b in (((fora - aba, t + 2.0), (fora - aba + fx.BAINHA, t + 2.0)), ((fora + g + 1.5, pe - g + 1.5), (fora + g + 1.5 - 7.07, pe - g + 1.5 + 7.07))):
        f.reta(N_CHAPA, a, b)
    parede = fora - 4.0
    for u in (parede - 40.0, parede):
        f.reta(N_CHAPA, (u, -25.0), (u, pe - 70.0))
    f.reta(N_CHAPA, (parede - 40.0, -25.0), (parede, -25.0))
    mt.quebra(f, (parede - 40.0, pe - 70.0), (parede, pe - 70.0))
    na_telha = min((k * passo for k in range(-3, 1) if fora - aba + 15.0 < k * passo), default=0.0)
    mt.parafuso(f, (na_telha, t + 0.5), (0.0, 1.0), fx.COSTURA.compr, fx.COSTURA.d)
    alto_da_parede = min(-40.0, pe + 0.35 * aba)
    mt.parafuso(f, (fora + 0.5, alto_da_parede), (1.0, 0.0), fx.COSTURA.compr, fx.COSTURA.d)
    f.medida((fora - aba, t), (fora, t), (0.0, 1.0), COTA_2, _mm(aba))
    f.medida((fora, t), (fora, pe), (1.0, 0.0), COTA_2, _mm(aba))
    col = (fora + g) / ESCALA + 24.0
    _nota(f, [fx.COSTURA.texto, "01x A CADA 500 mm", "NA TELHA E NA PAREDE"], (fora + 6.0, alto_da_parede), (col, alto_da_parede / ESCALA), 1.0)
    _nota(f, [f"PINGADEIRA {fx.PINGADEIRA:.0f} mm A {fx.GRAUS_DA_PINGADEIRA:.0f}°", f"BAINHA DE {fx.BAINHA:.0f} mm NAS PONTAS"], (fora + g, pe - g), (col, (pe - g) / ESCALA - 4.0), 1.0)
    _nota(f, [f"RUFO, DESENV. {1000 * x.desenvolvimento:.0f} mm", x.chapa.upper().replace(" MM", " mm")], (fora - 0.35 * aba, t + 0.5), (col - 8.0, t / ESCALA + 17.0), 1.0)
    _nota(f, [mt.caixa_alta(d)], (esq + 25.0, e + (0.0 if not p.crista else dict(mt.onda(p, esq, esq + 25.0)).get(esq + 25.0, 0.0))), (esq / ESCALA + 12.0, -14.0), 1.0)
    return 1.0, [(fx.COSTURA.texto, "Rufos, na telha e na parede", "01x a cada 500 mm")]


def _um_no_outro(f: _Folha, o, xs, x0: float, y0: float) -> tuple:
    """Dois rufos com 200 mm de um sobre o outro, a fita, a massa e os parafusos a cada 100. 1:10."""
    aba = next(1000 * x.aba for d in xs for x, _m in d.arremates if x.tipo in (ar.LATERAIS, ar.ALTO))
    k, g, t, meio = 0.5, fx.PINGADEIRA / math.sqrt(2), 2.0, 420.0
    s = fx.DO_RUFO

    def chapa(sobe, y1, y2):
        from shapely.geometry import LineString
        linha = [(-aba, sobe), (sobe, sobe), (sobe, -aba), (sobe + g, -aba - g)]
        c = LineString(linha).buffer(t / 2, cap_style="flat", join_style="mitre")
        return vs.prisma(list(c.exterior.coords)[:-1], y1, y2, EM_Y, ZERO, tipo="rufo")
    corpos = [chapa(2.5, -meio, s / 2), chapa(0.0, -s / 2, meio)]
    topo = [(-aba + 50.0 + 100.0 * i, 0.0, 3.6) for i in range(max(1, int((aba - 80.0) / 100.0) + 1))]
    for q in topo:
        corpos += _cabeca(*q)
    de_pe = [(3.6, 0.0, -50.0 - 100.0 * i) for i in range(max(1, int((aba - 80.0) / 100.0) + 1))]
    em_x = np.array([[0.0, 0.0, 1.0], [0.0, 1.0, 0.0], [1.0, 0.0, 0.0]])                  # o eixo do parafuso ao longo de x
    for q in de_pe:
        corpos += [_cilindro(0.0, 0.0, 18.0, 0.0, 3.0, em_x, np.array(q)), _cilindro(0.0, 0.0, 11.0, 3.0, 9.0, em_x, np.array(q), 6)]
    em, (esq, _b, direita, alto) = _perspectiva(f, corpos, k, x0, y0, {"rufo": N_CHAPA, "parafuso": N_FURO}, (-40.0, 30.0))
    for y in (-s / 2 + 25.0, s / 2 - 25.0):                  # as duas linhas de fita, debaixo do de cima
        for a, b in (((-aba, y, 3.6), (3.6, y, 3.6)), ((3.6, y, 3.6), (3.6, y, -aba))):
            f.reta(N_OCULTA, em(a), em(b), False)
    a, b = em((-aba, -s / 2, 3.6)), em((-aba, s / 2, 3.6))
    u = np.subtract(b, a) / math.dist(a, b)
    f.medida(a, b, (-u[1], u[0]) if u[0] > 0 else (u[1], -u[0]), COTA_1, f"{s:.0f}")
    q = k / ESCALA
    _nota(f, [fx.FITA_DA_COSTURA, "DUAS LINHAS"], em((3.6, s / 2 - 25.0, -0.25 * aba)), (direita * q + 2.0, em((3.6, s / 2 - 25.0, -0.25 * aba))[1] * q + 12.0), 1.0)
    _nota(f, [fx.COSTURA.texto, f"01x A CADA {fx.CADA_NO_TRANSPASSE:.0f} mm"], em((9.0, 0.0, -50.0)), (direita * q + 2.0, em((3.6, s / 2 - 25.0, -0.25 * aba))[1] * q - 4.0), 1.0)
    _nota(f, [fx.MASSA, "NA PONTA DO DE CIMA"], em((3.6, s / 2, -0.8 * aba)), (direita * q + 2.0, em((3.6, s / 2 - 25.0, -0.25 * aba))[1] * q - 20.0), 1.0)
    onde = "Transpasse dos rufos"
    return k, [(fx.COSTURA.texto, onde, "01x a cada 100 mm"), (fx.FITA_DA_COSTURA, onde, "02 linhas por emenda"), (fx.MASSA, onde, "01 cordão por emenda")]


# --- Isofachada -----------------------------------------------------------------------------------------------------
def _espessura(d) -> float:
    return 1000 * (d.p.variante.nucleo or d.p.variante.e)


def _bordas(e: float, sem_clipe: bool) -> tuple[list, list]:
    """Do encaixe, com a face de dentro em y = 0 e a de fora em y = −e: a borda do painel já montado e a do seguinte, de dentro para fora."""
    if sem_clipe:
        return ([(30.0, 0.0), (30.0, -8.0), (38.0, -8.0), (38.0, -16.0), (26.0, -16.0), (26.0, 14.0 - e), (-6.0, 14.0 - e), (-6.0, -e)],
                [(33.0, 0.0), (33.0, -5.0), (41.0, -5.0), (41.0, -19.0), (30.0, -19.0), (30.0, 5.0 - e), (-3.0, 5.0 - e), (-3.0, -e)])
    return ([(32.0, 0.0), (32.0, -8.0), (0.0, -8.0), (0.0, 8.0 - e), (11.0, 8.0 - e), (11.0, 4.0 - e), (-6.0, 4.0 - e), (-6.0, -e)],
            [(36.0, 0.0), (36.0, -20.0), (5.0, -20.0), (5.0, 12.0 - e), (15.0, 12.0 - e), (15.0, 1.5 - e), (-3.0, 1.5 - e), (-3.0, -e)])


def _encaixe(f: _Folha, o, xs, x0: float, y0: float) -> tuple:
    """O encontro de dois painéis visto de cima, na mesa da longarina, com o clipe e o parafuso. 1:2,5."""
    d = xs[0]
    e, sem_clipe, k, m = _espessura(d), fx.rb(d.p.produto), 2.0, 95.0
    f.em(x0, y0, k)
    a, b = _bordas(e, sem_clipe)
    for borda, ponta in ((a, -m), (b, m)):
        f.prim(N_CHAPA, "Polilinha", [f.p(q) for q in [(ponta, 0.0), *borda, (ponta, -e)]])
        mt.quebra(f, (ponta, -e - 3.0), (ponta, 3.0))
    _isolante(f, -m + 2, -8.0, -e + 2, -2.0)
    _isolante(f, 46.0, m - 2, -e + 2, -2.0)
    for y in (0.6, 3.25):                                    # a mesa da longarina
        f.reta(N_PERFIL, (-m, y), (m, y))
    x = fx.do_painel(fx.NO_ENCAIXE_RB, d.p.variante) if sem_clipe else fx.NO_CLIPE
    if sem_clipe:
        mt.parafuso(f, (12.0, 14.0 - e), (0.0, -1.0), x.compr)
        cordoes = [(-4.5, -e + 1.0), (28.0, 9.0 - e), (34.5, -6.5)]
        alvo = (12.0, 9.0 - e)
    else:
        _grossa(f, N_PERFIL, [(28.0, -9.0), (1.0, -9.0), (1.0, 7.0 - e), (12.5, 7.0 - e), (12.5, 2.5 - e)], 1.5)
        mt.parafuso(f, (16.0, -10.0), (0.0, -1.0), x.compr)
        cordoes, alvo = [(-4.5, -e + 1.0)], (16.0, -15.0)
    for q in cordoes:
        _massa(f, q, 1.8)
    u = k / ESCALA
    col, fundo = m * u + 5.0, -e * u
    consumo = "02x POR PAINEL" if sem_clipe else "02x POR CLIPE"
    _nota(f, [x.texto, consumo], alvo, (col, 9.0), 1.0)
    if not sem_clipe:
        _nota(f, [f"CLIPE PAINEL {_mm(e)} mm", "01x POR PAINEL", "EM CADA LONGARINA"], (1.5, -0.55 * e), (col, -0.35 * e * u), 1.0)
    _nota(f, [fx.MASSA, f"{len(cordoes):02d} {'CORDÕES' if len(cordoes) > 1 else 'CORDÃO'} NO ENCAIXE"], cordoes[0], (8.0, fundo - 9.0), 1.0)
    _nota(f, ["LONGARINA"], (-0.6 * m, 3.25), (-0.6 * m * u + 4.0, 9.0), 1.0)
    f.medida((-m, 0.0), (-m, -e), (-1.0, 0.0), COTA_1, _mm(e))
    itens = [(x.texto, "Longarina, no encaixe" if sem_clipe else "Clipe na longarina", "02x por painel em cada longarina"), (fx.MASSA, "Encaixe dos painéis", f"{len(cordoes):02d} {'cordões' if len(cordoes) > 1 else 'cordão'}")]
    return k, ([] if sem_clipe else [(f"Clipe painel {_mm(e)} mm", "Encaixe, em cada longarina", "01x por painel")]) + itens


def _painel(f: _Folha, o, xs, x0: float, y0: float) -> tuple:
    """Um painel em pé e as duas longarinas, com os clipes no encaixe à vista. 1:20."""
    d = xs[0]
    perfil, e, util, k = _do_apoio(o, *xs), _espessura(d), 1000 * d.p.produto.util, 0.25
    sem_clipe, alto, zs = fx.rb(d.p.produto), 1500.0, (300.0, 1200.0)
    borda, _b = _bordas(e, sem_clipe)
    contorno = [*((util + x, y) for x, y in borda), (0.0, -e), (0.0, 0.0)]
    corpos = [vs.prisma(contorno, 0.0, alto, tipo="painel")]
    nota = []
    for z in zs:
        corpos.append(vs.prisma([(1000 * b + perfil.h / 2 + 1.0, z + 1000 * a) for a, b in pf.contorno(perfil)], -80.0, util + 330.0, EM_X, ZERO, tipo="apoio"))
        m = fx.DO_CLIPE / 2
        if not sem_clipe:
            corpos.append(vs.prisma([(util + x, y) for x, y in ((28.0, -9.0), (28.0, -11.0), (3.0, -11.0), (3.0, 9.0 - e), (12.0, 9.0 - e), (12.0, 7.0 - e), (0.5, 7.0 - e), (0.5, -9.0))],
                                    z - m, z + m, tipo="clipe"))
        y = 14.0 - e if sem_clipe else -11.0
        frente = np.array([[1.0, 0.0, 0.0], [0.0, 0.0, -1.0], [0.0, 1.0, 0.0]])
        for v in (-20.0, 20.0):
            corpos.append(_cilindro(0.0, 0.0, 16.0, 0.0, 5.0, frente, np.array([util + (12.0 if sem_clipe else 16.0), y, z + v])))
        nota.append((util + 16.0, y - 5.0, z))
    em, (_x, _y, direita, _t) = _perspectiva(f, corpos, k, x0, y0, {"apoio": N_PERFIL, "painel": N_CHAPA, "clipe": N_PERFIL, "parafuso": N_FURO}, (-40.0, 25.0))
    u = k / ESCALA
    if not sem_clipe:
        _nota(f, ["CLIPE E 02 PARAFUSOS", "EM CADA LONGARINA"], em(nota[1]), (direita * u + 3.0, em(nota[1])[1] * u + 14.0), 1.0)
    else:
        _nota(f, ["02 PARAFUSOS", "EM CADA LONGARINA"], em(nota[1]), (direita * u + 3.0, em(nota[1])[1] * u + 14.0), 1.0)
    _nota(f, [f"LONGARINA {perfil.nome}"], em((util + 250.0, 0.0, zs[0])), (direita * u + 3.0, em((util + 330.0, 0.0, zs[0]))[1] * u - 10.0), 1.0)
    _nota(f, [mt.caixa_alta(d)], em((0.45 * util, -e, 0.62 * alto)), (em((0.0, -e, 0.0))[0] * u - 3.0, em((0.0, -e, alto))[1] * u + 9.0), 1.0)
    return k, []


def _no_chao(f: _Folha, o, xs, x0: float, y0: float) -> tuple:
    """O pé do painel no perfil U preso ao piso com bucha. 1:2,5."""
    d = xs[0]
    e, k, aba = _espessura(d), 2.0, fx.ABA_DO_U
    f.em(x0, y0, k)
    _painel_em_pe(f, e, 3.0, 130.0)
    _grossa(f, N_PERFIL, [(-1.0, aba), (-1.0, 0.0), (e + 1.0, 0.0), (e + 1.0, aba)], 0.8)
    a, b = -45.0, e + 45.0
    f.reta(N_CONCRETO, (a, -1.5), (b, -1.5))
    for x in (a, b):
        mt.quebra(f, (x, -75.0), (x, -1.5))
    mt.quebra(f, (a, -75.0), (b, -75.0))
    mv.hachura(f, [(a, -75.0), (b, -75.0), (b, -1.5), (a, -1.5)], "Diagonal", 2.0, [], N_QUADRO)
    f.anel(N_FURO, [(e / 2 - 4, -2.0), (e / 2 + 4, -2.0), (e / 2 + 4, -42.0), (e / 2 - 4, -42.0)])
    mt.parafuso(f, (e / 2, 0.5), (0.0, 1.0), 40.0, 4.8)
    _rebite(f, (e + 1.5, 11.0), (1.0, 0.0))
    nas_duas = fx.rb(d.p.produto)                            # no Isofachada comum, o manual só rebita a aba de fora
    if nas_duas:
        _rebite(f, (-1.5, 11.0), (-1.0, 0.0))
    _massa(f, (e + 2.0, aba + 2.0), 2.2)
    _massa(f, (e - 8.0, -1.0), 1.4)
    u = k / ESCALA
    col = b * u + 4.0
    _nota(f, [fx.MASSA, "AO LONGO DO PERFIL"], (e + 3.0, aba + 3.0), (col, 44.0 * u), 1.0)
    _nota(f, [fx.REBITE, f"01x A CADA {fx.CADA_REBITE:.0f} mm" + " EM CADA ABA" * nas_duas], (e + 3.0, 11.0), (col, 11.0 * u), 1.0)
    _nota(f, [f"PERFIL U {aba:.0f}x{_mm(e)}x{aba:.0f} mm"], (e + 1.0, 1.0), (col, -12.0 * u), 1.0)
    _nota(f, ["PARAFUSO COM BUCHA S8", f"01x A CADA {fx.CADA_BUCHA:.0f} mm"], (e / 2 + 4.0, -30.0), (col, -42.0 * u), 1.0)
    f.medida((0.0, 130.0), (e, 130.0), (0.0, 1.0), COTA_1, _mm(e))
    return k, [(f"Perfil U {aba:.0f}x{_mm(e)}x{aba:.0f} mm", "Pé no piso", "01 peça a cada 3 m"), ("Parafuso com bucha S8", "Pé no piso", f"01x a cada {fx.CADA_BUCHA:.0f} mm"),
               (fx.REBITE, "Pé no piso, nas duas abas" if nas_duas else "Pé no piso, por fora", f"01x a cada {fx.CADA_REBITE:.0f} mm"), (fx.MASSA, "Pé no piso", "Ao longo do perfil")]


def _suspenso(f: _Folha, o, xs, x0: float, y0: float) -> tuple:
    """A ponta de baixo do painel fora do piso, com o perfil de acabamento e a pingadeira. 1:2,5."""
    d = xs[0]
    e, k = _espessura(d), 2.0
    f.em(x0, y0, k)
    _painel_em_pe(f, e, 2.0, 120.0)
    perfil = fx.perfil_do_pe(e)
    _grossa(f, N_PERFIL, [(-1.0, 30.0), (-1.0, 0.0), (e + 1.0, 0.0), (e + 1.0, -20.0)], 0.8)
    f.reta(N_PERFIL, (e + 2.0, -20.0), (e + 2.0, 30.0))
    _rebite(f, (-1.5, 18.0), (-1.0, 0.0))
    _massa(f, (e + 2.0, 32.0), 2.2)
    _massa(f, (-2.0, 32.0), 2.2)
    u = k / ESCALA
    col = e * u + 20.0
    f.medida((e + 2.0, 0.0), (e + 2.0, -20.0), (1.0, 0.0), COTA_1, "20")
    f.medida((e + 2.0, 30.0), (e + 2.0, 0.0), (1.0, 0.0), COTA_1, "30")
    f.medida((-1.0, 0.0), (e + 1.0, 0.0), (0.0, -1.0), COTA_1 + 20.0 * u, _mm(e))
    _nota(f, [fx.MASSA, "AO LONGO DO PERFIL"], (e + 3.0, 33.0), (col, 70.0 * u), 1.0)
    _nota(f, ["PERFIL DO PÉ COM PINGADEIRA", f"DESENV. {fx.desenvolvimento(perfil, 2):.0f} mm"], (e + 2.0, -12.0), (col, -24.0 * u), 1.0)
    _nota(f, [fx.REBITE, f"01x A CADA {fx.CADA_REBITE:.0f} mm"], (-3.0, 18.0), (-8.0, 50.0 * u), -1.0)
    return k, [("Perfil do pé com pingadeira", "Ponta suspensa", "01 peça a cada 3 m"), (fx.REBITE, "Ponta suspensa, por dentro", f"01x a cada {fx.CADA_REBITE:.0f} mm"),
               (fx.MASSA, "Ponta suspensa", "Ao longo das duas abas")]


def _topo(f: _Folha, o, xs, x0: float, y0: float) -> tuple:
    """O topo do painel com o perfil de acabamento. 1:2,5."""
    d = xs[0]
    e, k = _espessura(d), 2.0
    f.em(x0, y0, k)
    _painel_em_pe(f, e, -170.0, -4.0, cortado=(True, False))
    perfil = fx.perfil_do_alto(e)
    _grossa(f, N_PERFIL, [(-1.0 if x == 0 else x + 1.0, y) for x, y in perfil], 0.8)
    f.reta(N_PERFIL, (-2.2, -50.0), (-2.2, -50.0 + fx.BAINHA))
    _rebite(f, (-1.5, -42.0), (-1.0, 0.0))
    _massa(f, (-2.0, -53.0), 2.2)
    _massa(f, (e + 2.0, -103.0), 2.2)
    u = k / ESCALA
    f.medida((-1.0, 0.0), (e + 21.0, 0.0), (0.0, 1.0), COTA_1, _mm(e + 20.0))
    f.medida((e + 21.0, 0.0), (e + 21.0, -100.0), (1.0, 0.0), COTA_1, "100")
    f.medida((-1.0, 0.0), (-1.0, -50.0), (-1.0, 0.0), COTA_1, "50")
    f.medida((e + 1.0, -100.0), (e + 21.0, -100.0), (0.0, -1.0), COTA_1, "20")
    col = (e + 21.0) * u + 14.0
    _nota(f, ["PERFIL DO TOPO", f"DESENV. {fx.desenvolvimento(perfil, 1):.0f} mm"], (e + 21.0, -12.0), (col, 3.0), 1.0)
    _nota(f, [fx.MASSA, "AO LONGO DO PERFIL"], (e + 3.0, -104.0), (col, -125.0 * u), 1.0)
    _nota(f, [fx.REBITE, f"01x A CADA {fx.CADA_REBITE:.0f} mm"], (-3.0, -42.0), (-9.0, -80.0 * u), -1.0)
    return k, [("Perfil do topo", "Topo", "01 peça a cada 3 m"), (fx.REBITE, "Topo, por dentro", f"01x a cada {fx.CADA_REBITE:.0f} mm"), (fx.MASSA, "Topo", "Ao longo das duas abas")]


def _aba_do_canto(xs) -> float:
    return next((1000 * x.aba for d in xs for x, _m in d.arremates if x.tipo == ar.CANTOS), fx.CANTONEIRA)


def _canto(f: _Folha, o, xs, x0: float, y0: float) -> tuple:
    """Os dois painéis cortados a 45° no canto, vistos de cima, com as cantoneiras de fora e de dentro. 1:5."""
    d = xs[0]
    e, aba, dentro = _espessura(d), _aba_do_canto(xs), fx.CANTONEIRA
    m = max(aba, e + dentro) + 70.0
    f.em(x0, y0)
    for a, b in (((0.0, 0.0), (m, 0.0)), ((e, e), (m, e)), ((0.0, 0.0), (0.0, m)), ((e, e), (e, m)), ((0.0, 0.0), (e, e))):          # a face de fora embaixo e à esquerda
        f.reta(N_CHAPA, a, b)
    mt.quebra(f, (m, -3.0), (m, e + 3.0))
    mt.quebra(f, (-3.0, m), (e + 3.0, m))
    _isolante(f, e + 2, m - 2, 2.0, e - 2)
    _isolante(f, 2.0, e - 2, e + 2, m - 2)
    _grossa(f, N_PERFIL, [(aba, -2.0), (-2.0, -2.0), (-2.0, aba)], 1.0)
    _grossa(f, N_PERFIL, [(e + dentro, e + 2.0), (e + 2.0, e + 2.0), (e + 2.0, e + dentro)], 1.0)
    for q, n in (((aba - 15.0, -2.5), (0.0, -1.0)), ((-2.5, aba - 15.0), (-1.0, 0.0)), ((e + dentro - 12.0, e + 2.5), (0.0, 1.0)), ((e + 2.5, e + dentro - 12.0), (1.0, 0.0))):
        _rebite(f, q, n)
    for q in ((aba + 2.0, -2.0), (-2.0, aba + 2.0), (e + dentro + 2.0, e + 2.0), (e + 2.0, e + dentro + 2.0)):
        _massa(f, q, 2.5)
    col = m / ESCALA + 5.0
    _nota(f, [f"CANTONEIRA DE DENTRO {dentro:.0f}x{dentro:.0f} mm"], (e + 3.0, e + 0.6 * dentro), (col, m / ESCALA - 4.0), 1.0)
    _nota(f, [fx.REBITE, f"01x A CADA {fx.CADA_REBITE:.0f} mm EM CADA ABA"], (e + dentro - 12.0, e + 5.0), (col, e / ESCALA + 7.0), 1.0)
    _nota(f, [fx.MASSA, "NA PONTA DAS ABAS"], (aba + 3.0, -4.0), (col, -7.0), 1.0)
    _nota(f, [f"CANTONEIRA DE FORA {aba:.0f}x{aba:.0f} mm"], (0.3 * aba, -2.5), (0.3 * aba / ESCALA + 4.0, -13.0), 1.0)
    return 1.0, [(f"Cantoneira de fora {aba:.0f}x{aba:.0f} mm", "Canto", "01 por canto"), (f"Cantoneira de dentro {dentro:.0f}x{dentro:.0f} mm", "Canto", "01 por canto"),
                 (fx.REBITE, "Canto, em cada aba", f"01x a cada {fx.CADA_REBITE:.0f} mm"), (fx.MASSA, "Canto", "Ao longo das abas")]


def _emenda(f: _Folha, o, xs, x0: float, y0: float) -> tuple:
    """A emenda de topo de dois painéis na longarina, com o perfil Z, o de alumínio e a tampa. 1:2,5."""
    d = xs[0]
    e, k, r, m = _espessura(d), 2.0, fx.FRESTA_DA_EMENDA / 2, 120.0
    f.em(x0, y0, k)
    _painel_em_pe(f, e, r, m)
    _painel_em_pe(f, e, -m, -r, cortado=(True, False))
    for x in (-0.8, -3.5):                                   # a mesa da longarina
        f.reta(N_PERFIL, (x, -75.0), (x, 75.0))
    for y in (-75.0, 75.0):
        mt.quebra(f, (-25.0, y), (-3.5, y))
        f.reta(N_PERFIL, (-25.0, y), (-3.5, y))
    _grossa(f, N_PERFIL, [(0.6, r + 50.0), (0.6, -r + 1.0), (e + 1.5, -r + 1.0), (e + 1.5, -r - 30.0)], 0.8)                       # o Z, por trás do de cima e por fora do de baixo
    f.anel(N_PERFIL, [(e + 2.5, 40.0), (e + 5.0, 40.0), (e + 5.0, 15.0), (e - 23.0, 15.0), (e - 23.0, -13.0), (e + 5.0, -13.0), (e + 5.0, -40.0), (e + 2.5, -40.0), (e + 2.5, -15.5),
                      (e - 25.5, -15.5), (e - 25.5, 17.5), (e + 2.5, 17.5)])
    f.anel(N_PERFIL, [(e + 3.0, 14.5), (e + 5.0, 14.5), (e + 5.0, -12.5), (e + 3.0, -12.5)])
    x = fx.do_painel(fx.NA_EMENDA_RB if fx.rb(d.p.produto) else fx.PASSANTE, d.p.variante)
    mt.parafuso(f, (e - 23.0, 1.0), (1.0, 0.0), x.compr)
    for y in (22.0, -32.0):
        mt._fita(f, (e + 2.4, y), (0.0, 1.0), (-1.0, 0.0), 9.5, 2.0)
    _massa(f, (e + 2.5, 42.5), 2.2)
    u = k / ESCALA
    col = e * u + 14.0
    f.medida((0.0, r), (0.0, -r), (-1.0, 0.0), COTA_2 + 4.0, _mm(2 * r))
    _nota(f, [fx.MASSA, "EM CIMA DO PERFIL"], (e + 3.0, 44.0), (col, 74.0 * u), 1.0)
    _nota(f, [fx.FITA_DA_COSTURA], (e + 1.5, 27.0), (col, 46.0 * u), 1.0)
    _nota(f, ["PERFIL DE ALUMÍNIO DA EMENDA E TAMPA"], (e + 5.0, 2.0), (col, 18.0 * u), 1.0)
    _nota(f, [f"{x.texto} CABEÇA CHATA COM ASA", f"01x A CADA {fx.CADA_EMENDA:.0f} mm"], (e - 18.0, -1.0), (col, -18.0 * u), 1.0)
    _nota(f, [f"PERFIL Z 50x{_mm(e)}x50 mm"], (e + 1.5, -r - 27.0), (col, -62.0 * u), 1.0)
    return k, [("Perfil de alumínio da emenda e tampa", "Emenda", "01 peça a cada 6 m"), (f"Perfil Z 50x{_mm(e)}x50 mm", "Emenda", "01 peça a cada 3 m"),
               (f"{x.texto}, cabeça chata com asa", "Emenda", f"01x a cada {fx.CADA_EMENDA:.0f} mm"), (fx.FITA_DA_COSTURA, "Emenda", "02 linhas"), (fx.MASSA, "Emenda", "Ao longo do perfil")]
