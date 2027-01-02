"""PRE.8e: planta de montagem e escoramento das vigotas treliçadas do edifício pré-moldado, uma por pavimento e etapa. Sem Qt.

A fôrma do pavimento com as vigotas pelo tipo, as linhas de escoras cotadas ao longo do vão livre e o quadro com o peso, os pontos de
içamento e a escora de cada tipo. Com etapas de montagem, cada planta traz as lajes que sobem nela, e as já montadas só no contorno (D-4544). As plantas de armadura da laje não mudam: esta é uma prancha a mais, na pasta das peças pré-moldadas.
"""
from __future__ import annotations

import math

from estructo.aplicacoes import laje_desenho as ld
from estructo.aplicacoes import montagem_pecas_desenho as mpd
from estructo.aplicacoes import peca_pre_moldada_desenho as pd
from estructo.aplicacoes import sapata_desenho as sd
from estructo.aplicacoes import trelicada_desenho as td
from estructo.desenho import documento as dd
from estructo.desenho.fonte_romans import largura_do_texto
from estructo.lajes import vigota_montagem as vm
from estructo.modelo import montagem_pecas as mp

APLICACAO = "montagem_vigotas"
N_ESCORA = sd.N_SECAO
AFASTA_CADEIA_MM = 1.7              # a linha da cadeia de cotas sai do meio do vão para o número ficar no meio
NIVEIS = (*(x for x in ld.NIVEIS if x[0] not in (ld.N_FERRO, ld.N_NUMERO, ld.N_NOME)), (ld.N_NOME, "Cotas e nomes das lajes"),
          (td.N_VIGOTA, "Vigotas treliçadas"), (td.N_TIPO_VIGOTA, "Tipos das vigotas"), (N_ESCORA, "Linhas de escoras"), (mpd.N_JA, "Já montado"),
          (td.N_TABELA, "Linhas da tabela"), (td.N_TABELA_TEXTO, "Textos da tabela"))
TRACO_MM, VAZIO_MM, GUIA_MM = 4.0, 1.5, 0.8        # a guia sobre as escoras: duas tracejadas a 0,8 mm
TEXTO_MM, NOTA_MM = 2.0, 3.6
# (cabeçalho, segunda linha, largura mm)
COLUNAS = (("Laje", "", 12.0), ("Vigota", "", 14.0), ("Peças", "", 12.0), ("Compr.", "cm", 14.0), ("Treliça", "", 20.0), ("Peso", "kgf", 13.0),
           ("Pontos de", "içamento", 18.0), ("Ponta", "cm", 13.0), ("Entre", "cm", 13.0), ("Linhas de", "escoras", 18.0), ("Distância", "cm", 18.0),
           ("Carga na linha", "kgf/m", 26.0))


def documentos(edificio, pavimento, processadas: list, escala: int, titulos: bool = True) -> list[dd.DocumentoDesenho]:
    """Uma por etapa de montagem em que sobe alguma das lajes `processadas` do `pavimento`; sem etapas, uma só."""
    return mpd.com_lajes(edificio, pavimento, [lp.laje_id for lp in processadas], escala,
                         lambda p, etapas, n: documento(edificio, pavimento, processadas, n, titulos, p, etapas))


