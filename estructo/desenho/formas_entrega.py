"""Planta de fôrmas no nível da entrega do escritório (EO.3, pedido do Eng. Rodrigo de 07/12/2026: «Sim, pacote
completo» no cartão da comparação da OBRA-3 com a entrega real). Sem Qt.

A referência é a entrega real das plantas de fôrmas do escritório (folhas 009, 012, 021 e 029 da OBRA-3, R01; material
privado): título de três linhas no canto superior esquerdo, detalhes típicos da biblioteca padrão ao lado da planta,
cotas internas, marcas de corte e a arquitetura ao fundo, em cinza, com o nome e a área dos ambientes. Este módulo
reúne as regras que não dependem da tela:

- o título da planta (`linhas_do_titulo`, `tracos_do_titulo`): «PLANTA DE FÔRMAS DO PAVIMENTO TÉRREO», «NÍVEL:
  +10,50m» e «ESCALA 1/50», alinhado à esquerda do desenho e acima dele. Alturas medidas no DXF da entrega (texto de
  25, 18,75 e 12,5 cm em 1:50 = 5,0, 3,75 e 2,5 mm de papel; linhas de base a 31 e 30 cm = 6,2 e 6,0 mm);
- os detalhes típicos sugeridos para cada pavimento (`tipicos_sugeridos`), pelo que o pavimento tem, com os nomes da
  biblioteca padrão do escritório (os mesmos dos blocos das folhas da entrega).
"""
from __future__ import annotations

import math
import re

# --- título da planta ------------------------------------------------------------------------------------------------
# (altura das maiúsculas em mm de papel, distância da linha de base à da linha seguinte em mm): medidos na entrega
ALTURAS_TITULO_MM = (5.0, 3.75, 2.5)
ENTRELINHAS_TITULO_MM = (6.2, 6.0)
AFASTAMENTO_TITULO_MM = 10.0            # mm de papel do alto do desenho até a linha de base da última linha (ESCALA)
ESPESSURAS_TITULO_MM = (0.35, 0.25, 0.2)
TIPOS_COM_NOME = {"Térreo": "TÉRREO", "Cobertura": "COBERTURA", "Ático": "ÁTICO"}


def nome_curto(pavimento) -> str:
    """O nome do pavimento no título, como na entrega: «TÉRREO», «SUPERIOR», «COBERTURA», «ÁTICO». O tipo dá o nome
    (com acento) quando é Térreo, Cobertura ou Ático; senão, o nome digitado sem o número de ordem do TQS («02-»)."""
    tipo = getattr(pavimento, "tipo", "")
    if tipo in TIPOS_COM_NOME:
        return TIPOS_COM_NOME[tipo]
    nome = re.sub(r"^\s*\d+\s*[-_.]\s*", "", getattr(pavimento, "nome", "") or "")
    return (nome or getattr(pavimento, "nome", "")).strip().upper()


def texto_do_nivel(cota: float) -> str:
    """«+10,50m» (duas casas, vírgula), como na entrega."""
    from estructo.modelo.titulos_planta import texto_do_nivel as nivel
    return f"{nivel(cota)}m"


def _primeira_linha(edificio, pavimento) -> str:
    from estructo.modelo.emissao import TIPO_FUNDACAO
    if getattr(pavimento, "tipo", "") != TIPO_FUNDACAO:
        return f"PLANTA DE FÔRMAS DO PAVIMENTO {nome_curto(pavimento)}"
    # a planta da Fundação é a de locação (sequência das folhas, 07/12/2026); o que ela loca, pelo que tem
    if getattr(pavimento, "sapatas", None):
        return "PLANTA DE LOCAÇÃO DE SAPATAS E PILARES"
    if getattr(pavimento, "blocos", None):
        return "PLANTA DE LOCAÇÃO DE BLOCOS E PILARES"
    return "PLANTA DE LOCAÇÃO DOS PILARES"


# --- pavimento pequeno encartado na folha do pavimento de baixo ------------------------------------------------------
# A entrega (folha 012) põe a «COB. HALL ENTRADA», um pavimento pequeno entre a Superior e a Cobertura, num quadro
# tracejado na folha da Superior, com o título só com o nome (hipótese D-1323)
FRACAO_ENCARTE = 0.25                  # área da caixa em planta, em relação ao maior pavimento
MARGEM_QUADRO_MM = 8.0