def documento(edificio, pavimento, processadas: list, escala: int, titulos: bool = True, da_etapa: mp.LajesDaEtapa | None = None,
              etapas: mp.Etapas | None = None) -> dd.DocumentoDesenho:
    """`da_etapa`: o que a planta mostra; sem ela, todas as lajes `processadas`."""
    etapas = etapas or mp.Etapas(edificio)
    p = da_etapa or mp.LajesDaEtapa(None, (1,), 1, frozenset(lp.laje_id for lp in processadas))
    de_pe, processadas = [lp for lp in processadas if lp.laje_id in p.de_pe], [lp for lp in processadas if lp.laje_id in p.sobem]
    f = sd._Folha(escala)
    mm, objetos, rotulos, ocupados = f.mm, f.objetos, [], []
    ld._forma(objetos, edificio, pavimento.id, mm, titulos, rotulos, p.fora)
    for lp in de_pe:
        _so_o_contorno(objetos, pavimento, lp, mm)
    for lp in processadas:
        _vigotas(objetos, pavimento, lp, mm)
        linhas = vm.linhas_na_planta(lp)
        ocupados += _escoras(f, lp, linhas, td._base_vigota(pavimento, lp))
        _nome(objetos, lp, linhas, mm)
    td._afastar_tipos_dos_rotulos(objetos, mm, base=td._base_vigota(pavimento, processadas[0]), ocupados=ocupados)
    ld._deslocar_titulos_das_vigas(objetos, rotulos, [], escala, mm, (td.N_TIPO_VIGOTA,))
    x0, y0, _x1, y1 = mpd.quadro_da_etapa(f, edificio, pavimento, p, titulos)
    y = _quadro(objetos, processadas, x0, y0 - 8.0 * mm, mm)
    _notas(objetos, processadas, x0, y, mm, mpd.notas_da_etapa(pavimento, p, etapas))
    nome = mpd.titulo_da_etapa(objetos, pavimento, f"{pavimento.nome} - Montagem e escoramento das vigotas", p, etapas, x0, y1, escala)
    doc = dd.DocumentoDesenho(tipo=pd.TIPO, nome=nome, escala=escala, niveis=[dd.NivelDesenho(n, t) for n, t in NIVEIS], objetos=list(objetos))
    doc.pasta, doc.pavimento_id = pd.PASTA, pavimento.id
    doc.aplicacao = {"tipo": APLICACAO, "escala": escala, "lajes": [lp.laje_id for lp in processadas], "objetos": [o.id for o in doc.objetos]}
    return doc


def _vigotas(objetos, pavimento, lp, mm: float) -> None:
    tr, forma, base = lp.trelicada, td._forma_da_laje(pavimento, lp), td._base_vigota(pavimento, lp)
    for nerv in getattr(lp, "nervuras_aberturas", ()) or ():
        objetos.append(td._poli(td.N_VIGOTA, nerv, True))
    juntas = td._faixas_das_justapostas([c for t in tr.tipos for c in t.coords], forma.intereixo_x if forma is not None else tr.secao.intereixo)
    for tipo in tr.tipos:
        for coord, inicio in zip(tipo.coords, tipo.inicios or [None] * len(tipo.coords)):
            td._vigota_em_planta(objetos, tr, tipo, coord, base, mm, inicio, juntas.get(round(coord, 4)))


def _so_o_contorno(objetos, pavimento, lp, mm: float) -> None:
    """As vigotas da laje já montada, sem o tipo."""
    dela: list = []
    _vigotas(dela, pavimento, lp, mm)
    for o in dela:
        if o.primitiva is not None:
            o.nivel = mpd.N_JA
            objetos.append(o)


def _ponto(lp):
    """(u ao longo das vigotas, t na transversal) → (x, y)."""
    return (lambda u, t: (u, t)) if lp.trelicada.direcao == "x" else (lambda u, t: (t, u))


def _entre_vigotas(lp, fracao: float) -> tuple:
    """(coordenada no meio, trecho livre ali ou None de face a face, as duas vigotas) do vão entre vigotas perto da `fracao` da largura."""
    vs = sorted(lp.trelicada.vigotas, key=lambda v: v.coord)
    if len(vs) < 2:
        return vs[0].coord + lp.trelicada.secao.intereixo / 2, None, ()
    pares = [(a, b) for a, b in zip(vs, vs[1:]) if b.coord - a.coord > 0.6 * lp.trelicada.secao.intereixo] or [(vs[0], vs[1])]
    inteiros = [(a, b) for a, b in pares if a.trecho == b.trecho] or pares
    a, b = inteiros[min(int(fracao * len(inteiros)), len(inteiros) - 1)]
    return (a.coord + b.coord) / 2, a.trecho, (a, b)