TRACO_QUADRO_MM = (4.0, 1.5)           # traço e espaço do quadro (mm de papel): desenhado em pedaços, sai igual em
                                       # qualquer leitor de DXF e no PDF


def tracejado(a, b, traco: float, espaco: float) -> list[tuple]:
    """Os traços (pares de pontos) de a até b."""
    import math
    comp = math.dist(a, b)
    if comp <= 0 or traco <= 0:
        return []
    ux, uy = (b[0] - a[0]) / comp, (b[1] - a[1]) / comp
    saida, t = [], 0.0
    while t < comp - 1e-12:
        f = min(t + traco, comp)
        saida.append(((a[0] + ux * t, a[1] + uy * t), (a[0] + ux * f, a[1] + uy * f)))
        t = f + espaco
    return saida


def _area_em_planta(pavimento) -> float:
    pts = [tuple(q) for v in getattr(pavimento, "vigas", ()) or () for q in (getattr(v, "pontos", None) or ())]
    pts += [tuple(q) for laje in getattr(pavimento, "lajes", ()) or () for q in (getattr(laje, "contorno", None) or ())]
    if len(pts) < 2:
        return 0.0
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    return (max(xs) - min(xs)) * (max(ys) - min(ys))


def destino_do_encarte(edificio, pavimento):
    """O pavimento em cuja folha de fôrmas este vai encartado, ou None (folha própria): pavimento pequeno (caixa em
    planta menor que `FRACAO_ENCARTE` da maior) que não é a Fundação nem o mais alto; vai na folha do de baixo."""
    from estructo.modelo.emissao import TIPO_FUNDACAO
    estruturais = sorted((p for p in edificio.pavimentos if getattr(p, "tipo", "") != TIPO_FUNDACAO),
                         key=lambda p: p.cota)
    if pavimento not in estruturais or pavimento is estruturais[-1]:
        return None
    maior = max((_area_em_planta(p) for p in estruturais), default=0.0)
    area = _area_em_planta(pavimento)
    if maior <= 0 or area <= 0 or area >= FRACAO_ENCARTE * maior:
        return None
    i = estruturais.index(pavimento)
    abaixo = [p for p in estruturais[:i] if _area_em_planta(p) >= FRACAO_ENCARTE * maior]
    return abaixo[-1] if abaixo else None


def linhas_do_titulo(edificio, pavimento, escala: float) -> list[tuple[str, float]]:
    """[(texto, altura em mm de papel)] das três linhas do título, de cima para baixo."""
    instancias = edificio.instancias_de(pavimento.id) if hasattr(edificio, "instancias_de") else []
    cota = instancias[0].cota if instancias else pavimento.cota
    encartado = hasattr(edificio, "pavimentos") and destino_do_encarte(edificio, pavimento) is not None
    textos = (nome_curto(pavimento) if encartado else _primeira_linha(edificio, pavimento), f"NÍVEL: {texto_do_nivel(cota)}", f"ESCALA 1/{round(escala)}")
    return list(zip(textos, ALTURAS_TITULO_MM))


def tem_titulo_proprio(pavimento) -> bool:
    """A planta já tem um título de fôrma lançado pelo usuário (comando Título ou o título automático G.16): o título da
    folha não se repete."""
    return any(getattr(d, "tipo", "") == "Título" for d in getattr(pavimento, "desenhos", ()) or ())


def titulo_embaixo(pavimento) -> bool:
    """O título vai embaixo da planta (a de locação da Fundação, como na entrega)."""
    from estructo.modelo.emissao import TIPO_FUNDACAO
    return getattr(pavimento, "tipo", "") == TIPO_FUNDACAO