def _tipo_do_outro_lado(objetos, lp, vigota, base: float, mm: float) -> None:
    """O tipo da `vigota` passa para o outro lado dela, adiante do tipo da vizinha: o vão fica livre para as cotas."""
    em_x = lp.trelicada.direcao == "x"
    k, afasta = (1, td.AFASTA_TIPO_MM * mm) if em_x else (0, -td.AFASTA_TIPO_MM * mm)
    alvo = vigota.coord + (base / 2 if em_x else -base / 2) + afasta
    f0 = vigota.trecho[0] if vigota.trecho is not None else lp.painel.faces(lp.trelicada.direcao)[0]
    for o in objetos:
        a = o.anotacao
        if o.nivel != td.N_TIPO_VIGOTA or abs(a.pontos[0][k] - alvo) > 1e-6 or abs(a.pontos[0][1 - k] - f0 - td.INICIO_TIPO_MM * mm) > 1e-6:
            continue
        pulo = base + (2 * td.AFASTA_TIPO_MM + td.TIPO_VIGOTA_MM) * mm
        largura = largura_do_texto(a.texto, td.TIPO_VIGOTA_MM) * mm
        ao_longo = a.pontos[0][1 - k] + largura + 2.0 * mm
        novo = a.pontos[0][k] + (-pulo if em_x else pulo)
        a.pontos = [(ao_longo, novo) if em_x else (novo, ao_longo)]


def _guia(objetos, a, b, mm: float) -> None:
    dx, dy = (0.0, GUIA_MM / 2 * mm) if abs(a[1] - b[1]) < 1e-9 else (GUIA_MM / 2 * mm, 0.0)
    for s in (-1, 1):
        td._tracejado(objetos, N_ESCORA, (a[0] + s * dx, a[1] + s * dy), (b[0] + s * dx, b[1] + s * dy), TRACO_MM * mm, VAZIO_MM * mm)


def _escoras(f, lp, linhas, base: float) -> list:
    """As linhas tracejadas e uma cadeia de cotas por laje, da face da viga à face da outra; devolve as caixas que elas ocupam."""
    mm, pt = f.mm, _ponto(lp)
    caixas = []
    for x in linhas:
        (xa, ya), (xb, yb) = pt(x.u - GUIA_MM / 2 * mm, x.t0 + 1.2 * mm), pt(x.u + GUIA_MM / 2 * mm, x.t1 - 1.2 * mm)      # ao lado da ponta da linha cabe texto
        caixas.append((xa, ya, xb, yb))
        _guia(f.objetos, pt(x.u, x.t0), pt(x.u, x.t1), mm)
    t, trecho, vizinhas = _entre_vigotas(lp, 0.25)
    u0, u1 = trecho[:2] if trecho is not None else lp.painel.faces(lp.trelicada.direcao)
    us = [u0, *sorted({round(x.u, 4) for x in linhas if x.t0 <= t <= x.t1 and u0 < x.u < u1}), u1]
    lado = (0.0, 1.0) if lp.trelicada.direcao == "x" else (1.0, 0.0)
    if len(us) > 2:
        em_x = lp.trelicada.direcao == "x"
        if vizinhas:
            _tipo_do_outro_lado(f.objetos, lp, vizinhas[0 if em_x else 1], base, mm)
        t += (-AFASTA_CADEIA_MM if em_x else AFASTA_CADEIA_MM) * mm
        for a, b in zip(us, us[1:]):
            f.cota(pt(a, t), pt(b, t), lado, 0.0, b - a)
        (xa, ya), (xb, yb) = pt(us[0], t - mm / 2), pt(us[-1], t + mm / 2)
        caixas.append((xa, ya, xb, yb))
    return caixas