def tracos_do_titulo(edificio, pavimento, tracos, escala: float) -> list:
    """Os traços do título (m do modelo) no canto superior esquerdo do desenho `tracos` (a planta como a tela a
    desenha), na escala 1:`escala`: a primeira linha alinhada com a borda esquerda do desenho e a última a
    `AFASTAMENTO_TITULO_MM` acima do alto dele (na planta de locação, embaixo: a primeira a essa distância abaixo). Sem desenho ou com título próprio, nada."""
    from estructo.desenho import planta_dxf as pd
    if tem_titulo_proprio(pavimento):
        return []
    xs = [x for t in tracos for anel in t.pontos for (x, _y) in anel]
    ys = [y for t in tracos for anel in t.pontos for (_x, y) in anel]
    if not xs:
        return []
    k = escala / 1000.0                                  # m do modelo por mm de papel
    linhas = linhas_do_titulo(edificio, pavimento, escala)
    if titulo_embaixo(pavimento):
        # a planta de locação da entrega (002) tem o título embaixo, à esquerda: a planta com os eixos ocupa a
        # altura toda da folha em 1:50
        bases = [min(ys) - (AFASTAMENTO_TITULO_MM + linhas[0][1]) * k]
        for entre in ENTRELINHAS_TITULO_MM:
            bases.append(bases[-1] - entre * k)
    else:
        bases = [max(ys) + AFASTAMENTO_TITULO_MM * k]     # linha de base da última linha
        for entre in reversed(ENTRELINHAS_TITULO_MM):
            bases.insert(0, bases[0] + entre * k)
    saida = [pd.Traco("Título", "texto", "texto", (((min(xs), y),),), texto=texto, altura=altura * k,
                      espessura_mm=esp)
             for (texto, altura), y, esp in zip(linhas, bases, ESPESSURAS_TITULO_MM)]
    if destino_do_encarte(edificio, pavimento) is not None:
        # o quadro tracejado em volta do desenho e do título (folha 012)
        m = MARGEM_QUADRO_MM * k
        topo = bases[0] + linhas[0][1] * k
        x0, y0, x1, y1 = min(xs) - m, min(ys) - m, max(xs) + m, max(max(ys), topo) + m
        cantos = [(x0, y0), (x1, y0), (x1, y1), (x0, y1), (x0, y0)]
        tracos_q = tuple(t for a, b in zip(cantos, cantos[1:]) for t in tracejado(a, b, TRACO_QUADRO_MM[0] * k,
                                                                                TRACO_QUADRO_MM[1] * k))
        saida.append(pd.Traco("Título", "quadro", "linha", tracos_q))
    return saida


# --- detalhes típicos sugeridos ----------------------------------------------------------------------------------------
# nomes dos detalhes na biblioteca padrão do escritório (DT.1; os mesmos blocos das folhas de fôrmas da entrega)
TIPICO_COBRIMENTOS = "DET-COBRIMENTOS"
TIPICO_BROCAS = "DET-ARRANQUE-BROCA"
TIPICO_SAPATA = "FUN-SAPATA1"             # «DETALHE TÍPICO SAPATA ISOLADA» da planta de locação (002)
TIPICO_SEMI_INVERTIDA = "LAJ-VIGA-SEMI-INVERTIDA"
TIPICO_VIGOTA_JUSTAPOSTA = "LAJ-VIGOTA-JUSTAPOSTA"
TIPICO_CAIXA_DAGUA = "FOR-CXDG-PERSPECTIVA"
PREFIXO_CORTE_LAJE = "LAJ-CORTE-H"
CARGA_CAIXA_DAGUA = 5.0         # kN/m²: carga de laje a partir da qual ela é base de caixa d'água (hipótese D-1320)


def _nascem_em_brocas(edificio, pavimento) -> bool:
    """Pilar circular vinculado no solo, sem sapata nem bloco (sem altura de fundação), nascendo no pavimento de
    fundação logo abaixo deste: a espera dele é a da broca (detalhe «esperas em brocas»)."""
    from estructo.modelo.emissao import TIPO_FUNDACAO
    ordem = sorted(edificio.pavimentos, key=lambda p: p.cota)
    i = ordem.index(pavimento)
    if i == 0 or ordem[i - 1].tipo != TIPO_FUNDACAO:
        return False
    fundacao = ordem[i - 1].id
    return any(getattr(p, "forma", "") == "Circular" and p.nasce_pavimento_id == fundacao
               and not getattr(p, "altura_fundacao", None) for p in getattr(edificio, "pilares", ()) or ())