def _nome(objetos, lp, linhas, mm: float) -> None:
    """O nome e o «h=» no vão entre duas vigotas do meio, longe das linhas de escoras."""
    t, trecho, _vizinhas = _entre_vigotas(lp, 0.5)
    u0, u1 = trecho[:2] if trecho is not None else lp.painel.faces(lp.trelicada.direcao)
    us = [u0, *sorted(x.u for x in linhas if x.t0 <= t <= x.t1 and u0 < x.u < u1), u1]
    meio = (u0 + u1) / 2
    u = min(((a + b) / 2 for a, b in zip(us, us[1:])), key=lambda v: abs(v - meio))
    td._nome_horizontal(objetos, lp.nome, f"h={round(lp.trelicada.secao.h * 100)}", _ponto(lp)(u, t), mm)


def _linhas_do_quadro(processadas: list) -> list[tuple]:
    saida = []
    for lp in processadas:
        m = lp.trelicada.montagem
        for i, t in enumerate(lp.trelicada.tipos):
            x = m.tipos[t.nome]
            pontas = x.balanco <= 0.0
            saida.append((lp.nome if i == 0 else "", t.nome, str(t.quantidade), str(t.ltot), t.trelica, vm._kgf(x.peso),
                          "pelas pontas" if pontas else str(x.pontos), "" if pontas else f"{x.balanco * 100:.0f}",
                          "" if pontas else f"{x.entre_pontos * 100:.0f}", str(x.linhas) if x.linhas else "sem escora",
                          f"{x.distancia * 100:.0f}" if x.linhas else "", vm._kgf(x.carga_da_linha) if x.linhas else ""))
    return saida


def _quadro(objetos, processadas, x0: float, topo: float, mm: float) -> float:
    """O quadro com o canto de cima à esquerda em (`x0`, `topo`); devolve o fundo dele."""
    return td.quadro_simples(objetos, "Montagem e escoramento das vigotas", COLUNAS, _linhas_do_quadro(processadas), x0, topo, mm)


def _notas(objetos, processadas, x0: float, topo: float, mm: float, da_etapa=()) -> None:
    ms = [lp.trelicada.montagem for lp in processadas]
    capas = " e ".join(dict.fromkeys(vm._br(m.capa * 100, 0) for m in ms))
    m = ms[0]
    y = topo - 6.0 * mm
    _guia(objetos, (x0, y + 0.9 * mm), (x0 + 15.0 * mm, y + 0.9 * mm), mm)
    td._txt(objetos, td.N_TABELA_TEXTO, "Linha de escoras, com guia contínua embaixo das vigotas.", x0 + 18.0 * mm, y, TEXTO_MM, mm=mm)
    notas = [
        *da_etapa,
        "Montar e nivelar as linhas de escoras antes das vigotas. A ponta da vigota apoia na viga pronta ou na fôrma dela.",
        f"Sobrecarga de construção: {vm._kgf(m.carga)} kgf/m². Andar e transportar concreto sobre tábuas apoiadas nas vigotas.",
        "Içar a vigota pelos nós do banzo de cima da treliça, nos pontos do quadro.",
        "Transportar e empilhar com apoio nos mesmos pontos.",
        f"fck mínimo da vigota no saque e no transporte: {math.ceil(m.fck_saque - 1e-9)} MPa. "
        f"Capa de {capas} cm concretada no local, fck {vm._br(m.fck_capa, 0)} MPa.",
        "Retirar as escoras do centro do vão para os apoios, só depois de a capa atingir o fck.",
        "Solda dos nós da treliça: garantia do fabricante (NBR 14862).",
        *dict.fromkeys(f"ATENÇÃO, {lp.nome}: {a}." for lp in processadas for a in lp.trelicada.montagem.avisos)]
    for n, texto in enumerate(notas, 1):
        td._txt(objetos, td.N_TABELA_TEXTO, texto, x0, y - NOTA_MM * n * mm, TEXTO_MM, mm=mm)