def _primeiro_acima_da_fundacao(edificio, pavimento) -> bool:
    from estructo.modelo.emissao import TIPO_FUNDACAO
    estruturais = [p for p in sorted(edificio.pavimentos, key=lambda p: p.cota) if p.tipo != TIPO_FUNDACAO]
    return bool(estruturais) and estruturais[0] is pavimento


def _desniveis(pavimento) -> set[float]:
    return {round(float(v.dfs or 0.0), 3) for v in pavimento.vigas} \
        | {round(float(laje.rebaixo or 0.0), 3) for laje in pavimento.lajes}


def _carga_maxima(laje) -> float:
    valores = [float(getattr(c, "valor", 0.0) or 0.0) for c in getattr(laje, "cargas", ()) or ()]
    return max(valores, default=0.0)


def _base_da_caixa_dagua(edificio, pavimento) -> bool:
    pesados = [p for p in edificio.pavimentos
               if any(_carga_maxima(laje) >= CARGA_CAIXA_DAGUA for laje in p.lajes)]
    return bool(pesados) and min(pesados, key=lambda p: p.cota).id == pavimento.id


def tipicos_sugeridos(edificio, pavimento, nomes_na_biblioteca=None) -> list[str]:
    """Os detalhes típicos da folha de fôrmas do pavimento, pelo que ele tem (hipótese D-1320, tirada das quatro folhas
    de fôrmas da entrega da OBRA-3):
    - sapata isolada: na planta de locação da Fundação com sapatas;
    - esperas em brocas: no pavimento logo acima da fundação com pilar circular sem sapata nem bloco;
    - cobrimentos (lajes, vigas e pilares): no primeiro pavimento acima da fundação;
    - corte das lajes treliçadas, um por espessura treliçada do edifício (LAJ-CORTE-H16, -H20...), no pavimento com
      treliçada;
    - viga semi-invertida: laje treliçada com desnível entre vigas e lajes no pavimento;
    - vigota justaposta (parede sobre laje): laje treliçada com carga linear (alvenaria), fora da Cobertura e do Ático;
    - base de caixa d'água: o pavimento mais baixo com laje de carga `CARGA_CAIXA_DAGUA` ou mais (na OBRA-3, a
      Cobertura, onde as caixas ficam; o Ático, a tampa, não leva).
    Com `nomes_na_biblioteca`, só os que a biblioteca tem, na ordem acima."""
    lista: list[str] = []
    from estructo.modelo.emissao import TIPO_FUNDACAO
    if getattr(pavimento, "tipo", "") == TIPO_FUNDACAO and getattr(pavimento, "sapatas", None):
        lista.append(TIPICO_SAPATA)
    if _nascem_em_brocas(edificio, pavimento):          # na entrega (009), as esperas no topo e os cobrimentos abaixo
        lista.append(TIPICO_BROCAS)
    if _primeiro_acima_da_fundacao(edificio, pavimento):
        lista.append(TIPICO_COBRIMENTOS)
    trelicadas = [laje for laje in pavimento.lajes if laje.tipo == "Treliçada"]
    # na entrega (012 e 021), a folha com treliçada traz o corte de TODAS as espessuras treliçadas do edifício
    # (a Superior, só com h=16, também leva o h=20 da Cobertura)
    todas = [laje for p in edificio.pavimentos for laje in p.lajes if laje.tipo == "Treliçada"] if trelicadas else []
    for h in sorted({round(float(laje.espessura) * 100) for laje in todas if laje.espessura}):
        lista.append(f"{PREFIXO_CORTE_LAJE}{h}")
    if trelicadas and len(_desniveis(pavimento)) > 1:
        lista.append(TIPICO_SEMI_INVERTIDA)
    if getattr(pavimento, "tipo", "") not in ("Cobertura", "Ático") and any(
            getattr(laje, "cargas_lineares", None) for laje in trelicadas):
        # na cobertura a carga linear é platibanda/telhado, não parede de ambiente (021 não leva; 012 leva)
        lista.append(TIPICO_VIGOTA_JUSTAPOSTA)
    if _base_da_caixa_dagua(edificio, pavimento):
        lista.append(TIPICO_CAIXA_DAGUA)
    if nomes_na_biblioteca is not None:
        nomes = set(nomes_na_biblioteca)
        lista = [n for n in lista if n in nomes]
    return lista


# ---------------------------------------------------------------------------------------------------------------------
# Arquitetura ao fundo (EO.3, D-1322): a referência externa do pavimento sai na planta de fôrmas em cinza claro (o
# «Vizinho», nível 9 do estado fôrmas, como a máscara de arquitetura cinza do escritório), recortada à caixa da
# estrutura com uma folga (o terreno e o entorno do DXF não aumentam a planta nem mudam a escala) e com o nome e a área
# dos ambientes lidos do DXF.
FOLGA_ARQUITETURA_M = 0.3
OBJETOS_DA_ESTRUTURA = {"Pilar", "Viga", "Laje", "Muro", "Parede", "Bloco", "Cortina", "Abertura", "Sapata", "Escada",
                        "Rampa", "Estaca"}
ALTURA_AMBIENTE_MM = (2.0, 3.0)          # altura no papel: a do DXF, limitada a este intervalo


def _caixa(tracos) -> tuple[float, float, float, float] | None:
    xs = [x for t in tracos for anel in t.pontos for x, _y in anel]
    ys = [y for t in tracos for anel in t.pontos for _x, y in anel]
    return (min(xs), min(ys), max(xs), max(ys)) if xs else None


def _recortar_segmento(p, q, caixa):
    """Liang–Barsky: o pedaço do segmento pq dentro da caixa (x0, y0, x1, y1), ou None."""
    x0, y0, x1, y1 = caixa
    dx, dy = q[0] - p[0], q[1] - p[1]
    t0, t1 = 0.0, 1.0
    for pk, qk in ((-dx, p[0] - x0), (dx, x1 - p[0]), (-dy, p[1] - y0), (dy, y1 - p[1])):
        if pk == 0:
            if qk < 0:
                return None
            continue
        r = qk / pk
        if pk < 0:
            t0 = max(t0, r)
        else:
            t1 = min(t1, r)
        if t0 > t1:
            return None
    return (p[0] + t0 * dx, p[1] + t0 * dy), (p[0] + t1 * dx, p[1] + t1 * dy)


def recortar_polilinha(pontos, fechada: bool, caixa) -> list[tuple]:
    """Os pedaços contínuos da polilinha dentro da caixa (cada um, uma polilinha aberta)."""
    pts = list(pontos) + ([pontos[0]] if fechada and len(pontos) > 2 else [])
    pedacos: list[list] = []
    atual: list = []
    for p, q in zip(pts, pts[1:]):
        r = _recortar_segmento(p, q, caixa)
        if r is None:
            if len(atual) > 1:
                pedacos.append(atual)
            atual = []
            continue
        a, b = r
        if atual and math.dist(atual[-1], a) < 1e-9:
            atual.append(b)
        else:
            if len(atual) > 1:
                pedacos.append(atual)
            atual = [a, b]
        if math.dist(b, q) > 1e-9:            # saiu da caixa: o pedaço fecha aqui
            pedacos.append(atual)
            atual = []
    if len(atual) > 1:
        pedacos.append(atual)
    if fechada and len(pedacos) == 1 and len(pedacos[0]) == len(pts) and math.dist(pedacos[0][0], pts[0]) < 1e-9:
        return [tuple(pontos)]                # inteira dentro: continua fechada (o chamador sabe)
    return [tuple(p) for p in pedacos]


TRACO_MIUDO_M = 0.05      # textura explodida do DXF (calçada, grama, pontilhado de piso): a máscara não leva


def _miudo(anel) -> bool:
    """Polilinha inteira menor que `TRACO_MIUDO_M` (a maior distância entre os pontos)."""
    xs, ys = [p[0] for p in anel], [p[1] for p in anel]
    return bool(xs) and max(max(xs) - min(xs), max(ys) - min(ys)) < TRACO_MIUDO_M


def _dentro(p, caixa) -> bool:
    return caixa[0] <= p[0] <= caixa[2] and caixa[1] <= p[1] <= caixa[3]


def arquitetura_ao_fundo(pavimento, tracos, escala: float, ambientes: bool = True) -> list:
    """Os traços com a referência externa do pavimento em cinza e recortada, mais os textos dos ambientes. Os outros
    traços passam iguais. Sem referência, a lista volta como veio."""
    from dataclasses import replace

    from estructo.desenho import planta_dxf as pd
    from estructo.desenho import referencia_externa as rx
    refs = {d.id: d for d in rx.referencias_do_pavimento(pavimento)}
    if not refs:
        return list(tracos)
    # a caixa da estrutura: só os elementos (as cotas e os textos ficam fora, como a máscara do escritório)
    proprios = [t for t in tracos if t.elemento_id not in refs and t.objeto in OBJETOS_DA_ESTRUTURA]
    caixa = _caixa(proprios) or _caixa([t for t in tracos if t.elemento_id not in refs])
    if caixa is None:
        return list(tracos)
    folga = (caixa[0] - FOLGA_ARQUITETURA_M, caixa[1] - FOLGA_ARQUITETURA_M,
             caixa[2] + FOLGA_ARQUITETURA_M, caixa[3] + FOLGA_ARQUITETURA_M)
    saida = []
    for t in tracos:
        if t.elemento_id not in refs:
            saida.append(t)
            continue
        if t.tipo == "linha":
            abertos, fechados = [], []
            for anel in t.pontos:
                if _miudo(anel):
                    continue
                for pedaco in recortar_polilinha(anel, t.fechada, folga):
                    (fechados if t.fechada and pedaco == tuple(anel) else abertos).append(pedaco)
            for grupo, fecha in ((abertos, False), (fechados, True)):
                if grupo:
                    saida.append(replace(t, objeto="Vizinho", parte="linha", pontos=tuple(grupo), fechada=fecha))
        elif t.tipo == "texto" and t.pontos and t.pontos[0] and _dentro(t.pontos[0][0], folga):
            saida.append(replace(t, objeto="Vizinho", parte="linha"))
    if ambientes:
        saida.extend(_textos_dos_ambientes(refs.values(), caixa, escala, pd))
    return saida


def _textos_dos_ambientes(referencias, caixa, escala: float, pd) -> list:
    from estructo.desenho import fonte_romans as fr
    from estructo.desenho import referencia_externa as rx
    k = escala / 1000.0                       # m do modelo por mm de papel
    saida = []
    for d in referencias:
        cfg = rx.config(d)
        if not cfg.get("visivel", True):
            continue
        ix, iy = d.pontos[0] if d.pontos else (0.0, 0.0)
        esc = float(cfg.get("escala", 1.0))
        for texto, x, y, altura in cfg.get("ambientes", []):
            px, py = ix + esc * x, iy + esc * y
            if not _dentro((px, py), caixa):
                continue
            mm = min(max(altura * esc / k, ALTURA_AMBIENTE_MM[0]), ALTURA_AMBIENTE_MM[1]) if k > 0 else 2.5
            h = mm * k
            largura = fr.largura_do_texto(texto, h)
            saida.append(pd.Traco("Vizinho", "linha", "texto", (((px - largura / 2, py - h / 2),),), texto=texto,
                                  altura=h, elemento_id=d.id))
    return saida


FOLGA_ENCARTE_M = 0.5


def so_o_encarte(edificio, pavimento, tracos) -> list:
    """A planta do pavimento encartado só com o que é dele: os traços inteiros dentro da caixa das vigas e lajes (com
    `FOLGA_ENCARTE_M`); os pilares que só passam, o vizinho e as notas longe dele ficam de fora (folha 012). Pavimento
    com folha própria: a lista volta como veio."""
    if destino_do_encarte(edificio, pavimento) is None:
        return list(tracos)
    caixa = _caixa([t for t in tracos if t.objeto in ("Viga", "Laje")])
    if caixa is None:
        return list(tracos)
    f = FOLGA_ENCARTE_M
    x0, y0, x1, y1 = caixa[0] - f, caixa[1] - f, caixa[2] + f, caixa[3] + f
    return [t for t in tracos
            if all(x0 <= x <= x1 and y0 <= y <= y1 for anel in t.pontos for x, y in anel)]
