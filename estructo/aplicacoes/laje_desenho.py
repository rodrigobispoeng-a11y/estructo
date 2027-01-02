"""Fatia 1 de lajes (21/11/2026): plantas de armação positiva e negativa das lajes maciças do pavimento. Sem Qt.

Arranjo do exemplo do TQS (`REF-TQS/DXF EXEMPLOS/L_3_14_Armacao_positiva_de_lajes.DXF` e `L_3_15`, fora do repositório;
resumo em `docs/desenho/LAJES-REFERENCIA.md` 2 e 3), com as regras já firmadas no projeto:

- uma planta por face (positiva e negativa), com a forma do pavimento ao fundo (vigas, pilares com os títulos deles
  «V1 20/60» / «P1» e «20/20» em linha própria, que o critério `lajes_titulos_forma` desliga, e o nome da laje com a espessura «L1 h=10»); vigas em linha fina de 0,15 mm e pilares em 0,2 mm (pedido de 21/11/2026);
- uma barra representativa POR FAIXA (D-140), na posição real em planta, com as dobras rebatidas na planta;
- a faixa de distribuição atravessando a barra, de face a face das vigas, com a SETA ABERTA nas pontas (escolha do
  Eng. Rodrigo, 21/11/2026) e a largura entre parênteses «(680)»;
- a chamada paralela ao trecho reto e centrada nele, do lado oposto às dobras, numa linha «35 N1 ø 8 C/19 C=324»
  quando cabe no trecho reto e em duas («15 N1 ø 5» / «C/19 C=72») quando o ferro é curto (ponto decimal), com o comprimento do trecho reto do outro lado e o de cada dobra junto da ponta
  (L_3_14/L_3_15; pedido do Eng. Rodrigo, 21/11/2026: o texto alinhado com o ferro);
- os estribos numa planta própria, «Armadura de cisalhamento», separada das de flexão (pedido do Eng. Rodrigo, 23/12/2026,
  D-2615), só no pavimento que os tem;
- título «<pavimento> - Armadura positiva» em cima e «(ESCALA 1:50)» em linha própria logo abaixo;
- sem tabela, resumo ou notas no detalhe: só na prancha (regra de 16/11/2026);
- cantos vivos nas dobras das barras de bitola menor que 12.5 mm; arco do pino só a partir de 12.5 (21/11/2026);
- textos dos ferros em Romans no nível «Textos de armação»; ferros no nível «Armaduras» (camada FERRO, cor 160).

Coordenadas do documento: as do modelo (m), em 1:E.
"""
from __future__ import annotations

import re

from estructo.desenho.titulos import TITULO_DETALHE_MM
import copy
import logging
import math
from contextlib import contextmanager
from dataclasses import replace

from estructo.desenho import documento as dd
from estructo.desenho.cotas import largura_do_texto_mm
from estructo.desenho.detalhes_tipicos import Primitiva
from estructo.desenho.ferro_desenho import FONTE_FERRO, FORMATO_LAJE, Ferro
from estructo.lajes import armacao as am
from estructo.lajes import cantos as ct
from estructo.lajes import dimensionamento as dm
from estructo.lajes import nervurada as nv
from estructo.lajes.colapso import PAPEL as PAPEL_COLAPSO
from estructo.modelo.elementos import DesenhoPlanta
from estructo.geometria.basicas import trechos_cruzam as _cruzam
from estructo.tqs import so_tqs

_LOG = logging.getLogger(__name__)


def _recusada(onde: str, erro: BaseException) -> None:
    """D2 (revisão de 10/12/2026): a opção que o desenho não aceita continua pulada; o erro de geometria fica em DEBUG e
    qualquer outro (provável erro de programação) vai ao registro com o rastro (`falhas_esperadas`)."""
    from estructo import falhas_esperadas as fe
    fe.registrar(_LOG, f"textos da laje: {onde}", erro)


N_FORMA, N_PILAR, N_FERRO, N_NOME, N_TITULO, N_ESCALA, N_ROTULO = 253, 254, 220, 221, 222, 223, 224
N_NUMERO = 225                        # hexágono com o número do desenho dos estribos, preto (pedido de 28/11/2026)
N_ENCHIMENTO = 248                    # blocos da treliçada (o mesmo nível da planta de montagem)
NIVEIS = ((N_FORMA, "Vigas (forma de fundo)"), (N_PILAR, "Pilares"), (N_FERRO, "Armaduras"), (N_NOME, "Nome das lajes"),
          (N_TITULO, "Título"), (N_ESCALA, "Escala do título"), (N_ROTULO, "Títulos de vigas e pilares"),
          (N_NUMERO, "Número do desenho"))
E = 50
TITULO_MM, ESCALA_MM, NOME_MM, DIM_MM = TITULO_DETALHE_MM, 2.0, 3.0, 2.0
DIMENSAO_MM = DIM_MM              # dimensão de viga e pilar, igual à da laje (2 mm; pedido de 22/11/2026)
AFASTA_TITULO_VIGA_MM = 1.0      # do título da viga até a linha da face
ROTULO_MM = NOME_MM                # título de vigas e pilares, igual ao da laje (3 mm; pedido de 22/11/2026)
ESPACO_TITULO_MM = 6.0           # livre entre o topo do desenho e a base da escala do título (22/11/2026)
COMPLEMENTAR = "complementar"      # D-3102: a planta com as barras de baixo das faixas maciças da nervurada protendida
CISALHAMENTO = "cisalhamento"      # D-2615: a «face» da planta só com os estribos (não é inferior nem superior)
ROTULOS = {dm.INFERIOR: "Armadura positiva", COMPLEMENTAR: "Armadura positiva complementar", dm.SUPERIOR: "Armadura negativa",
           CISALHAMENTO: "Armadura de cisalhamento"}
AMPLIADA = "ampliada"            # D-3101: na aplicação da planta à parte, os nomes das lajes dela


def titulo_da_planta(pavimento, nome: str) -> str:
    """O título escrito na planta de lajes: «PAV. SUPERIOR - Armadura Positiva» para o documento «02-SUPERIOR -
    Armadura positiva» (pedido do Rodrigo, 09/12/2026, folha 019 da OBRA-3 R02: o «02-» é só a ordem das pastas no
    TQS), com «PAV.» em todos os pavimentos (cobertura e ático também). O nome do
    documento não muda (as folhas e a lista o usam)."""
    from estructo.desenho.formas_entrega import nome_curto
    if getattr(pavimento, "titulo_planta_livre", False):       # a calculadora de lajes: «L1 - Armadura positiva»
        return nome
    curto = nome_curto(pavimento)
    pav = f"PAV. {curto}"                  # «PAV.» em todos, cobertura e ático também (Rodrigo, 09/12/2026)
    resto = nome[len(pavimento.nome):] if nome.startswith(pavimento.nome) else f" - {nome}"
    for r in sorted(ROTULOS.values(), key=len, reverse=True):
        resto = resto.replace(r, r.title().replace(" De ", " de "))
    return f"{pav}{resto}"
TIPO = "laje"
BITOLA_COM_ARCO = 12.5           # mm: abaixo dela os cantos das dobras ficam vivos na planta (Eng. Rodrigo, 21/11/2026)


def _texto(nivel, texto, ponto, altura_mm, angulo=0.0, fonte=FONTE_FERRO):
    """Texto em Romans (todos os textos dos detalhes, regra de 16/11/2026)."""
    return dd.ObjetoDesenho(nivel=nivel, anotacao=DesenhoPlanta(tipo="Texto", pontos=[tuple(ponto)], texto=texto,
                                                                altura_texto=altura_mm, angulo=angulo, fonte=fonte))


def _de_viga_ou_pilar(pr):
    """Marca a linha de viga ou de pilar da planta: os textos de armadura podem passar sobre ela (Eng. Rodrigo,
    08/12/2026); os furos, as aberturas e a borda livre continuam contando."""
    pr.viga_ou_pilar = True
    return pr


def _sem_as_de_fora(edificio, pavimento_id: str, fora):
    """O edifício como lido sem as vigas e os pilares de `fora`: a face em que uma delas encostaria sai inteira."""
    if not fora:
        return edificio
    vista = copy.copy(edificio)
    vista.pilares = [x for x in edificio.pilares if x.id not in fora]
    vista.pavimentos = list(edificio.pavimentos)
    k = next(k for k, p in enumerate(edificio.pavimentos) if p.id == pavimento_id)
    vista.pavimentos[k] = copy.copy(edificio.pavimentos[k])
    vista.pavimentos[k].vigas = [x for x in edificio.pavimentos[k].vigas if x.id not in fora]
    return vista


def _forma(objetos, edificio, pavimento_id, mm, titulos: bool = True, rotulos_viga: list | None = None, fora=frozenset()) -> None:
    """Vigas e pilares do pavimento (contornos da planta de fôrmas, sem os vizinhos), com os títulos deles na posição
    da planta de fôrmas («V1 20/60», «P1 20/20»; critério `lajes_titulos_forma`, pedido de 21/11/2026). `fora` (ids): vigas, pilares e
    lajes que não aparecem, as peças que ainda não subiram na etapa da planta de montagem (D-4544)."""
    from shapely.geometry import Point, Polygon

    from estructo import planta as pl
    from estructo.desenho.fonte_romans import largura_do_texto
    # aberturas (shafts e furos em laje) e furos das lajes: contorno com as duas diagonais, a convenção de vazio da
    # planta de fôrmas (S.5, 22/11/2026: o shaft que corta vigotas da treliçada não aparecia)
    pav = next((p for p in edificio.pavimentos if p.id == pavimento_id), None)
    vazios = [list(a.contorno) for a in getattr(pav, "aberturas", ()) if len(a.contorno) >= 3]
    vazios += [list(f) for laje in getattr(pav, "lajes", ()) for f in laje.furos if len(f) >= 3]
    lajes_fora = [Polygon(x.contorno).buffer(0) for x in getattr(pav, "lajes", ()) if x.id in fora]
    for v in vazios:
        if any(x.contains(Point(Polygon(v).centroid)) for x in lajes_fora):
            continue
        objetos.append(dd.ObjetoDesenho(nivel=N_FORMA, primitiva=Primitiva("Polilinha", [tuple(p) for p in v],
                                                                           fechada=True)))
        if len(v) == 4:
            for a, b in ((v[0], v[2]), (v[1], v[3])):
                objetos.append(dd.ObjetoDesenho(nivel=N_FORMA, primitiva=Primitiva("Linha", [tuple(a), tuple(b)])))
    # EO.4 (Eng. Rodrigo, 07/12/2026, folhas 027/028 da entrega real: «falta os X nos vazios»): o painel fechado por
    # vigas e sem laje leva o X de canto a canto, como na tela da planta (`planta.vazios`) e no TQS
    # (de face a face: as diagonais do vão livre, o painel menos as vigas e os pilares, como a 027)
    if pav is not None:
        from shapely.ops import unary_union
        figs = pl.figuras_da_planta(edificio, pavimento_id, vizinhos="Nenhum")
        ausentes = [Polygon(c).buffer(0) for f in figs if f.elemento_id in fora and f.tipo in ("Viga", "Pilar") for c in f.contornos if len(c) >= 3]
        cheios = unary_union([Polygon(c).buffer(0) for f in figs if f.tipo in ("Viga", "Pilar", "Bordo")
                              for c in f.contornos if len(c) >= 3])
        for contorno in pl.vazios_com_x(figs, pav.pisos_sobre_solo):
            if any(x.intersects(Polygon(contorno).buffer(0)) for x in ausentes):
                continue                             # o vão ainda não está fechado
            livre = Polygon(contorno).buffer(0).difference(cheios)
            partes = [g for g in getattr(livre, "geoms", [livre]) if g.geom_type == "Polygon" and g.area > 0]
            if not partes:
                continue
            g = max(partes, key=lambda g: g.area).simplify(1e-4)
            cantos = [tuple(map(float, q)) for q in list(g.exterior.coords)[:-1]]
            for a, b in pl.x_recortado(cantos):          # D-2391: o X não passa por cima dos elementos
                objetos.append(dd.ObjetoDesenho(nivel=N_FORMA, primitiva=Primitiva("Linha", [a, b])))
    # L.10n5 (D-504): a borda livre da laje (lado sem viga nenhuma) é linha de forma, como no TQS
    from estructo.lajes.painel import _sobre
    livres = []
    for laje in getattr(pav, "lajes", ()):
        if laje.id in fora:
            continue
        c = [tuple(map(float, q)) for q in laje.contorno]
        for a, b in zip(c, c[1:] + c[:1]):
            if sum(_sobre(a, b, p, q) for v in pav.vigas for p, q in zip(v.pontos, v.pontos[1:])) <= 1e-3:
                objetos.append(dd.ObjetoDesenho(nivel=N_FORMA, primitiva=Primitiva("Linha", [a, b])))
                livres.append((a, b))

    def na_borda_livre(pts, lado):
        """O lado («esq», «dir», «topo», «base») da caixa do pilar está sobre uma borda livre (até 12 cm dela)?"""
        x0_, x1_ = min(p[0] for p in pts), max(p[0] for p in pts)
        y0_, y1_ = min(p[1] for p in pts), max(p[1] for p in pts)
        for a, b in livres:
            if lado in ("esq", "dir") and abs(a[0] - b[0]) < 1e-6:
                xx = x0_ if lado == "esq" else x1_
                if abs(a[0] - xx) <= 0.12 and min(a[1], b[1]) <= y1_ and max(a[1], b[1]) >= y0_:
                    return True
            if lado in ("topo", "base") and abs(a[1] - b[1]) < 1e-6:
                yy = y1_ if lado == "topo" else y0_
                if abs(a[1] - yy) <= 0.12 and min(a[0], b[0]) <= x1_ and max(a[0], b[0]) >= x0_:
                    return True
        return False
    rot_pilares: list = []                      # caixas dos títulos de pilares já postos
    for fig in pl.figuras_da_planta(_sem_as_de_fora(edificio, pavimento_id, fora), pavimento_id, vizinhos="Nenhum"):
        if fig.tipo == "Viga":
            for a, b in (fig.arestas or ()):
                objetos.append(dd.ObjetoDesenho(nivel=N_FORMA, primitiva=_de_viga_ou_pilar(
                    Primitiva("Linha", [tuple(a), tuple(b)]))))
        elif fig.tipo == "Pilar":
            for c in fig.contornos:
                objetos.append(dd.ObjetoDesenho(nivel=N_PILAR, primitiva=_de_viga_ou_pilar(Primitiva(
                    "Polilinha", [tuple(p) for p in c], fechada=True))))
                if getattr(fig, "tracos_nos_cantos", False):
                    # pilar que nasce: o traço em cada canto, como na planta de fôrmas (`planta.tracos_dos_cantos`;
                    # pedido do Rodrigo, 09/12/2026, P104 e P105 da 019 da OBRA-3 R02)
                    for a, b in pl.tracos_dos_cantos(list(c)):
                        objetos.append(dd.ObjetoDesenho(nivel=N_PILAR, primitiva=_de_viga_ou_pilar(Primitiva(
                            "Linha", [tuple(a), tuple(b)]))))
        else:
            continue
        rotulo = fig.titulo
        if not titulos or not rotulo:
            continue
        # só o título de vigas e pilares nas plantas de lajes, sem a dimensão (pedido do Rodrigo, 09/12/2026, folha 019
        # da OBRA-3 R02; antes «V1 20/60» e «P1» com «20/20» abaixo, de 22/11/2026)
        dimensao = None
        if fig.tipo == "Pilar" and fig.contornos:
            # pilar: o nome e, em linha própria logo abaixo, a dimensão (22/11/2026), a partir do vértice inferior
            # direito do contorno, para fora do pilar (texto começando à direita do vértice, descendo)
            pts = [p for c in fig.contornos for p in c]
            vx = max(p[0] for p in pts)
            vy = min(p[1] for p in pts)
            base = vy - (0.5 + ROTULO_MM) * mm                       # 0,5 mm abaixo do vértice
            x_txt = vx + 0.5 * mm
            # L.10n5 (laje lisa sem viga de contorno): pilar na borda livre de cima ou da esquerda leva o título para
            # fora da laje, onde não há ferro (o título caía sobre as chamadas dos negativos da faixa maciça)
            desce = 0.6 * ROTULO_MM + DIMENSAO_MM
            if livres and not na_borda_livre(pts, "base"):
                larg = max(largura_do_texto(fig.titulo or "", ROTULO_MM), largura_do_texto(dimensao or "", DIMENSAO_MM))
                esq, dir_ = na_borda_livre(pts, "esq"), na_borda_livre(pts, "dir")
                if na_borda_livre(pts, "topo") and not dir_:
                    base = max(p[1] for p in pts) + (0.5 + desce) * mm
                    if esq:
                        x_txt = min(p[0] for p in pts) - (0.5 + larg) * mm
                elif esq or dir_:
                    # borda livre do lado: o título ao lado do pilar, centrado na altura dele (o U do negativo vizinho
                    # e o comprimento da perna ficam acima ou abaixo do pilar)
                    cy_ = (min(p[1] for p in pts) + max(p[1] for p in pts)) / 2
                    base = cy_ + (desce - ROTULO_MM) / 2 * mm
                    if esq:
                        x_txt = min(p[0] for p in pts) - (0.5 + larg) * mm
            if fig.titulo:
                # OBRA-3 R02, folha 019 (P104 sobre o P2, 09/12/2026): o título que cairia sobre o de outro pilar vai
                # para o outro canto do pilar (embaixo à esquerda, em cima à direita, em cima à esquerda)
                larg = largura_do_texto(fig.titulo, ROTULO_MM) * mm
                x0p, x1p = min(p[0] for p in pts), max(p[0] for p in pts)
                y1p = max(p[1] for p in pts)
                opcoes = [(x_txt, base), (x0p - 0.5 * mm - larg, base), (x1p + 0.5 * mm, y1p + 0.5 * mm),
                          (x0p - 0.5 * mm - larg, y1p + 0.5 * mm)]

                def _caixa_rot(q):
                    return (q[0], q[1], q[0] + larg, q[1] + ROTULO_MM * mm)

                def _livre(q, f=1.0 * mm):            # 1 mm de folga: a fonte da plotagem é mais larga que a Romans
                    c = _caixa_rot(q)
                    return not any(c[0] < r[2] + f and r[0] - f < c[2] and c[1] < r[3] + f and r[1] - f < c[3]
                                   for r in rot_pilares)
                x_txt, base = next((q for q in opcoes if _livre(q)), opcoes[0])
                rot_pilares.append(_caixa_rot((x_txt, base)))
                objetos.append(_texto(N_ROTULO, fig.titulo, (x_txt, base), ROTULO_MM))
            if dimensao:                             # dimensão menor que o nome (22/11/2026)
                objetos.append(_texto(N_ROTULO, dimensao, (x_txt, base - desce * mm), DIMENSAO_MM))
            continue
        ang = math.radians(fig.angulo_rotulo)
        x, y = fig.posicao_rotulo
        # viga: o título afastado da linha da face, para o lado em que já está (pedido de 22/11/2026)
        nrm = (-math.sin(ang), math.cos(ang))
        e0 = fig.eixo[0] if fig.eixo else (x, y)
        lado = 1.0 if (x - e0[0]) * nrm[0] + (y - e0[1]) * nrm[1] >= 0 else -1.0
        x, y = x + lado * nrm[0] * AFASTA_TITULO_VIGA_MM * mm, y + lado * nrm[1] * AFASTA_TITULO_VIGA_MM * mm
        # a anotação «Texto» guarda a inserção à esquerda: centro e fim recuam a largura real da Romans
        # o nome com ROTULO_MM e a dimensão menor (DIMENSAO_MM) na mesma linha, depois de um espaço (22/11/2026)
        partes = [(fig.titulo or rotulo, ROTULO_MM)] + ([(dimensao, DIMENSAO_MM)] if fig.titulo and dimensao
                                                         else [])
        esp = largura_do_texto(" ", ROTULO_MM)
        total = sum(largura_do_texto(t, h) for t, h in partes) + esp * (len(partes) - 1)
        avanco = -{"inicio": 0.0, "fim": 1.0}.get(fig.ancora_rotulo, 0.5) * total
        grupo = {"ang": ang, "origem": (x + avanco * mm * math.cos(ang), y + avanco * mm * math.sin(ang)),
                 "total": total, "partes": [], "eixo": [tuple(p) for p in (fig.eixo or ())]}
        rel = 0.0                                         # mm de papel a partir da origem do grupo
        for t, h in partes:
            grupo["partes"].append((t, h, rel))
            rel += largura_do_texto(t, h) + esp
        if rotulos_viga is None:
            _colocar_rotulo(objetos, grupo, 0.0, mm)
        else:
            rotulos_viga.append(grupo)


def _colocar_rotulo(objetos, grupo, desloc_mm: float, mm) -> None:
    """Título da viga (nome e dimensão) deslocado `desloc_mm` ao longo da face."""
    ang = grupo["ang"]
    c, s_ = math.cos(ang), math.sin(ang)
    x0, y0 = grupo["origem"]
    for t, h, rel in grupo["partes"]:
        d = (rel + desloc_mm) * mm
        objetos.append(_texto(N_ROTULO, t, (x0 + d * c, y0 + d * s_), h, ang))


def _clipa(p, q, u0, u1, v0, v1) -> bool:
    """O segmento p-q (coordenadas locais) toca o retângulo [u0,u1]×[v0,v1]? (Liang-Barsky)"""
    t0, t1 = 0.0, 1.0
    du, dv = q[0] - p[0], q[1] - p[1]
    for pp, qq in ((-du, p[0] - u0), (du, u1 - p[0]), (-dv, p[1] - v0), (dv, v1 - p[1])):
        if abs(pp) < 1e-12:
            if qq < 0:
                return False
            continue
        r = qq / pp
        if pp < 0:
            t0 = max(t0, r)
        else:
            t1 = min(t1, r)
        if t0 > t1:
            return False
    return True


def _caixa_texto(t, mm, centro_base: bool):
    """Os 4 cantos (m) da caixa do texto: `centro_base` = ponto no meio da base (textos de ferro), senão à esquerda."""
    from estructo.desenho.fonte_romans import largura_do_texto
    w = largura_do_texto(t.texto, t.altura_texto) * mm
    h = t.altura_texto * mm
    c, s_ = math.cos(t.angulo), math.sin(t.angulo)
    x, y = t.pontos[0]
    a0 = -w / 2 if centro_base else 0.0
    return [(x + u * c - v * s_, y + u * s_ + v * c) for u, v in ((a0, 0), (a0 + w, 0), (a0 + w, h), (a0, h))]


ESCALA_DETALHE_SHAFT = 25            # 1:25 (pedido do Eng. Rodrigo, 22/11/2026 13h29 Cuiabá)
AFASTA_DETALHE_MM = 15.0             # do pé da planta ao topo dos detalhes, e entre um detalhe e outro (mm de papel)


def detalhes_dos_shafts(objetos, pavimento, processadas, escala: int, y_topo: float, x0: float,
                        titulo: str = "REFORÇO DO SHAFT") -> None:
    """Detalhe ampliado do reforço de cada shaft da treliçada, abaixo da planta da negativa (pedido do Eng. Rodrigo,
    22/11/2026 13h29 Cuiabá): o shaft (contorno e diagonais), as nervuras transversais encostadas e as barras de cima
    em volta dele (reforço da capa e as de cima das nervuras), na escala 1:25, com as informações completas de cada
    ferro («2 N4 ø 12.5 C=180») e o título «REFORÇO DO SHAFT A1» com a escala. Só desenho: os ferros (para a relação)
    são os da planta, que mostra a barra e a posição. Na positiva (CT.9, `titulo` das tiras maciças) as barras são as das
    tiras do shaft, com as dobras e a medida do trecho reto."""
    from estructo.desenho import ferro_desenho as fd
    from estructo.desenho.fonte_romans import largura_do_texto
    mm = escala / 1000.0
    amp = escala / ESCALA_DETALHE_SHAFT
    alt = fd._altura("texto.corrente")
    ferros = [o.ferro for o in objetos if o.ferro is not None and o.ferro.chamada_so_marca]
    nomes = {tuple(map(tuple, a.contorno)): a.nome for a in getattr(pavimento, "aberturas", ())}
    x = x0
    for lp in processadas:
        for v in getattr(lp, "vazios_laje", ()) or ():
            vx0, vx1 = min(q[0] for q in v), max(q[0] for q in v)
            vy0, vy1 = min(q[1] for q in v), max(q[1] for q in v)
            perto = 0.30
            junto = [f for f in ferros if min(q[0] for q in f.pontos) < vx1 + perto and
                     max(q[0] for q in f.pontos) > vx0 - perto and min(q[1] for q in f.pontos) < vy1 + perto and
                     max(q[1] for q in f.pontos) > vy0 - perto]
            trechos = {}                                       # CT.9: ferro da tira → [dobra, reta, dobra] cm
            if titulo != "REFORÇO DO SHAFT":
                eixos = {tuple(map(tuple, t.posicao.faixas[0].eixo)): t.posicao.trechos
                         for t in getattr(lp, "tiras_do_shaft", ()) or () if _shaft_da_tira(t, lp) is v}
                junto = [f for f in ferros if tuple(map(tuple, f.pontos)) in eixos]
                trechos = {id(f): eixos[tuple(map(tuple, f.pontos))] for f in junto}
            if not junto:
                continue
            nervs = [rr for rr in getattr(lp, "nervuras_aberturas", ()) or ()
                     if min(q[0] for q in rr) < vx1 + perto and max(q[0] for q in rr) > vx0 - perto
                     and min(q[1] for q in rr) < vy1 + perto and max(q[1] for q in rr) > vy0 - perto]
            if trechos:                                        # as nervuras ficam na planta: aqui passariam sob os textos
                nervs = []
            pts = [q for f in junto for q in f.pontos] + [q for rr in nervs for q in rr] + list(v)
            bx0, bx1 = min(q[0] for q in pts), max(q[0] for q in pts)
            by1 = max(q[1] for q in pts)
            folga = (alt * 2.0 + 2.0) * mm                    # espaço das chamadas em volta, mm de papel
            ox = x + folga - bx0 * amp                         # origem: canto de cima à esquerda do detalhe em (x, y)
            titulo_h = (TITULO_MM * 0.75 + 2.2 * ESCALA_MM) * mm
            oy = y_topo - titulo_h - folga - by1 * amp

            def T(q):
                return (ox + q[0] * amp, oy + q[1] * amp)
            objetos.append(dd.ObjetoDesenho(nivel=N_FORMA, primitiva=Primitiva("Polilinha", [T(q) for q in v],
                                                                               fechada=True)))
            objetos.append(dd.ObjetoDesenho(nivel=N_FORMA, primitiva=Primitiva("Linha", [T((vx0, vy0)), T((vx1, vy1))])))
            objetos.append(dd.ObjetoDesenho(nivel=N_FORMA, primitiva=Primitiva("Linha", [T((vx0, vy1)), T((vx1, vy0))])))
            for rr in nervs:
                objetos.append(dd.ObjetoDesenho(nivel=N_FORMA, primitiva=Primitiva(
                    "Polilinha", [T(q) for q in rr], fechada=True)))
            cx, cy = (vx0 + vx1) / 2, (vy0 + vy1) / 2
            for f in junto:
                a, b = T(f.pontos[0]), T(f.pontos[-1])
                if id(f) not in trechos:
                    objetos.append(dd.ObjetoDesenho(nivel=N_FERRO, primitiva=Primitiva("Linha", [a, b])))
                texto = fd.texto_chamada(replace(f, chamada_so_marca=False), formato=fd.FORMATO_LAJE)
                w = largura_do_texto(texto, alt) * mm
                meio = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
                fora_y = (f.pontos[0][1] + f.pontos[-1][1]) / 2 >= cy
                fora_x = (f.pontos[0][0] + f.pontos[-1][0]) / 2 >= cx
                af = fd.AFASTAMENTO_TEXTO_MM * mm
                # barra dentro de uma nervura: o texto fica fora do contorno dela (texto nunca sobre linha)
                kt = 1 if abs(a[1] - b[1]) < 1e-9 else 0      # coordenada transversal da barra
                dentro = [rr for rr in nervs                   # nervura na direção da barra, com a barra dentro
                          if (max(q[kt] for q in rr) - min(q[kt] for q in rr)) <
                          (max(q[1 - kt] for q in rr) - min(q[1 - kt] for q in rr))
                          and min(q[kt] for q in rr) - 1e-6 <= f.pontos[0][kt] <= max(q[kt] for q in rr) + 1e-6]
                if abs(a[1] - b[1]) < 1e-9:                    # horizontal: em cima (face de cima) ou embaixo
                    ref = meio[1]
                    if dentro:
                        ref = T((0.0, max(q[1] for q in dentro[0]) if fora_y else min(q[1] for q in dentro[0])))[1]
                    yb = ref + (af if fora_y else -(af + alt * mm))
                    objetos.append(_texto(N_FERRO, texto, (meio[0] - w / 2, yb), alt))
                else:                                          # vertical: lido de baixo para cima, do lado de fora
                    ref = meio[0]
                    if dentro:
                        ref = T((max(q[0] for q in dentro[0]) if fora_x else min(q[0] for q in dentro[0]), 0.0))[0]
                    xb = ref + (af + alt * mm if fora_x else -af)
                    objetos.append(_texto(N_FERRO, texto, (xb, meio[1] - w / 2), alt, math.pi / 2))
                if id(f) in trechos:
                    _dobras_e_medidas(objetos, a, b, trechos[id(f)], fora_y if kt == 1 else fora_x, amp, alt, af, mm)
            nome = nomes.get(tuple(map(tuple, v)), "FURO")
            objetos.append(_texto(N_TITULO, f"{titulo} {nome}", (x, y_topo - TITULO_MM * 0.75 * mm),
                                  TITULO_MM * 0.75))
            objetos.append(_texto(N_ESCALA, f"(ESCALA 1:{ESCALA_DETALHE_SHAFT})",
                                  (x, y_topo - (TITULO_MM * 0.75 + 2.2 * ESCALA_MM) * mm), ESCALA_MM))
            x = ox + bx1 * amp + folga + AFASTA_DETALHE_MM * mm


def _dobras_e_medidas(objetos, a, b, trechos, fora: bool, amp: float, alt: float, af: float, mm: float) -> None:
    """CT.9: a barra de `a` a `b` do detalhe com as dobras rebatidas para fora do shaft e as medidas em cm: a do trecho reto
    do lado do shaft, as das dobras além das pontas."""
    from estructo.desenho.fonte_romans import largura_do_texto
    k = 0 if abs(a[1] - b[1]) < 1e-9 else 1
    sg = 1.0 if fora else -1.0

    def pt(u, t):
        return (u, t) if k == 0 else (t, u)

    def texto(cm, u, t):                             # centrado em (u, t), lido ao longo da barra
        w = largura_do_texto(str(cm), alt) * mm
        base = t - alt * mm / 2 if k == 0 else t + alt * mm / 2
        objetos.append(_texto(N_FERRO, str(cm), pt(u - w / 2, base), alt, 0.0 if k == 0 else math.pi / 2))
        return w
    ua, ub, t = a[k], b[k], a[1 - k]
    alto = [sg * c / 100 * amp for c in (trechos[0], trechos[2])]
    objetos.append(dd.ObjetoDesenho(nivel=N_FERRO, primitiva=Primitiva(
        "Polilinha", [pt(ua, t + alto[0]), pt(ua, t), pt(ub, t), pt(ub, t + alto[1])])))
    texto(trechos[1], (ua + ub) / 2, t - sg * (af + alt * mm / 2))
    for u, lado, c, y in ((ua, -1, trechos[0], alto[0]), (ub, 1, trechos[2], alto[1])):
        texto(c, u + lado * (af + largura_do_texto(str(c), alt) * mm / 2), t + y / 2)


ENTRE_ESTRIBOS_MM = 7.0              # mm de papel entre os detalhes dos estribos, na fileira e entre fileiras
ESCALA_DETALHE_ESTRIBO = 20          # croqui dos estribos: na planta 1:50 o TQS amplia o estribo 2,5 vezes (D-2547)
TITULO_ESTRIBOS = "ESTRIBOS DAS NERVURAS"
TITULO_ESTRIBOS_FAIXAS = "ESTRIBOS DAS FAIXAS MACIÇAS"                # D-2610
TITULO_ESTRIBOS_SHAFT, TITULO_ESTRIBOS_TODOS = "ESTRIBOS JUNTO DOS SHAFTS", "ESTRIBOS DA LAJE"      # CT.10
TITULO_ESTRIBOS_AMBOS = "ESTRIBOS DAS NERVURAS E DAS FAIXAS MACIÇAS"


def _chave_estribo(e) -> tuple:
    return ("estribo", e.phi, e.ramos, e.largura_cm, e.altura_cm, e.comprimento_cm)


def ferros_dos_estribos(processadas, proxima: int, escala: int, marcas: dict | None = None) -> tuple[list, int, dict, set]:
    """Fatia 7 de lajes (28/11/2026, D-501): a faixa de estribos de cada grupo de nervuras na planta de cisalhamento
    (D-2615), como a faixa de cisalhamento do TQS (docs id 3896): ao longo da nervura do meio do grupo, da 1ª à última peça (o 1º estribo
    a s/2 da face do apoio), ou ao longo do trecho da faixa maciça que pede estribo (D-2610). Na planta, a faixa leva um hexágono com o número do detalhe (pedido do Eng. Rodrigo,
    28/11/2026); o detalhe abaixo da planta (`detalhes_dos_estribos`) desenha o estribo com a descrição «7x9 N5 ø 5.0
    C/12 C=34» (7 nervuras com 9 estribos). Faixas com a mesma descrição têm o mesmo número. Devolve os objetos, a
    última marca, {número: (estribo, descrição, {na faixa maciça?})} e os ids dos ferros afastados do apoio (D-2611)."""
    from estructo.desenho import ferro_desenho as fd
    objetos, croquis, numeros = [], {}, {}
    marcas = {} if marcas is None else marcas             # {forma: posição}, a mesma dos estribos dos shafts
    afastados: set = set()
    com = [lp for lp in processadas if getattr(lp, "nervurada", None) is not None]
    # as faixas maciças por último: não mudam a numeração dos detalhes das nervuras (D-2610)
    for lp, macica in [(lp, False) for lp in com] + [(lp, True) for lp in com]:
        nd = lp.nervurada
        for fe in nd.faixas_estribos:
            e = fe.estribo
            if e.quantidade <= 0 or bool(fe.faixa) != macica:
                continue
            chave = _chave_estribo(e)
            if chave not in marcas:
                proxima += 1
                marcas[chave] = proxima
            cs = sorted(fe.coords)
            meio = 0.5 * (cs[0] + cs[-1])
            t = min(cs, key=lambda c: abs(c - meio))      # a nervura do meio do grupo, no eixo dela
            sg = 1.0 if e.lado == "a" else -1.0
            u0 = e.inicio + sg * e.s / 2
            u1 = u0 + sg * (e.quantidade - 1) * e.s
            if fe.direcao == "x":
                a, b = (u0, t), (u1, t)
            else:
                a, b = (t, u0), (t, u1)
            a, b = (a, b) if (a[0], a[1]) <= (b[0], b[1]) else (b, a)
            f = Ferro(pontos=[a, b], bitola=e.phi, aco="60A" if e.phi <= 5.0 else "50A", uso="estribo",
                      marca=marcas[chave], faixa=[a, b, e.s, e.quantidade], tipo="estribo",
                      comprimento_cm=e.comprimento_cm, arcos=[], grupos=fe.nervuras * e.linhas, forma_desenhada=False,
                      esquematico=True, simbolo_com_linha=bool(fe.faixa))
            # o hexágono do detalhe, do lado da faixa voltado para o meio da laje e do lado oposto ao texto da largura
            mm = escala / 1000.0
            cham = fd.texto_chamada(f, formato=fd.FORMATO_LAJE)
            if cham not in numeros:
                numeros[cham] = len(numeros) + 1
                croquis[numeros[cham]] = (e, cham, set())
            croquis[numeros[cham]][2].add(bool(fe.faixa))
            f.simbolo_detalhe = numeros[cham]
            r_h = fd.raio_hexagono_mm()
            larg = 2.0 * r_h * mm
            alto = math.sqrt(3.0) * r_h * mm
            af = 1.5 * mm
            m = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
            if fe.direcao == "x":            # faixa em pé? não: horizontal; o texto da largura fica em cima
                f.chamada = [m[0], m[1] - af]
            else:                            # faixa vertical: o texto da largura fica à esquerda; a chamada à direita
                f.chamada = [m[0] + af + larg / 2, m[1] + alto / 2]
            objetos.append(dd.ObjetoDesenho(nivel=N_FERRO, ferro=f))
            if e.afastado:
                afastados.add(id(f))
    return objetos, proxima, croquis, afastados


def _afastar_titulos_dos_pilares(objetos, estribos, nomes, mm: float) -> None:
    """D-2615: na planta de cisalhamento, o título do pilar com uma faixa de estribos por cima (a da nervura ao lado do
    pilar) vai para outro canto do pilar, sem faixa nem texto por baixo. Sem canto livre, fica onde estava."""
    folga = 1.2 * mm                   # meia largura da seta da faixa
    pilares = [[tuple(q) for q in o.primitiva.pontos] for o in objetos
               if o.nivel == N_PILAR and o.primitiva is not None and o.primitiva.fechada]
    faixas = [(tuple(o.ferro.faixa[0]), tuple(o.ferro.faixa[1])) for o in estribos]
    textos = [o for o in objetos if o.anotacao is not None and o.anotacao.tipo == "Texto"]
    for o in textos:
        a = o.anotacao
        if o.nivel != N_ROTULO or a.texto not in nomes or not pilares:
            continue
        x0, y0, x1, y1 = _caixa_da_anotacao(a, mm)
        outros = [_caixa_da_anotacao(t.anotacao, mm) for t in textos if t is not o]

        def livre(c, outros=outros):
            c = (c[0] - folga, c[1] - folga, c[2] + folga, c[3] + folga)
            return not any(_seg_no_retangulo(p, q, c) for p, q in faixas) and not any(
                _caixas_se_tocam(c, t) for t in outros)
        if not any(_seg_no_retangulo(p, q, (x0 - folga, y0 - folga, x1 + folga, y1 + folga)) for p, q in faixas):
            continue
        # o pilar do título: o de vértice mais perto da caixa dele
        pts = min(pilares, key=lambda c: min(math.hypot(q[0] - x0, q[1] - y1) for q in c))
        px0, px1 = min(q[0] for q in pts), max(q[0] for q in pts)
        py0, py1 = min(q[1] for q in pts), max(q[1] for q in pts)
        gap = AFASTA_TITULO_VIGA_MM * mm
        esq, dir_, baixo, cima = px0 - gap - x1, px1 + gap - x0, py0 - gap - y1, py1 + gap - y0
        for dx, dy in ((esq, baixo), (dir_, cima), (esq, cima), (dir_, baixo)):
            if livre((x0 + dx, y0 + dy, x1 + dx, y1 + dy)):
                a.pontos = [(q[0] + dx, q[1] + dy) for q in a.pontos]
                break


def _seg_no_retangulo(a, b, r) -> bool:
    """O segmento ab corta (ou fica dentro de) o retângulo r = (x0, y0, x1, y1)? (Liang-Barsky)"""
    x0, y0, x1, y1 = r
    t0, t1 = 0.0, 1.0
    dx, dy = b[0] - a[0], b[1] - a[1]
    for p_, q_ in ((-dx, a[0] - x0), (dx, x1 - a[0]), (-dy, a[1] - y0), (dy, y1 - a[1])):
        if abs(p_) < 1e-15:
            if q_ < 0:
                return False
            continue
        t = q_ / p_
        if p_ < 0:
            t0 = max(t0, t)
        else:
            t1 = min(t1, t)
        if t0 > t1:
            return False
    return True


_segmento_corta_caixa = _seg_no_retangulo      # o nome usado nos testes das lajes


def _posicionar_chamadas_dos_estribos(objetos, escala: int, processadas=()) -> None:
    """Fatia 7 (D-501): a chamada de cada faixa de estribos vai para a primeira posição livre (sem texto e sem linha de
    ferro, de faixa ou de forma por baixo) entre o meio da faixa e pontos ao longo dela, dos dois lados; sem posição
    livre, a de menos colisões (regra do Eng. Rodrigo: texto nunca sobre linha nem sobre outro texto)."""
    from estructo.desenho import ferro_desenho as fd
    from estructo.desenho.fonte_romans import largura_do_texto
    mm = escala / 1000.0
    alt = fd._altura("texto.corrente")
    estribos = [o.ferro for o in objetos if o.ferro is not None and o.ferro.tipo == "estribo"
                and not o.ferro.forma_desenhada and o.ferro.chamada is not None]
    if not estribos:
        return
    caixas, linhas = [], []
    for o in objetos:
        if o.anotacao is not None and o.anotacao.tipo == "Texto":
            q = _caixa_texto(o.anotacao, mm, False)
            caixas.append((min(c[0] for c in q), min(c[1] for c in q), max(c[0] for c in q), max(c[1] for c in q)))
        elif o.primitiva is not None and o.nivel != N_ENCHIMENTO and o.primitiva.tipo in ("Linha", "Polilinha"):
            pts = list(o.primitiva.pontos) + ([o.primitiva.pontos[0]] if o.primitiva.fechada else [])
            linhas += list(zip(pts, pts[1:]))
    reps = {}
    for o in objetos:
        if o.ferro is None:
            continue
        r = fd.representacao(o.ferro, escala, formato=fd.FORMATO_LAJE)
        reps[id(o.ferro)] = r
        for pr in list(r.eixo) + list(r.faixa):
            if pr.tipo in ("Linha", "Polilinha"):
                linhas += list(zip(pr.pontos, pr.pontos[1:]))
    textos_de = {k: [] for k in reps}
    for o in objetos:
        if o.ferro is None:
            continue
        for t in reps[id(o.ferro)].textos:
            q = _caixa_texto(t, mm, True)            # textos de ferro: ponto no meio da base
            textos_de[id(o.ferro)].append(((min(c[0] for c in q), min(c[1] for c in q), max(c[0] for c in q),
                                           max(c[1] for c in q)), t.texto))
    for f in estribos:
        cham = fd.texto_chamada(f, formato=fd.FORMATO_LAJE)
        k = cham.find(" C/")
        w = max(largura_do_texto(cham[:k], alt), largura_do_texto(cham[k + 1:], alt)) * mm
        alto = 2.6 * alt * mm
        if f.simbolo_detalhe:                       # o hexágono do número do detalhe (28/11/2026)
            w, alto = 2.0 * fd.raio_hexagono_mm() * mm, math.sqrt(3.0) * fd.raio_hexagono_mm() * mm
            cham = str(f.simbolo_detalhe)
            k = 0
        af = 1.5 * mm
        a, b = f.faixa[0], f.faixa[1]
        horizontal = abs(a[1] - b[1]) < 1e-9
        # os textos dos outros ferros, as anotações e, do próprio, só a largura «(L)» (a chamada é a que se move)
        outros_txt = [c for g, cs in textos_de.items() if g != id(f) for c, _t in cs] + caixas
        outros_txt += [c for c, t in textos_de[id(f)] if t not in (cham, cham[:k], cham[k + 1:])]
        # candidatos: do meio da faixa para as pontas, dos dois lados, encostados na linha e depois uma e duas linhas de
        # chamada mais longe (custo = colisões, depois a distância ao meio da faixa)
        cand = []
        meio_f = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
        for nivel in range(3):
            d_n = af + nivel * (alto + 1.0 * mm)
            for frac in (0.5, 0.35, 0.65, 0.2, 0.8, 0.0, 1.0, -0.5, 1.5, -1.0, 2.0):
                m = (a[0] + (b[0] - a[0]) * frac, a[1] + (b[1] - a[1]) * frac)
                if horizontal:
                    cand += [(nivel, [m[0], m[1] - d_n]), (nivel, [m[0], m[1] + d_n + alto])]
                else:
                    cand += [(nivel, [m[0] + d_n + w / 2, m[1] + alto / 2]),
                             (nivel, [m[0] - d_n - w / 2, m[1] + alto / 2])]
        # a chamada fica dentro da laje (entre as faces das vigas)
        dentro = None
        for lp in processadas:
            pn_ = lp.painel
            (fx0, fx1), (fy0, fy1) = pn_.faces("x"), pn_.faces("y")
            if fx0 - 1e-6 <= meio_f[0] <= fx1 + 1e-6 and fy0 - 1e-6 <= meio_f[1] <= fy1 + 1e-6:
                dentro = (fx0, fy0, fx1, fy1)

        def colisoes(c):
            r = (c[0] - w / 2 - 0.5 * mm, c[1] - alto - 0.5 * mm, c[0] + w / 2 + 0.5 * mm, c[1] + 0.5 * mm)
            if dentro is not None and not (dentro[0] <= r[0] and r[2] <= dentro[2] and dentro[1] <= r[1]
                                           and r[3] <= dentro[3]):
                return 1000
            n = sum(1 for q in outros_txt if r[0] < q[2] and q[0] < r[2] and r[1] < q[3] and q[1] < r[3])
            n += sum(1 for s_ in linhas if _seg_no_retangulo(s_[0], s_[1], r))
            return n
        # sem colisão, de preferência junto da linha da faixa (no prolongamento dela antes de afastar)
        f.chamada = min(cand, key=lambda nc: (colisoes(nc[1]), nc[0],
                                              math.dist((nc[1][0], nc[1][1] - alto / 2), meio_f)))[1]


SIMBOLO_FAIXA_ALCANCE_MM = 20.0      # papel: até onde o hexágono do estribo da faixa maciça procura lugar (D-2610)


def _posicionar_simbolos_das_faixas_macicas(objetos, novos, mm) -> None:
    """D-2610: o hexágono do estribo da faixa maciça vai para o lugar livre mais perto do meio da faixa, sem tocar texto nem
    linha, com linha de chamada que não cruza texto. Ao lado do furo quase não há lugar: por isso é o último a ser posto."""
    import numpy as np

    from estructo.desenho import ferro_desenho as fd
    escala = mm * 1000.0
    segs, caixas = [], []

    def soma(ferro):
        s_, c_ = _geometria_desenhada(fd.representacao(ferro, escala, formato=fd.FORMATO_LAJE), mm)
        segs.extend((*a, *b) for a, b in s_)
        caixas.extend(c_)
    for o in objetos:
        if o.ferro is not None:
            soma(o.ferro)
        elif o.anotacao is not None and o.anotacao.tipo == "Texto":
            caixas.append(_caixa_da_anotacao(o.anotacao, mm))
        elif o.primitiva is not None and o.nivel != N_ENCHIMENTO and o.primitiva.tipo in ("Linha", "Polilinha"):
            pts = list(o.primitiva.pontos) + ([o.primitiva.pontos[0]] if o.primitiva.fechada else [])
            segs.extend((*a[:2], *b[:2]) for a, b in zip(pts, pts[1:]))
    segs.extend((*o.ferro.faixa[0], *o.ferro.faixa[1]) for o in novos)
    r = fd.raio_hexagono_mm() * mm
    meio_alto, folga = math.sqrt(3.0) / 2.0 * r, 0.5 * mm
    passos = [k * 0.5 * mm for k in range(-int(2 * SIMBOLO_FAIXA_ALCANCE_MM), int(2 * SIMBOLO_FAIXA_ALCANCE_MM) + 1)]
    postas: list = []            # as linhas de chamada já postas: nenhuma cruza outra
    for o in novos:
        f = o.ferro
        alvo = fd.meio_da_faixa(f)
        linhas, textos = np.array(segs, dtype=float).reshape(-1, 4), np.array(caixas, dtype=float).reshape(-1, 4)
        melhor = None
        for dist, dx, dy in sorted((math.hypot(dx, dy), dx, dy) for dx in passos for dy in passos):
            if not r + folga < dist <= SIMBOLO_FAIXA_ALCANCE_MM * mm:
                continue
            c = (alvo[0] + dx, alvo[1] + dy)
            cx = (c[0] - r - folga, c[1] - meio_alto - folga, c[0] + r + folga, c[1] + meio_alto + folga)
            if _toques(textos, cx) or _segmento_em_caixas((c, alvo), textos) or any(_cruzam(c, alvo, *q) for q in postas):
                continue
            cortes = _cortes(linhas, cx)
            if melhor is None or cortes < melhor[0]:
                melhor = (cortes, c)
            if cortes == 0:
                break
        if melhor is not None:
            f.chamada = [melhor[1][0], melhor[1][1] + meio_alto]
            postas.append((melhor[1], alvo))
            x, y = melhor[1]             # a linha de chamada dos próximos não passa por dentro deste hexágono
            caixas.append((x - r, y - meio_alto, x + r, y + meio_alto))
        soma(f)


# pontos do trecho reto (fração) tentados para a chamada das barras das regiões: do meio para as pontas e, sem lugar
# livre, a busca fina de 2,5 em 2,5 % (L.10n5, 29/11/2026: a chamada cabe justa entre a barra que cruza e a faixa)
FRACOES_CHAMADA_REGIAO = (0.5, 0.6, 0.4, 0.7, 0.3, 0.75, 0.25, 0.8, 0.2) + tuple(
    round(0.2 + 0.025 * k, 3) for k in range(25) if round(0.2 + 0.025 * k, 3) not in (0.2, 0.25, 0.3, 0.4, 0.5, 0.6,
                                                                                      0.7, 0.75, 0.8))


def _posicionar_chamadas_das_regioes(objetos, escala: int, contornos=()) -> None:
    """Fatia 8 (D-502): a chamada (em duas linhas) e o comprimento das barras das regiões maciças vão para o ponto do
    trecho reto com menos colisões (textos de outros ferros, anotações como o nome da laje, linhas de ferro, de faixa
    e de forma), do meio para as pontas (regra do Eng. Rodrigo: texto nunca sobre linha nem sobre outro texto)."""
    from estructo.desenho import ferro_desenho as fd
    mm = escala / 1000.0
    regioes = [o.ferro for o in objetos if o.ferro is not None and o.ferro.vao_chamada == 0.0
               and o.ferro.meio_chamada is not None and not getattr(o.ferro, "faixa_estreita", False)
               and not getattr(o.ferro, "faixa_obliqua", False)
               and not o.ferro.sem_espacamento]           # L.7c3: a chamada das barras contra colapso tem lugar fixo
    # D-4330: as faixas estreitas do capitel, que cruzam o U do pilar da borda livre
    do_capitel = [o.ferro for o in objetos if o.ferro is not None and getattr(o.ferro, "no_capitel", False)]

    def caixa(q):
        return (min(c[0] for c in q), min(c[1] for c in q), max(c[0] for c in q), max(c[1] for c in q))

    # o nome da laje (que pode sair do lugar, abaixo) não conta aqui
    caixas, linhas_fixas, cubetas = [], [], []
    for o in objetos:
        if o.anotacao is not None and o.anotacao.tipo == "Texto" and o.nivel != N_NOME:
            caixas.append(caixa(_caixa_texto(o.anotacao, mm, False)))
        elif o.primitiva is not None and o.primitiva.tipo in ("Linha", "Polilinha"):
            pts = list(o.primitiva.pontos) + ([o.primitiva.pontos[0]] if o.primitiva.fechada else [])
            (cubetas if o.nivel == N_ENCHIMENTO else linhas_fixas).extend(zip(pts, pts[1:]))

    def caixas_de(f, so_chamada=False):
        r = fd.representacao(f, escala, formato=fd.FORMATO_LAJE)
        lin = [seg for pr in list(r.eixo) + list(r.faixa) if pr.tipo in ("Linha", "Polilinha")
               for seg in zip(pr.pontos, pr.pontos[1:])]
        cx = []
        for t in r.textos:
            if so_chamada and t.texto.startswith("("):     # a largura «(L)» da faixa fica onde está
                continue
            q = _caixa_texto(t, mm, True)
            cx.append((min(c[0] for c in q), min(c[1] for c in q), max(c[0] for c in q), max(c[1] for c in q)))
        return cx, lin

    do_capitel_txt = {q for g in do_capitel for q in caixas_de(g)[0]}            # não andam mais: valem como texto fixo

    # duas passadas: na segunda, cada chamada já vê onde as outras ficaram (L.10n5: cantos da faixa da borda livre,
    # com os negativos das duas direções sobre o mesmo pilar)
    for f in regioes * 2:
        if getattr(f, "chamada_externa", None) is not None:      # já foi para fora da laje (L.10n5)
            continue
        outros_txt, outras_lin = list(caixas), list(linhas_fixas)
        for o in objetos:
            if o.ferro is not None and o.ferro is not f:
                cx, lin = caixas_de(o.ferro)
                outros_txt += cx
                outras_lin += lin
        # a barra representativa pode ir para qualquer alinhamento da faixa (fora das linhas paralelas de outros
        # ferros) e a chamada para qualquer ponto do trecho reto
        # o trecho reto é o maior segmento (L.10n5: na borda livre a barra tem dobra e retorno); a barra inteira
        # anda junto na transversal
        pts0 = [tuple(q) for q in f.pontos]
        i_r = max(range(len(pts0) - 1), key=lambda i: math.dist(pts0[i], pts0[i + 1]))
        (a0, b0) = (pts0[i_r], pts0[i_r + 1])
        n_eixo = len(pts0) - 1
        vertical = abs(a0[0] - b0[0]) < 1e-9
        kt = 0 if vertical else 1                      # coordenada transversal da barra
        t_ini, t_fim = f.faixa[0][kt], f.faixa[1][kt]
        paralelas = [s_ for s_ in outras_lin if (abs(s_[0][0] - s_[1][0]) < 1e-9) == vertical
                     and math.dist(s_[0], s_[1]) > 1e-6]
        melhor = None
        # L.10n5: a linha de distribuição (com a largura «(L)») também pode ir para a outra ponta da barra
        ku = 1 - kt
        faixa0 = list(f.faixa)
        u_esp = a0[ku] + b0[ku] - faixa0[0][ku]
        faixas = [faixa0, [[u_esp if k == ku else q[k] for k in (0, 1)] for q in faixa0[:2]] + faixa0[2:]]
        if len(pts0) > 3:
            # com o U da borda livre: a linha na ponta de dentro da barra, além da chamada (centrada no trecho reto)
            dentro = a0 if i_r == 0 else b0
            faixas = [faixa0, [[dentro[ku] if k == ku else q[k] for k in (0, 1)] for q in faixa0[:2]] + faixa0[2:]]
        for ft, fx_ in ((ft, fx_) for fx_ in faixas
                        for ft in (None, 0.3, 0.7, 0.15, 0.85, 0.45, 0.55, 0.2, 0.8, 0.35, 0.65, 0.25, 0.75)):
            f.faixa = list(fx_)
            t = a0[kt] if ft is None else t_ini + ft * (t_fim - t_ini)
            a = list(a0)
            b = list(b0)
            a[kt] = b[kt] = t
            junto = sum(1 for s_ in paralelas if abs(s_[0][kt] - t) < 3.0 * mm)
            novos = [[q[0] + (t - a0[0] if kt == 0 else 0.0), q[1] + (t - a0[1] if kt == 1 else 0.0)] for q in pts0]
            for frac in (0.5, 0.6, 0.4, 0.7, 0.3, 0.75, 0.25, 0.8, 0.2):
                f.pontos = [list(q) for q in novos]
                m = [a[0] + (b[0] - a[0]) * frac, a[1] + (b[1] - a[1]) * frac]
                f.meio_chamada = f.meio_reta = m
                cx, lin = caixas_de(f, True)
                proprias = [q for q in caixas_de(f)[0] if q not in cx]     # a largura «(L)» da faixa do próprio ferro
                n = 10 * junto
                for r in cx:
                    n += sum(1 for q in proprias if r[0] < q[2] and q[0] < r[2] and r[1] < q[3] and q[1] < r[3])
                    r = (r[0] - 0.5 * mm, r[1] - 0.5 * mm, r[2] + 0.5 * mm, r[3] + 0.5 * mm)
                    n += sum(1 for q in outros_txt if r[0] < q[2] and q[0] < r[2] and r[1] < q[3] and q[1] < r[3])
                    # as linhas do próprio ferro (a faixa dele) também não passam sob os textos dele
                    n += sum(1 for s_ in outras_lin + lin[n_eixo:] if _seg_no_retangulo(s_[0], s_[1], r))
                # L.10n4: a linha da própria barra também não passa sobre outro texto (o nome do pilar no capitel);
                # L.10n6: sobre o texto fixo pesa mais que ficar junto de uma linha paralela (a faixa estreita do
                # capitel em cruz não tem alinhamento longe das faces do pilar e do texto dele ao mesmo tempo)
                # (só os textos fixos, como o nome do pilar; a chamada de outro ferro ainda anda na 2ª passada)
                n += sum((20 if q in caixas or q in do_capitel_txt else 1) for s_ in lin[:n_eixo] for q in outros_txt
                         if _seg_no_retangulo(s_[0], s_[1], q))
                if melhor is None or n < melhor[0]:
                    melhor = (n, [list(q) for q in novos], m, list(f.faixa))
                if n == 0:
                    break
            if melhor[0] == 0:
                break
        f.pontos = melhor[1]
        f.meio_chamada = f.meio_reta = melhor[2]
        f.faixa = melhor[3]
        def reta(g):
            q = [tuple(v) for v in g.pontos]
            j = max(range(len(q) - 1), key=lambda k: math.dist(q[k], q[k + 1]))
            return q[j], q[j + 1]

        def cruza(g):
            """Outra barra com U, perpendicular, cujo trecho reto cruza o desta: o canto da laje (U nas duas direções)."""
            if g is f or (len(g.pontos) <= 3 and not getattr(g, "no_capitel", False)):
                return False
            (c0, c1), (d0, d1) = reta(f), reta(g)
            if (abs(c0[0] - c1[0]) < 1e-9) == (abs(d0[0] - d1[0]) < 1e-9):
                return False
            return (min(c0[0], c1[0]) - 1e-6 <= max(d0[0], d1[0]) and min(d0[0], d1[0]) - 1e-6 <= max(c0[0], c1[0])
                    and min(c0[1], c1[1]) - 1e-6 <= max(d0[1], d1[1]) and min(d0[1], d1[1]) - 1e-6 <= max(c0[1], c1[1]))
        if melhor[0] > 0 and len(pts0) > 3 and f.chamada_externa is None and any(cruza(g) for g in [*regioes, *do_capitel]):
            # L.10n5 (cantos da laje lisa sem viga, recomendação adotada em 28/11/2026): sem lugar livre junto da
            # barra com o U, a chamada vai para fora da borda livre, numa linha, com linha de chamada até a ponta
            p_ = [tuple(q) for q in f.pontos]
            a_, b_ = p_[i_r], p_[i_r + 1]
            u_, o_ = (b_, a_) if i_r == 0 else (a_, b_)            # a ponta do U e a outra
            alt = fd._altura("texto.corrente")
            if vertical:
                acima = u_[1] > o_[1]
                ey = u_[1] + 10.0 * mm if acima else u_[1] - (10.0 + alt) * mm
                f.chamada_externa, f.alinhamento_chamada_externa = [u_[0], ey], 0.5
            else:
                # barra horizontal: a chamada em pé, junto da borda livre do lado de fora (além do comprimento da
                # perna), começando na altura da barra e indo para longe do canto; linha de chamada horizontal
                esq = u_[0] < o_[0]
                ex = u_[0] - 7.0 * mm if esq else u_[0] + (7.0 + alt) * mm
                todos = [q[1] for g in regioes for q in g.pontos]
                yc = (min(todos) + max(todos)) / 2
                para_cima = u_[1] < yc                       # canto de baixo: o texto sobe; de cima: desce
                f.chamada_externa = [ex, u_[1]]
                f.angulo_chamada_externa = math.pi / 2
                f.alinhamento_chamada_externa = 0.0 if para_cima else 1.0
            if do_capitel:
                # D-4330: só o comprimento fica junto da barra; vai para o ponto sem linha nem texto
                def sobre(frac):
                    f.meio_chamada = f.meio_reta = [a_[0] + (b_[0] - a_[0]) * frac, a_[1] + (b_[1] - a_[1]) * frac]
                    rs = [(r[0] - 0.5 * mm, r[1] - 0.5 * mm, r[2] + 0.5 * mm, r[3] + 0.5 * mm) for r in caixas_de(f)[0]]
                    return sum(1 for r in rs for s_ in outras_lin if _seg_no_retangulo(s_[0], s_[1], r)) + sum(
                        1 for r in rs for q in outros_txt if r[0] < q[2] and q[0] < r[2] and r[1] < q[3] and q[1] < r[3])
                sobre(min((0.5, 0.4, 0.6, 0.3, 0.7, 0.2, 0.8), key=sobre))
    _chamada_do_u_com_a_barra_que_cruza(objetos, regioes, escala, caixas, linhas_fixas, caixas_de)
    _posicionar_textos_dos_retornos(objetos, regioes, escala, caixas, linhas_fixas, caixas_de)
    _afastar_nome_das_regioes(objetos, regioes, escala, caixas, linhas_fixas + cubetas, caixas_de, caixa, linhas_fixas,
                              contornos)


def _reta_do_ferro(f):
    q = [tuple(v) for v in f.pontos]
    j = max(range(len(q) - 1), key=lambda k: math.dist(q[k], q[k + 1]))
    return q[j], q[j + 1]


def _chamada_do_u_com_a_barra_que_cruza(objetos, regioes, escala, caixas, linhas_fixas, caixas_de) -> None:
    """L.10n5 (regra dos textos afastados das linhas, 29/11/2026): no meio da borda livre a chamada da barra com o U
    (em duas linhas) cabe só entre a barra da outra direção que a cruza e a linha da faixa na ponta de dentro. Sem
    lugar livre depois das passadas, a barra que cruza e a chamada do U procuram juntas a posição (a barra anda na
    transversal, dentro da faixa dela; a chamada, ao longo do trecho reto) com menos colisões das duas."""
    from estructo.desenho import ferro_desenho as fd
    mm = escala / 1000.0
    folga = 0.5 * mm

    def eixos():
        # as linhas de ferro (não as de faixa) de todos os ferros, na posição atual
        return {seg for o in objetos if o.ferro is not None
                for pr in fd.representacao(o.ferro, escala, formato=fd.FORMATO_LAJE).eixo
                if pr.tipo in ("Linha", "Polilinha") for seg in zip(pr.pontos, pr.pontos[1:])}

    def contexto(fora):
        txt, lin = list(caixas), list(linhas_fixas)
        for o in objetos:
            if o.ferro is not None and all(o.ferro is not g for g in fora):
                cx, ln = caixas_de(o.ferro)
                txt += cx
                lin += ln
        return txt, lin

    def custo(f, outros_txt, outras_lin):
        n_eixo = len(f.pontos) - 1
        cx, lin = caixas_de(f, True)
        proprias = [q for q in caixas_de(f)[0] if q not in cx]
        ferros = eixos()
        n = 0
        for r in cx:
            n += sum(1 for q in proprias if r[0] < q[2] and q[0] < r[2] and r[1] < q[3] and q[1] < r[3])
            r = (r[0] - folga, r[1] - folga, r[2] + folga, r[3] + folga)
            n += sum(1 for q in outros_txt if r[0] < q[2] and q[0] < r[2] and r[1] < q[3] and q[1] < r[3])
            # D-961: texto sobre a linha de outro ferro é o pior caso (com a série C/10 a barra que cruza descia e
            # a chamada dela caía sobre o retorno do U do pilar do meio)
            n += sum(100 if s_ in ferros else 1 for s_ in outras_lin + lin[n_eixo:]
                     if _seg_no_retangulo(s_[0], s_[1], r))
        n += sum(1 for s_ in lin[:n_eixo] for q in outros_txt if _seg_no_retangulo(s_[0], s_[1], q))
        return n

    def vertical(f):
        a, b = _reta_do_ferro(f)
        return abs(a[0] - b[0]) < 1e-9

    def cruza(f, g):
        (c0, c1), (d0, d1) = _reta_do_ferro(f), _reta_do_ferro(g)
        if vertical(f) == vertical(g):
            return False
        return (min(c0[0], c1[0]) - 1e-6 <= max(d0[0], d1[0]) and min(d0[0], d1[0]) - 1e-6 <= max(c0[0], c1[0])
                and min(c0[1], c1[1]) - 1e-6 <= max(d0[1], d1[1]) and min(d0[1], d1[1]) - 1e-6 <= max(c0[1], c1[1]))

    def mover(g, dt):
        k = 0 if vertical(g) else 1
        g.pontos = [[q[0] + (dt if k == 0 else 0.0), q[1] + (dt if k == 1 else 0.0)] for q in g.pontos]
        for campo in ("meio_chamada", "meio_reta"):
            v = getattr(g, campo)
            if v is not None:
                setattr(g, campo, [v[0] + (dt if k == 0 else 0.0), v[1] + (dt if k == 1 else 0.0)])

    def por_na_fracao(f, frac):
        a, b = _reta_do_ferro(f)
        f.meio_chamada = f.meio_reta = [a[0] + (b[0] - a[0]) * frac, a[1] + (b[1] - a[1]) * frac]

    for f in [f for f in regioes if len(f.pontos) > 3 and getattr(f, "chamada_externa", None) is None]:
        for g in [g for g in regioes if g is not f and len(g.pontos) == 2 and cruza(f, g)]:
            txt, lin = contexto((f, g))
            gt, gl = caixas_de(g)
            ft_, fl_ = caixas_de(f)
            atual = custo(f, txt + gt, lin + gl) + custo(g, txt + ft_, lin + fl_)
            if atual == 0:
                continue
            k = 0 if vertical(g) else 1
            t0 = _reta_do_ferro(g)[0][k]
            t_ini, t_fim = g.faixa[0][k], g.faixa[1][k]
            # linhas paralelas que correm junto da barra (as que se sobrepõem a ela no comprimento)
            ga, gb = _reta_do_ferro(g)
            u0, u1 = sorted((ga[1 - k], gb[1 - k]))
            paralelas = [s_ for s_ in lin if (abs(s_[0][0] - s_[1][0]) < 1e-9) == vertical(g)
                         and math.dist(s_[0], s_[1]) > 1e-6
                         and min(s_[0][1 - k], s_[1][1 - k]) < u1 and max(s_[0][1 - k], s_[1][1 - k]) > u0]
            salvo_g = ([list(q) for q in g.pontos], g.meio_chamada, g.meio_reta)
            salvo_f = (f.meio_chamada, f.meio_reta)
            melhor = (atual, 0.0, salvo_f)
            for ft in (0.1, 0.15, 0.2, 0.25, 0.3, 0.35, 0.4, 0.45, 0.5, 0.55, 0.6, 0.65, 0.7, 0.75, 0.8, 0.85, 0.9):
                dt = t_ini + ft * (t_fim - t_ini) - t0
                mover(g, dt)
                gt, gl = caixas_de(g)
                cf = None
                for frac in FRACOES_CHAMADA_REGIAO:
                    por_na_fracao(f, frac)
                    n = custo(f, txt + gt, lin + gl)
                    if cf is None or n < cf[0]:
                        cf = (n, f.meio_chamada)
                    if n == 0:
                        break
                f.meio_chamada = f.meio_reta = cf[1]
                ft_, fl_ = caixas_de(f)
                junto = sum(1 for s_ in paralelas if abs(s_[0][k] - (t0 + dt)) < 3.0 * mm)
                total = cf[0] + custo(g, txt + ft_, lin + fl_) + 10 * junto
                if total < melhor[0]:
                    melhor = (total, dt, (cf[1], cf[1]))
                g.pontos, g.meio_chamada, g.meio_reta = [list(q) for q in salvo_g[0]], salvo_g[1], salvo_g[2]
                f.meio_chamada, f.meio_reta = salvo_f
            if melhor[1] != 0.0:
                mover(g, melhor[1])
                f.meio_chamada, f.meio_reta = melhor[2]


def _posicionar_textos_dos_retornos(objetos, regioes, escala, caixas, linhas_fixas, caixas_de) -> None:
    """L.10n5 (regra do Eng. Rodrigo: texto nunca sobre linha nem sobre outro texto; pedido de 29/11/2026): o
    comprimento do retorno do U da borda livre vai para o lado (fora do retorno ou dentro do U) e o ponto ao longo
    do retorno com menos colisões com os textos e as linhas dos outros ferros e com os textos do próprio ferro."""
    from estructo.desenho import ferro_desenho as fd
    mm = escala / 1000.0
    folga = 0.5 * mm
    us = [f for f in regioes if len(f.pontos) > 3]
    for f in us * 2:                     # na segunda passada cada um vê onde os outros ficaram
        outros_txt, outras_lin = list(caixas), list(linhas_fixas)
        for o in objetos:
            if o.ferro is not None and o.ferro is not f and not o.ferro.so_relacao:
                cx, lin = caixas_de(o.ferro)
                outros_txt += cx
                outras_lin += lin

        ferros = {seg for o in objetos if o.ferro is not None and o.ferro is not f and not o.ferro.so_relacao
                  for pr in fd.representacao(o.ferro, escala, formato=fd.FORMATO_LAJE).eixo
                  if pr.tipo in ("Linha", "Polilinha") for seg in zip(pr.pontos, pr.pontos[1:])}

        def colisoes():
            cx, lin = caixas_de(f)
            n = 0
            for k, r in enumerate(cx):
                n += 100 * sum(1 for q in cx[k + 1:] if r[0] < q[2] and q[0] < r[2] and r[1] < q[3] and q[1] < r[3])
                n += 100 * sum(1 for q in outros_txt if r[0] < q[2] and q[0] < r[2] and r[1] < q[3] and q[1] < r[3])
                r = (r[0] - folga, r[1] - folga, r[2] + folga, r[3] + folga)
                n += sum(1 for q in outros_txt if r[0] < q[2] and q[0] < r[2] and r[1] < q[3] and q[1] < r[3])
                # D-961: texto sobre texto ou sobre a linha de outro ferro é o pior caso; a folga e as linhas de
                # faixa e de forma pesam menos
                n += sum(100 if s_ in ferros else 1 for s_ in outras_lin + lin if _seg_no_retangulo(s_[0], s_[1], r))
            return n

        melhor = None
        for lado in (1.0, -1.0):
            # D-961: no canto com os dois U a faixa livre entre as barras é estreita; os pontos intermediários entram
            # depois dos de antes, que continuam valendo quando já servem
            for fr in (0.5, 0.35, 0.65, 0.2, 0.8, 0.4, 0.6, 0.3, 0.7, 0.25, 0.75, 0.45, 0.55, 0.15, 0.85):
                f.lado_texto_retorno, f.fracao_texto_retorno = lado, fr
                n = colisoes()
                if melhor is None or n < melhor[0]:
                    melhor = (n, lado, fr)
                if n == 0:
                    break
            if melhor[0] == 0:
                break
        f.lado_texto_retorno, f.fracao_texto_retorno = melhor[1], melhor[2]
    # a largura «(L)» da faixa, escrita junto da ponta direita, recua (mm de papel) quando cai sobre a chamada ou
    # outro texto (no meio da borda livre a chamada em duas linhas desce até a linha da faixa na ponta de dentro)
    for f in regioes:
        outros_txt, outras_lin = list(caixas), list(linhas_fixas)
        for o in objetos:
            if o.ferro is not None and o.ferro is not f and not o.ferro.so_relacao:
                cx, lin = caixas_de(o.ferro)
                outros_txt += cx
                outras_lin += lin
        r0 = float(f.recuo_texto_faixa_mm or 0.0)
        melhor = None
        for extra in range(0, 13):
            f.recuo_texto_faixa_mm = r0 + extra
            cx, lin = caixas_de(f)
            n = 0
            for k, r in enumerate(cx):
                n += sum(1 for q in cx[k + 1:] if r[0] < q[2] and q[0] < r[2] and r[1] < q[3] and q[1] < r[3])
                r = (r[0] - folga, r[1] - folga, r[2] + folga, r[3] + folga)
                n += sum(1 for q in outros_txt if r[0] < q[2] and q[0] < r[2] and r[1] < q[3] and q[1] < r[3])
                n += sum(1 for s_ in outras_lin if _seg_no_retangulo(s_[0], s_[1], r))
            if melhor is None or n < melhor[0]:
                melhor = (n, f.recuo_texto_faixa_mm)
            if n == 0:
                break
        f.recuo_texto_faixa_mm = melhor[1]


def _afastar_nome_das_regioes(objetos, regioes, escala, caixas, linhas, caixas_de, caixa, fixas=(), contornos=()) -> None:
    """D-502: o nome da laje e a espessura («L1», «h=26», nível do nome) que ficam sob a chamada de uma barra da região
    maciça vão para o ponto livre mais perto (sem texto nem linha por baixo, nem cubeta), em passos de 5 cm. L.10n4
    (D-503): também quando caem sobre outro texto (o nome do pilar no capitel) ou sobre uma linha de forma (`fixas`). O
    nome que está dentro do contorno da laje (`contornos`) não sai dele: sem lugar livre ali, fica onde está."""
    from estructo.desenho import ferro_desenho as fd
    from estructo.geometria import poligonos as pg
    mm = escala / 1000.0
    nomes = [o for o in objetos if o.anotacao is not None and o.nivel == N_NOME]
    if not nomes:
        return
    txt_reg, ocupado, lin = [], list(caixas), list(linhas)
    for o in objetos:
        if o.ferro is None:
            continue
        cx, ln = caixas_de(o.ferro)
        ocupado += cx
        lin += ln
        if o.ferro in regioes:
            txt_reg += cx

    def bate(r, outros):
        return any(r[0] < q[2] and q[0] < r[2] and r[1] < q[3] and q[1] < r[3] for q in outros)

    usados = set()
    for o in nomes:
        if id(o) in usados:
            continue
        # o nome e a espessura logo abaixo dele andam juntos
        grupo = [o] + [g for g in nomes if g is not o and id(g) not in usados
                       and abs(g.anotacao.pontos[0][0] - o.anotacao.pontos[0][0]) < 1e-6
                       and 0 < o.anotacao.pontos[0][1] - g.anotacao.pontos[0][1] < 3.0 * o.anotacao.altura_texto * mm]
        usados.update(id(g) for g in grupo)
        bx = [caixa(_caixa_texto(g.anotacao, mm, False)) for g in grupo]
        if not any(bate(b, txt_reg) or bate(b, caixas) or any(_seg_no_retangulo(s_[0], s_[1], b) for s_ in fixas)
                   for b in bx):
            continue
        af = fd.AFASTAMENTO_TEXTO_LAJE_MM * mm                  # textos afastados das linhas (22/11)
        todo = (min(b[0] for b in bx), min(b[1] for b in bx), max(b[2] for b in bx), max(b[3] for b in bx))
        meio = ((todo[0] + todo[2]) / 2, (todo[1] + todo[3]) / 2)
        donos = [c for c in contornos if pg.ponto_no_poligono(meio, c) != pg.FORA]

        def dentro(dx, dy, todo=todo, donos=donos):
            return not donos or any(_cabe_no_contorno((todo[0] + dx, todo[1] + dy, todo[2] + dx, todo[3] + dy), c) for c in donos)
        melhor = _posicao_livre_mais_perto(bx, ocupado, lin, af, bate, dentro=dentro)
        if melhor is None:
            continue
        for g in grupo:
            g.anotacao.pontos = [(p[0] + melhor[1], p[1] + melhor[2]) for p in g.anotacao.pontos]


def _afastar_nome_do_pilar_das_faixas(objetos, escala: int, mm: float) -> None:
    """D-4330: a faixa do capitel pode ser mais estreita que o nome do pilar, e a barra dela não tem como desviar dele. O nome vai para o
    lugar livre mais perto, sem linha nem texto por cima (a linha clara da cubeta pode)."""
    from estructo.desenho import ferro_desenho as fd
    barras = [_reta(o.ferro) for o in objetos if o.ferro is not None and getattr(o.ferro, "no_capitel", False)]
    nomes = [o.anotacao for o in objetos if o.nivel == N_ROTULO and o.anotacao is not None and o.anotacao.tipo == "Texto"]
    cruzados = [a for a in nomes if any(_seg_no_retangulo(p, q, _caixa_da_anotacao(a, mm)) for p, q in barras)]
    if not cruzados:
        return
    linhas, caixas = [], []
    for o in objetos:
        if o.ferro is not None and not o.ferro.so_relacao:
            segs, cxs = _geometria_desenhada(fd.representacao(o.ferro, escala, fd.FORMATO_LAJE), mm)
            linhas += segs
            caixas += cxs
        elif o.primitiva is not None and o.nivel != N_ENCHIMENTO and o.primitiva.tipo in ("Linha", "Polilinha"):
            pts = list(o.primitiva.pontos) + ([o.primitiva.pontos[0]] if o.primitiva.fechada else [])
            linhas += list(zip(pts, pts[1:]))
    for a in cruzados:
        ocupado = caixas + [_caixa_da_anotacao(o.anotacao, mm) for o in objetos if o.anotacao is not None and o.anotacao is not a
                            and o.anotacao.tipo == "Texto" and o.anotacao.pontos and o.anotacao.texto]
        livre = _posicao_livre_mais_perto([_caixa_da_anotacao(a, mm)], ocupado, linhas, 0.5 * mm,
                                          lambda r, qs: any(_caixas_se_tocam(r, q) for q in qs))
        if livre is not None:
            a.pontos = [(q[0] + livre[1], q[1] + livre[2]) for q in a.pontos]


def _posicao_livre_mais_perto(bx, ocupado, lin, af, bate, passo=0.05, dentro=None):
    """D-502: o deslocamento (d, dx, dy) da grade de 41 × 41 passos que deixa as caixas `bx` (afastadas `af`) livres de
    `ocupado` e das linhas `lin`, o de menor distância (empate: o primeiro na varredura i, j); None sem posição livre.
    PG.17: as posições em ordem de distância (empate na ordem da varredura), parando na primeira livre: é a mesma que a
    varredura completa escolhia. Só as caixas e linhas que tocam a janela de busca entram no teste (as outras não
    cortam nenhuma posição). `dentro(dx, dy)`: se a posição serve (o nome no contorno da laje)."""
    candidatos = sorted(((math.hypot(i * passo, j * passo), k, i * passo, j * passo)
                         for k, (i, j) in enumerate((i, j) for i in range(-20, 21) for j in range(-20, 21))))
    folga = 20 * passo + af + 1e-6                              # a janela, com folga de arredondamento
    jan = (min(b[0] for b in bx) - folga, min(b[1] for b in bx) - folga,
           max(b[2] for b in bx) + folga, max(b[3] for b in bx) + folga)
    ocup_j = [q for q in ocupado if q[0] <= jan[2] and jan[0] <= q[2] and q[1] <= jan[3] and jan[1] <= q[3]]
    lin_j = [s_ for s_ in lin if min(s_[0][0], s_[1][0]) <= jan[2] and jan[0] <= max(s_[0][0], s_[1][0])
             and min(s_[0][1], s_[1][1]) <= jan[3] and jan[1] <= max(s_[0][1], s_[1][1])]
    for d, _k, dx, dy in candidatos:
        rs = [(b[0] + dx - af, b[1] + dy - af, b[2] + dx + af, b[3] + dy + af) for b in bx]
        if any(bate(r, ocup_j) or any(_seg_no_retangulo(s_[0], s_[1], r) for s_ in lin_j) for r in rs):
            continue
        if dentro is not None and not dentro(dx, dy):
            continue
        return (d, dx, dy)
    return None


def _cotas_do_estribo_aberto(objetos, e, T, alt: float, af: float, mm: float) -> float:
    """D-2547: a medida de cada lado do estribo aberto, junto dele e do lado livre. Devolve o y de baixo do croqui com os textos."""
    from estructo.desenho.fonte_romans import largura_do_texto
    lados, h = e.lados_cm, alt * mm
    ys = [q[1] for q in T]

    def deitado(k, acima, x=None):
        w = largura_do_texto(str(lados[k]), alt) * mm
        xm = (T[k][0] + T[k + 1][0]) / 2 if x is None else x
        objetos.append(_texto(N_FERRO, str(lados[k]), (xm - w / 2, T[k][1] + af if acima else T[k][1] - af - h), alt))

    def em_pe(k, direita):
        w = largura_do_texto(str(lados[k]), alt) * mm
        x = T[k][0] + af + h if direita else T[k][0] - af
        objetos.append(_texto(N_FERRO, str(lados[k]), (x, (T[k][1] + T[k + 1][1]) / 2 - w / 2), alt, math.pi / 2))
    if e.ramos == 1:                    # ponta do U, base, perna e aba
        em_pe(0, True)
        deitado(1, False)
        em_pe(2, False)
        deitado(3, True)
    else:                               # aba, perna, base, perna e aba: as abas se cruzam, o texto fica no trecho de fora
        x = [q[0] for q in T]
        # base de 15 cm ou mais: as abas não passam da outra perna; o texto fica junto da perna de cada uma
        deitado(0, True, (x[0] + x[4]) / 2 if x[0] < x[4] else x[1] - (x[1] - x[0]) / 4)
        em_pe(1, True)
        deitado(2, False)
        em_pe(3, False)
        deitado(4, True, (x[1] + x[5]) / 2 if x[5] > x[1] else x[4] + (x[5] - x[4]) / 4)
    return min(ys) - af - h


def detalhes_dos_estribos(objetos, croquis: dict, escala: int, y_topo: float, x0: float,
                          x1: float | None = None) -> None:
    """O croqui de cada posição de estribo das nervuras abaixo da planta de cisalhamento, na escala 1:20: o
    estribo aberto da D-2547 com a medida de cada lado, ou o de ganchos de 135° (1 ramo =
    grampo vertical; 2 ramos = fechado) com a medida externa ao lado; o hexágono com o número do desenho (o mesmo da planta, pedido do Eng. Rodrigo de 28/11/2026) em cima e a
    descrição do ferro «4x2 N6 ø 5.0 C/13 C=34» embaixo; o título «ESTRIBOS DAS NERVURAS» (ou das faixas maciças, D-2610) com a escala. Só desenho: os
    ferros da relação são as faixas da planta."""
    from estructo.desenho import ferro_desenho as fd
    from estructo.desenho import tipos_ferro as tf
    from estructo.desenho.fonte_romans import largura_do_texto
    from estructo.lajes import nervurada as nv_
    if not croquis:
        return
    mm = escala / 1000.0
    escala_croqui = ESCALA_DETALHE_ESTRIBO
    amp = escala / escala_croqui
    alt = fd._altura("texto.corrente")
    onde = set().union(*(c[2] for c in croquis.values()))
    titulo = (TITULO_ESTRIBOS if onde == {False} else TITULO_ESTRIBOS_FAIXAS if onde == {True} else
              TITULO_ESTRIBOS_AMBOS if onde <= {False, True} else TITULO_ESTRIBOS_SHAFT if len(onde) == 1 else TITULO_ESTRIBOS_TODOS)
    objetos.append(_texto(N_TITULO, titulo, (x0, y_topo - TITULO_MM * mm), TITULO_MM))
    objetos.append(_texto(N_ESCALA, f"(ESCALA 1:{escala_croqui})",
                          (x0, y_topo - (TITULO_MM + 2.2 * ESCALA_MM) * mm), ESCALA_MM))
    r_h = fd.raio_hexagono_mm() * mm
    alto_h = math.sqrt(3.0) * r_h
    topo_hex = y_topo - (TITULO_MM + 2.2 * ESCALA_MM + 4.0) * mm
    topo = topo_hex - alto_h - 2.0 * fd.AFASTAMENTO_TEXTO_MM * mm
    x, fundo = x0 + 4.0 * mm, topo
    for num, (e, desc, _onde) in sorted(croquis.items()):
        h = e.altura_cm / 100.0
        aco = "60A" if e.phi <= 5.0 else "50A"
        aberto = e.forma == nv_.FORMA_ABERTA
        if aberto:                                           # D-2547
            pts = [(q[0] / 100.0, q[1] / 100.0) for q in e.pontos_cm]
        elif e.ramos == 1:
            barra = tf.grampo(h, e.phi, aco)                 # horizontal, ganchos para +y: gira para ficar em pé
            pts = [(-q[1], q[0]) for q in barra.pontos]
        else:
            barra = tf.estribo_retangular(e.largura_cm / 100.0, h, e.phi, aco)
            pts = list(barra.pontos)
        xs, ys = [q[0] for q in pts], [q[1] for q in pts]
        w_desc = largura_do_texto(desc, alt) * mm
        meia = max((max(xs) - min(xs)) * amp / 2, w_desc / 2, r_h)
        if x1 is not None and x > x0 + 4.0 * mm + 1e-9 and x + 2 * meia > x1:      # não cabe na largura da planta: outra fileira
            topo_hex = fundo - ENTRE_ESTRIBOS_MM * mm
            topo, x = topo_hex - alto_h - 2.0 * fd.AFASTAMENTO_TEXTO_MM * mm, x0 + 4.0 * mm
        ox = x + meia - (min(xs) + max(xs)) / 2 * amp           # centro do croqui = centro da descrição
        # o estribo de 2 ramos leva a largura em cima do croqui: o croqui desce o texto e o afastamento, para a largura
        # não encostar no hexágono (P.12d6f, 07/12/2026)
        oy = topo - max(ys) * amp - ((alt + fd.AFASTAMENTO_TEXTO_MM) * mm if e.ramos == 2 or aberto else 0.0)
        T = [(ox + q[0] * amp, oy + q[1] * amp) for q in pts]
        objetos.append(dd.ObjetoDesenho(nivel=N_FERRO, primitiva=Primitiva("Polilinha", T)))
        cx0, cx1 = ox + min(xs) * amp, ox + max(xs) * amp
        cy0, cy1 = oy + min(ys) * amp, oy + max(ys) * amp
        af = fd.AFASTAMENTO_TEXTO_MM * mm
        if aberto:
            cy0 = _cotas_do_estribo_aberto(objetos, e, T, alt, af, mm)
        txt = f"{e.altura_cm}"          # a altura externa, em pé, do lado sem ganchos (à direita)
        w = largura_do_texto(txt, alt) * mm
        if not aberto:
            objetos.append(_texto(N_FERRO, txt, (cx1 + af + alt * mm, (cy0 + cy1) / 2 - w / 2), alt, math.pi / 2))
        if e.ramos == 2 and not aberto:
            txt = f"{e.largura_cm}"
            w = largura_do_texto(txt, alt) * mm
            objetos.append(_texto(N_FERRO, txt, ((cx0 + cx1) / 2 - w / 2, cy1 + af), alt))
        xm = (cx0 + cx1) / 2
        objetos.append(dd.ObjetoDesenho(nivel=N_NUMERO, primitiva=fd.simbolo_hexagono(xm, topo_hex, mm)))
        txt = str(num)
        w = largura_do_texto(txt, alt) * mm
        objetos.append(_texto(N_NUMERO, txt, (xm - w / 2, topo_hex - alto_h / 2 - alt * mm / 2), alt))
        objetos.append(_texto(N_FERRO, desc, (xm - w_desc / 2, cy0 - af - alt * mm), alt))
        fundo = min(fundo, cy0 - af - alt * mm)
        x = xm + meia + ENTRE_ESTRIBOS_MM * mm


TITULO_BORDA_LIVRE = "BORDA LIVRE"
TITULO_BORDA_LIVRE_FURO = "BORDA LIVRE E FACES DO FURO"
U_CHAMADA_MM = 8.0                   # mm de papel da ponta do U até a base da chamada, fora da laje
ESCALA_DETALHE_BORDA = 25            # como os croquis dos estribos e o reforço do shaft


def _u_do_furo(pos) -> bool:
    return any(getattr(fx, "face_do_furo", False) for fx in pos.faixas)


def _chave_marca(pos) -> tuple:
    """A chave da marca na planta: face, bitola, trechos e retornos. L.7c4b (D-1141): o U das faces do furo, que só
    está na relação, tem uma marca só nas duas faces (o da face de coordenada maior é o espelho do da menor)."""
    trechos, ret = tuple(pos.trechos), tuple(getattr(pos, "retornos", (0, 0)))
    if _u_do_furo(pos) and ret[1] and not ret[0]:
        trechos, ret = trechos[::-1], ret[::-1]
    # VI.10e5 (D-2914): as barras de comprimento variável só dividem a marca com as mesmas barras
    varia = tuple(tuple(round(b - a, 2) for _t, a, b in f.barras) for f in pos.faixas if getattr(f, "variavel", False) and f.barras)
    return (pos.face, pos.bitola, trechos, ret, *varia)


def _croqui_borda_livre(croquis: dict, lp, pos, marcas: dict) -> None:
    """Guarda, pela marca das barras da borda, o U que elas acompanham (a primeira posição de cima com retorno e a
    mesma bitola) e a laje: dados do corte do detalhe típico (L.10n5, D-504 item 10)."""
    chave_b = (pos.face, pos.bitola, tuple(pos.trechos), (0, 0))
    mb = marcas.get(chave_b)
    if mb is None:
        return
    linhas = []                       # (ponto da linha das barras, meio delas): uma por faixa (L.7c4b: duas faces)
    for fb in pos.faixas:
        (e0, e1) = fb.eixo
        linhas.append((e0, ((e0[0] + e1[0]) / 2, (e0[1] + e1[1]) / 2)))

    def acompanha(q):
        """O U `q` termina na linha destas barras e a faixa dele cobre o meio delas."""
        if q.direcao == pos.direcao or not any(getattr(q, "retornos", (0, 0))):
            return False
        k = 0 if q.direcao == "x" else 1                      # coordenada ao longo do U
        for fx in q.faixas:
            pontas = [pt[k] for pt in fx.eixo]
            lo, hi = sorted((fx.inicio[1 - k], fx.fim[1 - k]))
            for e0, meio in linhas:
                if any(abs(t - e0[k]) < 1e-6 for t in pontas) and lo - 0.2 <= meio[1 - k] <= hi + 0.2:
                    return True
        return False
    us = [q for q in lp.armacao.posicoes if acompanha(q)]
    if not us:
        return
    u = us[0]
    perna = u.trechos[0] if u.retornos[0] else u.trechos[2]
    volta = u.retornos[0] or u.retornos[1]
    mu = marcas.get(_chave_marca(u))
    if mu is not None and _u_do_furo(u):
        # L.7c4b: o U das faces do furo só está aqui (na planta, só na relação): o detalhe leva a quantidade, somada
        # nas duas faces (os dois U espelhados têm a mesma marca)
        mu = (mu, sum(q.quantidade for q in us if _u_do_furo(q) and marcas.get(_chave_marca(q)) == mu))
    if mb in croquis:                   # as mesmas barras em outro U: o croqui lista todos os U
        if mu is not None and mu not in croquis[mb][4]:
            croquis[mb][4].append(mu)
        return
    # L.10n7b (D-507): o U curto da maciça (grampo) tem a aba de cima com comprimento próprio; o negativo da nervurada
    # segue além do corte (0)
    topo = u.trechos[1] if u.papel == am.PAPEL_U_BORDA_LIVRE else 0
    croquis[mb] = (lp.painel.h, perna, volta, pos.bitola, [mu] if mu is not None else [], pos.quantidade,
                   pos.comprimento_cm, topo)


def detalhes_da_borda_livre(objetos, croquis: dict, escala: int, y_topo: float, x0: float,
                            titulo: str = TITULO_BORDA_LIVRE) -> None:
    """O detalhe típico da borda livre abaixo da planta negativa, 1:25 (NBR 6118, 20.2 e figura 20.1; pedido do Eng.
    Rodrigo de 28/11/2026): o corte da ponta da laje (contorno de fôrma), o U do negativo que dobra para baixo e volta
    para dentro, as 2 barras nos cantos do U (círculos), as medidas da perna e do retorno e, embaixo, «N.. (U)» e a
    descrição das barras «2 N7 ø 8 C=180». As barras são da relação (planta: `so_relacao`)."""
    from estructo.desenho import ferro_desenho as fd
    from estructo.desenho.ferros import texto_bitola
    from estructo.desenho.fonte_romans import largura_do_texto
    mm = escala / 1000.0
    amp = escala / ESCALA_DETALHE_BORDA
    alt = fd._altura("texto.corrente")
    af = fd.AFASTAMENTO_TEXTO_MM * mm
    objetos.append(_texto(N_TITULO, titulo, (x0, y_topo - TITULO_MM * mm), TITULO_MM))
    objetos.append(_texto(N_ESCALA, f"(ESCALA 1:{ESCALA_DETALHE_BORDA})",
                          (x0, y_topo - (TITULO_MM + 2.2 * ESCALA_MM) * mm), ESCALA_MM))
    topo = y_topo - (TITULO_MM + 2.2 * ESCALA_MM + 6.0) * mm
    if any(v[7] for v in croquis.values()):  # L.10n7b: o grampo leva a aba de cima cotada: uma linha a mais
        topo -= 1.6 * alt * mm
    x = x0 + 4.0 * mm
    for mb, (h, perna, volta, phi, mu, qtd, c_cm, aba_topo) in sorted(croquis.items()):
        c = (h - perna / 100.0) / 2                                 # cobrimento: perna = h − 2c
        larg = volta / 100.0 + 0.25                                 # o corte mostra o retorno e mais 25 cm de laje
        desc = f"{qtd} N{mb} ø {texto_bitola(phi)} C={c_cm}"
        w_desc = largura_do_texto(desc, alt) * mm
        L = max(larg * amp, w_desc)
        ox, oy = x, topo - h * amp                                   # canto de baixo, à esquerda, do corte
        xd = ox + L                                                  # a face da borda livre, à direita
        Q = lambda u, v: (xd - u * amp, oy + v * amp)                # u: da face para dentro; v: de baixo para cima
        objetos.append(dd.ObjetoDesenho(nivel=N_FORMA, primitiva=Primitiva(
            "Polilinha", [(xd - L, oy + h * amp), Q(0, h), Q(0, 0), (xd - L, oy)])))
        inicio = Q(c + aba_topo / 100.0, h - c) if aba_topo else (xd - L, Q(0, h - c)[1])
        U = [inicio, Q(c, h - c), Q(c, c), Q(c + volta / 100.0, c)]
        objetos.append(dd.ObjetoDesenho(nivel=N_FERRO, primitiva=Primitiva("Polilinha", U)))
        r = max(phi / 1000.0 * amp, 0.4 * mm)
        for v in (h - c - phi / 2000.0 - r / amp, c + phi / 2000.0 + r / amp):
            ctr = Q(c + phi / 2000.0 + r / amp, v)
            objetos.append(dd.ObjetoDesenho(nivel=N_FERRO, primitiva=Primitiva("Círculo", [ctr], raio=r)))
        # medidas: a perna ao lado de fora (à direita) e o retorno embaixo; «N.. (U)» em cima do trecho de cima
        t = f"{perna}"
        w = largura_do_texto(t, alt) * mm
        objetos.append(_texto(N_FERRO, t, (xd + af + alt * mm, oy + h * amp / 2 - w / 2), alt, math.pi / 2))
        t = f"{volta}"
        w = largura_do_texto(t, alt) * mm
        xm = (Q(c, 0)[0] + Q(c + volta / 100.0, 0)[0]) / 2
        objetos.append(_texto(N_FERRO, t, (xm - w / 2, oy - af - alt * mm), alt))
        sobe = 0.0
        if aba_topo:                    # a aba de cima do grampo, cotada em cima dela, fora do corte
            t = f"{aba_topo}"
            w = largura_do_texto(t, alt) * mm
            xm = (Q(c, 0)[0] + Q(c + aba_topo / 100.0, 0)[0]) / 2
            objetos.append(_texto(N_FERRO, t, (xm - w / 2, oy + h * amp + af), alt))
            sobe = 1.6 * alt * mm
        if mu:
            t = ", ".join(f"{m[1]} N{m[0]}" if isinstance(m, tuple) else f"N{m}"
                          for m in sorted(mu, key=lambda m: m[0] if isinstance(m, tuple) else m)) + " (U)"
            w = largura_do_texto(t, alt) * mm
            objetos.append(_texto(N_FERRO, t, (xd - L / 2 - w / 2, oy + h * amp + af + sobe), alt))
        objetos.append(_texto(N_FERRO, desc, (xd - L / 2 - w_desc / 2, oy - 2 * af - 2.6 * alt * mm), alt))
        x = xd + 4 * alt * mm + AFASTA_DETALHE_MM * mm


def ferros_das_nervuras(lp, face: str, proxima: int, escala: int) -> tuple[list, int]:
    """S.5 (pedido de 22/11/2026): os ferros das nervuras transversais dos shafts e o reforço das aberturas da laje
    treliçada processada `lp`. Positiva (INFERIOR): as barras de baixo de cada nervura (os estribos vão na planta
    de cisalhamento, D-2546). Negativa (SUPERIOR): as barras de cima de cada nervura e o reforço das faces
    da abertura na capa. Marcas a partir de `proxima` + 1; devolve os objetos e a última marca."""
    from estructo.desenho import ferro_desenho as fd
    from estructo.desenho.fonte_romans import largura_do_texto
    from estructo.lajes import aberturas as ab
    mm = escala / 1000.0
    objetos: list = []
    marcas: dict = {}

    def marca(chave):
        nonlocal proxima
        if chave not in marcas:
            proxima += 1
            marcas[chave] = proxima
        return marcas[chave]

    def aco(phi):
        return "50A" if phi > 5.0 else "60A"
    for a in getattr(lp, "nervuras_armadas", ()) or ():
        k = 0 if a.direcao == "y" else 1               # coordenada transversal da nervura
        c = (min(q[k] for q in a.retangulo) + max(q[k] for q in a.retangulo)) / 2
        u0 = min(q[1 - k] for q in a.retangulo)
        u1 = max(q[1 - k] for q in a.retangulo)
        e = (a.c_barra_cm / 100.0 - (u1 - u0)) / 2

        def pt(u, t):
            return (t, u) if a.direcao == "y" else (u, t)
        n, phi = (a.n_inf, a.phi_inf) if face == dm.INFERIOR else (a.n_sup, a.phi_sup)
        # zonas da nervura além do shaft (fora das barras de reforço das faces dele): a chamada das barras numa delas,
        # pelo lado de fora (oposto ao shaft), espelhada entre as duas nervuras
        sg = ab.lado_de_fora(a, getattr(lp, "vazios_laje", ()))
        v_lo, v_hi = ab.extensao_do_vazio(a, getattr(lp, "vazios_laje", ()))
        z_hi = (max(v_hi + 0.10, u0), u1 + e)
        z_lo = (u0 - e, min(v_lo - 0.10, u1))
        z_barra = z_hi if sg < 0 else z_lo
        cs = sorted({v.coord for v in lp.trelicada.vigotas})

        def no_vao(zona):
            """O meio do vão entre duas vigotas mais perto do meio da zona (a chamada em duas linhas cabe ali)."""
            m = (max(zona[0], u0) + min(zona[1], u1)) / 2
            meios = [(p0 + p1) / 2 for p0, p1 in zip(cs, cs[1:]) if zona[0] <= (p0 + p1) / 2 <= zona[1]
                     and u0 <= (p0 + p1) / 2 <= u1]
            return min(meios, key=lambda x: abs(x - m)) if meios else m
        alt = fd._altura("texto.corrente")
        alto = 2.6 * alt * mm                       # duas linhas e a entrelinha
        barra = Ferro(pontos=[pt(u0 - e, c), pt(u1 + e, c)], bitola=phi, aco=aco(phi),
                      marca=marca(("long", face, phi, a.c_barra_cm)), quantidade=n, comprimento_cm=a.c_barra_cm,
                      arcos=[])
        # chamada horizontal em duas linhas («2 N1 ø 8» / «C=220»), do lado de fora (oposto ao shaft); no negativo
        # só a posição «N3» (o reforço do shaft vai completo no detalhe ampliado, pedido de 22/11/2026 13h29)
        barra.chamada_so_marca = face == dm.SUPERIOR
        if barra.chamada_so_marca:
            alto = 1.0 * alt * mm
        larg_b = (largura_do_texto(f"N{barra.marca}", alt) if barra.chamada_so_marca else
                  max(largura_do_texto(f"{n} N{barra.marca} ø {phi:g}", alt),
                      largura_do_texto(f"C={a.c_barra_cm}", alt))) * mm
        fora = c + sg * a.b / 2                    # a chamada fica do lado de fora (oposto ao shaft)
        ub = no_vao(z_barra)
        if face == dm.INFERIOR and getattr(lp, "transversais", ()):
            # CT.6: ao longo da barra, no meio dela e do lado do shaft; do outro lado passam as transversais dos blocos,
            # cada uma com a chamada dela, e os nomes das vigotas
            barra.lado_chamada_laje = sg if a.direcao == "y" else -sg
        elif barra.chamada_so_marca:
            # na negativa, a posição «N3» paralela à barra, junto dela (pedido de 22/11/2026 13h39 Cuiabá)
            barra.meio_chamada = list(pt(ub, c))
        elif a.direcao == "y":
            barra.chamada = [fora + sg * (1.5 * mm + larg_b / 2), ub + alto / 2]
        else:
            barra.chamada = [ub, fora + (1.5 * mm + alto if sg > 0 else -1.5 * mm)]
        objetos.append(dd.ObjetoDesenho(nivel=N_FERRO, ferro=barra))
    if face == dm.SUPERIOR:
        for r in getattr(lp, "reforcos_aberturas", ()) or ():
            (xa, ya), (xb, yb) = r.eixo
            f = Ferro(pontos=[(xa, ya), (xb, yb)], bitola=r.phi, aco=aco(r.phi),
                      marca=marca(("reforco", r.phi, r.c_cm)), quantidade=r.n, comprimento_cm=r.c_cm, arcos=[])
            # na planta, só a posição «N4» do lado de fora da abertura (pedido de 22/11/2026 13h29 Cuiabá); as
            # informações completas ficam no detalhe ampliado do shaft, abaixo da planta
            f.chamada_so_marca = True
            alt = fd._altura("texto.corrente")
            alto = 1.0 * alt * mm
            larg = largura_do_texto(f"N{f.marca}", alt) * mm
            if r.direcao == "x":
                f.chamada = [(xa + xb) / 2, ya + (1.5 * mm + alto if r.face == "y1" else -1.5 * mm)]
            else:
                f.chamada = [xa + (1.5 * mm + larg / 2 if r.face == "x1" else -1.5 * mm - larg / 2),
                             (ya + yb) / 2 + alto / 2]
            objetos.append(dd.ObjetoDesenho(nivel=N_FERRO, ferro=f))
    return objetos, proxima


def ferros_das_transversais(lp, proxima: int, escala: int, marcas: dict, textos: list,
                            vizinhas=()) -> tuple[list, int, dict]:
    """CT.4 (D-2543): as barras de baixo das nervuras transversais dos blocos com calha na planta de montagem, como as da
    nervurada (D-500): a barra de uma nervura e a faixa da primeira à última. A chamada corre ao longo do
    ferro (pedido do Eng. Rodrigo, 22/12/2026), na nervura e do lado em que não encosta nos `textos` já postos (caixas em
    m, que ganham as novas) nem em outra barra; centrada nele, com a medida do trecho reto do outro lado; a linha da
    faixa fica no meio de uma fileira de blocos. As barras com menos fileiras à disposição (as cortadas pelo shaft) escolhem primeiro. `marcas`: as já dadas na planta (barras iguais de outra laje dividem a marca). Devolve os objetos, a última
    marca e {objeto: 1ª e última barra} (3D). `vizinhas`: os ferros das transversais das outras lajes já desenhados; a barra
    não fica na mesma linha de uma delas (as duas em sequência parecem um ferro só, CT.5)."""
    from estructo.desenho import ferro_desenho as fd
    from estructo.desenho.fonte_romans import largura_do_texto
    from estructo.lajes.nervurada import DESLOCAMENTO_VIZINHA
    mm = escala / 1000.0
    alt = fd._altura("texto.corrente")
    objetos, distribuicao, a_por = [], {}, []
    cs = sorted({v.coord for v in lp.trelicada.vigotas})
    fileiras = [(p + q) / 2 for p, q in zip(cs, cs[1:])]
    if fileiras:                                   # e as fileiras das bordas, entre a última vigota e a viga
        fileiras = [2 * cs[0] - fileiras[0], *fileiras, 2 * cs[-1] - fileiras[-1]]
    for pos in getattr(lp, "transversais", ()) or ():
        if pos.face != dm.INFERIOR:
            continue
        # a dobra de um lado só: a barra do outro lado da viga comum é a mesma, virada na obra
        chave = (pos.face, pos.bitola, tuple(min(pos.trechos, pos.trechos[::-1])))
        if chave not in marcas:
            proxima += 1
            marcas[chave] = proxima
        k = 0 if pos.direcao == "x" else 1
        for faixa in pos.faixas:
            f = _ferro(faixa, pos, lp.painel, (pos.trechos[0] / 100, pos.trechos[2] / 100), marcas[chave], escala)
            a, b = faixa.eixo[0][k], faixa.eixo[1][k]
            folga = 1.3 * alt * mm + 0.1           # meia altura da chamada e a meia largura da viga
            meios = [m for m in fileiras if a + folga < m < b - folga]
            if meios:
                a_por.append((f, faixa, k, a, b, meios))
            ob = dd.ObjetoDesenho(nivel=N_FERRO, ferro=f)
            objetos.append(ob)
            distribuicao[ob.id] = [list(map(float, faixa.inicio)), list(map(float, faixa.fim))]
    # as chamadas ficam dentro da laje, sem cruzar as vigas dos lados
    x0, y0, x1, y1 = lp.painel.x0, lp.painel.y0, lp.painel.x1, lp.painel.y1
    if a_por:
        longe = 100.0
        textos += ([(x0 - longe, y0, x0 + 0.1, y1), (x1 - 0.1, y0, x1 + longe, y1)] if a_por[0][2] == 1 else
                   [(x0, y0 - longe, x1, y0 + 0.1), (x0, y1 - 0.1, x1, y1 + longe)])
    com_lugar = {id(q[0]) for q in a_por}
    textos += caixas_dos_textos([o for o in objetos if id(o.ferro) not in com_lugar], escala)
    for q in a_por:
        _linha_da_faixa(*q, mm, textos)
    a_por.sort(key=lambda q: (len(q[5]), q[1].quantidade))
    for q in a_por:
        barras = [_limites(o.ferro.pontos) for o in objetos if o.ferro is not q[0]]
        _textos_da_transversal(*q[:5], alt, mm, largura_do_texto, textos, barras, [_reta(g) for g in vizinhas],
                               DESLOCAMENTO_VIZINHA * lp.nervura_do_bloco.b)
        textos += caixas_dos_textos([o for o in objetos if o.ferro is q[0]], escala)
    return objetos, proxima, distribuicao


def ferros_das_tiras(lp, proxima: int, escala: int, marcas: dict) -> tuple[list, int]:
    """CT.9 (D-2545): as barras de baixo das tiras maciças ao lado dos shafts, uma linha por tira, no meio dela, só com a
    posição («N3»), centrada e do lado de fora do shaft: ao lado passam as vigotas e as nervuras transversais, e as informações
    completas ficam no detalhe ampliado do shaft (`detalhes_dos_shafts`), como o reforço da negativa."""
    mm = escala / 1000.0
    from estructo.desenho import ferro_desenho as fd
    alto = fd._altura("texto.corrente") * mm
    objetos = []
    for t in getattr(lp, "tiras_do_shaft", ()) or ():
        pos = t.posicao
        chave = ("tira", pos.bitola, pos.por_nervura, tuple(pos.trechos))
        if chave not in marcas:
            proxima += 1
            marcas[chave] = proxima
        a, b = pos.faixas[0].eixo
        f = Ferro(pontos=[a, b], bitola=pos.bitola, aco="50A", marca=marcas[chave], quantidade=pos.por_nervura,
                  comprimento_cm=pos.comprimento_cm, arcos=[], chamada_so_marca=True)
        fora = _depois_do_shaft(t, lp)
        if pos.direcao == "x":
            f.chamada = [(a[0] + b[0]) / 2, a[1] + (1.5 * mm + alto if fora else -1.5 * mm)]
        else:
            larg = largura_do_texto_mm(f"N{f.marca}", fd._altura("texto.corrente")) * mm
            f.chamada = [a[0] + (1.5 * mm + larg / 2) * (1 if fora else -1), (a[1] + b[1]) / 2 + alto / 2]
        objetos.append(dd.ObjetoDesenho(nivel=N_FERRO, ferro=f))
    return objetos, proxima


def _shaft_da_tira(t, lp):
    """O shaft da laje `lp` mais perto da tira `t` (entre os centros)."""
    k = 0 if t.direcao == "x" else 1

    def longe(v):
        s, c = [q[k] for q in v], [q[1 - k] for q in v]
        return math.dist((min(s) + max(s), min(c) + max(c)), (sum(t.vao), sum(t.tira)))
    return min(getattr(lp, "vazios_laje", ()) or (), key=longe, default=None)


def _depois_do_shaft(t, lp) -> bool:
    """A tira fica do lado de coordenada maior do shaft dela (acima, ou à direita)?"""
    v = _shaft_da_tira(t, lp)
    k = 1 if t.direcao == "x" else 0
    return v is None or sum(t.tira) >= min(q[k] for q in v) + max(q[k] for q in v)


def caixas_dos_textos(objetos, escala: int) -> list[tuple]:
    """As caixas (x0, y0, x1, y1), m, dos textos dos ferros de `objetos`."""
    from estructo.desenho import ferro_desenho as fd
    return [_limites(_caixa_texto(t, escala / 1000.0, True)) for o in objetos if o.ferro is not None
            for t in fd.representacao(o.ferro, escala, formato=fd.FORMATO_LAJE).textos]


def _limites(pts) -> tuple:
    return min(q[0] for q in pts), min(q[1] for q in pts), max(q[0] for q in pts), max(q[1] for q in pts)


def _sobrepostas(cx, caixas) -> int:
    return sum(cx[0] < q[2] and q[0] < cx[2] and cx[1] < q[3] and q[1] < cx[3] for q in caixas)


def _linha_da_faixa(f, faixa, k: int, a: float, b: float, meios, mm: float, textos) -> None:
    """A linha da faixa do ferro `f` no meio da fileira de blocos mais perto de 1/4 da barra em que o texto dela não
    encosta nos `textos`. Reserva o lugar do texto e da linha."""
    from estructo.desenho import ferro_desenho as fd
    from estructo.desenho.fonte_romans import largura_do_texto
    if faixa.quantidade < 2:
        return
    t0, t1 = faixa.inicio[1 - k], faixa.fim[1 - k]

    def caixas(m):
        f.faixa[0], f.faixa[1] = ([m, t0], [m, t1]) if k == 0 else ([t0, m], [t1, m])
        return [_limites(_caixa_texto(t, mm, True)) for t in
                fd.representacao(f, round(mm * 1000), formato=fd.FORMATO_LAJE).textos if t.texto.startswith("(")]
    # e que fica fora da chamada, centrada na barra
    cham = (largura_do_texto(fd.texto_chamada(f, formato=fd.FORMATO_LAJE), fd._altura("texto.corrente")) + 4.0) * mm
    u = min(meios, key=lambda m: (sum(_sobrepostas(c, textos) for c in caixas(m)),
                                  cham <= b - a and abs(m - (a + b) / 2) < cham / 2, abs(m - (a + 0.25 * (b - a)))))
    textos += caixas(u)
    textos.append(_limites([(q[0] + s_ * mm, q[1] + s_ * mm) for q in f.faixa[:2] for s_ in (-1.0, 1.0)]))


def _textos_da_transversal(f, faixa, k: int, a: float, b: float, alt: float, mm: float, largura, textos,
                         barras=(), vizinhas=(), desvio: float = 0.0) -> None:
    """Põe no ferro `f` (nervura transversal, ao longo do eixo `k`) a chamada paralela a ele e, do outro lado, a medida do
    trecho reto, as duas centradas na barra (Eng. Rodrigo, 22/12/2026). Escolhe a nervura da barra desenhada e o lado da
    chamada: o lugar que menos encosta nos `textos` e, depois, nas outras `barras`. Antes de tudo, fora da linha das retas
    `vizinhas` que chegam à ponta dela; sem nervura livre, a barra se desloca `desvio` dentro da nervura (Eng. Rodrigo,
    22/11/2026, na nervurada)."""
    from estructo.desenho import ferro_desenho as fd

    def pt(u, t):
        return (u, t) if k == 0 else (t, u)

    def caixa(u, meia, t, lado, fim_mm):           # texto ao longo da barra, a até `fim_mm` dela; lado +1 = acima / à esquerda
        s_ = lado if k == 0 else -lado
        return _limites([pt(u - meia, t + s_ * 0.3 * mm), pt(u + meia, t + s_ * fim_mm * mm)])
    af = fd.AFASTAMENTO_TEXTO_LAJE_MM
    cham = fd.texto_chamada(f, formato=fd.FORMATO_LAJE)
    uma = largura(cham, alt) * mm <= b - a
    i = cham.find(" C/")
    meia = (largura(cham, alt) if uma else max(largura(cham[:i], alt), largura(cham[i + 1:], alt))) * mm / 2 + mm
    fim = af + alt * (1.0 if uma else 2.6) + 1.0
    t0, t1 = sorted((faixa.inicio[1 - k], faixa.fim[1 - k]))
    n = faixa.quantidade
    nervuras = [t0 + (t1 - t0) * j / (n - 1) for j in range(n)] if n > 1 else [t0]
    atual = faixa.eixo[0][1 - k]
    normal = -1.0 if len(f.pontos) > 2 else 1.0    # o lado oposto às dobras, como nas outras barras da planta
    u, w = (a + b) / 2, largura(str(round((b - a) * 100)), alt) * mm / 2
    melhor = None

    def em_sequencia(t) -> bool:
        return any(abs(p[1 - k] - t) < desvio / 2 and abs(q[1 - k] - t) < desvio / 2 and
                   max(a, min(p[k], q[k])) - min(b, max(p[k], q[k])) < FOLGA_PONTAS_ALINHADAS_MM * mm for p, q in vizinhas)
    livres = [t for t in nervuras if not em_sequencia(t)] or [t + desvio for t in nervuras]
    for t in livres:
        for lado in (normal, -normal):
            cx, med = caixa(u, meia, t, lado, fim), caixa(u, w, t, -lado, af + alt)
            custo = (_sobrepostas(cx, textos) + (len(f.pontos) > 2 and _sobrepostas(med, textos)),
                     _sobrepostas(cx, barras), round(abs(t - atual), 6), lado != normal)
            if melhor is None or custo < melhor[0]:
                melhor = (custo, t, lado)
    _custo, t, lado = melhor
    f.pontos = [pt(p[k], t) if abs(p[1 - k] - atual) < 1e-9 else pt(p[k], p[1 - k] + t - atual) for p in f.pontos]
    f.meio_chamada, f.meio_reta, f.lado_chamada_laje = list(pt(u, t)), list(pt(u, t)), lado


FOLGA_TITULO_VIGA_MM = 1.5         # folga em volta do título da viga contra ferros, faixas e textos
PASSO_TITULO_VIGA_MM = 0.5
FOLGA_TITULO_FORMA_MM = 0.5        # folga do título da viga contra as faces das outras vigas e dos pilares


def _deslocar_titulos_das_vigas(objetos, grupos, ferros, escala, mm, niveis_texto=()) -> None:
    """O título da viga (nome e dimensão) anda ao longo da face da viga até sair de cima de ferros, dobras, faixas e
    textos de armação (pedido do Eng. Rodrigo, 22/11/2026: deslocar ao longo da face resolve todos os casos). Fica
    dentro do comprimento da viga; sem posição livre, fica onde estava. `niveis_texto`: outros níveis de texto a evitar
    (os tipos das vigotas da treliçada)."""
    from estructo.desenho import ferro_desenho as fd
    segs, caixas = [], []
    for f in ferros:
        r = fd.representacao(f, escala, formato=fd.FORMATO_LAJE)
        for pr in list(r.eixo) + list(r.faixa):
            if pr.tipo in ("Linha", "Polilinha"):
                pts = [tuple(p) for p in pr.pontos]
                segs += list(zip(pts, pts[1:]))
            elif pr.tipo in ("Círculo", "Arco"):
                (cx, cy), rr = pr.pontos[0], pr.raio
                caixas.append([(cx - rr, cy - rr), (cx + rr, cy - rr), (cx + rr, cy + rr), (cx - rr, cy + rr)])
        caixas += [_caixa_texto(t, mm, True) for t in r.textos]
    for o in objetos:                                        # títulos de pilares e da laje já postos
        a = getattr(o, "anotacao", None)
        if a is not None and a.tipo == "Texto" and (o.nivel in (N_ROTULO, N_NOME) or o.nivel in niveis_texto):
            caixas.append(_caixa_texto(a, mm, False))
    for cx in caixas:
        segs += list(zip(cx, cx[1:] + cx[:1])) + [(cx[0], cx[2]), (cx[1], cx[3])]
    # P.12d6f (07/12/2026): e as linhas da fôrma (faces das outras vigas e dos pilares): o título começava sobre a viga
    # que chega no canto (V1 do reservatório sobre a V3)
    # (a face da própria viga fica a AFASTA_TITULO_VIGA_MM, fora da folga menor destas)
    segs_forma = []
    for o in objetos:
        pr = getattr(o, "primitiva", None)
        if pr is not None and o.nivel in (N_FORMA, N_PILAR) and pr.tipo in ("Linha", "Polilinha") \
                and len(pr.pontos) >= 2:
            pts = [tuple(p) for p in pr.pontos] + ([tuple(pr.pontos[0])] if pr.fechada else [])
            segs_forma += list(zip(pts, pts[1:]))
    for g in grupos:
        ang = g["ang"]
        c, s_ = math.cos(ang), math.sin(ang)
        ox, oy = g["origem"]

        def local(p):
            dx, dy = p[0] - ox, p[1] - oy
            return (dx * c + dy * s_) / mm, (-dx * s_ + dy * c) / mm          # mm de papel

        locs = [(local(p), local(q)) for p, q in segs]
        locs_f = [(local(p), local(q)) for p, q in segs_forma]
        w = g["total"]
        h = max(hh for _t, hh, _r in g["partes"])
        fo = FOLGA_TITULO_VIGA_MM
        us = [local(p)[0] for p in g["eixo"]] or [0.0, w]
        umin, umax = min(us), max(us)

        def procurar():
            # só o que passa na altura do título (a planta das protendidas tem milhares de linhas; VI.10e9)
            perto, perto_f = ([(p, q) for p, q in ls if min(p[1], q[1]) <= h + fl + 1e-6 and max(p[1], q[1]) >= -fl - 1e-6]
                              for ls, fl in ((locs, fo), (locs_f, FOLGA_TITULO_FORMA_MM)))

            def livre(d):
                u0, u1 = d - fo, d + w + fo
                return not any(_clipa(p, q, u0, u1, -fo, h + fo) for p, q in perto) and \
                    not any(_clipa(p, q, u0, u1, -FOLGA_TITULO_FORMA_MM, h + FOLGA_TITULO_FORMA_MM) for p, q in perto_f)

            if livre(0.0):
                return 0.0
            n = int((umax - umin) / PASSO_TITULO_VIGA_MM) + 1
            for k in range(1, n + 1):
                for d in (k * PASSO_TITULO_VIGA_MM, -k * PASSO_TITULO_VIGA_MM):
                    if umin <= d and d + w <= umax and livre(d):
                        return d
            return None

        escolha = procurar()
        if escolha is None and g["eixo"]:
            # L.7c5: sem lugar do lado de sempre, o título passa para o outro lado da viga (espelhado no eixo dela),
            # se lá houver lugar; senão fica onde estava
            v_eixo = local(g["eixo"][0])[1]                   # o eixo da viga, em mm de papel acima da base do título
            salto = 2 * v_eixo - h                            # a base nova: o topo do texto espelhado no eixo
            locs = [((p[0], p[1] - salto), (q[0], q[1] - salto)) for p, q in locs]
            locs_f = [((p[0], p[1] - salto), (q[0], q[1] - salto)) for p, q in locs_f]
            escolha = procurar()
            if escolha is not None:
                g = dict(g, origem=(ox - s_ * salto * mm, oy + c * salto * mm))
            else:
                locs = [((p[0], p[1] + salto), (q[0], q[1] + salto)) for p, q in locs]
                locs_f = [((p[0], p[1] + salto), (q[0], q[1] + salto)) for p, q in locs_f]
        _colocar_rotulo(objetos, g, escolha or 0.0, mm)


def _ferro(faixa, pos, painel, h_dobra, marca, escala: int = E) -> Ferro:
    """A barra representativa da faixa: trecho reto na planta e as dobras rebatidas (perpendiculares à barra, no
    sentido fixo do TQS), e a faixa de distribuição de face a face cruzando a barra."""
    (xa, ya), (xb, yb) = faixa.eixo
    d = faixa.direcao or pos.direcao
    if pos.papel == nv.PAPEL_BORDA_LIVRE:
        # L.10n5 (D-504 item 10): as 2 barras dos cantos do U ao longo da borda livre: só na relação (a planta não as
        # desenha; ficam no detalhe típico «BORDA LIVRE» abaixo dela, decisão de 28/11/2026)
        cx, cy = (painel.x0 + painel.x1) / 2, (painel.y0 + painel.y1) / 2
        dx, dy = (0.05 * math.copysign(1.0, cx - xa), 0.0) if d == "y" else (0.0, 0.05 * math.copysign(1.0, cy - ya))
        # chamada numa linha do lado de FORA da laje, além da borda (1 mm de papel = os 5 cm do recuo a 1:50; lá não há texto de ferro); normal de leitura
        # é +y na barra em x e −x na barra em y
        from estructo.desenho import ferro_desenho as fd
        fora_acima = (dy < 0) if d == "x" else (dx > 0)
        abaixo = (-(fd.AFASTAMENTO_TEXTO_LAJE_MM + 1.0) if fora_acima
                  else fd.AFASTAMENTO_TEXTO_LAJE_MM + fd._altura("texto.corrente") + 1.0)
        return Ferro(pontos=[(xa + dx, ya + dy), (xb + dx, yb + dy)], bitola=pos.bitola,
                     aco="50A" if pos.bitola > 5.0 else "60A", marca=marca, quantidade=faixa.quantidade,
                     tipo="generico", comprimento_cm=pos.comprimento_cm, chamada_abaixo_mm=abaixo,
                     so_relacao=True, arcos=None if pos.bitola >= BITOLA_COM_ARCO else [])
    # lado das dobras na planta, fixo como no TQS (L_3_14/L_3_15; Eng. Rodrigo, 21/11/2026): positiva com o U para cima
    # na barra horizontal e para a esquerda na vertical; negativa ao contrário (para baixo e para a direita)
    cx, cy = (painel.x0 + painel.x1) / 2, (painel.y0 + painel.y1) / 2
    positiva = pos.face != dm.SUPERIOR
    if d == "x":
        sg = 1.0 if positiva else -1.0
        perna = [(0.0, sg * h_dobra[0]), (0.0, sg * h_dobra[1])]
    else:
        sg = -1.0 if positiva else 1.0
        perna = [(sg * h_dobra[0], 0.0), (sg * h_dobra[1], 0.0)]
    if getattr(faixa, "obliqua", False):
        # TR.2b (09/12/2026): barra perpendicular ao chanfro: as dobras perpendiculares à barra, do mesmo lado que
        # teriam na barra alinhada aos eixos
        L_ = math.dist((xa, ya), (xb, yb)) or 1.0
        wx, wy = (xb - xa) / L_, (yb - ya) / L_
        q = (-wy, wx)
        ref = perna[0] if any(perna[0]) else perna[1]
        if q[0] * ref[0] + q[1] * ref[1] < 0:
            q = (wy, -wx)
        perna = [(q[0] * h_dobra[0], q[1] * h_dobra[0]), (q[0] * h_dobra[1], q[1] * h_dobra[1])]
    pts = [(xa, ya), (xb, yb)]
    if h_dobra[0] > 0:
        pts.insert(0, (xa + perna[0][0], ya + perna[0][1]))
    if h_dobra[1] > 0:
        pts.append((xb + perna[1][0], yb + perna[1][1]))
    # L.10n5 (D-504): na borda livre a dobra volta para dentro (U), paralela ao trecho reto
    ret = getattr(pos, "retornos", (0, 0))
    L_ = math.dist((xa, ya), (xb, yb)) or 1.0
    ux, uy = (xb - xa) / L_, (yb - ya) / L_
    if ret[0] and h_dobra[0] > 0:
        pts.insert(0, (pts[0][0] + ux * ret[0] / 100, pts[0][1] + uy * ret[0] / 100))
    if ret[1] and h_dobra[1] > 0:
        pts.append((pts[-1][0] - ux * ret[1] / 100, pts[-1][1] - uy * ret[1] / 100))
    # faixa: na outra direção, de face a face, cruzando a barra a 1/4 (principal) ou 3/4 (secundário) do trecho reto;
    # no negativo, a 0,85 do trecho reto a partir da viga (perto da ponta de dentro): a largura da faixa, escrita junto
    # da ponta direita da faixa vizinha, não passa por cima desta (21/11/2026)
    outra = "y" if d == "x" else "x"
    f0, f1 = painel.faces(outra)
    if pos.papel == dm.NEGATIVA_CONTINUIDADE:
        frac = 0.8          # dentro da laje do lado de coordenada maior, fora da viga comum (fatia 3, 22/11/2026)
    elif pos.papel == dm.MALHA_SUPERIOR:
        # FR.5c1 (D-1240): a malha de cima da casa de máquinas cruza como o positivo (corrida de viga a viga)
        frac = 0.7 if pos.direcao == painel.direcao_secundaria else 0.3
    elif pos.face == dm.SUPERIOR:
        dentro_b = math.dist((xb, yb), (cx, cy)) < math.dist((xa, ya), (cx, cy))
        frac = 0.85 if dentro_b else 0.15
        # FR.3b2 (06/12/2026): o negativo de borda que passa do meio da laje (balancim/gancho, reto ≥ 1,40 m) levaria a
        # faixa e a largura «(L)» a 0,85, sobre a chamada das barras da outra direção, que ficam no meio: a faixa fica
        # mais perto da viga (0,3 do trecho reto)
        g0, g1 = painel.faces(d)
        if pos.papel == dm.NEGATIVA_BORDA and math.dist((xa, ya), (xb, yb)) > 0.5 * (g1 - g0):
            frac = 0.7 if not dentro_b else 0.3
    else:
        frac = 0.75 if pos.direcao == painel.direcao_secundaria else 0.25      # também em duas direções
        if not painel.uma_direcao:
            frac = 0.8 if pos.direcao == painel.direcao_secundaria else 0.2
    u = (xa + frac * (xb - xa), ya + frac * (yb - ya))
    nerv = getattr(pos, "por_nervura", 0)
    if nerv:          # nervurada (fatia 6, D-500): a faixa vai da primeira à última nervura do grupo
        k = 1 if d == "x" else 0
        f0, f1 = faixa.inicio[k], faixa.fim[k]
    elif pos.papel in (nv.PAPEL_MACICO, nv.PAPEL_MACICO_NEG, dm.NEGATIVA_PILAR, PAPEL_COLAPSO) or getattr(faixa, "parcial", False):
        # região maciça da nervurada (fatia 8, D-502): a faixa só na largura da região, onde `armar_regioes` a pôs
        k = 1 if d == "x" else 0
        f0, f1 = faixa.inicio[k], faixa.fim[k]
        u = tuple(faixa.inicio)
    elif getattr(faixa, "regiao", ()):       # D-2468: só a parte da largura armada por esta posição, com a cota dela
        f0, f1 = faixa.regiao
    if d == "x":
        ini, fim = (u[0], f0), (u[0], f1)
    else:
        ini, fim = (f0, u[1]), (f1, u[1])
    if getattr(faixa, "obliqua", False):
        ini, fim = tuple(faixa.inicio), tuple(faixa.fim)      # TR.2b: ao longo do chanfro
    if faixa.quantidade == 1:          # uma barra só: a faixa é um ponto (ds.Faixa recusa comprimento com 1 barra)
        fim = ini
    # chamada: ao longo do trecho reto (uma ou duas linhas), centrada nele (ferro_desenho._textos_laje, como o TQS)
    f = Ferro(pontos=pts, bitola=pos.bitola, aco="50A" if pos.bitola > 5.0 else "60A", marca=marca,
              faixa=[ini, fim, pos.espacamento, faixa.quantidade], tipo="generico",
              comprimento_cm=pos.comprimento_cm, arcos=None if pos.bitola >= BITOLA_COM_ARCO else [],
              grupos=max(nerv, 1), por_nervura=bool(nerv), faixa_desenhada=not nerv or faixa.quantidade > 1,
              chamada_uma_linha=CHAMADA_LAJE_UMA_LINHA)
    f.comprimento_variavel = bool(getattr(faixa, "variavel", False))     # D-2914: C=VAR
    f.faixa_da_regiao = bool(getattr(faixa, "regiao", ()))     # D-2468: várias faixas lado a lado na mesma viga
    if getattr(faixa, "obliqua", False):
        f.faixa_obliqua = True        # TR.2b: os ajustes finais movem a faixa ao longo da barra (`_faixa_cruzando_em`)
        f.faixa_inclinada = True      # o grip da faixa segue a direção dela (ao longo do chanfro)
        # a linha da faixa a 0,8 do trecho reto (dentro da laje, longe da viga; a ponta da viga é a da dobra)
        (va, vb) = ((xa, ya), (xb, yb)) if h_dobra[0] > 0 or h_dobra[1] <= 0 else ((xb, yb), (xa, ya))
        L_ = math.dist(va, vb) or 1.0
        w = ((vb[0] - va[0]) / L_, (vb[1] - va[1]) / L_)
        p3 = (va[0] + 0.8 * (vb[0] - va[0]), va[1] + 0.8 * (vb[1] - va[1]))
        dd = (p3[0] - ini[0]) * w[0] + (p3[1] - ini[1]) * w[1]
        f.faixa[0] = (ini[0] + dd * w[0], ini[1] + dd * w[1])
        f.faixa[1] = (fim[0] + dd * w[0], fim[1] + dd * w[1])
        # a chamada numa linha, horizontal, além da ponta de dentro da barra, com linha de chamada até ela (como nos
        # cantos da laje lisa, L.10n5): ao longo da barra a 45° ela não cabe e cruzaria a viga inclinada e o título dela
        fora = (vb[0] + w[0] * CHAMADA_CHANFRO_M, vb[1] + w[1] * CHAMADA_CHANFRO_M)
        f.chamada_externa = [fora[0], fora[1]]
        f.alinhamento_chamada_externa = 0.0 if w[0] >= 0 else 1.0
        f.angulo_chamada_externa = 0.0
        # a largura «(L)» da faixa vai para o meio do pedaço da faixa sem a barra (a barra fica a 3/4 do chanfro e o
        # texto, junto da ponta direita, cairia sobre ela)
        from estructo.desenho import ferro_desenho as fd_
        from estructo.desenho.fonte_romans import largura_do_texto
        mm_ = escala / 1000.0
        q0, q1 = f.faixa[0], f.faixa[1]
        Lf = math.dist(q0, q1)
        if Lf > 1e-9:
            ux_, uy_ = (q1[0] - q0[0]) / Lf, (q1[1] - q0[1]) / Lf
            ang_ = fd_._angulo_legivel((ux_, uy_))
            lx_ = (math.cos(ang_), math.sin(ang_))
            ponta = max((q0, q1), key=lambda q: q[0] * lx_[0] + q[1] * lx_[1])
            d_b = math.dist(ponta, p3)
            if d_b < Lf / 2:
                alvo = (d_b + Lf) / 2 / mm_
                txt_w = largura_do_texto(f"({round(Lf * 100):d})", fd_._altura("texto.faixa"))
                f.recuo_texto_faixa_mm = max(0.0, alvo - fd_.recuo_texto_faixa_laje_mm(f) - txt_w / 2)
    if pos.papel == am.PAPEL_U_BORDA_LIVRE:
        # L.10n7b (D-507): o U curto da borda livre da maciça: a chamada numa linha fora da laje, além da borda, com
        # linha de chamada até a ponta do U; os comprimentos (perna e abas de poucos cm, que se sobrepunham) só no
        # detalhe típico «BORDA LIVRE»
        from estructo.desenho import ferro_desenho as fd
        mm = escala / 1000.0
        alt = fd._altura("texto.corrente")
        (pa_, pb_) = ((xa, ya), (xb, yb))
        ponta, outra_p = (pb_, pa_) if pos.retornos[1] else (pa_, pb_)
        if d == "y":
            acima = ponta[1] > outra_p[1]
            ey = ponta[1] + U_CHAMADA_MM * mm if acima else ponta[1] - (U_CHAMADA_MM + alt) * mm
            f.chamada_externa, f.alinhamento_chamada_externa = [ponta[0], ey], 0.5
        else:
            esq = ponta[0] < outra_p[0]
            f.chamada_externa = [ponta[0] - U_CHAMADA_MM * mm if esq else ponta[0] + (U_CHAMADA_MM + alt) * mm,
                                 ponta[1]]
            f.angulo_chamada_externa, f.alinhamento_chamada_externa = math.pi / 2, 0.5
        f.medidas_na_planta = False
    if getattr(faixa, "face_do_furo", False):
        # L.7c4b (D-1141): o U das faces do furo fica só na relação e no detalhe típico «BORDA LIVRE» (em volta de um
        # furo de 60 cm a 1:50 as quatro chamadas não cabem); a planta leva a nota junto do furo
        f.so_relacao = True
        return f
    if getattr(faixa, "do_furo", False):
        _ferro_do_furo(f, faixa, pos, d)
    if pos.papel in (nv.PAPEL_MACICO, nv.PAPEL_MACICO_NEG, dm.NEGATIVA_PILAR, PAPEL_COLAPSO):
        # D-502: chamada em duas linhas a 3/4 da barra curta (longe do nome da laje, no meio, e da linha da faixa)
        f.vao_chamada = 0.0
        f.meio_chamada = f.meio_reta = [xa + 0.75 * (xb - xa), ya + 0.75 * (yb - ya)]
        # L.7c1: a chamada das faixas sobre os pilares é posicionada em conjunto no fim (`_posicionar_chamadas_das_
        # faixas_estreitas`): as faixas de 35 cm ficam a 7 mm umas das outras em 1:50
        f.faixa_estreita = pos.papel == dm.NEGATIVA_PILAR or getattr(faixa, "estreita", False)
        f.no_capitel = getattr(faixa, "estreita", False)
        if pos.papel == PAPEL_COLAPSO:
            _chamada_do_colapso(f, faixa, d)
    if pos.papel == ct.PAPEL_CANTO:
        _chamada_do_canto(f, faixa, d, escala, painel)
    if pos.papel == dm.NEGATIVA_CONTINUIDADE:
        # o texto não passa sobre as linhas da viga comum (regra de desenho técnico): a chamada e o comprimento do
        # trecho reto no meio da metade de coordenada menor, entre a ponta e a face da viga; a faixa cruza na outra
        k = 0 if d == "x" else 1
        e = (xa + xb) / 2 if d == "x" else (ya + yb) / 2
        b = _largura_viga_comum(painel, pos, faixa)
        lo = min((xa, ya)[k], (xb, yb)[k])
        m0 = (lo + e - b / 2) / 2

        def ponto(c):
            return [c, ya] if d == "x" else [xa, c]
        f.meio_chamada, f.meio_reta, f.vao_chamada = ponto(m0), ponto(m0), (e - b / 2) - lo
    elif pos.papel == dm.NEGATIVA_BORDA and getattr(faixa, "parcial", False) and faixa.lado:
        # D-2643: a parte da barra sobre a viga de borda (e 4 mm de papel além da face), em fração do trecho reto
        k, ponta = 0 if d == "x" else 1, int(faixa.lado[1])
        (a, b), face = sorted(((xa, ya)[k], (xb, yb)[k])), painel.faces(d)[ponta]
        fr = (face - a) / (b - a) + (1 - 2 * ponta) * 4 * escala / 1000 / (b - a)
        f.trecho_na_viga = (0.0, fr) if ponta == 0 else (fr, 1.0)
    if getattr(faixa, "junto_da_viga", False):
        _ferro_junto_da_viga(f, faixa, pos, painel, d, escala)
    if getattr(faixa, "linha_do_pilar", False):
        _ferro_da_linha_do_pilar(f, faixa, painel, d, escala)
    return f


def _ferro_da_linha_do_pilar(f, faixa, painel, d: str, escala: int) -> None:
    """D-2644: as barras curtas das duas direções cruzam-se no espaço de uma cubeta, e as chamadas ao longo delas ficariam uma sobre a outra.
    Cada chamada vai numa linha, horizontal, para o lado do meio da laje, com linha de chamada até a ponta da barra: a da barra em x no
    nível dela, a da barra em y além da ponta de dentro. As barras são contadas, sem a largura «(L)»."""
    from estructo.desenho import ferro_desenho as fd
    mm, alt = escala / 1000.0, fd._altura("texto.corrente")
    (x0, x1), (y0, y1) = painel.faces("x"), painel.faces("y")
    xs, ys = [q[0] for q in faixa.eixo], [q[1] for q in faixa.eixo]
    direita, acima = (xs[0] + xs[-1]) / 2 < (x0 + x1) / 2, (ys[0] + ys[-1]) / 2 < (y0 + y1) / 2
    x = max(xs) if direita else min(xs)
    if d == "x":
        y = ys[0] - alt / 2 * mm
        # a linha da distribuição na ponta esquerda, além do comprimento escrito à esquerda da barra em y; à direita fica o título do pilar
        u = min(xs) + 0.1 * (max(xs) - min(xs))
        f.faixa = [[u, f.faixa[0][1]], [u, f.faixa[1][1]]] + list(f.faixa[2:])
    else:
        y = max(ys) + LINHA_DO_PILAR_CHAMADA_MM * mm if acima else min(ys) - (LINHA_DO_PILAR_CHAMADA_MM + alt) * mm
    f.chamada_externa = [x + (1 if direita else -1) * LINHA_DO_PILAR_CHAMADA_MM * mm, y]
    f.alinhamento_chamada_externa, f.angulo_chamada_externa = 0.0 if direita else 1.0, 0.0
    f.faixa_estreita, f.largura_da_faixa_na_planta = True, False           # as passadas dos textos a mantêm no lugar


LINHA_DO_PILAR_CHAMADA_MM = 4.0    # papel, da ponta da barra à chamada


JUNTO_DA_VIGA_FAIXA_M = 0.05       # da face da viga transversal à linha da distribuição da faixa junto da viga
JUNTO_DA_VIGA_FOLGA_MM = 1.0       # papel, da faixa transversal (que ela cruza no canto) ao começo da chamada


def _ferro_junto_da_viga(f, faixa, pos, painel, d: str, escala: int) -> None:
    """D-2643: a faixa maciça junto da viga tem as barras contadas («4 N2 ø 8 C/9 C=120»), sem a largura «(L)». A barra
    desenhada é a de dentro da laje, e a chamada corre numa linha entre ela e a viga, sobre o concreto da faixa, para
    dentro da laje a partir da faixa transversal do canto; a linha da distribuição fica junto da viga que a barra cruza
    ou, na continuidade, na outra laje."""
    from estructo.desenho import ferro_desenho as fd
    from estructo.desenho.fonte_romans import largura_do_texto
    mm, k = escala / 1000.0, 0 if d == "x" else 1
    f0, f1 = painel.faces("y" if d == "x" else "x")
    v0, v1 = sorted((faixa.inicio[1 - k], faixa.fim[1 - k]))
    embaixo = (v0 + v1) / 2 < (f0 + f1) / 2                      # a faixa do lado de coordenada menor da laje
    v, atual = v1 if embaixo else v0, faixa.eixo[0][1 - k]
    f.pontos = [(q[0], q[1] + v - atual) if k == 0 else (q[0] + v - atual, q[1]) for q in f.pontos]
    # a chamada do lado da viga: a normal de leitura é +y na barra em x e −x na barra em y
    f.lado_chamada_laje = (-1.0 if embaixo else 1.0) * (1.0 if d == "x" else -1.0)
    alt = fd._altura("texto.corrente")
    if v1 - v0 + pos.espacamento / 2 < (alt + 1.0) * mm:            # não cabe até a viga
        f.lado_chamada_laje = -f.lado_chamada_laje
    ponta = int((faixa.lado or faixa.chave or d + "0")[1])
    face, sg = painel.faces(d)[ponta], 1.0 if ponta == 0 else -1.0                    # sg: para dentro da laje
    comeco = face + sg * ((v1 - v0) + pos.espacamento + JUNTO_DA_VIGA_FOLGA_MM * mm)
    w = largura_do_texto(fd.texto_chamada(f, formato=fd.FORMATO_LAJE), alt) * mm

    def em(u, t=v):
        return [u, t] if k == 0 else [t, u]
    f.meio_chamada, f.vao_chamada, f.chamada_uma_linha = em(comeco + sg * w / 2), 1e9, False
    a, b = sorted((faixa.eixo[0][k], faixa.eixo[-1][k]))
    # o comprimento do trecho reto logo depois da barra de canto (mais para dentro passa a faixa das nervuras); o da barra
    # em x começa depois do texto da barra em y, que fica no mesmo canto
    alem = largura_do_texto("99", alt) / 2 + 0.5 + (alt + fd.AFASTAMENTO_TEXTO_LAJE_MM + 0.7 if d == "x" else 0.0)
    f.meio_reta = em(comeco + sg * (alem * mm - pos.espacamento / 2 - JUNTO_DA_VIGA_FOLGA_MM * mm))
    u = face + sg * JUNTO_DA_VIGA_FAIXA_M if pos.papel == dm.NEGATIVA_BORDA else (a + b) / 2 - sg * 0.3 * (b - a)
    f.faixa = [em(u, v0), em(u, v1)] + list(f.faixa[2:])
    f.faixa_estreita, f.largura_da_faixa_na_planta = True, False           # as passadas dos textos a mantêm no lugar


def _ferro_do_furo(f, faixa, pos, d: str) -> None:
    """L.7c4 (D-508): barras cortadas no furo e reforço dele. A faixa de uma barra só não leva a largura «(0)». O
    reforço (barras a 5 cm, junto da face do furo): sem a linha da faixa e sem o espaçamento na chamada, que fica numa
    linha, do lado de fora do furo (longe do X do vazio)."""
    from estructo.lajes import furos as fu
    if faixa.quantidade <= 1:
        f.faixa_desenhada = False
    if pos.papel != fu.PAPEL_REFORCO:
        # tocos: a barra representativa, a linha da faixa, a chamada e o lado
        # da largura escolhidos no fim, longe dos outros textos (`_posicionar_faixas_dos_tocos`): (coordenada ao
        # longo da barra, início, fim, a ponta na viga é o início, coordenadas transversais das barras)
        if f.faixa_desenhada and getattr(faixa, "toco", False):
            from estructo.lajes.furos import posicoes_na_faixa
            (xa, ya), (xb, yb) = faixa.eixo
            k = 0 if d == "x" else 1
            lo, hi = sorted(((xa, ya)[k], (xb, yb)[k]))
            f.toco_do_furo = (k, lo, hi, getattr(faixa, "ponta_lo", True), posicoes_na_faixa(faixa))
        return
    from estructo.desenho import ferro_desenho as fd
    f.faixa_desenhada = False
    f.sem_espacamento = True
    # em duas linhas («3 N7 ø 10» / «C=160»): cabe entre as barras de reforço da outra direção, que cruzam perto
    f.chamada_lado_duas_linhas = True
    f.chamada_fracao = getattr(faixa, "fracao_chamada", 0.5)
    # normal de leitura: +y na barra em x, −x na barra em y; «abaixo» é o outro lado
    fora_acima = (faixa.lado_do_furo > 0) if d == "x" else (faixa.lado_do_furo < 0)
    f.chamada_abaixo_mm = (-fd.AFASTAMENTO_TEXTO_LAJE_MM if fora_acima
                           else fd.AFASTAMENTO_TEXTO_LAJE_MM + fd._altura("texto.corrente"))


def _pontas_na_posicao(objetos, das_barras: dict) -> None:
    """D-2914: na faixa de comprimento variável, a barra desenhada vai de contorno a contorno na posição em que está; os ajustes
    dos textos a deslocam ao longo da faixa, e as pontas têm de acompanhar o lado inclinado. `das_barras`: {id: [(t, a, b)...]}."""
    for o in objetos:
        barras = das_barras.get(o.id)
        if not barras or o.ferro is None or not o.ferro.comprimento_variavel:
            continue
        pts = o.ferro.pontos
        (p, q) = max(zip(pts, pts[1:]), key=lambda s: math.dist(*s))          # o trecho reto
        k = 0 if abs(q[0] - p[0]) >= abs(q[1] - p[1]) else 1
        lo, hi = sorted((p[k], q[k]))
        _t, a, b = min(barras, key=lambda r: abs(r[0] - p[1 - k]))
        meio, passo = (lo + hi) / 2, (min(a, b) - lo, max(a, b) - hi)
        novos = []
        for r in pts:
            r = list(r)
            r[k] += passo[0] if r[k] < meio else passo[1]
            novos.append(r)
        o.ferro.pontos = novos


OPCOES_LINHA_TOCO = (0.75, 0.25, 0.5)     # L.7c4: onde a linha da faixa do toco pode cruzar a barra (fração do toco)
POSICOES_CHAMADA_TOCO = (0.5, 0.35, 0.65)  # e onde fica o meio da chamada no pedaço livre (fração dele)


PESO_LINHA_CHAMADA_CANTO = 10     # L.7c5: linha cruzando a chamada de canto pesa como meio texto encostado
PASSO_CHAMADA_CANTO_MM = 2.0      # L.7c5: recuo da chamada de canto ao longo da barra, por tentativa


def _posicionar_faixas_dos_tocos(objetos, mm, furos=()) -> None:
    """L.7c4 (D-508): em cada toco cortado no furo, a linha da distribuição (e com ela a chamada, que fica no maior
    pedaço livre do trecho reto) e o lado da largura «(L)» escolhidos entre `OPCOES_LINHA_TOCO` × 2 lados pelo menor
    custo: linhas que cruzam os textos do toco, textos dos outros que ele toca (peso 20) e textos dos outros que as
    linhas dele cruzam. Duas passadas, cada toco com os outros fixos."""
    from estructo.desenho import ferro_desenho as fd
    ferros = [o.ferro for o in objetos if o.ferro is not None]
    alvo = [f for f in ferros if getattr(f, "toco_do_furo", None) is not None and f.faixa]
    # L.7c5 (D-1140): as chamadas da armadura de canto entram na mesma busca (barra, lado e recuo ao longo dela)
    cantos = [f for f in ferros if getattr(f, "canto_do_ferro", None) is not None]
    if not alvo and not cantos:
        return
    escala = mm * 1000.0
    fixos_segs, fixos_caixas = [], []
    for o in objetos:
        pr = o.primitiva
        if pr is not None and getattr(pr, "tipo", "") in ("Linha", "Polilinha") and len(pr.pontos) >= 2:
            pts = [tuple(map(float, q)) for q in pr.pontos]
            fixos_segs += list(zip(pts, pts[1:])) + ([(pts[-1], pts[0])] if getattr(pr, "fechada", False) else [])
        a = o.anotacao
        if a is not None and getattr(a, "tipo", "") == "Texto" and a.pontos and a.texto:
            fixos_caixas.append(_caixa_da_anotacao(a, mm))

    def geometria(g):
        try:
            rep = fd.representacao(g, escala, fd.FORMATO_LAJE)
        except Exception:           # noqa: BLE001 — ferro de outro formato: só o eixo
            pts = [tuple(map(float, q)) for q in g.pontos]
            return list(zip(pts, pts[1:])), [], []
        segs, caixas = _geometria_desenhada(rep, mm)
        lin = [s_ for pr in rep.faixa if getattr(pr, "tipo", "") in ("Linha", "Polilinha")
               for s_ in zip(map(tuple, pr.pontos), map(tuple, pr.pontos[1:])) if math.dist(*s_) > 1e-12]
        return segs, caixas, lin
    # o contorno dos furos
    vazios = [(tuple(map(float, v[i])), tuple(map(float, v[(i + 1) % len(v)]))) for v in (furos or ())
              for i in range(len(v))]

    def cruzam(p, q, a, b) -> bool:
        def lado(o, r, t):
            return (r[0] - o[0]) * (t[1] - o[1]) - (r[1] - o[1]) * (t[0] - o[0])
        return lado(p, q, a) * lado(p, q, b) < 0 and lado(a, b, p) * lado(a, b, q) < 0
    outros = {id(g): geometria(g) for g in ferros}
    folga = FOLGA_CHAMADA_ESTREITA_MM * mm

    def inflar(q):
        return (q[0] - folga, q[1] - folga, q[2] + folga, q[3] + folga)

    vizinhos: dict = {}                       # do ferro da vez: os segmentos dos outros, que só mudam quando um deles se move

    def dos_outros(f):
        import numpy as np
        if id(f) not in vizinhos:
            s_out = fixos_segs + [s_ for g in ferros if g is not f for s_ in outros[id(g)][0]]
            vizinhos.clear()
            vizinhos[id(f)] = np.array([(*p, *q) for p, q in s_out], dtype=float).reshape(-1, 4)
        return vizinhos[id(f)]

    def custo(f, peso_linhas=1):
        rep = fd.representacao(f, escala, fd.FORMATO_LAJE)
        segs, caixas = _geometria_desenhada(rep, mm)
        caixas = [inflar(c) for c in caixas]
        s_out = dos_outros(f)
        c_out = fixos_caixas + [c for g in ferros if g is not f for c in outros[id(g)][1]]
        total = peso_linhas * sum(_cortes(s_out, c) for c in caixas)
        total += 20 * sum(1 for c in caixas for o in c_out if _caixas_se_tocam(c, o))
        total += sum(1 for p, q in segs for o in c_out if _seg_no_retangulo(p, q, o))
        # e com ele mesmo: a linha da faixa (e as setas) cruzando a chamada, e textos dele se tocando
        lin = [s_ for pr in rep.faixa if getattr(pr, "tipo", "") in ("Linha", "Polilinha")
               for s_ in zip(map(tuple, pr.pontos), map(tuple, pr.pontos[1:])) if math.dist(*s_) > 1e-12]
        total += 5 * sum(1 for c in caixas for p, q in lin if _seg_no_retangulo(p, q, c))
        total += 20 * sum(1 for i, c in enumerate(caixas) for o in caixas[i + 1:] if _caixas_se_tocam(c, o))
        # a linha da faixa dele cruzando as linhas de faixa dos outros e o contorno dos furos
        lin_out = [s_ for g in ferros if g is not f for s_ in outros[id(g)][2]] + vazios
        total += 3 * sum(1 for p, q in lin for a, b in lin_out if cruzam(p, q, a, b))
        return total

    def mover(f, t, k):
        """Translada a barra representativa (com as dobras) para a coordenada transversal t."""
        a = _reta(f)[0]
        dv = t - a[1 - k]
        f.pontos = [[q[0], q[1] + dv] if k == 0 else [q[0] + dv, q[1]] for q in f.pontos]

    for _passada in range(2):
        for f in alvo:
            k, lo, hi, ponta_lo, ts = f.toco_do_furo
            ini, fim = f.faixa[0], f.faixa[1]
            melhor = None
            # a barra representativa: a do meio ou a de 1/4 ou 3/4 da faixa
            reps = sorted({ts[len(ts) // 2], ts[len(ts) // 4], ts[(3 * len(ts)) // 4]}) if ts else [_reta(f)[0][1 - k]]
            for fr, t in ((fr, t) for fr in OPCOES_LINHA_TOCO for t in reps):
                u = lo + fr * (hi - lo) if ponta_lo else hi - fr * (hi - lo)
                # a chamada no maior pedaço do trecho reto livre da linha
                m0, m1 = (lo, u) if u - lo >= hi - u else (u, hi)
                mover(f, t, k)
                for lado, x, duas in ((lado, x, duas) for lado in (1.0, -1.0) for x in POSICOES_CHAMADA_TOCO
                                      for duas in (False, True)):
                    c_ = m0 + x * (m1 - m0)
                    meio = [c_, t] if k == 0 else [t, c_]
                    f.faixa = [[u if k == 0 else ini[0], u if k == 1 else ini[1]],
                               [u if k == 0 else fim[0], u if k == 1 else fim[1]]] + list(f.faixa[2:])
                    f.lado_texto_faixa = lado
                    # vão 0: a chamada em duas linhas
                    vao = 0.0 if duas else m1 - m0
                    f.meio_chamada, f.meio_reta, f.vao_chamada = list(meio), list(meio), vao
                    c = custo(f)
                    if melhor is None or c < melhor[0]:
                        melhor = (c, list(f.faixa), lado, list(meio), vao, t)
            f.faixa, f.lado_texto_faixa = melhor[1], melhor[2]
            f.meio_chamada, f.meio_reta, f.vao_chamada = list(melhor[3]), list(melhor[3]), melhor[4]
            mover(f, melhor[5], k)
            outros[id(f)] = geometria(f)
            vizinhos.clear()
        def lins_canto(f):
            return [s_ for g in ferros if g is not f for s_ in outros[id(g)][2]]

        for f in cantos:
            k, ts, cruza, sg, w, lado0 = f.canto_do_ferro
            reta = _reta(f)
            ponta = max(q[k] for q in reta) if sg > 0 else min(q[k] for q in reta)
            t0 = reta[0][1 - k]
            melhor = None
            reps = [t0] + [t for t in sorted(ts, key=lambda t: -abs(t - t0)) if abs(t - t0) > 1e-9]
            # do cruzamento até a chamada passar a ponta de dentro da barra (o texto pode seguir além dela)
            passos = [j * PASSO_CHAMADA_CANTO_MM * mm for j in range(int(abs(ponta - cruza) / mm
                                                                         / PASSO_CHAMADA_CANTO_MM) + 1)]
            for t in reps:
                mover(f, t, k)
                for lado in (lado0, -lado0):
                    for dp in passos:
                        c_ = cruza + sg * (fd.AFASTAMENTO_TEXTO_LAJE_MM * mm + w / 2 + dp)
                        meio = [c_, t] if k == 0 else [t, c_]
                        f.meio_chamada, f.meio_reta, f.lado_chamada_laje = list(meio), list(meio), lado
                        c = custo(f, PESO_LINHA_CHAMADA_CANTO)    # a chamada de canto não cruza linha nenhuma
                        # FR.5c2 (D-1240): a barra não corre em cima da linha da faixa de outro ferro (no canto de
                        # ℓx/3 ela caía sobre a faixa do negativo de borda, a 0,85 do trecho reto)
                        c += 20 * _sobre_linhas(_reta(f), lins_canto(f), mm)
                        c += 5 * _sobre_linhas(_reta(f), fixos_segs, mm, 2.0)      # nem colada na face da viga
                        livre = getattr(f, "canto_livre", None)
                        if livre is not None:
                            rep_ = fd.representacao(f, escala, fd.FORMATO_LAJE)
                            c += 50 * sum(1 for q in _geometria_desenhada(rep_, mm)[1]
                                          if q[0] < livre[0] or q[1] < livre[1] or q[2] > livre[2] or q[3] > livre[3])
                        if melhor is None or c < melhor[0]:
                            melhor = (c, t, lado, meio)
                        if c == 0:
                            break
                    if melhor[0] == 0:
                        break
                if melhor[0] == 0:
                    break
            mover(f, melhor[1], k)
            f.meio_chamada, f.meio_reta, f.lado_chamada_laje = list(melhor[3]), list(melhor[3]), melhor[2]
            outros[id(f)] = geometria(f)
            vizinhos.clear()


def _sobre_linhas(reta, linhas, mm, tol_mm: float = 1.0) -> int:
    """FR.5c2: quantas `linhas` (segmentos, m) correm paralelas e a menos de `tol_mm` de papel da `reta`, com trecho
    em comum ao longo dela."""
    (a, b) = reta
    L = math.dist(a, b)
    if L <= 1e-12:
        return 0
    ux, uy = (b[0] - a[0]) / L, (b[1] - a[1]) / L
    n = 0
    for p, q in linhas:
        dp = abs((p[0] - a[0]) * uy - (p[1] - a[1]) * ux)
        dq = abs((q[0] - a[0]) * uy - (q[1] - a[1]) * ux)
        if dp > tol_mm * mm or dq > tol_mm * mm:
            continue
        tp = (p[0] - a[0]) * ux + (p[1] - a[1]) * uy
        tq = (q[0] - a[0]) * ux + (q[1] - a[1]) * uy
        if min(max(tp, tq), L) - max(min(tp, tq), 0.0) > tol_mm * mm:
            n += 1
    return n


# L.7c6 (06/12/2026): passada final contra os textos encostados (CT-25d com furo: as chamadas dos negativos de borda
# cortados no furo, as de canto e as do reforço disputavam os mesmos cantos)
FOLGA_CHOQUE_FINAL_MM = 0.5                           # papel livre em volta de cada texto de ferro
# em ordem de preferência (do meio para as pontas); a linha da faixa não chega perto das vigas
FRACOES_CHAMADA_FINAL = (0.5, 0.42, 0.58, 0.35, 0.65, 0.28, 0.72, 0.2, 0.8)
FRACOES_FAIXA_FINAL = (0.5, 0.42, 0.58, 0.35, 0.65, 0.28, 0.72)
FRACOES_CHAMADA_CANTO_FINAL = (0.88, 0.96, 1.04, 1.12)     # a de canto passa da ponta de dentro (fração da barra)
PASSADAS_CHOQUE_FINAL = 3
PESO_FAIXA_NA_CHAMADA = 5                             # a linha da faixa do ferro cruzando a chamada dele
RECUOS_LARGURA_FINAL_MM = (0.0, 4.0, 8.0, 14.0)       # a largura «(L)» recua ao longo da linha da faixa
BARRAS_FINAL = 7                                      # barras representativas tentadas no vizinho empurrado
PASSO_CHAMADA_FORA = 0.05                             # m, grade da chamada de canto com linha de chamada
AFASTA_CHAMADA_FORA = 1.20                            # m, até onde ela se afasta da barra (para cada lado)
TENTATIVAS_EMPURRAR = 12                              # opções do ferro sem lugar testadas empurrando os vizinhos


CHAMADA_CHANFRO_M = 0.25      # TR.2b: a chamada do negativo do chanfro além da ponta de dentro da barra (m)


def _fracoes_da_faixa(f, fracoes, mm):
    """Onde a linha da faixa pode cruzar o ferro: com a chamada centrada, fora do meio (22/12/2026: na continuidade, o
    meio é a viga comum, e a linha sumia entre as faces dela)."""
    na_viga = getattr(f, "trecho_na_viga", None)                 # D-2643: a linha não vai para cima da viga de borda
    if na_viga:
        fracoes = tuple(x for x in fracoes if not na_viga[0] <= x <= na_viga[1])
    if not getattr(f, "chamada_centrada", False):
        return fracoes
    from estructo.desenho import ferro_desenho as fd
    from estructo.desenho.fonte_romans import largura_do_texto
    uma_linha = largura_do_texto(fd.texto_chamada(f, formato=fd.FORMATO_LAJE), fd._altura("texto.corrente")) * mm \
        <= math.dist(*_reta(f))
    # e junto da ponta, fora da chamada; no ferro curto de borda a ponta está sobre a viga
    fracoes = tuple(x for x in fracoes if abs(x - 0.5) > 0.1) + ((0.05, 0.95) if uma_linha else ())
    return tuple(x for x in fracoes if not na_viga or not na_viga[0] <= x <= na_viga[1])


def _faixa_cruzando_em(f, k: int, u: float) -> tuple[list, list]:
    """As pontas da linha da faixa de `f` levada a cruzar a barra na coordenada `u` (índice `k`, ao longo dela). Na
    faixa oblíqua (TR.2b, barra perpendicular ao chanfro) a linha anda ao longo da barra, paralela a si mesma."""
    q0, q1 = list(f.faixa[0]), list(f.faixa[1])
    if not getattr(f, "faixa_obliqua", False):
        q0[k] = q1[k] = u
        return q0, q1
    a, b = _reta(f)
    L = math.dist(a, b)
    if L < 1e-12 or abs(b[k] - a[k]) < 1e-12:
        return q0, q1
    fr = (u - a[k]) / (b[k] - a[k])
    p = (a[0] + fr * (b[0] - a[0]), a[1] + fr * (b[1] - a[1]))
    w = ((b[0] - a[0]) / L, (b[1] - a[1]) / L)
    d = (p[0] - q0[0]) * w[0] + (p[1] - q0[1]) * w[1]
    return [q0[0] + d * w[0], q0[1] + d * w[1]], [q1[0] + d * w[0], q1[1] + d * w[1]]


def _resolver_choques_finais(objetos, mm) -> None:
    """L.7c6: cada ferro da planta com um texto ENCOSTADO em outro (chamada, largura «(L)», comprimento, títulos da
    fôrma) procura o ponto da chamada ao longo do trecho reto, o lado dela, onde a linha da faixa
    cruza a barra e o lado da largura «(L)», pelo menor custo: texto sobre texto 20, texto sobre linha de ferro ou da
    fôrma 1.
    A barra representativa não muda, e os ferros sem texto encostado ficam como estão. Só troca o que deixa o custo
    dele MENOR sem encostar mais textos."""
    import numpy as np
    from estructo.desenho import ferro_desenho as fd
    escala = mm * 1000.0
    folga = FOLGA_CHOQUE_FINAL_MM * mm
    ferros = [o.ferro for o in objetos if o.ferro is not None and not o.ferro.so_relacao
              and getattr(o.ferro, "chamada_externa", None) is None and not fd.e_estribo(o.ferro)
              # as faixas estreitas da laje lisa já têm o arranjo delas (L.7c1): ficam fixas; a barra perpendicular
              # ao chanfro também (TR.2b: as opções daqui andam só nos eixos)
              and not getattr(o.ferro, "faixa_estreita", False) and not getattr(o.ferro, "faixa_obliqua", False)]
    if not ferros:
        return
    fixos_segs, fixos_caixas = [], []
    for o in objetos:
        pr = o.primitiva                  # a fôrma (faces das vigas, pilares, furos)
        if pr is not None and getattr(pr, "tipo", "") in ("Linha", "Polilinha") and len(pr.pontos) >= 2:
            pts = [tuple(map(float, q)) for q in pr.pontos]
            fixos_segs += list(zip(pts, pts[1:])) + ([(pts[-1], pts[0])] if getattr(pr, "fechada", False) else [])
        a = o.anotacao
        if a is not None and getattr(a, "tipo", "") == "Texto" and a.pontos and a.texto:
            fixos_caixas.append(_caixa_da_anotacao(a, mm))
    for o in objetos:                     # os outros ferros (estribos, chamadas externas) ficam fixos
        g = o.ferro
        if g is None or g in ferros or g.so_relacao:
            continue
        try:
            sg, cg = _geometria_desenhada(fd.representacao(g, escala, fd.FORMATO_LAJE), mm)
        except Exception as erro:                 # noqa: BLE001 — ferro de outro formato
            _recusada("ferros fixos da laje", erro)
            continue
        fixos_segs += sg
        fixos_caixas += cg

    ja_desenhadas = {}

    def geometria(g):
        """(segmentos, caixas dos textos, quais caixas são da chamada). PG.33 (11/12/2026): o ferro que volta a um
        estado já desenhado (as opções repetem entre as passadas, o `empurrar` e o `por_fora`) reusa o desenho dele;
        a chave é o texto de todos os campos do ferro (sem objeto de endereço no texto, que não diria o estado)."""
        chave = repr(vars(g))
        if " at 0x" in chave:
            return _geometria(g)
        guardada = ja_desenhadas.get((id(g), chave))
        if guardada is not None and guardada[0] is g:
            return guardada[1]
        saida = _geometria(g)
        ja_desenhadas[(id(g), chave)] = (g, saida)
        return saida

    def _geometria(g):
        rep = fd.representacao(g, escala, fd.FORMATO_LAJE)
        segs, _c = _geometria_desenhada(rep, mm)
        ts = [t for t in rep.textos if t.texto]
        caixas = [_caixa_do_texto(t, mm) for t in ts]
        caixas = [(c[0] - folga, c[1] - folga, c[2] + folga, c[3] + folga) for c in caixas]
        chama = [" N" in t.texto or "C/" in t.texto or "C=" in t.texto for t in ts]
        # as mesmas listas em arrays para a conta vetorizada (P.12d6f: o custo ia por pares em Python puro);
        # PG.32: a representação vai junto ([4]) para quem precisa dela no mesmo estado do ferro
        return (segs, caixas, chama, (np.array([[p[0], p[1], q[0], q[1]] for p, q in segs]).reshape(-1, 4),
                                      np.array(caixas).reshape(-1, 4), np.array(chama, dtype=bool)), rep,
                envolvente(segs, caixas))

    def envolvente(segs, caixas) -> tuple:
        """A caixa de tudo o que o ferro desenha: só ferros com as caixas se tocando interagem (VI.10e9)."""
        xs = [p[0] for s_ in segs for p in s_] + [v for c in caixas for v in (c[0], c[2])]
        ys = [p[1] for s_ in segs for p in s_] + [v for c in caixas for v in (c[1], c[3])]
        return (min(xs) - 1e-6, min(ys) - 1e-6, max(xs) + 1e-6, max(ys) + 1e-6) if xs else (math.inf, math.inf, -math.inf, -math.inf)

    def chamada_cruzada_pela_faixa(g, rep=None) -> int:
        """A linha da faixa do próprio ferro cruzando a chamada dele (a largura «(L)» fica de fora: vai junto dela).
        `rep` (PG.32): a representação do ferro no estado atual, já feita (a mesma conta)."""
        if rep is None:
            rep = fd.representacao(g, escala, fd.FORMATO_LAJE)
        lin = [s_ for pr in rep.faixa if getattr(pr, "tipo", "") in ("Linha", "Polilinha")
               for s_ in zip(map(tuple, pr.pontos), map(tuple, pr.pontos[1:])) if math.dist(*s_) > 1e-12]
        cham = [_caixa_do_texto(t, mm) for t in rep.textos if t.texto and (" N" in t.texto or "C/" in t.texto
                                                                           or "C=" in t.texto)]
        return sum(1 for c in cham for p, q in lin if _seg_no_retangulo(p, q, c))

    def parceiros(f, gf=None) -> set:
        """Com quem os textos do ferro encostam (outros ferros, títulos da fôrma, ele mesmo)."""
        caixas = (gf or geometria(f))[1]
        saida = {id(g) for g in perto(f, gf or geometria(f))
                 if any(_caixas_se_tocam(c, o) for c in caixas for o in geo[id(g)][1])}
        saida |= {("fixo", k) for k, o in enumerate(fixos_caixas) if any(_caixas_se_tocam(c, o) for c in caixas)}
        if any(_caixas_se_tocam(c, o) for i, c in enumerate(caixas) for o in caixas[i + 1:]):
            saida.add("ele mesmo")
        return saida
    geo = {id(g): geometria(g) for g in ferros}
    ordem = {id(g): i for i, g in enumerate(ferros)}
    caixas_geo = np.array([geo[id(g)][5] for g in ferros])
    contados: dict = {}

    def mudar(f, gf) -> None:
        geo[id(f)] = gf
        caixas_geo[ordem[id(f)]] = gf[5]

    def perto(f, gf) -> list:
        """Os outros ferros, na ordem de `ferros`, com a caixa envolvente tocando a de `gf` (o desenho de `f`): os demais não encostam nem
        cruzam."""
        c = gf[5]
        ok = ((caixas_geo[:, 0] <= c[2]) & (caixas_geo[:, 2] >= c[0]) & (caixas_geo[:, 1] <= c[3]) & (caixas_geo[:, 3] >= c[1]))
        ok[ordem[id(f)]] = False
        return [ferros[i] for i in np.flatnonzero(ok)]
    fixos_segs_a = np.array([[p[0], p[1], q[0], q[1]] for p, q in fixos_segs]).reshape(-1, 4)
    fixos_caixas_a = np.array(fixos_caixas).reshape(-1, 4)

    def sobrepostas_matriz(a, b, fo):
        """`sobrepostas` de todas as caixas `a` (infladas) contra todas as `b` (desinfladas de `fo`)."""
        if len(a) == 0 or len(b) == 0:
            return np.zeros((len(a), len(b)), dtype=bool)
        return ((a[:, 0:1] + folga < b[:, 2] - fo) & (b[:, 0] + fo < a[:, 2:3] - folga)
                & (a[:, 1:2] + folga < b[:, 3] - fo) & (b[:, 1] + fo < a[:, 3:4] - folga))

    def custo(f, gf=None, rep=None):
        """(textos encostados, custo total) do ferro contra os outros e os textos da fôrma (vetorizado: as mesmas
        contas que iam por pares). PG.32: `rep`, a representação do ferro no estado atual (a de `gf` quando ela acabou
        de ser feita); sem ela, refeita como antes."""
        if gf is None:
            gf = geometria(f)
            rep = gf[4]
        vizinhos = [geo[id(g)] for g in perto(f, gf)]
        chave = (id(gf), *map(id, vizinhos))              # o mesmo desenho com os mesmos vizinhos: a mesma conta
        if chave in contados:
            return contados[chave][0]
        saida = _custo(f, gf, rep, [g[3] for g in vizinhos])
        contados[chave] = (saida, gf, vizinhos)           # guardados para os endereços não voltarem com outro desenho
        return saida

    def _custo(f, gf, rep, outros):
        caixas = gf[1]
        segs_a, caixas_a, chama_a = gf[3]
        o_segs = np.concatenate([o[0] for o in outros] + [np.zeros((0, 4))])
        o_caixas = np.concatenate([o[1] for o in outros] + [np.zeros((0, 4))])
        o_chama = np.concatenate([o[2] for o in outros] + [np.zeros(0, dtype=bool)])
        # a chamada cruzada por linha de outro ferro pesa como texto encostado (regra de desenho técnico); a largura
        # «(L)» e os comprimentos, 1
        pesos = np.where(chama_a, PESO_TEXTO_SOBRE_TEXTO, 1)
        tt = int(_toques_matriz(caixas_a, o_caixas).sum()) + int(_toques_matriz(caixas_a, fixos_caixas_a).sum())
        tt += int(np.triu(_toques_matriz(caixas_a, caixas_a), 1).sum())
        real = int(sobrepostas_matriz(caixas_a, o_caixas, folga).sum())
        real += int(sobrepostas_matriz(caixas_a, fixos_caixas_a, 0.0).sum())
        total = int((_cortes_matriz(o_segs, caixas_a) * pesos).sum())
        total += int((_cortes_matriz(segs_a, o_caixas) * np.where(o_chama, PESO_TEXTO_SOBRE_TEXTO, 1)).sum())
        total += int(_cortes_matriz(fixos_segs_a, caixas_a).sum()) + int(_cortes_matriz(segs_a, fixos_caixas_a).sum())
        total += PESO_FAIXA_NA_CHAMADA * chamada_cruzada_pela_faixa(f, rep)
        total += 50 * fora_do_livre(f, caixas)
        # encostar (a menos da folga) pesa 20; passar por cima do outro texto, mais 20
        return tt, total + PESO_TEXTO_SOBRE_TEXTO * (tt + real)

    def sobrepostas(c, o, folga_o=None) -> bool:
        """As caixas (infladas da folga; as da fôrma, sem folga: `folga_o`) se sobrepõem de verdade?"""
        fo = folga if folga_o is None else 0.0
        return (c[0] + folga < o[2] - fo and o[0] + fo < c[2] - folga and c[1] + folga < o[3] - fo
                and o[1] + fo < c[3] - folga)

    def fora_do_livre(f, caixas) -> int:
        """L.7c5: a chamada de canto não sai do vão livre (não passa sobre as vigas)."""
        livre = getattr(f, "canto_livre", None)
        if livre is None:
            return 0
        return sum(1 for q in caixas if q[0] < livre[0] - folga or q[1] < livre[1] - folga
                   or q[2] > livre[2] + folga or q[3] > livre[3] + folga)

    campos = ("pontos", "faixa", "meio_chamada", "meio_reta", "vao_chamada", "lado_chamada_laje", "lado_texto_faixa",
              "recuo_texto_faixa_mm")

    def guardar(f):
        return {c: _copia_estado(getattr(f, c, None)) for c in campos}

    def repor(f, est):
        for c, v in est.items():
            setattr(f, c, _copia_estado(v))

    def reta_e_fracao(f):
        a, b = _reta(f)
        meio = f.meio_chamada if f.meio_chamada is not None else ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
        L = math.dist(a, b)
        fr = ((meio[0] - a[0]) * (b[0] - a[0]) + (meio[1] - a[1]) * (b[1] - a[1])) / (L * L) if L > 1e-12 else 0.5
        return a, b, fr

    def por_chamada(f, fr):
        a, b = _reta(f)
        m = [a[0] + fr * (b[0] - a[0]), a[1] + fr * (b[1] - a[1])]
        f.meio_chamada, f.meio_reta = list(m), list(m)

    def opcoes(f, barras_tambem=False):
        """Os grupos da busca (cada um, as combinações de opções que se testam juntas): a linha da faixa e o lado da
        largura «(L)» (com `barras_tambem`, também a barra representativa, entre as de dentro da faixa); o ponto da
        chamada e o lado dela."""
        saida = []
        a, b = _reta(f)
        horizontal = abs(a[1] - b[1]) < abs(a[0] - b[0])
        k = 0 if horizontal else 1                   # ao longo da barra
        faixas, lados_faixa, barras = [None], [None], [None]
        if f.faixa and len(f.faixa) >= 2 and getattr(f, "faixa_desenhada", True):
            i0, i1 = f.faixa[0], f.faixa[1]
            t0, t1 = sorted((i0[1 - k], i1[1 - k]))
            esp = f.faixa[2] if len(f.faixa) >= 3 else None
            n = int(esp[1]) if isinstance(esp, (list, tuple)) and len(esp) > 1 else 0
            if barras_tambem and n >= 5 and not getattr(f, "barra_fixa", False) and not getattr(f, "faixa_obliqua", False):
                # as barras de dentro da faixa (a primeira e a última, junto da viga ou do furo, ficam de fora)
                js = sorted({round(1 + j * (n - 3) / (BARRAS_FINAL - 1)) for j in range(BARRAS_FINAL)})

                def barra(t, k=k):
                    def aplicar(f):
                        _a, _b, fr = reta_e_fracao(f)
                        dv = t - _reta(f)[0][1 - k]
                        f.pontos = [[q[0], q[1] + dv] if k == 0 else [q[0] + dv, q[1]] for q in f.pontos]
                        por_chamada(f, fr)
                    return aplicar
                barras = [barra(t0 + j * (t1 - t0) / (n - 1)) for j in js]

            def faixa_em(fr, k=k):
                def aplicar(f):
                    a_, b_ = _reta(f)
                    u = a_[k] + fr * (b_[k] - a_[k])
                    q0, q1 = _faixa_cruzando_em(f, k, u)
                    f.faixa = [q0, q1] + list(f.faixa[2:])
                return aplicar
            faixas = [faixa_em(fr) for fr in _fracoes_da_faixa(f, FRACOES_FAIXA_FINAL, mm)]
            base_recuo = float(f.recuo_texto_faixa_mm or 0.0)
            lados_faixa = [lambda f, v=v, r=r: (setattr(f, "lado_texto_faixa", v),
                                                setattr(f, "recuo_texto_faixa_mm", base_recuo + r))
                           for v in (1.0, -1.0) for r in RECUOS_LARGURA_FINAL_MM]
        fracoes = (0.5,) if getattr(f, "chamada_centrada", False) else FRACOES_CHAMADA_FINAL
        if getattr(f, "chamada_de_canto", False):
            # a chamada de canto pode seguir além da ponta de dentro da barra (L.7c5)
            fracoes = fracoes + FRACOES_CHAMADA_CANTO_FINAL
        chamadas = [lambda f, fr=fr: por_chamada(f, fr) for fr in fracoes]
        lados = [lambda f, v=v: setattr(f, "lado_chamada_laje", v) for v in (1.0, -1.0)]

        def junto(*fs):
            def aplicar(f):
                for g in fs:
                    if g is not None:
                        g(f)
            return aplicar
        if faixas != [None] or barras != [None]:
            saida.append([junto(b_, x_, l_) for b_ in barras for x_ in faixas for l_ in lados_faixa])
        saida.append([junto(c_, l_) for c_ in chamadas for l_ in lados])
        return saida

    def melhorar(f, barras_tambem=False) -> bool:
        """Descida coordenada do ferro `f` sozinho, sem encostar mais textos; True se mudou."""
        tt0, atual = custo(f, geo[id(f)])
        com_quem = parceiros(f, geo[id(f)])
        mudou = False
        for _volta in range(2):
            for grupo in opcoes(f, barras_tambem):
                base = guardar(f)
                melhor = (atual, None)
                for aplicar in grupo:
                    repor(f, base)
                    try:
                        aplicar(f)
                        gf = geometria(f)             # PG.32: uma representação para o custo e os parceiros
                        t_, c = custo(f, gf, gf[4])
                    except Exception as erro:     # noqa: BLE001 — opção que o desenho não aceita
                        _recusada("opção de texto (choques)", erro)
                        continue
                    # não encosta em quem ainda não encostava (a troca de um choque por outro não vale)
                    if c < melhor[0] and t_ <= tt0 and parceiros(f, gf) <= com_quem:
                        melhor = (c, guardar(f))
                repor(f, melhor[1] if melhor[1] is not None else base)
                if melhor[1] is not None:
                    atual = melhor[0]
                    tt0 = custo(f)[0]
                    mudar(f, geometria(f))
                    mudou = True
                if tt0 == 0 and atual == 0:
                    return mudou
        return mudou

    def encostados() -> tuple:
        cs = [custo(g, geo[id(g)]) for g in ferros]
        return sum(c[0] for c in cs), sum(c[1] for c in cs)

    def pares() -> set:
        """Os pares de ferros com textos encostados (para o empurrão não trocar um choque por outro novo)."""
        return {(i, ordem[id(g)]) for i, f in enumerate(ferros) for g in perto(f, geo[id(f)]) if i < ordem[id(g)]
                and any(_caixas_se_tocam(c, o) for c in geo[id(f)][1] for o in geo[id(g)][1])}

    def empurrar(f) -> bool:
        """O ferro que não acha lugar sozinho vai para a opção dele que só encosta em chamadas de outros ferros, e
        esses procuram lugar de novo; fica se caem os textos encostados e o custo total da planta."""
        antes = encostados()
        pares_antes = pares()
        estado_f, geo_f = guardar(f), geo[id(f)]
        tentativas = []
        for grupo in opcoes(f):
            for aplicar in grupo:
                repor(f, estado_f)
                try:
                    aplicar(f)
                    gf = geometria(f)
                    caixas = gf[1]
                except Exception as erro:         # noqa: BLE001
                    _recusada("opção de texto (vizinhos)", erro)
                    continue
                de_perto = perto(f, gf)
                fixo = custo(f, gf, gf[4])[0] - sum(
                    1 for g in de_perto for c in caixas for o in geo[id(g)][1] if _caixas_se_tocam(c, o))
                if fixo or fora_do_livre(f, caixas):
                    continue              # encosta num título da fôrma ou nele mesmo, ou sai do vão: não adianta
                vizinhos = [g for g in de_perto
                            if any(_caixas_se_tocam(c, o) for c in caixas for o in geo[id(g)][1])]
                tentativas.append((custo(f, gf, gf[4])[1], guardar(f), vizinhos))
        tentativas.sort(key=lambda t: t[0])
        for _c, est, vizinhos in tentativas[:TENTATIVAS_EMPURRAR]:
            movidos = [(f, estado_f, geo_f)] + [(g, guardar(g), geo[id(g)]) for g in vizinhos]      # só estes mudam na tentativa
            repor(f, est)
            mudar(f, geometria(f))
            for g in vizinhos:
                melhorar(g, True)          # o vizinho pode trocar até a barra representativa
            depois = encostados()
            # nenhum par novo de textos encostados (o vizinho empurrado não vai parar sobre um terceiro)
            if depois[0] < antes[0] and depois[1] < antes[1] and pares() <= pares_antes:
                return True
            for g, estado, gg in movidos:
                repor(g, estado)
                mudar(g, gg)
        repor(f, estado_f)
        return False

    def por_fora(f) -> bool:
        """A chamada de canto que não acha lugar junto da barra vai numa linha, paralela a ela, para o lugar livre
        mais perto, com linha de chamada até a ponta do trecho reto (`Ferro.chamada_externa`, como a das faixas
        estreitas e a dos cantos da L.10n5)."""
        from estructo.desenho.fonte_romans import largura_do_texto
        tt0, c0 = custo(f, geo[id(f)])
        base = guardar(f)
        a, b = _reta(f)
        horizontal = abs(a[1] - b[1]) < abs(a[0] - b[0])
        k = 0 if horizontal else 1
        w = largura_do_texto(fd.texto_chamada(f, formato=fd.FORMATO_LAJE), fd._altura("texto.corrente")) * mm
        lo, hi = sorted((a[k], b[k]))
        v = a[1 - k]
        melhor = None
        passos_u = int((hi - lo + 2 * w) / PASSO_CHAMADA_FORA) + 1
        passos_v = int(2 * AFASTA_CHAMADA_FORA / PASSO_CHAMADA_FORA) + 1
        for iu in range(passos_u):
            u = lo - w + iu * PASSO_CHAMADA_FORA
            for iv in range(passos_v):
                dv = -AFASTA_CHAMADA_FORA + iv * PASSO_CHAMADA_FORA
                ponto = [u, v + dv] if horizontal else [v + dv, u]
                alvo_p = min((a, b), key=lambda q: math.dist(q, ponto))
                ax = 0.0 if alvo_p[k] < u else 1.0
                f.chamada_externa = ponto
                f.angulo_chamada_externa = 0.0 if horizontal else math.pi / 2
                f.alinhamento_chamada_externa = ax
                n = math.dist(ponto, alvo_p)
                if n > LINHA_DE_CHAMADA_MAX_MM * mm:
                    continue
                try:
                    gf = geometria(f)
                    t_, c = custo(f, gf)
                except Exception as erro:         # noqa: BLE001
                    _recusada("linha de chamada", erro)
                    continue
                if t_:
                    continue
                # o texto não cruza linha nenhuma (só a linha de chamada pode cruzar barras), e a linha mais curta
                cruz = sum(1 for q in gf[1] for p_, q_ in fixos_segs + [s_ for g in ferros if g is not f
                                                                      for s_ in geo[id(g)][0]]
                           if _seg_no_retangulo(p_, q_, q))
                if melhor is None or (cruz, n, c) < melhor[:3]:
                    melhor = (cruz, n, c, guardar(f), ponto, ax)
        repor(f, base)
        f.chamada_externa = None
        if melhor is None or melhor[0] or melhor[2] >= c0:
            return False
        repor(f, melhor[3])
        f.chamada_externa = melhor[4]
        f.angulo_chamada_externa = 0.0 if horizontal else math.pi / 2
        f.alinhamento_chamada_externa = melhor[5]
        mudar(f, geometria(f))
        return True

    for _passada in range(PASSADAS_CHOQUE_FINAL):
        mudou = False
        for f in ferros:
            if custo(f, geo[id(f)])[0] == 0:
                continue
            mudou |= melhorar(f)
            if custo(f, geo[id(f)])[0]:
                mudou |= empurrar(f)
            if custo(f, geo[id(f)])[0] and getattr(f, "chamada_de_canto", False) and f.chamada_externa is None:
                mudou |= por_fora(f)
        if not mudou:
            break

FOLGA_TEXTO_LINHA_MM = 0.3            # P.12d6f: papel livre em volta de cada texto na passada contra as linhas
# do meio para as pontas, a cada 2,5 % do trecho reto (a chamada encaixa entre a face da viga e a faixa vizinha)
FRACOES_CHAMADA_LINHAS = tuple(sorted((round(0.1 + 0.025 * i, 3) for i in range(33)), key=lambda x: (abs(x - 0.5), x)))
FRACOES_FAIXA_LINHAS = (0.5, 0.42, 0.58, 0.35, 0.65, 0.28, 0.72, 0.2, 0.8, 0.12, 0.88)
PASSADAS_TEXTO_LINHA = 3
FOLGA_ENCOSTO_REAL_MM = 0.2           # o texto encolhido como no teste `colisao_textos`: encosto de verdade
PESO_ENCOSTO_REAL = 10
BLOQUEADORES_TEXTO_LINHA = 4          # ferros que se movem para abrir lugar a uma chamada
ALCANCE_OPCOES_M = 3.0                # m em volta do ferro: o que as opções dele podem alcançar
PESO_LINHA_DE_OUTRO = 3
AFASTAMENTOS_CHAMADA_REFORCO_MM = (5.0, 8.0, 11.0)
FRACOES_CHAMADA_TOCO = tuple(round(0.26 + 0.04 * i, 2) for i in range(13))
BARRAS_TEXTO_LINHA = 9                                # barras vizinhas tentadas como representativa
# o reforço do furo pode levar a chamada além do cruzamento com o reforço da outra direção, até a ponta da barra
# (a cada 2,5 %: a chamada cabe no vão entre a barra representativa do toco e o reforço da outra direção)
FRACOES_CHAMADA_REFORCO = tuple(sorted((round(0.05 + 0.025 * i, 3) for i in range(37)), key=lambda x: (abs(x - 0.5), x)))


def _copia_estado(v):
    """PG.33 (11/12/2026): cópia funda dos campos do ferro guardados nas opções (listas e tuplas de números e
    textos), sem o custo geral do `copy.deepcopy`; o que não for desses tipos vai ao `deepcopy`."""
    t = type(v)
    if v is None or t in (float, int, str, bool):
        return v
    if t is list:
        return [_copia_estado(x) for x in v]
    if t is tuple:
        return tuple(_copia_estado(x) for x in v)
    return copy.deepcopy(v)


def _nucleo_textos():
    """(`conta_textos`, `interacoes_textos`) do núcleo compilado, ou (None, None) sem ele (GD.20)."""
    from estructo.geometria import nucleo
    rs = nucleo.modulo()
    return getattr(rs, "conta_textos", None), getattr(rs, "interacoes_textos", None)


def _parte_propria(gf):
    """Os encostos do ferro com ele mesmo: as linhas dele sobre cada texto e os textos entre si (inflados, encolhidos)."""
    import numpy as np
    segs, caixas, est = gf
    m = len(caixas)
    c2 = np.concatenate([caixas, est])
    proprios = _toques_matriz(c2, c2)
    entre_si = tuple((int(proprios[a:b, a:b].sum()) - int(np.trace(proprios[a:b, a:b]))) // 2
                     for a, b in ((0, m), (m, 2 * m)))
    return (_cortes_matriz(segs, c2).sum(axis=0) if m else None, entre_si)


def _conta_textos_py(gf, viz, parte_propria, so_real=False) -> int:
    """Encostos do ferro `f`: texto × linha 1, texto × texto PESO_TEXTO_SOBRE_TEXTO, com os fixos, os outros
    ferros e ele mesmo; duas vezes: com os textos inflados da folga (`FOLGA_TEXTO_LINHA_MM`, o afastamento que se
    quer) e com os textos encolhidos como no teste `colisao_textos` (o encosto de verdade, que pesa
    PESO_ENCOSTO_REAL: a troca de um quase-encosto por um encosto não vale, a de um encosto por um quase, sim)."""
    import numpy as np
    segs, caixas, est = gf
    o_segs, o_caixas, o_est = viz
    m = len(caixas)
    if m == 0 and len(segs) == 0:
        return 0
    # só o que cai perto do ferro entra na conta: as linhas dos outros na caixa envolvente dos textos dele, os
    # textos dos outros na envolvente dos textos e das linhas dele
    if m and len(o_segs):
        cx0, cy0, cx1, cy1 = caixas[:, 0].min(), caixas[:, 1].min(), caixas[:, 2].max(), caixas[:, 3].max()
        o_segs = o_segs[(np.minimum(o_segs[:, 0], o_segs[:, 2]) <= cx1) & (np.maximum(o_segs[:, 0], o_segs[:, 2])
                        >= cx0) & (np.minimum(o_segs[:, 1], o_segs[:, 3]) <= cy1)
                        & (np.maximum(o_segs[:, 1], o_segs[:, 3]) >= cy0)]
    if len(o_caixas):
        xs = [caixas[:, 0], caixas[:, 2], segs[:, 0], segs[:, 2]]
        ys = [caixas[:, 1], caixas[:, 3], segs[:, 1], segs[:, 3]]
        ex0, ex1 = min(v.min() for v in xs if len(v)), max(v.max() for v in xs if len(v))
        ey0, ey1 = min(v.min() for v in ys if len(v)), max(v.max() for v in ys if len(v))
        perto = ((o_caixas[:, 0] <= ex1) & (o_caixas[:, 2] >= ex0) & (o_caixas[:, 1] <= ey1)
                 & (o_caixas[:, 3] >= ey0))
        o_caixas, o_est = o_caixas[perto], o_est[perto]
    k = len(o_caixas)
    # as caixas infladas e as encolhidas juntas: uma conta de matriz para as duas
    c2 = np.concatenate([caixas, est])
    o2 = np.concatenate([o_caixas, o_est])
    # a linha de outro ferro ou da fôrma pesa o triplo da do próprio ferro: a troca de uma pela outra não vale
    # (a faixa do U da borda livre sobre a própria chamada ia para a barra vizinha, laje lisa sem viga)
    # PG.33: a parte do próprio ferro (as linhas dele sobre os textos dele e os textos dele entre si) só depende
    # da geometria dele e sai da memória; somas de inteiros, o mesmo total da matriz única de antes
    proprias, entre_si = parte_propria(gf)
    linhas = PESO_LINHA_DE_OUTRO * _cortes_matriz(o_segs, c2).sum(axis=0) + proprias if m else np.zeros(0)
    toques = _toques_matriz(o2, c2)
    sobre = _cortes_matriz(segs, o2)

    def encostos(a, b, ob):
        n = int(linhas[a:b].sum())
        n += PESO_TEXTO_SOBRE_TEXTO * (int(toques[ob:ob + k, a:b].sum()) + entre_si[0 if a == 0 else 1])
        return n + PESO_LINHA_DE_OUTRO * int(sobre[:, ob:ob + k].sum())
    if so_real:
        return encostos(m, 2 * m, k)
    n = encostos(0, m, 0)
    # o texto encolhido fica dentro do inflado: sem quase-encosto não há encosto
    return n + PESO_ENCOSTO_REAL * encostos(m, 2 * m, k) if n else 0


def _interacoes_py(op_a, op_b):
    """Matriz (len(op_a) × len(op_b)) dos encostos entre cada opção de um ferro e cada opção de outro, com os
    mesmos pesos da `conta` (linha × texto PESO_LINHA_DE_OUTRO, texto × texto PESO_TEXTO_SOBRE_TEXTO, o encosto de
    verdade mais PESO_ENCOSTO_REAL vezes), de uma vez só. Cada opção é (linhas, textos inflados, textos encolhidos)."""
    import numpy as np

    def junta(ops, k):
        arr = [g[k] for g in ops]
        idx = np.concatenate([np.full(len(a), i) for i, a in enumerate(arr)] + [np.zeros(0, dtype=int)])
        return np.concatenate(arr + [np.zeros((0, 4))]), idx.astype(int)
    saida = np.zeros((len(op_a), len(op_b)))

    def soma(m, ia, ib, peso):
        r, c = np.nonzero(m)
        np.add.at(saida, (ia[r], ib[c]), peso)
    sa, isa = junta(op_a, 0)
    sb, isb = junta(op_b, 0)
    for k, extra in ((1, 1), (2, PESO_ENCOSTO_REAL)):
        ca, ica = junta(op_a, k)
        cb, icb = junta(op_b, k)
        soma(_cortes_matriz(sa, cb), isa, icb, PESO_LINHA_DE_OUTRO * extra)
        r, c = np.nonzero(_cortes_matriz(sb, ca))
        np.add.at(saida, (ica[c], isb[r]), PESO_LINHA_DE_OUTRO * extra)
        soma(_toques_matriz(ca, cb), ica, icb, PESO_TEXTO_SOBRE_TEXTO * extra)
    return saida


def _afastar_textos_das_linhas(objetos, mm) -> None:
    """P.12d6f (07/12/2026, regra do Eng. Rodrigo de 22/11/2026: textos afastados das linhas de ferro e de cota em todos
    os detalhes): a última passada da planta conta, para cada ferro, os textos dele que encostam em linha (faces das
    vigas e pilares, barras e faixas dos outros ferros, as dele mesmo) ou em outro texto, e as linhas dele que passam
    sobre textos, com a largura real da Romans (`fonte_romans`), como o teste `colisao_textos`. A `_resolver_choques_
    finais` só mexe em ferro com texto sobre texto; aqui entram também os textos sobre linha. Opções, pela menor conta:
    o ponto e o lado da chamada ao longo do trecho reto, a chamada em uma ou duas linhas (a de duas linhas cabe numa
    das metades do negativo, fora da viga comum), e a linha da faixa com a largura «(L)». A barra representativa não
    muda; o ferro só troca o que deixa a conta dele MENOR (então a da planta também cai). Fora da conta: os blocos de
    enchimento da nervurada e da treliçada (fundo da laje inteira, como no TQS) e a tarja «IMPOSSÍVEL DIMENSIONAR»
    (por cima do elemento, de propósito)."""
    import numpy as np
    from estructo.desenho import ferro_desenho as fd
    from estructo.desenho.tarja_igualado import N_TARJA_IMPOSSIVEL
    escala = mm * 1000.0
    folga = FOLGA_TEXTO_LINHA_MM * mm
    fundo = (N_ENCHIMENTO, N_TARJA_IMPOSSIVEL)
    moveis = [o.ferro for o in objetos if o.ferro is not None and not o.ferro.so_relacao and o.nivel not in fundo
              and not fd.e_estribo(o.ferro) and not getattr(o.ferro, "faixa_estreita", False)
              and not getattr(o.ferro, "faixa_obliqua", False)]
    if not moveis:
        return

    campos = ("pontos", "faixa", "meio_chamada", "meio_reta", "vao_chamada", "lado_chamada_laje", "lado_texto_faixa",
              "recuo_texto_faixa_mm", "chamada_fracao", "chamada_abaixo_mm")
    ja_desenhadas = {}

    def geometria(g):
        # a mesma opção volta nas passadas seguintes e na troca conjunta: o desenho dela sai do que já foi feito
        chave = (id(g), repr([getattr(g, c, None) for c in campos]))
        if chave in ja_desenhadas:
            return ja_desenhadas[chave]
        rep = fd.representacao(g, escala, fd.FORMATO_LAJE)
        segs, _c = _geometria_desenhada(rep, mm)
        caixas = np.array([_caixa_do_texto(t, mm) for t in rep.textos if t.texto]).reshape(-1, 4)
        saida = (np.array([[p[0], p[1], q[0], q[1]] for p, q in segs]).reshape(-1, 4), caixas + infla,
                 caixas + encolhe)
        ja_desenhadas[chave] = saida
        return saida

    infla = np.array([-folga, -folga, folga, folga])
    encolhe = -np.array([-1.0, -1.0, 1.0, 1.0]) * FOLGA_ENCOSTO_REAL_MM * mm
    fixos_segs, fixos_caixas, fixos_est = [], [], []
    for o in objetos:
        if o.nivel in fundo:
            continue
        pr = o.primitiva
        if pr is not None and getattr(pr, "tipo", "") in ("Linha", "Polilinha") and len(pr.pontos) >= 2 \
                and not getattr(pr, "viga_ou_pilar", False):     # texto de armadura pode sobrepor viga e pilar
            pts = [tuple(map(float, q)) for q in pr.pontos] + ([tuple(map(float, pr.pontos[0]))]
                                                               if getattr(pr, "fechada", False) else [])
            fixos_segs += [[p[0], p[1], q[0], q[1]] for p, q in zip(pts, pts[1:]) if math.dist(p, q) > 1e-12]
        a = o.anotacao
        if a is not None and getattr(a, "tipo", "") == "Texto" and a.pontos and a.texto:
            fixos_caixas.append(_caixa_da_anotacao(a, mm))
            fixos_est.append(list(np.array(fixos_caixas[-1]) + encolhe))
        g = o.ferro
        if g is not None and g not in moveis and not g.so_relacao:
            try:
                sg, cg, eg = geometria(g)
            except Exception as erro:             # noqa: BLE001 — ferro de outro formato
                _recusada("ferros fixos (afastar textos)", erro)
                continue
            fixos_segs += sg.tolist()
            fixos_caixas += cg.tolist()
            fixos_est += eg.tolist()
    fixos_segs = np.array(fixos_segs).reshape(-1, 4)
    fixos_caixas = np.array(fixos_caixas).reshape(-1, 4)
    fixos_est = np.array(fixos_est).reshape(-1, 4)
    geo = {id(g): geometria(g) for g in moveis}
    # PG.33 (11/12/2026): a vizinhança e a conta são funções puras da geometria guardada em `geo`; enquanto nenhum
    # ferro troca de geometria (`versao`), a mesma pergunta devolve a mesma resposta guardada (a última passada, que
    # só confirma que nada muda, e as contas repetidas do `abrir_lugar` saem da memória, com o mesmo resultado)
    versao = [0]
    memo_viz, memo_conta = {}, {}
    # GD.20 (22/12/2026): a conta e as interações pelo núcleo compilado; `_conta_textos_py` e `_interacoes_py` são a
    # referência e a reserva
    conta_rs, interacoes_rs = _nucleo_textos()
    pesos = (PESO_LINHA_DE_OUTRO, PESO_TEXTO_SOBRE_TEXTO, PESO_ENCOSTO_REAL)

    def trocar(f, gf):
        geo[id(f)] = gf
        versao[0] += 1
        memo_viz.clear()
        memo_conta.clear()

    def vizinhanca(f, sem=()):
        chave = (id(f),) + tuple(id(h) for h in sem)
        if chave not in memo_viz:
            memo_viz[chave] = _vizinhanca(f, sem)
        return memo_viz[chave]

    def _vizinhanca(f, sem=()):
        """As linhas e os textos de tudo menos o ferro `f` (fixos e os outros ferros), juntos para a conta; sem os
        ferros `sem` também, quando a geometria deles entra depois."""
        outros = [geo[id(g)] for g in moveis if g is not f and all(g is not h for h in sem)]
        segs = np.concatenate([fixos_segs] + [o[0] for o in outros])
        caixas = np.concatenate([fixos_caixas] + [o[1] for o in outros])
        est = np.concatenate([fixos_est] + [o[2] for o in outros])
        # só o que fica ao alcance das opções do ferro (a barra inteira, a chamada e a troca de barra em volta)
        sg, cx, _e = geo[id(f)]
        xs = np.concatenate([sg[:, 0], sg[:, 2], cx[:, 0], cx[:, 2]])
        ys = np.concatenate([sg[:, 1], sg[:, 3], cx[:, 1], cx[:, 3]])
        if len(xs) == 0:
            return segs, caixas, est
        m = ALCANCE_OPCOES_M
        x0, x1, y0, y1 = xs.min() - m, xs.max() + m, ys.min() - m, ys.max() + m
        ps = ((np.minimum(segs[:, 0], segs[:, 2]) <= x1) & (np.maximum(segs[:, 0], segs[:, 2]) >= x0)
              & (np.minimum(segs[:, 1], segs[:, 3]) <= y1) & (np.maximum(segs[:, 1], segs[:, 3]) >= y0))
        pc = (caixas[:, 0] <= x1) & (caixas[:, 2] >= x0) & (caixas[:, 1] <= y1) & (caixas[:, 3] >= y0)
        return segs[ps], caixas[pc], est[pc]

    def conta(f, gf=None, viz=None, so_real=False) -> int:
        gf = gf if gf is not None else geo[id(f)]
        viz = viz if viz is not None else vizinhanca(f)
        chave = (id(gf), id(viz), so_real)
        guardada = memo_conta.get(chave)
        if guardada is not None and guardada[0] is gf and guardada[1] is viz:
            return guardada[2]
        n = conta_rs(gf, viz, pesos, so_real) if conta_rs is not None else \
            _conta_textos_py(gf, viz, parte_propria, so_real)
        memo_conta[chave] = (gf, viz, n)
        return n

    def guardar(f):
        return {c: _copia_estado(getattr(f, c, None)) for c in campos}

    def repor(f, est):
        for c, v in est.items():
            setattr(f, c, _copia_estado(v))

    memo_proprio = {}

    def parte_propria(gf):
        guardada = memo_proprio.get(id(gf))
        if guardada is None or guardada[0] is not gf:
            guardada = memo_proprio[id(gf)] = (gf, _parte_propria(gf))
        return guardada[1]

    def opcoes(f):
        a, b = _reta(f)
        k = 0 if abs(a[1] - b[1]) < abs(a[0] - b[0]) else 1          # ao longo da barra
        grupos = []
        if f.chamada_externa is None and f.chamada_abaixo_mm is not None:
            # o reforço do furo (L.7c4): a chamada ao longo do trecho (`chamada_fracao`) e o lado (`chamada_abaixo_mm`)
            from estructo.desenho import ferro_desenho as fd_
            # junto da barra (1,5 mm) e, com linha de chamada, mais longe (P.12d6f: o texto passa da ponta do reforço
            # da outra direção e só o toco fica no caminho)
            lados = tuple(v for g_ in (fd_.AFASTAMENTO_TEXTO_LAJE_MM,) + AFASTAMENTOS_CHAMADA_REFORCO_MM
                          for v in (-g_, g_ + fd_._altura("texto.corrente")))

            com_faixa = bool(f.faixa and len(f.faixa) >= 2 and getattr(f, "faixa_desenhada", True)
                             and math.dist(f.faixa[0], f.faixa[1]) > 1e-9)

            def ao_lado(fr, d_, longe=False):
                def aplicar(f):
                    f.chamada_fracao, f.chamada_abaixo_mm = fr, d_
                    if longe:                 # a linha da faixa do feixe vai para a outra ponta, longe da chamada
                        u = a[k] + (0.15 if fr > 0.5 else 0.85) * (b[k] - a[k])
                        q0, q1 = _faixa_cruzando_em(f, k, u)
                        f.faixa = [q0, q1] + list(f.faixa[2:])
                return aplicar
            grupos.append([ao_lado(fr, d_, longe) for fr in FRACOES_CHAMADA_REFORCO for d_ in lados
                           for longe in ((False, True) if com_faixa else (False,))])
        elif f.chamada_externa is None:
            def chamada(fr, lado, duas):
                def aplicar(f):
                    m = [a[0] + fr * (b[0] - a[0]), a[1] + fr * (b[1] - a[1])]
                    f.meio_chamada, f.meio_reta = list(m), list(m)
                    f.vao_chamada = 0.0 if duas else None
                    f.lado_chamada_laje = lado
                return aplicar
            fracoes = FRACOES_CHAMADA_LINHAS + (FRACOES_CHAMADA_CANTO_FINAL if getattr(f, "chamada_de_canto", False)
                                                else ())
            centrada = getattr(f, "chamada_centrada", False)
            if centrada:                       # sempre no meio do ferro (Eng. Rodrigo, 22/12/2026): só o lado muda
                fracoes = (0.5,)
            grupos.append([chamada(fr, lado, duas) for duas in ((False,) if centrada else (False, True))
                           for fr in fracoes for lado in (1.0, -1.0)])
        if f.faixa and len(f.faixa) >= 2 and getattr(f, "faixa_desenhada", True) and math.dist(f.faixa[0],
                                                                                               f.faixa[1]) > 1e-9:
            base_recuo = float(f.recuo_texto_faixa_mm or 0.0)

            def faixa(fr, lado, r):
                def aplicar(f):
                    u = a[k] + fr * (b[k] - a[k])
                    q0, q1 = _faixa_cruzando_em(f, k, u)
                    f.faixa = [q0, q1] + list(f.faixa[2:])
                    f.lado_texto_faixa, f.recuo_texto_faixa_mm = lado, base_recuo + r
                return aplicar
            grupos.append([faixa(fr, lado, r) for fr in _fracoes_da_faixa(f, FRACOES_FAIXA_LINHAS, mm)
                           for lado in (1.0, -1.0)
                           for r in RECUOS_LARGURA_FINAL_MM])
            # a barra representativa entre as de dentro da faixa (a primeira e a última, junto da viga ou do furo, ficam
            # de fora): a barra que passa sobre o título do pilar ou da viga vai para a vizinha
            esp = f.faixa[2] if len(f.faixa) >= 3 else None
            n = int(f.faixa[3]) if len(f.faixa) >= 4 and f.faixa[3] else 0
            if isinstance(esp, (int, float)) and n >= 5 and f.chamada is None and not getattr(f, "por_nervura", False):
                t0, t1 = sorted((f.faixa[0][1 - k], f.faixa[1][1 - k]))
                atual_t = a[1 - k]

                def barra(t, lado=None, fr_c=None):
                    def aplicar(f):
                        if lado is not None:      # a barra e o lado da chamada juntos (um sem o outro não sai)
                            f.lado_chamada_laje = lado
                        fr_m = fr_c
                        if f.meio_chamada is not None and fr_m is None:
                            a_, b_ = _reta(f)
                            L_ = math.dist(a_, b_)
                            m_ = f.meio_chamada
                            fr_m = (((m_[0] - a_[0]) * (b_[0] - a_[0]) + (m_[1] - a_[1]) * (b_[1] - a_[1])) / (L_ * L_)
                                    if L_ > 1e-12 else 0.5)
                        dv = t - _reta(f)[0][1 - k]
                        f.pontos = [[q[0], q[1] + dv] if k == 0 else [q[0] + dv, q[1]] for q in f.pontos]
                        if fr_m is not None:
                            a_, b_ = _reta(f)
                            m_ = [a_[0] + fr_m * (b_[0] - a_[0]), a_[1] + fr_m * (b_[1] - a_[1])]
                            f.meio_chamada, f.meio_reta = list(m_), list(m_)
                    return aplicar
                passo = (t1 - t0) / (n - 1)
                # no toco do furo as barras da ponta também valem: a de fora fica junto da face lateral do furo, que
                # não continua (o reforço do furo cabe entre ela e o reforço da outra direção)
                pontas = 0 if getattr(f, "toco_do_furo", None) else 1
                alvos = sorted({t0 + j * passo for j in range(pontas, n - pontas)
                                if not getattr(f, "chamada_centrada", False)
                                or not any(_alinhadas(f, g, mm, t0 + j * passo) for g in moveis)},
                               key=lambda t: abs(t - atual_t))
                # no toco, a barra, o lado e o ponto da chamada juntos (a barra que abre lugar ao reforço leva a
                # chamada dela para longe do reforço)
                fracoes = (None,) + (FRACOES_CHAMADA_TOCO if getattr(f, "toco_do_furo", None) else ())
                grupos.append([barra(t, lado, fr_c) for t in alvos[:BARRAS_TEXTO_LINHA] for lado in (None, 1.0, -1.0)
                               for fr_c in fracoes])
        return grupos

    def melhorar(f) -> bool:
        """Descida coordenada do ferro `f` sozinho; True se mudou."""
        viz = vizinhanca(f)

        def total(gf):
            return conta(f, gf, viz)
        atual = total(None)
        mudou = False
        for grupo in opcoes(f) if atual else ():
            base = guardar(f)
            melhor = (atual, None, None)
            for aplicar in grupo:
                repor(f, base)
                try:
                    aplicar(f)
                    gf = geometria(f)
                except Exception as erro:         # noqa: BLE001 — opção que o desenho não aceita
                    _recusada("opção de texto (custo total)", erro)
                    continue
                c = total(gf)
                if c < melhor[0]:
                    melhor = (c, guardar(f), gf)
                    if c == 0:                # nada encosta: não há opção melhor no grupo
                        break
            repor(f, base if melhor[1] is None else melhor[1])
            if melhor[1] is not None:
                atual = melhor[0]
                trocar(f, melhor[2])
                mudou = True
            if atual == 0:
                break
        return mudou

    sem_moveis = (fixos_segs, fixos_caixas, fixos_est)

    def todas_as_opcoes(f):
        """(estado, geometria) de cada opção de `f`, cada uma a partir do estado atual dele."""
        base, saida = guardar(f), []
        for grupo in opcoes(f):
            for aplicar in grupo:
                repor(f, base)
                try:
                    aplicar(f)
                    saida.append((guardar(f), geometria(f)))
                except Exception as erro:         # noqa: BLE001 — opção que o desenho não aceita
                    _recusada("opções de texto", erro)
                    continue
        repor(f, base)
        return saida

    def interacoes(op_a, op_b):
        a, b = [g for _e, g in op_a], [g for _e, g in op_b]
        if interacoes_rs is None:
            return _interacoes_py(a, b)
        return np.frombuffer(interacoes_rs(a, b, pesos), dtype=float).reshape(len(a), len(b))

    def abrir_lugar(f) -> bool:
        """O ferro que continua com texto encostado de verdade (o reforço do furo entre os tocos e a faixa vizinha)
        troca de opção junto com cada ferro que se move e em que ele encosta (no máximo `BLOQUEADORES_TEXTO_LINHA`):
        todas as opções de um contra todas as do outro, pela soma das duas contas, e a troca só fica se a soma cai."""
        # os ferros que barram as opções de `f` livres da fôrma e dos fixos (não só a opção atual: o toco que cruza a
        # chamada do reforço só aparece com ela fora do cruzamento com o outro reforço)
        op_livres = [(e, gf) for e, gf in [(None, geo[id(f)])] + todas_as_opcoes(f)
                     if conta(f, gf, sem_moveis) == 0]
        if not op_livres:
            return False
        # PG.26 (11/12/2026): todos os outros ferros numa matriz só (uma coluna por ferro); antes, uma `interacoes`
        # por ferro juntava de novo as opções de `f` a cada um. Pesos positivos: a contagem de não nulos é a mesma
        outros = [(i, g) for i, g in enumerate(moveis) if g is not f]
        cruzados = np.count_nonzero(interacoes(op_livres, [(None, geo[id(g)]) for _i, g in outros]), axis=0) \
            if outros else ()
        bloq = [(-int(n), i, g) for (i, g), n in zip(outros, cruzados, strict=True) if n]
        bloq = [g for _n, _i, g in sorted(bloq, key=lambda b: (b[0], b[1]))]
        mudou = False
        for g in bloq[:BLOQUEADORES_TEXTO_LINHA]:
            op_f = [(None, geo[id(f)])] + todas_as_opcoes(f)
            op_g = [(None, geo[id(g)])] + todas_as_opcoes(g)
            viz_f, viz_g = vizinhanca(f, sem=(g,)), vizinhanca(g, sem=(f,))
            a_f = np.array([conta(f, gf, viz_f) for _e, gf in op_f], dtype=float)
            a_g = np.array([conta(g, gg, viz_g) for _e, gg in op_g], dtype=float)
            total = a_f[:, None] + a_g[None, :] + 2 * interacoes(op_f, op_g)
            i_f, i_g = np.unravel_index(int(np.argmin(total)), total.shape)
            if total[i_f, i_g] < total[0, 0]:
                antes = guardar(f), guardar(g)
                for h, (est, _gh) in ((f, op_f[i_f]), (g, op_g[i_g])):
                    if est is not None:
                        repor(h, est)
                if _alinhadas(f, g, mm) and getattr(f, "chamada_centrada", False):     # as duas viraram um ferro só
                    repor(f, antes[0])
                    repor(g, antes[1])
                    continue
                for h, (est, gh) in ((f, op_f[i_f]), (g, op_g[i_g])):
                    if est is not None:
                        repor(h, est)
                        trocar(h, gh)
                mudou = True
        return mudou

    tentados = set()
    for _passada in range(PASSADAS_TEXTO_LINHA + 2):
        mudou = False
        for f in moveis:
            mudou |= melhorar(f)
        if not mudou:
            # quem continua com texto encostado de verdade tenta, uma vez, abrir lugar com os vizinhos; depois a
            # descida volta para os outros ferros se acomodarem
            for f in moveis:
                if id(f) not in tentados and conta(f, so_real=True):
                    tentados.add(id(f))
                    if abrir_lugar(f):
                        mudou = True
                        tentados.clear()      # os vizinhos mudaram: quem ficou preso tenta outra vez
                        tentados.add(id(f))
        if not mudou:
            break


def _chamada_do_canto(f, faixa, d: str, escala: int = E, painel=None) -> None:
    """L.7c5 (D-1140): armadura de canto. A barra representativa é a mais longe do canto, sem a linha da faixa nem as
    medidas (a forma e o C vão na relação); a chamada em duas linhas («2 N5 ø 6.3» / «C=150», sem o espaçamento, o
    das barras intercaladas no negativo de borda) a partir do cruzamento com a barra da outra direção do mesmo canto,
    de um lado da barra (acima ou abaixo, à esquerda ou à direita) escolhido por canto para as duas chamadas do canto
    caírem em quadrantes diferentes e longe dos títulos: o título do pilar de cima à esquerda fica dentro da laje (a
    chamada em x do canto x0/y1 vai para dentro); os títulos das vigas de baixo e da direita, dentro da laje, acham
    lugar ao longo da face ou passam para fora (`_deslocar_titulos_das_vigas`)."""
    from estructo.desenho import ferro_desenho as fd
    from estructo.desenho.fonte_romans import largura_do_texto
    k = 0 if d == "x" else 1
    mm = escala / 1000.0
    f.sem_espacamento = True
    f.faixa_desenhada = False
    f.medidas_na_planta = False
    f.vao_chamada = 0.0
    f.chamada_de_canto = True
    cham = fd.texto_chamada(f, formato=FORMATO_LAJE)
    alt = fd._altura("texto.corrente")
    w = max(largura_do_texto(cham[:cham.find(" C=")], alt), largura_do_texto(cham[cham.find(" C=") + 1:], alt)) * mm
    (xa, ya), (xb, yb) = faixa.eixo
    canto = getattr(faixa, "canto", ("x0", "y0"))
    sg = 1.0 if canto[k].endswith("0") else -1.0       # para dentro da laje, ao longo da barra
    c = [xa, ya]
    c[k] = getattr(faixa, "cruza", (xa, ya)[k]) + sg * (fd.AFASTAMENTO_TEXTO_LAJE_MM * mm + w / 2)
    f.meio_chamada = f.meio_reta = c
    # lado: +1 = acima da barra em x, à esquerda da barra em y (normal de leitura)
    if d == "x":
        f.lado_chamada_laje = -1.0 if canto in (("x1", "y0"), ("x0", "y1")) else 1.0
    else:
        f.lado_chamada_laje = -1.0 if canto == ("x1", "y1") else 1.0
    # a busca do fim (`_posicionar_faixas_dos_tocos`) parte daqui e troca a barra, o lado e o recuo se houver choque
    f.canto_do_ferro = (k, ct.posicoes_na_faixa(faixa, d), getattr(faixa, "cruza", (xa, ya)[k]), sg, w,
                        f.lado_chamada_laje)
    if painel is not None:                     # o vão livre: a chamada não sai dele (não passa sobre as vigas)
        (fx0, fx1), (fy0, fy1) = painel.faces("x"), painel.faces("y")
        f.canto_livre = (fx0, fy0, fx1, fy1)


def _chamada_do_colapso(f, faixa, d: str) -> None:
    """L.7c3 (D-496): barras contra colapso sobre o pilar. Barra representativa no eixo do pilar; chamada em duas
    linhas («6 N3 ø 8» / «C=144», sem o espaçamento) começando a AFASTA_PILAR_COLAPSO_MM da face do pilar: a da barra
    em x acima dela, à direita do pilar; a da barra em y à esquerda dela, abaixo do pilar (o nome do pilar fica à direita,
    embaixo). A largura da faixa ao lado da barra, fora dela (`recuo_texto_faixa_mm`)."""
    from estructo.desenho import ferro_desenho as fd
    from estructo.desenho.fonte_romans import largura_do_texto
    f.sem_espacamento = True
    f.faixa_estreita = False
    k = 0 if d == "x" else 1
    (xa, ya), (xb, yb) = faixa.eixo
    meio = ((xa + xb) / 2, (ya + yb) / 2)
    mm = E / 1000.0
    cham = fd.texto_chamada(f, formato=FORMATO_LAJE)
    alt = fd._altura("texto.corrente")
    w = max(largura_do_texto(cham[:cham.find(" C=")], alt), largura_do_texto(cham[cham.find(" C=") + 1:], alt)) * mm
    b_pilar = getattr(faixa, "largura_pilar", 0.30)
    desloc = b_pilar / 2 + AFASTA_PILAR_COLAPSO_MM * mm + w / 2
    sg = 1.0 if d == "x" else -1.0
    c = [meio[0], meio[1]]
    c[k] += sg * desloc
    f.meio_chamada = f.meio_reta = c
    f.vao_chamada = 0.0
    if f.faixa is not None:
        larg = math.dist(f.faixa[0], f.faixa[1]) / mm
        # o texto «(L)» ao lado da barra, não sobre ela (textos afastados das linhas de ferro): começa a
        # AFASTAMENTO_TEXTO_LAJE_MM da barra, à esquerda na faixa da barra em y e abaixo na da barra em x
        f.recuo_texto_faixa_mm = 0.0
        f.recuo_texto_faixa_mm = larg / 2 + fd.AFASTAMENTO_TEXTO_LAJE_MM - fd.recuo_texto_faixa_laje_mm(f)


AFASTA_PILAR_COLAPSO_MM = 1.5


def _largura_viga_comum(painel, pos, faixa) -> float:
    """Largura da viga sob o negativo de continuidade (o lado do painel mais perto do meio da barra)."""
    (xa, ya), (xb, yb) = faixa.eixo
    c = (xa + xb) / 2 if pos.direcao == "x" else (ya + yb) / 2
    lados = painel.lados_da_direcao(pos.direcao)
    eixos = painel.eixos(pos.direcao)
    return painel.apoios[min(zip(lados, eixos), key=lambda t: abs(t[1] - c))[0]].b


FOLGA_TEXTO_FAIXA_MM = 1.0


# chamada do ferro de laje: em duas linhas no ferro curto (pedido de 21/11/2026, confirmado pelo Eng. Rodrigo no cartão
# de 28/11/2026 contra a linha única da prancha 016; D-960 item 5). True = sempre numa linha, a partir da ponta da viga
CHAMADA_LAJE_UMA_LINHA = False
FAIXA_TITULO_LAJE_MM = 3.0          # mm de papel entre o nome da laje e as barras, faixas e linhas de base dos textos
# onde tentar o nome da laje quando o centro está ocupado (frações do painel), do centro para as bordas
_CANDIDATOS_TITULO_LAJE = tuple(sorted(((fx, fy) for fx in (0.5, 0.35, 0.65, 0.25, 0.75, 0.15, 0.85)
                                        for fy in (0.5, 0.4, 0.6, 0.3, 0.7, 0.2, 0.8, 0.12, 0.88)),
                                       key=lambda t: (abs(t[0] - 0.5) + abs(t[1] - 0.5), t)))


def _cabe_no_contorno(caixa, pts) -> bool:
    """A caixa (x0, y0, x1, y1) inteira dentro do contorno `pts`: os quatro cantos dentro e nenhum vértice dele na caixa."""
    from estructo.geometria import poligonos as pg
    x0, y0, x1, y1 = caixa
    return (all(pg.ponto_no_poligono(q, pts) == pg.DENTRO for q in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)))
            and not any(x0 < q[0] < x1 and y0 < q[1] < y1 for q in pts))


def _largura_do_titulo_da_laje(nome: str, mm: float) -> float:
    """A largura (m) reservada para o nome e o «h=» da laje."""
    return max(0.6 * NOME_MM * len(nome), 0.6 * DIM_MM * 4) * mm


def _caixa_do_titulo_da_laje(base, larg: float, mm: float) -> tuple:
    """A caixa do nome e do «h=» da laje, com o nome escrito a partir de `base` e a largura `larg` (m)."""
    return base[0], base[1] - 1.6 * NOME_MM * mm, base[0] + larg, base[1] + NOME_MM * mm


def _base_do_titulo_da_laje(contorno, base, larg: float, mm: float) -> tuple:
    """Onde escrever o nome da laje: em `base` (o centro da caixa), se o título cabe ali dentro do contorno; senão, na laje em «L»
    ou «U», em volta do ponto do título da fôrma (pedido do Eng. Rodrigo, 24/12/2026: o título dentro do contorno da laje)."""
    from estructo import planta as pl
    pts = [tuple(map(float, q)) for q in contorno]
    if len(pts) < 3 or _cabe_no_contorno(_caixa_do_titulo_da_laje(base, larg, mm), pts):
        return base
    c = pl.ponto_do_titulo_da_laje(pts)
    return c[0] - larg / 2, c[1] + 0.3 * NOME_MM * mm


def _textos_como_segmentos(f, mm) -> list:
    """Os textos da barra (chamada e comprimentos) como segmentos ao longo da linha de base, do meio ± meia largura
    (a chamada do ferro curto passa da barra: D-960)."""
    from estructo.desenho import ferro_desenho as fd
    from estructo.desenho.fonte_romans import largura_do_texto
    segs = []
    for t in fd._textos_laje(f, mm):
        (x, y), w = t.pontos[0], largura_do_texto(t.texto, t.altura_texto) * mm / 2
        c, s_ = math.cos(t.angulo), math.sin(t.angulo)
        segs.append(((x - c * w, y - s_ * w), (x + c * w, y + s_ * w)))
    return segs


def _caixa_cruza_segmento(caixa, a, b, folga) -> bool:
    """A caixa (x0, y0, x1, y1) chega a menos de `folga` do segmento ab (horizontal ou vertical, como as barras e as
    faixas da planta de lajes; inclinado: pela caixa envolvente)."""
    x0, y0, x1, y1 = caixa
    sx0, sx1 = sorted((a[0], b[0]))
    sy0, sy1 = sorted((a[1], b[1]))
    return x0 < sx1 + folga and x1 > sx0 - folga and y0 < sy1 + folga and y1 > sy0 - folga


def _centrar_chamadas_longas(ferros, mm) -> None:
    """Pedido do Eng. Rodrigo (22/11/2026 18h59 Cuiabá, negativo de continuidade da nervurada): ferro comprido leva a
    descrição em UMA linha, centrada no trecho reto. O negativo de continuidade só fica com a chamada numa das metades
    (fora da viga comum, em duas linhas) quando a chamada não cabe numa linha no trecho reto inteiro."""
    from estructo.desenho import ferro_desenho as fd
    from estructo.desenho.fonte_romans import largura_do_texto
    alt = fd._altura("texto.corrente")
    for f in ferros:
        if f.meio_chamada is None or f.vao_chamada is None or f.vao_chamada == 0.0 or not f.largura_da_faixa_na_planta:
            continue                    # vão zero: duas linhas fora do meio de propósito (região maciça, D-502)
        reta = max(math.dist(a, b) for a, b in zip(f.pontos, f.pontos[1:]))
        if f.chamada_uma_linha or largura_do_texto(fd.texto_chamada(f, formato=fd.FORMATO_LAJE), alt) * mm <= reta:
            # o comprimento do trecho reto também centrado no ferro (pedido de 22/11/2026 19h22 Cuiabá)
            f.meio_chamada = f.meio_reta = f.vao_chamada = None


def _afastar_textos_das_faixas(ferros, mm) -> None:
    """A largura «(L)» de cada faixa fica junto da ponta direita dela (no sentido de leitura); se a faixa de outra
    barra cruza ali, o texto recua até depois do cruzamento (pedido de 21/11/2026: texto da faixa à direita)."""
    from estructo.desenho import ferro_desenho as fd
    from estructo.desenho.fonte_romans import largura_do_texto
    alt = fd._altura("texto.faixa")
    linhas = [(f, tuple(f.faixa[0]), tuple(f.faixa[1])) for f in ferros if f.faixa]
    for f, a, b in linhas:
        horizontal = abs(a[1] - b[1]) < 1e-9
        k = 0 if horizontal else 1                     # a coordenada ao longo da faixa (leitura: +x ou +y)
        fim = max(a[k], b[k])
        outro = a[1 - k]
        largura = largura_do_texto(f"({round(math.dist(a, b) * 100):d})", alt)
        for _g, c, d in linhas:
            if _g is f or (abs(c[1] - d[1]) < 1e-9) == horizontal:
                continue
            lo, hi = sorted((c[1 - k], d[1 - k]))
            if not lo - 1e-9 <= outro <= hi + 1e-9:
                continue
            dc = (fim - c[k]) / mm                        # mm de papel da ponta até o cruzamento
            r0 = fd.recuo_texto_faixa_laje_mm(f)
            if r0 - FOLGA_TEXTO_FAIXA_MM <= dc <= r0 + largura + FOLGA_TEXTO_FAIXA_MM:
                f.recuo_texto_faixa_mm += dc + FOLGA_TEXTO_FAIXA_MM - r0


def _afastar_textos_das_faixas_dos_titulos(ferros, titulos, mm) -> None:
    """A largura «(L)» da faixa recua ao longo dela até sair de cima do título do pilar («P2» / «20/20»), que fica junto
    do vértice do pilar, dentro da laje (pedido de 28/11/2026, fila da D-960), e (L.7c5) das chamadas da armadura de
    canto, que ficam perto da ponta das faixas dos negativos."""
    from estructo.desenho import ferro_desenho as fd
    from estructo.desenho.fonte_romans import largura_do_texto
    alt = fd._altura("texto.faixa")
    caixas = []
    for t in titulos:
        (x, y), w = t.pontos[0], largura_do_texto(t.texto, t.altura_texto) * mm
        caixas.append((x, y, x + w, y + t.altura_texto * mm))
    for f in ferros:
        if getattr(f, "chamada_de_canto", False):
            for t in fd.representacao(f, round(mm * 1000), formato=fd.FORMATO_LAJE).textos:
                q = _caixa_texto(t, mm, True)
                fo = FOLGA_TEXTO_FAIXA_MM * mm
                caixas.append((min(p[0] for p in q) - fo, min(p[1] for p in q) - fo, max(p[0] for p in q) + fo,
                               max(p[1] for p in q) + fo))
    for f in ferros:
        if not f.faixa:
            continue
        a, b = tuple(f.faixa[0]), tuple(f.faixa[1])
        horizontal = abs(a[1] - b[1]) < 1e-9
        k = 0 if horizontal else 1
        fim, outro = max(a[k], b[k]), a[1 - k]
        largura = largura_do_texto(f"({round(math.dist(a, b) * 100):d})", alt)
        banda = (alt + 2 * FOLGA_TEXTO_FAIXA_MM) * mm          # o texto fica de um dos lados da linha da faixa
        for _ in range(len(caixas) + 1):
            r0 = fd.recuo_texto_faixa_laje_mm(f)
            lo, hi = fim - (r0 + largura) * mm, fim - r0 * mm
            bate = [c for c in caixas
                    if c[k] < hi and c[k + 2] > lo and c[1 - k] < outro + banda and c[3 - k] > outro - banda]
            if not bate:
                break
            abaixo = min(c[k] for c in bate)                     # o texto termina antes do título, com folga
            f.recuo_texto_faixa_mm += (fim - abaixo) / mm + FOLGA_TEXTO_FAIXA_MM - r0


FOLGA_FAIXA_BARRA_MM = 2.0     # papel livre entre a linha de uma faixa e a barra ou a faixa paralela mais perto
FRACOES_FAIXA_BARRA = tuple(0.05 * i for i in range(2, 19))


def _afastar_faixas_das_barras(objetos, mm) -> None:
    """D-2468: com a largura dividida em faixas, a linha de uma delas pode cair em cima de uma barra paralela da outra
    direção (as duas viram uma linha só no papel). As faixas de `faixa_da_regiao` que ficam a menos de
    FOLGA_FAIXA_BARRA_MM de uma barra ou de outra faixa paralela, no mesmo trecho, andam ao longo da própria barra até o
    ponto livre mais perto em que os textos não encostam em mais nada do que antes. As vizinhas na mesma linha andam
    junto (as cotas das larguras continuam em fila)."""
    import numpy as np
    from estructo.desenho import ferro_desenho as fd
    from estructo.desenho.fonte_romans import largura_do_texto
    escala = mm * 1000.0
    ferros = [o.ferro for o in objetos if o.ferro is not None and not o.ferro.so_relacao and o.ferro.pontos]
    alvo = [f for f in ferros if (getattr(f, "faixa_da_regiao", False) or getattr(f, "chamada_centrada", False)) and f.faixa
            and math.dist(f.faixa[0], f.faixa[1]) > 1e-9]
    if not alvo:
        return
    # os textos da fôrma têm a inserção à esquerda, na base
    textos = np.array([(x, y, x + largura_do_texto(t.texto, t.altura_texto) * mm, y + t.altura_texto * mm)
                       for t in (o.anotacao for o in objetos) if t is not None and t.texto and not t.angulo
                       for x, y in [t.pontos[0]]], dtype=float).reshape(-1, 4)

    def geometria(f):
        segs, caixas = _geometria_desenhada(fd.representacao(f, escala, fd.FORMATO_LAJE), mm)
        return (np.array([(*a, *b) for a, b in segs], dtype=float).reshape(-1, 4),
                np.array(caixas, dtype=float).reshape(-1, 4))

    def eixo(f):
        a, b = _reta(f)
        return 0 if abs(a[1] - b[1]) < abs(a[0] - b[0]) else 1

    def paralelas(f, fixas):
        """Quantas linhas de `fixas` correm junto da faixa de `f`, no mesmo trecho."""
        k = eixo(f)
        u = f.faixa[0][k]
        lo, hi = sorted((f.faixa[0][1 - k], f.faixa[1][1 - k]))
        return sum(1 for a, b in fixas if abs(a[k] - b[k]) < 1e-6 and abs(a[k] - u) < FOLGA_FAIXA_BARRA_MM * mm
                   and min(max(a[1 - k], b[1 - k]), hi) - max(min(a[1 - k], b[1 - k]), lo) > FOLGA_FAIXA_BARRA_MM * mm)

    grupos: dict = {}
    for f in alvo:
        k = eixo(f)
        grupos.setdefault((k, round(f.faixa[0][k], 4)), []).append(f)
    for (k, _u), grupo in grupos.items():
        dentro = {id(f) for f in grupo}
        outros = [g for g in ferros if id(g) not in dentro]
        fixas = [_reta(g) for g in outros]
        fixas += [(tuple(g.faixa[0]), tuple(g.faixa[1])) for g in outros if g.faixa and getattr(g, "faixa_desenhada", True)]
        if not any(paralelas(f, fixas) for f in grupo):
            continue
        geo = [geometria(g) for g in outros]
        o_segs = np.concatenate([g[0] for g in geo] + [np.zeros((0, 4))])
        o_caixas = np.concatenate([g[1] for g in geo] + [np.zeros((0, 4)), textos])

        def conta(o_segs=o_segs, o_caixas=o_caixas, grupo=grupo, fixas=fixas):
            minhas = [geometria(f) for f in grupo]
            segs, caixas = (np.concatenate([m[i] for m in minhas]) for i in (0, 1))
            return (sum(paralelas(f, fixas) for f in grupo),
                    int(_cortes_matriz(np.concatenate([o_segs, segs]), caixas).sum()) + int(_cortes_matriz(segs, o_caixas).sum())
                    + int(_toques_matriz(caixas, o_caixas).sum()) + int(_toques_matriz(caixas, caixas).sum()) - len(caixas))

        antes = [[list(f.faixa[0]), list(f.faixa[1])] for f in grupo]
        u0, inicial = grupo[0].faixa[0][k], conta()

        def por(u, grupo=grupo, k=k):
            for f in grupo:
                q0, q1 = _faixa_cruzando_em(f, k, u)
                f.faixa = [q0, q1] + list(f.faixa[2:])

        a, b = _reta(grupo[0])
        melhor = None
        for fr in FRACOES_FAIXA_BARRA:
            u = a[k] + fr * (b[k] - a[k])
            if any(not min(p[k], q[k]) < u < max(p[k], q[k]) for p, q in map(_reta, grupo)):
                continue
            por(u)
            n, textos_ = conta()
            if n < inicial[0] and textos_ <= inicial[1] and (melhor is None or (n, abs(u - u0)) < melhor[0]):
                melhor = ((n, abs(u - u0)), u)
        if melhor is not None:
            por(melhor[1])
        else:
            for f, (q0, q1) in zip(grupo, antes):
                f.faixa = [q0, q1] + list(f.faixa[2:])


def _reta(f):
    """O trecho reto (o mais longo) da barra representativa."""
    pts = [tuple(p) for p in f.pontos]
    return max(zip(pts, pts[1:]), key=lambda s: math.dist(*s))


FOLGA_CHAMADA_CRUZAMENTO_MM = 1.0   # papel livre entre a ponta da chamada e a linha que cruza a barra


def _faixa_de_uma_barra_no_ponto(objetos) -> None:
    """Ferro de uma barra só com faixa de comprimento: a faixa vira o ponto da barra (`ds.Faixa` recusa comprimento
    com 1 barra; 08/12/2026, OBRA-7 12-RESERVATÓRIO: uma faixa de 15 cm com 1 barra derrubava as plantas de lajes da
    obra inteira). Só na planta de lajes: no editor a faixa encurtada até 1 barra continua recusada."""
    for o in objetos:
        f = o.ferro
        if f is not None and f.faixa and len(f.faixa) == 4 and f.faixa[3] == 1 and \
                tuple(f.faixa[0]) != tuple(f.faixa[1]):
            f.faixa = [f.faixa[0], f.faixa[0], *f.faixa[2:]]


def _faixas_fora_das_chamadas(ferros, mm) -> bool:
    """Eng. Rodrigo (22/12/2026): o texto fica centralizado em relação ao ferro. Onde a linha da faixa da própria barra
    cruzaria a chamada centrada e sobra ferro além do texto, a linha vai para o meio dessa sobra. Diz se moveu alguma."""
    from estructo.desenho import ferro_desenho as fd
    from estructo.desenho.fonte_romans import largura_do_texto
    alt = fd._altura("texto.corrente")
    moveu = False
    for f in ferros:
        if f.meio_chamada is not None or f.meio_reta is not None or not f.faixa:
            continue
        a, b = _reta(f)
        k = 0 if abs(a[1] - b[1]) < 1e-9 else 1
        lo, hi = sorted((a[k], b[k]))
        u, meio = f.faixa[0][k], (lo + hi) / 2
        meia = largura_do_texto(fd.texto_chamada(f, formato=fd.FORMATO_LAJE), alt) / 2 * mm \
            + FOLGA_CHAMADA_CRUZAMENTO_MM * mm
        if abs(f.faixa[0][k] - f.faixa[1][k]) > 1e-9 or abs(u - meio) > meia or hi - meio - meia < mm:
            continue
        f.faixa[0], f.faixa[1] = _faixa_cruzando_em(f, k, (meio + meia + hi) / 2 if u >= meio else (lo + meio - meia) / 2)
        moveu = True
    return moveu


SEPARA_ALINHADAS_MM = 8.0            # papel entre duas barras em sequência: cabe a chamada de uma ao lado da outra
FOLGA_PONTAS_ALINHADAS_MM = 5.0      # pontas mais perto que isto, na mesma linha, parecem um ferro só
PESO_ALINHADAS = 100
BARRAS_FORA_DA_CHAMADA = 24          # posições tentadas para a barra que cruza a chamada de outra (e para as faixas)


def _mesma_faixa_estreita(f, g, mm) -> bool:
    """Se as barras `f` e `g` representam a mesma faixa, estreita demais para as duas ficarem a `SEPARA_ALINHADAS_MM` uma da outra."""
    if not f.faixa or not g.faixa:
        return False
    k = 0 if abs(_reta(f)[0][1] - _reta(f)[1][1]) < 1e-9 else 1
    da_f, da_g = (sorted((q.faixa[0][1 - k], q.faixa[1][1 - k])) for q in (f, g))
    return max(abs(u - v) for u, v in zip(da_f, da_g)) < 0.02 and 0.7 * (da_f[1] - da_f[0]) < SEPARA_ALINHADAS_MM * mm


def _alinhadas(f, g, mm, t=None) -> bool:
    """As barras `f` (na posição transversal `t`, ou onde está) e `g`, na mesma linha e com as pontas encostadas ou
    sobrepostas: no papel, um ferro só. O reforço do furo, a armadura de canto e as faixas estreitas têm arranjo
    próprio e não contam."""
    if g is f or not g.faixa or g.chamada_abaixo_mm is not None or getattr(g, "chamada_de_canto", False) \
            or getattr(g, "faixa_estreita", False):
        return False
    (a, b), (c, d) = _reta(f), _reta(g)
    k = 0 if abs(a[1] - b[1]) < 1e-9 else 1
    if (0 if abs(c[1] - d[1]) < 1e-9 else 1) != k:
        return False
    separa = SEPARA_ALINHADAS_MM * mm
    if _mesma_faixa_estreita(f, g, mm):                        # uma em cada lado da faixa basta
        separa = 0.7 * abs(f.faixa[1][1 - k] - f.faixa[0][1 - k])
    return abs((a[1 - k] if t is None else t) - c[1 - k]) < separa - 1e-9 and \
        max(min(a[k], b[k]), min(c[k], d[k])) - min(max(a[k], b[k]), max(c[k], d[k])) < FOLGA_PONTAS_ALINHADAS_MM * mm


def _barras_fora_das_chamadas(ferros, mm, titulos=()) -> None:
    """A chamada fica no meio do ferro (Eng. Rodrigo, 22/12/2026); quem sai de cima dela é a linha que a cruza. A barra
    representativa pode ser qualquer uma da faixa dela, e a linha da faixa cruza o ferro em qualquer ponto: a barra ou a
    faixa que passa sobre uma chamada centrada vai para a posição livre mais próxima. Sem posição livre, fica onde está
    (o texto pode ser cruzado). Duas barras em sequência na mesma linha, com as pontas encostadas ou sobrepostas, parecem
    um ferro só com dois textos (Eng. Rodrigo, 22/12/2026, 23h23): uma delas vai para o lado, antes de tudo o mais, e as
    passadas finais não as juntam de novo. `titulos`: caixas (x0, y0, x1, y1) dos textos da fôrma, que a barra não
    cobre."""
    from estructo.desenho import ferro_desenho as fd
    from estructo.desenho.fonte_romans import largura_do_texto
    alt = fd._altura("texto.corrente")
    banda = (fd.AFASTAMENTO_TEXTO_LAJE_MM + 1.2 * alt) * mm
    folga = FOLGA_CHAMADA_CRUZAMENTO_MM * mm

    guardados: dict = {}                       # id do ferro → {conta: valor}; só `menor` muda um ferro, e tira o dele

    def guardar(conta):
        def valor(f):
            do_ferro = guardados.setdefault(id(f), {})
            if conta not in do_ferro:
                do_ferro[conta] = conta(f)
            return do_ferro[conta]
        return valor

    @guardar
    def eixo(f):
        a, b = _reta(f)
        return 0 if abs(a[1] - b[1]) < 1e-9 else 1

    @guardar
    def caixa(f):
        """A faixa de papel da chamada, dos dois lados do ferro (o lado é escolhido depois)."""
        a, b = _reta(f)
        k, L = eixo(f), math.dist(a, b)
        cham = fd.texto_chamada(f, formato=fd.FORMATO_LAJE)
        w = largura_do_texto(cham, alt) * mm
        q = cham.find(" C/") if " C/" in cham else cham.find(" C=")
        if w > L and q > 0:                    # ferro curto: em duas linhas
            w = max(largura_do_texto(cham[:q], alt), largura_do_texto(cham[q + 1:], alt)) * mm
        m, v = (a[k] + b[k]) / 2, a[1 - k]
        c = [0.0] * 4
        c[k], c[k + 2], c[1 - k], c[3 - k] = m - w / 2 - folga, m + w / 2 + folga, v - banda, v + banda
        return c

    @guardar
    def linhas(f):
        saida = [_reta(f)]
        if f.faixa and len(f.faixa) >= 2:
            saida.append((tuple(f.faixa[0]), tuple(f.faixa[1])))
        return saida

    centradas = [f for f in ferros if getattr(f, "chamada_centrada", False)]

    def choques(f) -> int:
        """Linhas transversais sobre a chamada de `f` e chamadas (e títulos) sob as linhas de `f`."""
        def sobre(ls, c, k):
            return sum(1 for p, q in ls if abs(p[1 - k] - q[1 - k]) > 1e-9 and _seg_no_retangulo(p, q, c))
        n = 0
        if f in centradas:
            n += sum(sobre(linhas(g), caixa(f), eixo(f)) for g in ferros if g is not f) + sobre(linhas(f)[1:], caixa(f), eixo(f))
        n += sum(sobre(linhas(f), caixa(g), eixo(g)) for g in centradas if g is not f)
        n += sum(1 for c in titulos for p, q in linhas(f)[:1] if _seg_no_retangulo(p, q, c))
        if f in centradas:                     # nem texto sobre texto
            c = caixa(f)
            n += sum(1 for o in [caixa(g) for g in centradas if g is not f] + list(titulos) if _caixas_se_tocam(c, o))
        return n + PESO_ALINHADAS * sum(1 for g in ferros if _alinhadas(f, g, mm))

    def menor(f, aplicar, valores, atual) -> None:
        def por(u):
            aplicar(u)
            guardados.pop(id(f), None)
        base, melhor = choques(f), None
        if not base:
            return
        for u in sorted(valores, key=lambda x: abs(x - atual)):
            por(u)
            n = choques(f)
            if n < base:
                base, melhor = n, u
                if not n:
                    break
        por(atual if melhor is None else melhor)

    # as da mesma faixa estreita (linha de pilares da nervurada protendida): uma num lado dela, a seguinte no outro
    soltas = [f for f in centradas if f.faixa and not getattr(f, "faixa_estreita", False) and not getattr(f, "toco_do_furo", None)]
    for k in (0, 1):
        fila = sorted((f for f in soltas if eixo(f) == k), key=lambda f: min(q[k] for q in _reta(f)))
        fixas: dict = {}                       # id do ferro → o lado da faixa em que ficou
        for i, f in enumerate(fila):
            for g in fila[i + 1:]:
                if id(g) not in fixas and _mesma_faixa_estreita(f, g, mm) and _alinhadas(f, g, mm, _reta(g)[0][1 - k]):
                    lado = fixas.setdefault(id(f), 1)
                    fixas[id(g)] = 1 - lado
        for f in fila:
            if id(f) in fixas:
                dv = sorted(q[1 - k] for q in f.faixa[:2])[fixas[id(f)]] - _reta(f)[0][1 - k]
                f.pontos = [[q[0], q[1] + dv] if k == 0 else [q[0] + dv, q[1]] for q in f.pontos]
                f.barra_fixa = True
                guardados.pop(id(f), None)

    for f in ferros:
        fx = f.faixa
        if not fx or len(fx) < 4 or getattr(f, "faixa_estreita", False) or getattr(f, "toco_do_furo", None) \
                or getattr(f, "chamada_de_canto", False) or fd.e_estribo(f) or f.so_relacao or f not in centradas:
            continue
        k, a, b = eixo(f), *_reta(f)
        if abs(fx[0][k] - fx[1][k]) > 1e-9:
            continue
        lo, hi = sorted((a[k], b[k]))

        def faixa(u, f=f, k=k):
            f.faixa[0], f.faixa[1] = _faixa_cruzando_em(f, k, u)

        def barra(t, f=f, k=k):
            dv = t - _reta(f)[0][1 - k]
            f.pontos = [[q[0], q[1] + dv] if k == 0 else [q[0] + dv, q[1]] for q in f.pontos]
        na_viga = getattr(f, "trecho_na_viga", None) or (2.0, 2.0)
        menor(f, faixa, [lo + (hi - lo) * i / BARRAS_FORA_DA_CHAMADA for i in range(1, BARRAS_FORA_DA_CHAMADA)
                         if not na_viga[0] <= i / BARRAS_FORA_DA_CHAMADA <= na_viga[1]], fx[0][k])
        t0, t1 = sorted((fx[0][1 - k], fx[1][1 - k]))
        n = int(fx[3] or 0)
        if n >= 5 and f.chamada is None and not getattr(f, "por_nervura", False) and not getattr(f, "barra_fixa", False):
            passo = max(1, (n - 2) // BARRAS_FORA_DA_CHAMADA)     # as pontas da faixa, junto da viga, ficam de fora
            fila = [g for g in ferros if _alinhadas(f, g, mm)]
            menor(f, barra, [t0 + (t1 - t0) * j / (n - 1) for j in range(1, n - 1, passo)], a[1 - k])
            for g in fila:
                if not _alinhadas(f, g, mm):
                    f.barra_fixa = g.barra_fixa = True


def _centrar_chamadas_no_ferro(ferros, mm, titulos=()) -> None:
    """Todas as plantas de lajes: a chamada fica centrada no trecho reto, mesmo que outra barra ou linha a cruze
    (Eng. Rodrigo, 22/12/2026: «texto do ferro centralizado em relação ao ferro, mesmo que cause sobreposição»). A
    linha da faixa da própria barra e as barras que podem mudar de lugar saem de baixo dela. A da faixa junto da viga fica
    fora (D-2643): centrada, ela cairia sobre a da outra direção, que cruza a barra no canto."""
    ferros = [f for f in ferros if f.largura_da_faixa_na_planta]
    for f in ferros:                           # a continuidade curta, em duas linhas numa das metades: também no meio
        if f.meio_chamada is not None and f.vao_chamada:
            f.meio_chamada = f.meio_reta = f.vao_chamada = None
    for f in ferros:                           # as passadas finais (`_resolver_choques_finais` e a seguinte) a mantêm no meio
        f.chamada_centrada = f.meio_chamada is None and not getattr(f, "chamada_de_canto", False) \
            and not getattr(f, "toco_do_furo", None)
    _faixas_fora_das_chamadas(ferros, mm)
    _barras_fora_das_chamadas(ferros, mm, titulos)
    _afastar_textos_das_faixas(ferros, mm)


def _caixa_do_texto(t, mm):
    """Retângulo (x0, y0, x1, y1) em m de um texto da planta de lajes (inserção no meio da base, `ferro_desenho`)."""
    from estructo.desenho.fonte_romans import largura_do_texto
    (px, py), alt = t.pontos[0], float(t.altura_texto)
    w, h = largura_do_texto(t.texto, alt) * mm, alt * mm
    ux, uy = math.cos(t.angulo or 0.0), math.sin(t.angulo or 0.0)
    nx, ny = -uy, ux
    xs = [px - ux * w / 2, px + ux * w / 2, px - ux * w / 2 + nx * h, px + ux * w / 2 + nx * h]
    ys = [py - uy * w / 2, py + uy * w / 2, py - uy * w / 2 + ny * h, py + uy * w / 2 + ny * h]
    return (min(xs), min(ys), max(xs), max(ys))


def _caixa_da_anotacao(a, mm):
    """Retângulo (x0, y0, x1, y1) em m de um texto da fôrma (títulos de vigas e pilares, nome da laje): a inserção é
    a ponta ESQUERDA da base (`_texto`), não o meio, como nos textos de ferro (`_caixa_do_texto`). L.7c6: as buscas
    das chamadas de canto e das faixas estreitas usavam a caixa centrada e deixavam a chamada sobre o «20/20»."""
    q = _caixa_texto(a, mm, False)
    return (min(c[0] for c in q), min(c[1] for c in q), max(c[0] for c in q), max(c[1] for c in q))


def _caixas_se_tocam(a, b) -> bool:
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


FOLGA_CHAMADA_ESTREITA_MM = 0.6      # papel livre em volta da chamada das faixas estreitas
PASSADAS_FAIXAS_ESTREITAS = 2
PESO_TEXTO_SOBRE_TEXTO = 20     # texto sobre texto é pior que texto sobre linha (uma linha = 1)
PESO_FERRO_NO_CAPITEL = 5         # D-4330: a linha de ferro contra a da cubeta, nas faixas do capitel
LINHA_DE_CHAMADA_MAX_MM = 25.0   # linha de chamada mais longa aceita para a chamada fora da barra (1,25 m em 1:50)


def _geometria_desenhada(rep, mm):
    """(segmentos, caixas de texto) de uma `ferro_desenho.Representacao` (eixo, faixa, setas e textos)."""
    segs, caixas = [], []
    for pr in list(rep.eixo) + list(rep.faixa):
        tipo = getattr(pr, "tipo", "")
        if tipo in ("Linha", "Polilinha") and len(pr.pontos) >= 2:
            pts = [tuple(map(float, q)) for q in pr.pontos]
            segs += [(p, q) for p, q in zip(pts, pts[1:]) if math.dist(p, q) > 1e-12]
    caixas += [_caixa_do_texto(t, mm) for t in rep.textos if t.texto]
    return segs, caixas


def _cortes(segs, cx) -> int:
    """Quantos segmentos (array n×4: x0, y0, x1, y1) passam dentro do retângulo `cx` (Liang–Barsky vetorizado)."""
    import numpy as np
    if len(segs) == 0:
        return 0
    x0, y0, x1, y1 = cx
    ax, ay, bx, by = segs.T                    # só os segmentos com a caixa envolvente na do retângulo (VI.10e9: mesmo resultado)
    segs = segs[((ax <= x1) | (bx <= x1)) & ((ax >= x0) | (bx >= x0)) & ((ay <= y1) | (by <= y1)) & ((ay >= y0) | (by >= y0))]
    if len(segs) == 0:
        return 0
    px, py, dx, dy = segs[:, 0], segs[:, 1], segs[:, 2] - segs[:, 0], segs[:, 3] - segs[:, 1]
    t0 = np.zeros(len(segs))
    t1 = np.ones(len(segs))
    ok = np.ones(len(segs), dtype=bool)
    for pp, qq in ((-dx, px - x0), (dx, x1 - px), (-dy, py - y0), (dy, y1 - py)):
        par = np.abs(pp) < 1e-15
        ok &= ~(par & (qq < 0))
        with np.errstate(divide="ignore", invalid="ignore"):
            r = np.where(par, 0.0, qq / np.where(par, 1.0, pp))
        t0 = np.where(~par & (pp < 0), np.maximum(t0, r), t0)
        t1 = np.where(~par & (pp > 0), np.minimum(t1, r), t1)
    return int(np.count_nonzero(ok & (t0 <= t1)))


def _cortes_matriz(segs, caixas):
    """`_cortes_matriz_py` (a referência) pelo núcleo compilado quando ele existe (GD.15, 14/12/2026: OBRA-3, Cobertura,
    75 mil chamadas com matrizes pequenas, ~3 s em numpy → ~0,2 s; mesmo resultado, tests/test_gd15_cortes_rust.py)."""
    import numpy as np
    rs = _nucleo_cortes()
    if rs is not None and isinstance(segs, np.ndarray) and isinstance(caixas, np.ndarray) and segs.ndim == 2 \
            and caixas.ndim == 2 and segs.dtype == np.float64 and caixas.dtype == np.float64:
        return np.frombuffer(rs(segs, caixas), dtype=bool).reshape(len(segs), len(caixas))
    return _cortes_matriz_py(segs, caixas)


_NUCLEO_CORTES: list = []


def _nucleo_cortes():
    """`estructo_nucleo.cortes_matriz`, ou None (sem o núcleo, ou `ESTRUCTO_NUCLEO=python`)."""
    if not _NUCLEO_CORTES:
        from estructo.geometria import nucleo
        rs = nucleo.modulo()
        _NUCLEO_CORTES.append(getattr(rs, "cortes_matriz", None) if rs is not None else None)
    return _NUCLEO_CORTES[0]


def _cortes_matriz_py(segs, caixas):
    """Matriz n×m: o segmento i (array n×4: x0, y0, x1, y1) passa dentro do retângulo j (array m×4), contato na borda
    incluído. Separação por eixos: as caixas envolventes se tocam e os quatro cantos do retângulo não ficam todos do
    mesmo lado da reta do segmento (o segmento de comprimento nulo é o ponto). P.12d6f: 2,7 vezes mais rápido que o
    Liang–Barsky de `_cortes`, com o mesmo resultado fora dos contatos exatos na borda."""
    import numpy as np
    if len(segs) == 0 or len(caixas) == 0:
        return np.zeros((len(segs), len(caixas)), dtype=bool)
    px, py, qx, qy = segs[:, 0:1], segs[:, 1:2], segs[:, 2:3], segs[:, 3:4]
    x0, y0, x1, y1 = caixas[:, 0], caixas[:, 1], caixas[:, 2], caixas[:, 3]
    ok = ((np.minimum(px, qx) <= x1) & (np.maximum(px, qx) >= x0) & (np.minimum(py, qy) <= y1)
          & (np.maximum(py, qy) >= y0))
    # a reta do segmento, dy·x − dx·y + k, nos quatro cantos: o mínimo e o máximo saem dos extremos de cada termo
    dx, dy = qx - px, qy - py
    k = dx * py - dy * px
    if ok.size > _CORTES_DENSO:
        # PG.26 (11/12/2026): na matriz grande (todas as opções de um ferro × as de outro) só uns 3 % dos pares têm
        # as caixas se tocando; a reta só é testada neles, com as mesmas operações na mesma ordem (mesmo resultado)
        i, j = np.nonzero(ok)
        dxi, dyi, ki = dx[i, 0], dy[i, 0], k[i, 0]
        ax0, ax1, by0, by1 = dyi * x0[j], dyi * x1[j], dxi * y0[j], dxi * y1[j]
        lo = np.minimum(ax0, ax1) - np.maximum(by0, by1) + ki
        hi = np.maximum(ax0, ax1) - np.minimum(by0, by1) + ki
        ok[i, j] = (lo <= 0) & (hi >= 0)
        return ok
    ax0, ax1, by0, by1 = dy * x0, dy * x1, dx * y0, dx * y1
    lo = np.minimum(ax0, ax1) - np.maximum(by0, by1) + k
    hi = np.maximum(ax0, ax1) - np.minimum(by0, by1) + k
    return ok & (lo <= 0) & (hi >= 0)


_CORTES_DENSO = 4096       # PG.26: acima disso, `_cortes_matriz` testa a reta só nos pares com as caixas se tocando


def _toques_matriz(a, b):
    """Matriz n×m: a caixa i de `a` toca a caixa j de `b`."""
    import numpy as np
    if len(a) == 0 or len(b) == 0:
        return np.zeros((len(a), len(b)), dtype=bool)
    return ((a[:, 0:1] < b[:, 2]) & (b[:, 0] < a[:, 2:3]) & (a[:, 1:2] < b[:, 3]) & (b[:, 1] < a[:, 3:4]))


def _toques(caixas, cx) -> int:
    """Quantas caixas (array m×4) tocam o retângulo `cx`."""
    import numpy as np
    if len(caixas) == 0:
        return 0
    return int(np.count_nonzero((caixas[:, 0] < cx[2]) & (cx[0] < caixas[:, 2]) & (caixas[:, 1] < cx[3])
                                & (cx[1] < caixas[:, 3])))


def _segmento_em_caixas(seg, caixas) -> int:
    """Quantas caixas (array m×4) o segmento atravessa."""
    import numpy as np
    if len(caixas) == 0:
        return 0
    (px, py), (qx, qy) = seg
    caixas = caixas[(caixas[:, 0] <= max(px, qx)) & (caixas[:, 2] >= min(px, qx)) & (caixas[:, 1] <= max(py, qy))
                    & (caixas[:, 3] >= min(py, qy))]
    if len(caixas) == 0:
        return 0
    dx, dy = qx - px, qy - py
    t0 = np.zeros(len(caixas))
    t1 = np.ones(len(caixas))
    ok = np.ones(len(caixas), dtype=bool)
    for pp, qq in ((-dx, px - caixas[:, 0]), (dx, caixas[:, 2] - px), (-dy, py - caixas[:, 1]), (dy, caixas[:, 3] - py)):
        if abs(pp) < 1e-15:
            ok &= qq >= 0
            continue
        r = qq / pp
        if pp < 0:
            t0 = np.maximum(t0, r)
        else:
            t1 = np.minimum(t1, r)
    return int(np.count_nonzero(ok & (t0 <= t1)))


def _barras_perto(f, g) -> bool:
    """As barras de `f` e `g` se cruzam ou correm no mesmo pilar: a caixa de uma toca a da outra."""
    def caixa(h, folga):
        xs, ys = [q[0] for q in _reta(h)], [q[1] for q in _reta(h)]
        return min(xs) - folga, min(ys) - folga, max(xs) + folga, max(ys) + folga
    return _caixas_se_tocam(caixa(f, 0.5), caixa(g, 0.0))


def _posicionar_chamadas_das_faixas_estreitas(objetos, mm) -> None:
    """L.7c1 (laje lisa, faixas de 35 cm sobre os pilares, 7 mm em 1:50): cada faixa escolhe em conjunto com as
    outras, pela regra geral de que o texto fica afastado das linhas de ferro e de cota e dos outros textos (regras de
    desenho técnico, 20/11 e 22/11/2026; pedido de 29/11/2026: nenhum texto cruzando linha):
    - a barra representativa: uma das barras da faixa (a atual ou 5 posições entre a primeira e a última);
    - a chamada: numa linha (1,5 + 2 mm cabem entre duas barras vizinhas) ou em duas, ao longo do trecho reto (até 1/4
      do texto além da ponta);
    - a linha da distribuição e a largura «(25)» dela, ao longo do trecho reto.
    Custo: as linhas que cada texto da faixa cruza (também as dela), os textos que ele toca (peso 20) e os textos dos
    outros que as linhas dela cruzam. Duas passadas, cada faixa escolhendo com as outras fixas; a geometria de cada
    opção é a do desenho (`ferro_desenho.representacao`) transladada."""
    import numpy as np

    from estructo.desenho import ferro_desenho as fd
    ferros = [o.ferro for o in objetos if o.ferro is not None]
    alvo = [f for f in ferros if getattr(f, "faixa_estreita", False) and f.faixa and len(f.pontos) >= 2
            and f.largura_da_faixa_na_planta]             # a junto da viga já tem o lugar dela (D-2643)
    if not alvo:
        return
    escala = mm * 1000.0
    folga = FOLGA_CHAMADA_ESTREITA_MM * mm

    def inflar(q):
        return (q[0] - folga, q[1] - folga, q[2] + folga, q[3] + folga)

    def arr(xs, n=4):
        return np.array(xs, dtype=float).reshape(-1, n)

    def segarr(segs):
        return arr([[p[0], p[1], q[0], q[1]] for p, q in segs])
    segs_fixos, caixas_fixas, das_cubetas = [], [], set()
    for o in objetos:
        pr = o.primitiva
        if pr is not None and getattr(pr, "tipo", "") in ("Linha", "Polilinha") and len(pr.pontos) >= 2:
            pts = [tuple(map(float, q)) for q in pr.pontos]
            novos = list(zip(pts, pts[1:])) + ([(pts[-1], pts[0])] if getattr(pr, "fechada", False) else [])
            segs_fixos += novos
            if o.nivel == N_ENCHIMENTO:
                das_cubetas.update(novos)
        a = o.anotacao
        if a is not None and getattr(a, "tipo", "") == "Texto" and a.pontos and a.texto:
            caixas_fixas.append(_caixa_do_texto(a, mm))
    for g in ferros:
        if g in alvo:
            continue
        try:
            sg, cx = _geometria_desenhada(fd.representacao(g, escala, fd.FORMATO_LAJE), mm)
        except Exception:           # noqa: BLE001 — ferro de outro formato: só o eixo
            pts = [tuple(map(float, q)) for q in g.pontos]
            sg, cx = list(zip(pts, pts[1:])), []
        segs_fixos += sg
        caixas_fixas += cx

    def partes(f):
        """(barra, linhas da faixa, caixas da chamada, caixas da largura da faixa) como desenhadas agora."""
        rep = fd.representacao(f, escala, fd.FORMATO_LAJE)
        barra = [s_ for pr in rep.eixo if getattr(pr, "tipo", "") in ("Linha", "Polilinha")
                 for s_ in zip(map(tuple, pr.pontos), map(tuple, pr.pontos[1:])) if math.dist(*s_) > 1e-12]
        lin = [s_ for pr in rep.faixa if getattr(pr, "tipo", "") in ("Linha", "Polilinha")
               for s_ in zip(map(tuple, pr.pontos), map(tuple, pr.pontos[1:])) if math.dist(*s_) > 1e-12]
        cham = [inflar(_caixa_do_texto(t, mm)) for t in rep.textos if t.texto and not t.texto.startswith("(")]
        larg = [inflar(_caixa_do_texto(t, mm)) for t in rep.textos if t.texto and t.texto.startswith("(")]
        return barra, lin, cham, larg
    # a largura «(L)» da faixa estreita centrada na linha da distribuição (o recuo da faixa de laje a põe além da ponta
    # direita, fora da faixa de 35 cm e sobre as barras da vizinha); com a linha junto da ponta da barra, o texto fica
    # além da ponta, sem cruzar barra nenhuma
    from estructo.desenho.fonte_romans import largura_do_texto
    alt_f = fd._altura("texto.faixa")
    for f in alvo:
        f.recuo_texto_faixa_mm = 0.0
        largura = math.dist(f.faixa[0], f.faixa[1]) / mm
        texto = f"({round(math.dist(f.faixa[0], f.faixa[1]) * 100):d})"
        f.recuo_texto_faixa_mm = (largura - largura_do_texto(texto, alt_f)) / 2 - fd.recuo_texto_faixa_laje_mm(f)
    estado = {}
    for f in alvo:
        b_, l_, c_, w_ = partes(f)
        estado[id(f)] = (b_ + l_, c_ + w_)

    def configurar(f, v, c, duas, uf, lado=None):
        if lado is not None:
            f.lado_texto_faixa = lado
        (a, b) = _reta(f)
        horizontal = abs(a[1] - b[1]) < 1e-9
        dv = v - (a[1] if horizontal else a[0])                 # a barra inteira, com as dobras (VI.10e9)
        f.pontos = [[q[0], q[1] + dv] if horizontal else [q[0] + dv, q[1]] for q in f.pontos]
        f.meio_chamada = f.meio_reta = [c, v] if horizontal else [v, c]
        f.vao_chamada = 0.0 if duas else 1e9
        ini, fim = f.faixa[0], f.faixa[1]
        f.faixa = [[uf, ini[1]] if horizontal else [ini[0], uf], [uf, fim[1]] if horizontal else [fim[0], uf]] \
            + list(f.faixa[2:])

    def escolher(f, sem_textos=False) -> int:
        """O melhor lugar de `f` com as outras fixas; devolve o custo. `sem_textos`: os textos das outras faixas do capitel não contam."""
        (a, b) = _reta(f)
        horizontal = abs(a[1] - b[1]) < 1e-9
        k = 0 if horizontal else 1                  # coordenada ao longo da barra
        lo, hi = sorted((a[k], b[k]))
        v0 = a[1 - k]
        uf0 = f.faixa[0][k]
        c_ref = (lo + hi) / 2
        t_a, t_b = sorted((f.faixa[0][1 - k], f.faixa[1][1 - k]))
        # D-4330: a faixa do capitel é mais larga que a de 35 cm do pilar da maciça, com mais posições para a barra
        n_reps = 12 if getattr(f, "no_capitel", False) else 4
        reps = sorted({v0} | ({t_a + (t_b - t_a) * x / n_reps for x in range(n_reps + 1)} if t_b > t_a + 1e-9 else set()))
        # a geometria de referência (v0, c_ref, uf0) com a chamada em uma e em duas linhas
        base, larg0 = {}, {}
        lado0 = getattr(f, "lado_texto_faixa", 1.0)
        for duas in (False, True):
            configurar(f, v0, c_ref, duas, uf0)
            base[duas] = partes(f)
        for lado in (1.0, -1.0):
            configurar(f, v0, c_ref, False, uf0, lado)
            larg0[lado] = partes(f)[3]
        f.lado_texto_faixa = lado0
        barra0, lin0 = base[False][0], base[False][1]

        def mover(xs, du, dv):
            """As caixas ou os segmentos (n×4) deslocados de `du` (K valores ou um) ao longo da barra e `dv` através dela: (n·K)×4."""
            du = np.atleast_1d(np.asarray(du, dtype=float))
            d = np.empty((len(du), 4))
            d[:, k] = d[:, 2 + k] = du
            d[:, 1 - k] = d[:, 3 - k] = dv
            return (xs[:, None, :] + d[None, :, :]).reshape(-1, 4)

        def por_opcao(matriz, n):
            """A soma de uma matriz (linhas × n·K caixas) por opção K."""
            return matriz.sum(axis=0).reshape(n, -1).sum(axis=0) if n and len(matriz) else 0
        # até onde vão a barra (dentro da faixa), a chamada (até 0,35 dela além da ponta) e a largura da faixa
        r = (t_b - t_a) + max((q[2 + k_] - q[k_] for d_ in base for q in base[d_][2] + larg0[1.0] for k_ in (0, 1)), default=0.0) + 20.0 * mm
        zona = (min(a[0], b[0]) - r, min(a[1], b[1]) - r, max(a[0], b[0]) + r, max(a[1], b[1]) + r)
        outros_s = segs_fixos + [s_ for g in alvo if g is not f for s_ in estado[id(g)][0]]
        outros_c = caixas_fixas + [q for g in alvo if g is not f and not (sem_textos and getattr(g, "no_capitel", False))
                                   for q in estado[id(g)][1]]
        na_zona = [s_ for s_ in outros_s if _caixas_se_tocam(
            (min(s_[0][0], s_[1][0]) - 1e-9, min(s_[0][1], s_[1][1]) - 1e-9,
             max(s_[0][0], s_[1][0]) + 1e-9, max(s_[0][1], s_[1][1]) + 1e-9), zona)]
        O = segarr(na_zona)
        # D-4330: junto do capitel, a linha clara da cubeta pesa menos que a de ferro (o texto cabe entre as barras, não na cubeta)
        peso = PESO_FERRO_NO_CAPITEL if getattr(f, "no_capitel", False) else 1
        O_cub = segarr([s_ for s_ in na_zona if s_ in das_cubetas]) if peso > 1 else None
        OB = arr([q for q in outros_c if _caixas_se_tocam(q, zona)])
        OB_fixo = arr([q for q in caixas_fixas if _caixas_se_tocam(q, zona)])

        # D-4330: no capitel, a barra não fica na mesma linha da de outro pilar (as duas em sequência parecem uma só)
        na_linha = [_reta(g)[0][1 - k] for g in alvo if g is not f and getattr(f, "no_capitel", False)
                    and (abs(_reta(g)[0][1] - _reta(g)[1][1]) < 1e-9) == horizontal
                    and max(q[k] for q in _reta(g)) > lo - 1.0 and min(q[k] for q in _reta(g)) < hi + 1.0]

        barras, linhas = segarr(barra0), segarr(lin0)
        chamadas, larguras = {d_: arr(base[d_][2]) for d_ in base}, {l_: arr(larg0[l_]) for l_ in larg0}

        def entre_si(cxs):
            return int(_toques_matriz(cxs, cxs).sum()) - len(cxs)

        def custos_de(v, duas, c, uf, lado):
            """O custo de cada opção: `c` (a chamada) ou `uf` (a linha da distribuição) é um vetor, o outro um número ou também um vetor."""
            dc, du, dv = np.atleast_1d(c) - c_ref, np.atleast_1d(uf) - uf0, v - v0
            cham, larg = chamadas[duas], larguras[lado]
            barra = mover(barras, 0.0, dv)
            n = np.zeros(max(len(dc), len(du)))
            fixas = np.vstack([O, barra])
            for q, d_, t_ in ((cham, dc, dv), (larg, du, 0.0)):
                cx = mover(q, d_, t_)
                n = n + peso * por_opcao(_cortes_matriz(fixas, cx), len(q)) + PESO_TEXTO_SOBRE_TEXTO * por_opcao(
                    _toques_matriz(OB, cx), len(q))
                if peso > 1:
                    n = n - (peso - 1) * por_opcao(_cortes_matriz(O_cub, cx), len(q))
            # a chamada contra a linha da distribuição e a largura dela, que andam juntas: só o deslocamento relativo conta
            relativa = mover(cham, dc - du, dv)
            n = n + peso * (por_opcao(_cortes_matriz(linhas, relativa), len(cham)) + int(_cortes_matriz(linhas, larg).sum()))
            n = n + PESO_TEXTO_SOBRE_TEXTO * (2 * por_opcao(_toques_matriz(larg, relativa), len(cham)) + entre_si(cham) + entre_si(larg))
            n = n + peso * (int(_cortes_matriz(barra, OB).sum())
                            + _cortes_matriz(mover(linhas, du, 0.0), OB).sum(axis=1).reshape(len(linhas), -1).sum(axis=0))
            if peso > 1:                 # a barra sobre o nome do pilar, que não anda, pesa como texto sobre texto
                n = n + PESO_TEXTO_SOBRE_TEXTO * int(_cortes_matriz(barra, OB_fixo).sum())
            return n + 2 * peso * sum(1 for q in na_linha if abs(q - v) < mm)
        # a chamada pode sair da barra até 0,35 da largura dela (fica pelo menos 15 % sobre a barra); a linha da
        # distribuição vai de uma ponta à outra da barra
        w_ch = max((q[2 + k] - q[k] for q in base[False][2]), default=0.0)
        passo = (hi - lo + 0.7 * w_ch) / 32
        cs = [lo - 0.35 * w_ch + passo * n for n in range(33)]

        def sobre_a_barra(cs_, duas):
            """D-4330: no capitel, a chamada não passa da ponta da barra (as faixas do pilar vizinho estão ali)."""
            m = max((q[2 + k] - q[k] for q in base[duas][2]), default=0.0) / 2
            return cs_ if peso == 1 or hi - lo <= 2 * m else sorted({min(max(c, lo + m), hi - m) for c in cs_})
        ufs = [lo + 0.01 + (hi - lo - 0.02) * n / 24 for n in range(25)]
        melhor = None
        for v in reps:
            for duas in (False, True):
                # a chamada com a faixa onde está, depois a linha da distribuição com essa chamada
                def melhores(cs_, n, v=v, duas=duas):
                    cs_ = np.asarray(cs_, dtype=float)
                    custos_ = custos_de(v, duas, cs_, uf0, lado0)
                    ordem = np.lexsort((np.abs(cs_ - (lo + 0.75 * (hi - lo))), custos_))[:n]
                    return [(int(custos_[q]), float(cs_[q])) for q in ordem]
                perto = melhores(sobre_a_barra(cs, duas), 3)
                if peso > 1 and perto[0][0] >= peso:            # entre os pontos da grade, junto dos melhores
                    perto = melhores(sobre_a_barra([c + passo * n / 5 for _n, c in perto for n in range(-3, 4)], duas), 1)
                cb = perto[0][1]
                opcoes = [uf0, *ufs]
                por_lado = {lado: custos_de(v, duas, cb, opcoes, lado) for lado in (1.0, -1.0)}
                for q, uf in enumerate(opcoes):
                    for lado in (1.0, -1.0):
                        chave = (int(por_lado[lado][q]), duas, abs(v - v0) > 1e-9, lado < 0, abs(uf - lo - 0.12 * (hi - lo)))
                        if melhor is None or chave < melhor[0]:
                            melhor = (chave, (v, cb, duas, uf, lado))
        configurar(f, *melhor[1])
        b_, l_, c_, w_ = partes(f)
        estado[id(f)] = (b_ + l_, c_ + w_)
        return melhor[0][0]

    for _passada in range(PASSADAS_FAIXAS_ESTREITAS):
        for f in alvo:
            escolher(f)

    # D-4330: as faixas do capitel se cruzam nas duas direções, e uma pode ficar presa num lugar ruim pelos textos das que escolheram
    # antes. Ela escolhe sem esses textos e as outras escolhem de novo; vale se a soma dos custos cai
    def guardado():
        return [(g, [list(q) for q in g.pontos], g.meio_chamada, g.meio_reta, g.vao_chamada, list(g.faixa),
                 getattr(g, "lado_texto_faixa", 1.0), estado[id(g)]) for g in do_capitel]
    do_capitel = [f for f in alvo if getattr(f, "no_capitel", False)]
    custos = {id(f): escolher(f) for f in do_capitel}
    for f in do_capitel:
        if custos[id(f)] < PESO_FERRO_NO_CAPITEL:            # sobre a linha clara da cubeta pode
            continue
        antes = guardado()
        escolher(f, sem_textos=True)
        perto = [g for g in do_capitel if g is not f and _barras_perto(f, g)]
        for g in perto:
            escolher(g)
        novos = custos | {id(g): escolher(g) for g in [*perto, f]}
        if sum(novos.values()) < sum(custos.values()):
            custos = novos
            continue
        for g, pontos, mc, mr, vao, faixa, lado, est in antes:
            g.pontos, g.meio_chamada, g.meio_reta, g.vao_chamada, g.faixa, g.lado_texto_faixa = pontos, mc, mr, vao, faixa, lado
            estado[id(g)] = est
    _chamadas_com_linha_de_chamada(alvo, estado, segs_fixos, caixas_fixas, partes, inflar, mm, das_cubetas)


def _chamadas_com_linha_de_chamada(alvo, estado, segs_fixos, caixas_fixas, partes, inflar, mm, das_cubetas=()) -> None:
    """Onde a chamada não achou lugar junto da barra sem cruzar linha nem tocar texto (faixas de 35 cm muito juntas),
    ela vai para o lugar livre mais perto, numa linha, com linha de chamada até a ponta da barra (como as chamadas de
    canto da L.10n5, `Ferro.chamada_externa`). A linha de chamada pode cruzar barras, mas não textos."""
    import numpy as np

    from estructo.desenho import ferro_desenho as fd
    from estructo.desenho.fonte_romans import largura_do_texto
    alt = fd._altura("texto.corrente")

    def arr(xs):
        return np.array(xs, dtype=float).reshape(-1, 4)
    for f in alvo:
        b_, l_, cham, larg = partes(f)
        outros_s = segs_fixos + [s_ for g in alvo if g is not f for s_ in estado[id(g)][0]] + b_ + l_
        outros_c = caixas_fixas + [q for g in alvo if g is not f for q in estado[id(g)][1]] + larg
        if das_cubetas and getattr(f, "no_capitel", False):        # D-4330: a chamada não sai da barra só pela linha clara da cubeta
            outros_s = [s_ for s_ in outros_s if s_ not in das_cubetas]
        O = arr([[p[0], p[1], q[0], q[1]] for p, q in outros_s])
        OB = arr(outros_c)
        if all(_cortes(O, q) == 0 and _toques(OB, q) == 0 for q in cham):
            continue
        # FR.5b: sem lugar livre, aceita o lugar que cruza MENOS linhas que o atual (nunca toca texto); com lugar livre
        # ele ganha (menos cortes primeiro, depois a linha de chamada mais curta)
        atual = max(_cortes(O, q) for q in cham)
        (a, b) = _reta(f)
        horizontal = abs(a[1] - b[1]) < 1e-9
        texto = fd.texto_chamada(f, formato=fd.FORMATO_LAJE)
        w, h = largura_do_texto(texto, alt) * mm, alt * mm
        melhor = None
        k = 0 if horizontal else 1
        lo, hi = sorted((a[k], b[k]))
        v = a[1 - k]
        # todos os lugares de uma vez: o ponto `u` ao longo da barra e `t` através dela
        u, t = (m.ravel() for m in np.meshgrid(np.arange(lo - w - 1.0, hi + w + 1.0, 0.1), v + np.arange(-1.5, 1.5001, 0.05),
                                               indexing="ij"))
        ua, ub = a[k], b[k]
        ta, tb = a[1 - k], b[1 - k]
        perto_a = np.hypot(ua - u, ta - t) <= np.hypot(ub - u, tb - t)
        ur, tr = np.where(perto_a, ua, ub), np.where(perto_a, ta, tb)
        comeca = ur < u                                            # o texto começa no ponto; senão, acaba nele
        u0, u1 = np.where(comeca, u, u - w), np.where(comeca, u + w, u)
        t0, t1 = (t, t + h) if horizontal else (t - h, t)
        ui, ti = np.where(comeca, u - 0.5 * mm, u + 0.5 * mm), (t0 + t1) / 2
        n = np.hypot(ui - ur, ti - tr)
        cx = np.array(inflar((u0, t0, u1, t1) if horizontal else (t0, u0, t1, u1))).T
        ok = np.nonzero((n <= LINHA_DE_CHAMADA_MAX_MM * mm) & ~_toques_matriz(cx, OB).any(axis=1))[0]
        zona = (cx[ok].min(axis=0)[:2], cx[ok].max(axis=0)[2:]) if len(ok) else None
        if zona is not None:
            perto = ((np.minimum(O[:, 0], O[:, 2]) <= zona[1][0]) & (np.maximum(O[:, 0], O[:, 2]) >= zona[0][0])
                     & (np.minimum(O[:, 1], O[:, 3]) <= zona[1][1]) & (np.maximum(O[:, 1], O[:, 3]) >= zona[0][1]))
            cortes = _cortes_matriz(O[perto], cx[ok]).sum(axis=0)
            for m in np.lexsort((n[ok], cortes)):
                q = ok[m]
                if cortes[m] >= max(atual, 1):
                    break
                ini, alvo_p = ((ui[q], ti[q]), (ur[q], tr[q])) if horizontal else ((ti[q], ui[q]), (tr[q], ur[q]))
                if not _segmento_em_caixas((ini, alvo_p), OB):
                    ponto = [float(u[q]), float(t[q])]
                    melhor = (None, ponto if horizontal else ponto[::-1], 0.0 if comeca[q] else 1.0)
                    break
        if melhor is None:
            continue
        f.chamada_externa = melhor[1]
        f.angulo_chamada_externa = 0.0 if horizontal else math.pi / 2
        f.alinhamento_chamada_externa = melhor[2]
        b_, l_, cham, larg = partes(f)
        estado[id(f)] = (b_ + l_, cham + larg)


def _tirar_chamadas_sobre_textos(objetos, mm) -> None:
    """VI.11e3t3 (D-2733): a chamada que, depois de todas as passadas, continua em cima de outro texto (faixas curtas junto do
    furo na viga: tira, nervura e faixa da viga lado a lado) vai para o lugar livre mais perto, com linha de chamada
    (`_chamadas_com_linha_de_chamada`). Uma de cada vez, a barra mais curta primeiro: a outra do par pode ficar onde está.
    A chamada centrada não sai do meio do ferro, mesmo sobreposta (Eng. Rodrigo, 22/12/2026)."""
    import numpy as np

    from estructo.desenho import ferro_desenho as fd
    from estructo.desenho.tarja_igualado import N_TARJA_IMPOSSIVEL
    escala, folga = mm * 1000.0, FOLGA_CHAMADA_ESTREITA_MM * mm
    fundo = (N_ENCHIMENTO, N_TARJA_IMPOSSIVEL)

    def e_chamada(t) -> bool:
        return " N" in t.texto or "C/" in t.texto or "C=" in t.texto

    def geometria(g):
        """(linhas, caixas dos textos, quais são da chamada) do ferro como está agora."""
        rep = fd.representacao(g, escala, fd.FORMATO_LAJE)
        ts = [t for t in rep.textos if t.texto]
        return _geometria_desenhada(rep, mm)[0], [_caixa_do_texto(t, mm) for t in ts], [e_chamada(t) for t in ts]
    segs_fixos, caixas_fixas, geo, moveis = [], [], {}, []
    for o in objetos:
        if o.nivel in fundo:
            continue
        pr, a, g = o.primitiva, o.anotacao, o.ferro
        if pr is not None and getattr(pr, "tipo", "") in ("Linha", "Polilinha") and len(pr.pontos) >= 2:
            pts = [tuple(map(float, q)) for q in pr.pontos]
            segs_fixos += list(zip(pts, pts[1:])) + ([(pts[-1], pts[0])] if getattr(pr, "fechada", False) else [])
        if a is not None and getattr(a, "tipo", "") == "Texto" and a.pontos and a.texto:
            caixas_fixas.append(_caixa_da_anotacao(a, mm))
        if g is None or g.so_relacao:
            continue
        try:
            geo[id(g)] = geometria(g)
        except Exception as erro:                 # noqa: BLE001 — ferro de outro formato
            _recusada("chamadas sobre textos", erro)
            continue
        if (g.chamada is None and g.chamada_externa is None and g.chamada_abaixo_mm is None and len(g.pontos) >= 2
                and not fd.e_estribo(g) and not getattr(g, "faixa_obliqua", False)
                and not getattr(g, "chamada_centrada", False)):
            moveis.append(g)
    encolhe = np.array([1.0, 1.0, -1.0, -1.0]) * FOLGA_ENCOSTO_REAL_MM * mm

    def sobre_texto(f) -> bool:
        outras = np.array([q for i, g in geo.items() if i != id(f) for q in g[1]] + caixas_fixas).reshape(-1, 4) + encolhe
        _s, caixas, chama = geo[id(f)]
        return any(_toques(outras, np.array(q) + encolhe) for q, c in zip(caixas, chama) if c)

    def partes(f):
        rep = fd.representacao(f, escala, fd.FORMATO_LAJE)
        barra, lin = ([s_ for pr in prs if getattr(pr, "tipo", "") in ("Linha", "Polilinha")
                       for s_ in zip(map(tuple, pr.pontos), map(tuple, pr.pontos[1:])) if math.dist(*s_) > 1e-12]
                      for prs in (rep.eixo, rep.faixa))
        caixas = [(inflar(_caixa_do_texto(t, mm)), e_chamada(t)) for t in rep.textos if t.texto]
        return barra, lin, [q for q, c in caixas if c], [q for q, c in caixas if not c]

    def inflar(q):
        return (q[0] - folga, q[1] - folga, q[2] + folga, q[3] + folga)
    for f in sorted(moveis, key=lambda g: math.dist(*_reta(g))):
        if not sobre_texto(f):
            continue
        outros = [g for i, g in geo.items() if i != id(f)]
        _chamadas_com_linha_de_chamada([f], {}, segs_fixos + [s_ for g in outros for s_ in g[0]],
                                       caixas_fixas + [q for g in outros for q in g[1]], partes, inflar, mm)
        geo[id(f)] = geometria(f)
    _reassentar_chamadas_externas(objetos, geo, geometria, sobre_texto, partes, inflar, segs_fixos, caixas_fixas, mm)


def _reassentar_chamadas_externas(objetos, geo, geometria, sobre_texto, partes, inflar, segs_fixos, caixas_fixas, mm) -> None:
    """D-3103: a chamada que já tem linha de chamada e ficou em cima de outro texto (duas faixas vizinhas do contorno) procura outro lugar
    com os textos dos outros como estão agora; sem lugar livre, fica onde estava."""
    from estructo.desenho import ferro_desenho as fd
    campos = ("chamada_externa", "angulo_chamada_externa", "alinhamento_chamada_externa")
    for f in [o.ferro for o in objetos if o.ferro is not None and id(o.ferro) in geo]:
        if f.chamada_externa is None or fd.e_estribo(f) or getattr(f, "faixa_obliqua", False) or not sobre_texto(f):
            continue
        antes = [getattr(f, c) for c in campos]
        outros = [g for i, g in geo.items() if i != id(f)]
        f.chamada_externa = None
        _chamadas_com_linha_de_chamada([f], {}, segs_fixos + [s_ for g in outros for s_ in g[0]],
                                       caixas_fixas + [q for g in outros for q in g[1]], partes, inflar, mm)
        geo[id(f)] = geometria(f)
        if f.chamada_externa is None or sobre_texto(f):
            for c, v in zip(campos, antes):
                setattr(f, c, v)
            geo[id(f)] = geometria(f)


def _laje_3d(lp, edificio=None) -> dict:
    """Geometria da laje para o 3D (frente «Detalhe de armadura em 3D», P.4e3d2c): o retângulo dos eixos, a espessura,
    o cobrimento, a direção principal (a camada de baixo, d1 do dimensionamento) e a largura das vigas de cada lado."""
    p = lp.painel
    dim = getattr(lp, "dimensionamento", None)
    c = float(dim.parametros.cobrimento) if dim is not None else 0.025
    tipo = "nervurada" if getattr(lp, "nervurada", None) is not None else (
        "treliçada" if getattr(lp, "trelicada", None) is not None else "maciça")
    altura = {v.id: float(v.h) for pav in (getattr(edificio, "pavimentos", None) or ()) for v in pav.vigas}
    dados = {"id": lp.laje_id, "nome": lp.nome, "x0": p.x0, "y0": p.y0, "x1": p.x1, "y1": p.y1, "h": p.h,
             "cobrimento": c, "tipo": tipo,
             "direcao_principal": lp.nervurada.ordem[0] if tipo == "nervurada" else p.direcao_principal,
             "vigas": {lado: float(a.b) for lado, a in p.apoios.items()},
             "alturas_vigas": {lado: altura.get(a.viga_id, p.h) for lado, a in p.apoios.items()}}
    if tipo != "maciça":
        dados.update(_nervuras_3d(lp, edificio, tipo))
    elif getattr(lp, "partes", None):                    # D-2914: a recortada, no contorno dela e com as vigas de cada trecho
        from estructo.lajes import macica_recortada as mr
        dados["contorno"] = [list(q) for q in mr.contorno_externo(lp)]
        dados["trechos_vigas"] = [[*q.a, *q.b, float(q.apoio.b), altura.get(q.apoio.viga_id, p.h)]
                                  for q in lp.partes[0].contorno.lados if q.apoio.b > 0]
    elif getattr(lp, "passiva_rpus", None) is not None:  # VI.10e9: a protendida, no contorno dela (as cubetas não entram no 3D)
        dados["contorno"] = [list(q) for q in lp.contorno_recortado]
        dados["trechos_vigas"] = [[*q.a, *q.b, float(q.apoio.b), altura.get(q.apoio.viga_id, p.h)]
                                  for q in lp.passiva_rpus.c.lados if q.apoio.b > 0]
    return dados


def _nervuras_3d(lp, edificio, tipo: str) -> dict:
    """P.4e3d2d: a capa, as nervuras (trapézio da fôrma: largura embaixo e em cima, ao longo de cada alinhamento), as
    faixas maciças entre as vigas e os enchimentos e, na treliçada, as vigotas (treliça e adicional de cada uma)."""
    from estructo.lajes import nervurada as nv
    from estructo.modelo.enchimentos import base_da_vigota
    from estructo.modelo.formas_nervura import secao_da_nervura
    p = lp.painel
    laje = next((x for pav in (getattr(edificio, "pavimentos", None) or ()) for x in pav.lajes if x.id == lp.laje_id),
                None)
    nerv = getattr(laje, "nervura", None)
    if nerv is None:
        return {}
    trel = getattr(lp, "trelicada", None)
    linhas = []
    vigotas = []
    do_furo: list = []
    for d in ("x", "y"):
        sec = secao_da_nervura(nerv.forma, nv.direcao_da_forma(nerv, d), nerv.capa)
        if sec is None:
            continue
        if tipo == "treliçada":
            if trel is None or trel.direcao != d:
                continue
            fa = p.faces(d)[0]
            for t in trel.tipos:
                inicios = t.inicios or [None] * len(t.coords)
                for coord, ini in zip(t.coords, inicios):
                    a = (fa if ini is None else float(ini)) - t.lap_e / 100.0
                    b = a + t.ltot / 100.0
                    linhas.append({"d": d, "coord": float(coord), "a": a, "b": b, "inf": sec.bw_inferior,
                                   "sup": sec.bw_superior})
                    vigotas.append({"tipo": t.nome, "d": d, "coord": float(coord), "a": a, "b": b,
                                    "base": float(base_da_vigota(nerv.forma)),
                                    "trelica": t.trelica, "adicional": list(t.adicional),
                                    "prolongamento": t.prolongamento})
        else:
            a, b = p.eixos(d)
            for n in (getattr(lp, "nervurada", None).nervuras.get(d, ()) if getattr(lp, "nervurada", None) else ()):
                if n.tira_do_pilar:                       # tira maciça da linha do pilar (D-2618): não há nervura ali
                    continue
                u0, u1 = a, b
                if not lp.nervurada.unidirecional and n.pontas != (None, None):
                    # D-2616: a nervura cortada vai até a face do furo; a tira maciça em volta dele é um bloco
                    c = float(lp.dimensionamento.parametros.cobrimento)
                    u0, u1 = (a if n.pontas[0] is None else float(n.pontas[0]) - c,
                              b if n.pontas[1] is None else float(n.pontas[1]) + c)
                    if n.faixa and n.eixo is None:
                        t0, t1 = float(n.coord - n.faixa / 2), float(n.coord + n.faixa / 2)
                        do_furo.append([u0, t0, u1, t1] if d == "x" else [t0, u0, t1, u1])
                        continue
                linhas.append({"d": d, "coord": float(n.coord if n.eixo is None else n.eixo), "a": u0, "b": u1, "inf": sec.bw_inferior,
                               "sup": sec.bw_superior})
    # faixas maciças: das faces das vigas até os enchimentos (a caixa das cubetas), na altura toda
    macicas = do_furo
    cubs = [c.contorno for c in (getattr(lp, "cubetas", ()) or ()) if len(c.contorno) >= 3]
    if cubs:
        cx0, cx1 = min(q[0] for c in cubs for q in c), max(q[0] for c in cubs for q in c)
        cy0, cy1 = min(q[1] for c in cubs for q in c), max(q[1] for c in cubs for q in c)
        for r in ((p.x0, p.y0, cx0, p.y1), (cx1, p.y0, p.x1, p.y1), (p.x0, p.y0, p.x1, cy0), (p.x0, cy1, p.x1, p.y1)):
            if r[2] - r[0] > 1e-6 and r[3] - r[1] > 1e-6:
                macicas.append([float(v) for v in r])
    caixas = [[min(q[0] for q in c), min(q[1] for q in c), max(q[0] for q in c), max(q[1] for q in c)] for c in cubs]
    dados = {"capa": float(nerv.capa), "nervuras": linhas, "macicas": macicas, "vigotas": vigotas,
             "cubetas": [[float(v) for v in cx] for cx in caixas]}
    a = getattr(lp, "nervura_do_bloco", None)
    if a is not None:              # CT.4: as nervuras transversais dos blocos com calha, sobre a aba de altura `base`
        k = 0 if a.direcao == "x" else 1
        dados["transversais"] = [
            {"d": a.direcao, "coord": float(q.faixas[0].eixo[0][1 - k]) if n == 1 else
             float(q.faixas[0].inicio[1 - k] + (q.faixas[0].fim[1 - k] - q.faixas[0].inicio[1 - k]) * j / (n - 1)),
             "a": float(q.faixas[0].eixo[0][k]), "b": float(q.faixas[0].eixo[1][k]), "largura": float(a.b),
             "base": float(p.h - a.h)}
            for q in lp.transversais if q.face == dm.INFERIOR for n in (q.faixas[0].quantidade,) for j in range(n)]
    return dados


_FORA_DO_ESCOPO = re.compile(r"nesta versão|protendida sem a armadura passiva|fica para a L\.\d")


def fora_do_escopo(erro: str | None) -> bool:
    """EO.2 (D-1330): a recusa é do alcance do detalhamento automático desta versão (`lajes.painel.ErroPainel`: «só a
    laje retangular alinhada aos eixos entra nesta versão», «borda livre fica para a L.7c»), não do dimensionamento."""
    return bool(_FORA_DO_ESCOPO.search(str(erro or "")))


def _caixa_da_tarja(pts) -> tuple:
    """A caixa sobre a qual vai a tarja da laje recusada: a do contorno; na laje em «L» ou «U» (área bem menor que a
    da caixa), o quadrado do círculo inscrito em volta do polo de inacessibilidade (`planta.ponto_do_titulo_da_laje`).
    OBRA-3 R02, Cobertura (10/12/2026): a faixa da L314 (em «U») ia pela caixa inteira, passava pelas lajes vizinhas e
    saía da planta, que ficava larga demais para o projeto de fabricação das vigotas caber ao lado dela."""
    from estructo import planta as pl
    from estructo.geometria import poligonos as pg
    x0, y0 = min(p[0] for p in pts), min(p[1] for p in pts)
    x1, y1 = max(p[0] for p in pts), max(p[1] for p in pts)
    area_caixa = (x1 - x0) * (y1 - y0)
    if area_caixa <= 0 or abs(pg.area(pts)) >= 0.9 * area_caixa:
        return x0, y0, x1, y1
    c = pl.ponto_do_titulo_da_laje(pts)
    q = [tuple(map(float, v)) for v in pts]
    r = min(pg.distancia_ponto_segmento(c, a, b) for a, b in zip(q, q[1:] + q[:1]))
    return c[0] - r, c[1] - r, c[0] + r, c[1] + r


def _nomear_recusadas(docs, pavimento, ruins) -> None:
    """Nome e «h=» da laje recusada cuja armação vem do desenho do TQS, em cada planta do pavimento: no ponto dentro
    da laje (texto inteiro dentro do contorno) com menos barras e chamadas por perto (`FAIXA_TITULO_LAJE_MM`), e o mais
    perto do ponto do título da fôrma (`planta.ponto_do_titulo_da_laje`). L301 da OBRA-3: faixa de 97 cm ao longo da
    V301, com as chamadas das N1/N2 do TQS no meio dela."""
    import numpy as np
    from estructo import planta as pl
    from estructo.geometria import poligonos as pg
    from estructo.desenho import ferro_desenho as fd
    from estructo.modelo import pavimento_tipo as pt
    lajes = {laje.id: laje for laje in pavimento.lajes}
    for doc in docs:
        mm = doc.escala / 1000.0
        segs, caixas = [], []
        for o in doc.objetos:              # como em `_deslocar_titulos_das_vigas`: linhas, faixas e textos dos ferros
            f = getattr(o, "ferro", None)
            a = getattr(o, "anotacao", None)
            if f is not None:
                r = fd.representacao(f, doc.escala, formato=fd.FORMATO_LAJE)
                for pr in list(r.eixo) + list(r.faixa):
                    if pr.tipo in ("Linha", "Polilinha"):
                        q = [tuple(v) for v in pr.pontos]
                        segs += list(zip(q, q[1:]))
                caixas += [_caixa_texto(t, mm, True) for t in r.textos]
            elif a is not None and a.tipo == "Texto":
                caixas.append(_caixa_texto(a, mm, False))
        for cx in caixas:
            segs += list(zip(cx, cx[1:] + cx[:1])) + [(cx[0], cx[2]), (cx[1], cx[3])]
        for lp in ruins:
            laje = lajes.get(getattr(lp, "laje_id", None))
            pts = [tuple(map(float, q)) for q in (getattr(laje, "contorno", None) or ())]
            if len(pts) < 3:
                continue
            h = f"h={round(pt.ler(laje, pavimento.id, 1).espessura * 100):d}"
            larg = max(0.6 * NOME_MM * len(lp.nome), 0.6 * DIM_MM * len(h)) * mm
            c = pl.ponto_do_titulo_da_laje(pts)
            x0, y0 = min(q[0] for q in pts), min(q[1] for q in pts)
            x1, y1 = max(q[0] for q in pts), max(q[1] for q in pts)
            melhor = None
            n = 40
            folga = fd.AFASTAMENTO_TEXTO_LAJE_MM * mm
            # PG.33 (11/12/2026): os limites de `_caixa_cruza_segmento` de cada segmento calculados uma vez (as mesmas
            # contas e comparações, em vetor) em vez de uma chamada por segmento em cada um dos 41 × 41 pontos
            lim = np.array([(min(sa[0], sb[0]), max(sa[0], sb[0]), min(sa[1], sb[1]), max(sa[1], sb[1]))
                            for sa, sb in segs], dtype=float).reshape(-1, 4)
            lx0, lx1, ly0, ly1 = lim[:, 0] - folga, lim[:, 1] + folga, lim[:, 2] - folga, lim[:, 3] + folga
            for a in range(n + 1):
                for b in range(n + 1):
                    base = (x0 + (x1 - x0) * a / n, y0 + (y1 - y0) * b / n)
                    caixa = (base[0], base[1] - 1.6 * NOME_MM * mm - DIM_MM * mm, base[0] + larg,
                             base[1] + NOME_MM * mm)
                    cantos = [(caixa[0], caixa[1]), (caixa[2], caixa[1]), (caixa[2], caixa[3]), (caixa[0], caixa[3])]
                    if any(pg.ponto_no_poligono(q, pts) != pg.DENTRO for q in cantos):
                        continue
                    conflitos = int(np.count_nonzero((caixa[0] < lx1) & (caixa[2] > lx0) & (caixa[1] < ly1)
                                                     & (caixa[3] > ly0)))
                    meio = ((caixa[0] + caixa[2]) / 2, (caixa[1] + caixa[3]) / 2)
                    chave = (conflitos, math.dist(meio, c))
                    if melhor is None or chave < melhor[0]:
                        melhor = (chave, base)
            base = melhor[1] if melhor else (c[0] - larg / 2, c[1])
            doc.objetos.append(_texto(N_NOME, lp.nome, base, NOME_MM))
            doc.objetos.append(_texto(N_NOME, h, (base[0], base[1] - 1.6 * NOME_MM * mm), DIM_MM))


def _tarjar_recusadas(docs, pavimento, ruins) -> None:
    """«IMPOSSÍVEL DIMENSIONAR» (Eng. Rodrigo, 07/12/2026): a laje que o processamento recusou fica na planta sem
    ferro, com a faixa vermelha a 45° sobre a caixa do contorno dela, em cada planta (positiva e negativa) do
    pavimento; os nomes vão em `aplicacao["impossiveis"]`. EO.2 (D-1330): a laje fora do alcance do detalhamento
    automático (`fora_do_escopo`) leva a tarja «NÃO DETALHADA» e vai em `aplicacao["nao_detalhadas"]`."""
    from estructo.desenho.tarja_igualado import tarjar_impossivel, tarjar_nao_detalhada
    lajes = {laje.id: laje for laje in pavimento.lajes}
    for lp in ruins:
        laje = lajes.get(getattr(lp, "laje_id", None))
        pts = list(getattr(laje, "contorno", None) or ())
        if len(pts) < 3:
            continue
        caixa = _caixa_da_tarja(pts)
        escopo = fora_do_escopo(getattr(lp, "erro", None))
        tarjar, chave = (tarjar_nao_detalhada, "nao_detalhadas") if escopo else (tarjar_impossivel, "impossiveis")
        for doc in docs:
            if tarjar(doc, caixa):
                doc.aplicacao = dict(doc.aplicacao or {})
                doc.aplicacao[chave] = [*doc.aplicacao.get(chave, []), lp.nome]
                _nome_da_recusada(doc, laje, lp.nome, caixa)


def _nome_da_recusada(doc, laje, nome: str, caixa) -> None:
    """ID.2 (D-1291): o nome e a espessura da laje recusada, que saíam das barras dela (D-960) e sumiam, no quarto de
    cima à esquerda da caixa, longe da faixa a 45° (que vai do canto de baixo à esquerda ao de cima à direita)."""
    from estructo.desenho.fonte_romans import largura_do_texto
    if any(o.nivel == N_NOME and o.anotacao is not None and o.anotacao.texto == nome for o in doc.objetos):
        return
    if doc.nivel(N_NOME) is None:
        doc.niveis.append(dd.NivelDesenho(N_NOME, dict(NIVEIS)[N_NOME]))
    mm = doc.escala / 1000.0
    x0, y0, x1, y1 = caixa
    larg = largura_do_texto(nome, NOME_MM * mm)
    base = (x0 + 0.25 * (x1 - x0) - larg / 2, y0 + 0.75 * (y1 - y0))
    doc.objetos.append(_texto(N_NOME, nome, base, NOME_MM))
    h = getattr(laje, "espessura", None)
    if h:
        doc.objetos.append(_texto(N_NOME, f"h={round(float(h) * 100):d}", (base[0], base[1] - 1.6 * NOME_MM * mm),
                                  DIM_MM))


# OBRA-3 R02 (Eng. Rodrigo, cartão de 10/12/2026, folha 032 do Ático): a planta de lajes de um pavimento em que as
# lajes ocupam pouco da fôrma (a L401 de 1,6 m junto da caixa d'água) mostra só a região delas, em escala maior
FRACAO_RECORTE_LAJES = 0.25        # área da caixa das lajes / área da caixa da estrutura abaixo da qual recorta
FRACAO_RECORTE_FOLHA = 0.80        # D-3101: idem, para a planta que não cabe na folha na escala pedida
LADO_APERTADO_MM = 35.0            # D-3101: mm no papel; a chamada em duas linhas («11 N72 ø 8 / C/12 C=199») tem ~20 mm mais as cotas
VIZINHA_AMPLIADA = 0.6             # m entre os contornos (a largura da viga ou do pilar entre as lajes)
MARGEM_RECORTE_LAJES = 0.6         # m em volta da caixa das lajes (vigas, pilares e os títulos deles)
LADO_AMPLIAR_LAJES = 4.0           # m: recortada com a caixa das lajes até este lado, a planta vai a 1:25
ESCALA_AMPLIADA_LAJES = 25


def _caixa_dos_pontos(pontos):
    pontos = [tuple(p) for p in pontos]
    if not pontos:
        return None
    return (min(p[0] for p in pontos), min(p[1] for p in pontos), max(p[0] for p in pontos), max(p[1] for p in pontos))


def _caixa_do_pavimento(pavimento):
    """A caixa (m) das lajes, das vigas e das aberturas."""
    return _caixa_dos_pontos([p for laje in pavimento.lajes for p in laje.contorno] + [p for v in pavimento.vigas for p in v.pontos]
                             + [p for a in getattr(pavimento, "aberturas", ()) for p in a.contorno])


def janela_das_lajes(pavimento, fracao: float = FRACAO_RECORTE_LAJES):
    """(x0, y0, x1, y1) da região das lajes quando ela é pequena diante da estrutura do pavimento (menos de `fracao` da área); senão None."""
    lajes = _caixa_dos_pontos([p for laje in pavimento.lajes for p in laje.contorno])
    tudo = _caixa_do_pavimento(pavimento)
    if lajes is None or tudo is None:
        return None
    area = (lajes[2] - lajes[0]) * (lajes[3] - lajes[1])
    total = (tudo[2] - tudo[0]) * (tudo[3] - tudo[1])
    if total <= 0 or area / total >= fracao:
        return None
    m = MARGEM_RECORTE_LAJES
    return (lajes[0] - m, lajes[1] - m, lajes[2] + m, lajes[3] + m)


def _janela_de(pavimento, processadas):
    """A região (m) das `processadas`, com a margem do recorte."""
    ids, m = {lp.laje_id for lp in processadas}, MARGEM_RECORTE_LAJES
    x0, y0, x1, y1 = _caixa_dos_pontos([p for laje in pavimento.lajes if laje.id in ids for p in laje.contorno])
    return x0 - m, y0 - m, x1 + m, y1 + m


def lajes_da_planta_ampliada(pavimento, processadas, escala: int, pedida: int) -> list:
    """D-3101: as lajes protendidas estreitas demais para as chamadas delas na planta reduzida a 1:`escala` (lado menor que
    `LADO_APERTADO_MM` no papel) e as vizinhas que cabem com elas na folha em 1:`pedida`: saem em planta à parte. [] se nenhuma."""
    from shapely.geometry import Polygon
    if escala <= pedida or len(processadas) < 2:
        return []
    ids = {lp.laje_id for lp in processadas}
    pol = {laje.id: Polygon([tuple(p) for p in laje.contorno]) for laje in pavimento.lajes if laje.id in ids and len(laje.contorno) >= 3}

    def lado(p):
        x0, y0, x1, y1 = p.bounds
        return min(x1 - x0, y1 - y0) * 1000.0 / escala
    grupo = {lp.laje_id for lp in processadas if getattr(lp, "passiva_rpus", None) is not None and lp.laje_id in pol
             and lado(pol[lp.laje_id]) < LADO_APERTADO_MM}
    if not grupo:
        return []
    lw, lh = (v * pedida / 1000.0 - 2 * MARGEM_RECORTE_LAJES for v in _area_util_da_folha())

    def cabe(nomes):
        x0, y0, x1, y1 = _caixa_dos_pontos([p for i in nomes for p in pol[i].exterior.coords])
        return x1 - x0 <= lw and y1 - y0 <= lh
    if not cabe(grupo):
        return []
    recusadas: set = set()
    while True:                                    # a menor vizinha primeiro, enquanto o conjunto couber na folha
        vizinhas = [i for i in pol if i not in grupo and i not in recusadas
                    and any(pol[i].distance(pol[g]) <= VIZINHA_AMPLIADA for g in grupo)]
        if not vizinhas:
            break
        i = min(vizinhas, key=lambda k: pol[k].area)
        (grupo if cabe(grupo | {i}) else recusadas).add(i)
    return [lp for lp in processadas if lp.laje_id in grupo] if len(grupo) < len(processadas) else []


def _recortar(objetos, rotulos_viga, janela) -> None:
    """Só o que está na `janela`: linhas e polilinhas da fôrma cortadas nela, títulos fora dela tirados."""
    from shapely.geometry import LineString, box
    caixa = box(*janela)
    dentro = (lambda p: janela[0] <= p[0] <= janela[2] and janela[1] <= p[1] <= janela[3])
    saida = []
    for o in objetos:
        pr = o.primitiva
        if pr is not None and pr.tipo in ("Linha", "Polilinha") and len(pr.pontos) >= 2:
            if all(dentro(p) for p in pr.pontos):
                saida.append(o)
                continue
            pts = [tuple(p) for p in pr.pontos] + ([tuple(pr.pontos[0])] if pr.fechada else [])
            corte = LineString(pts).intersection(caixa)
            for k, g in enumerate(getattr(corte, "geoms", [corte])):
                if g.geom_type == "LineString" and g.length > 1e-6:
                    q = copy.copy(o)
                    q.primitiva = Primitiva("Polilinha" if len(g.coords) > 2 else "Linha",
                                            [tuple(map(float, c)) for c in g.coords])
                    q.id = dd.ObjetoDesenho(nivel=o.nivel).id if k else o.id      # cada pedaço com o seu id
                    saida.append(q)
            continue
        if pr is not None and pr.pontos and not dentro(pr.pontos[0]):
            continue
        if o.anotacao is not None and o.anotacao.pontos and not dentro(o.anotacao.pontos[0]):
            continue
        saida.append(o)
    objetos[:] = saida
    rotulos_viga[:] = [g for g in rotulos_viga if dentro(g["origem"])]


def da_planta(lp, face: str) -> list:
    """As posições da laje na planta `face`: as complementares das faixas maciças (D-3102) saem na planta delas."""
    from estructo.lajes.passiva_rpus import PAPEL_COMPLEMENTAR
    return [p for p in lp.armacao.da_face(dm.INFERIOR if face == COMPLEMENTAR else face)
            if face == dm.SUPERIOR or (p.papel == PAPEL_COMPLEMENTAR) == (face == COMPLEMENTAR)]


MARCA_FALTA = "(*)"                  # na chamada da barra que não cobre o aço necessário
TITULO_FALTA = "ARMADURA INSUFICIENTE"
LADOS_FALTA = {"x0": "da esquerda", "x1": "da direita", "y0": "de baixo", "y1": "de cima"}
NOTA_FALTA = "Rever a espessura, o capitel, o fck ou o arranjo das barras antes de emitir."


def faltas_de_aco(lp) -> dict:
    """VI.11l3: {id da faixa: (onde, As necessária, As adotada em cm²/m)} das barras de `lp` que não cobrem o aço necessário porque ele não
    cabe na maior bitola com o menor espaçamento. Sai na planta, e não só nos avisos da laje."""
    da_faixa = {(f"{f.pilar.removeprefix('borda ')}:{f.t0:.3f}" if f.zona == "borda" else f.chave): f
                for f in getattr(lp, "faixas_pilar", ()) or ()}
    camadas_das_faixas = {id(f.camada) for f in da_faixa.values()}
    outras = [c for c in getattr(getattr(lp, "dimensionamento", None), "camadas", ()) or ()
              if id(c) not in camadas_das_faixas and c.espacamento > 0.0 and not c.ok]
    faltas = {}
    for pos in lp.armacao.posicoes:
        if pos.por_nervura or pos.espacamento <= 0.0:
            continue
        for faixa in pos.faixas:
            fp = da_faixa.get(faixa.chave)
            direcao = faixa.direcao or pos.direcao
            if fp is not None:
                cam, onde = fp.camada, fp.pilar
                if fp.zona == "borda":
                    onde = f"borda {LADOS_FALTA[fp.pilar.removeprefix('borda ')]}"
                onde += f", direção {direcao}"
            else:
                cam = next((c for c in outras if (c.papel, c.direcao, c.lado, c.bitola, c.espacamento)
                            == (pos.papel, direcao, faixa.lado, pos.bitola, pos.espacamento)), None)
                onde = f"direção {direcao}"
            adotada = dm.area_barra(pos.bitola) / pos.espacamento
            if cam is not None and adotada < 0.995 * cam.as_necessaria:
                faltas[id(faixa)] = (onde, cam.as_necessaria, adotada)
    return faltas


def _nota_das_faltas(objetos, linhas: list, x0: float, y_topo: float, mm: float) -> float:
    """O quadro das barras marcadas com `MARCA_FALTA`, abaixo da planta; devolve o y de baixo dele."""
    y = y_topo - TITULO_MM * mm
    objetos.append(_texto(N_TITULO, TITULO_FALTA, (x0, y), TITULO_MM))
    for linha in [*linhas, NOTA_FALTA]:
        y -= 2.0 * ESCALA_MM * mm
        objetos.append(_texto(N_ESCALA, linha, (x0, y), ESCALA_MM))
    return y


def documento(edificio, pavimento, processadas: list, face: str, escala: int = E,
              titulos_forma: bool = True, janela=None, sufixo: str = "", proxima: int = 0) -> dd.DocumentoDesenho:
    """Documento «armadura_laje» da planta `face` (inferior = positiva, superior = negativa, `CISALHAMENTO` = só os
    estribos, D-2615; `COMPLEMENTAR`, D-3102) do `pavimento`, com as
    lajes processadas (`lajes.processamento.LajeProcessada` com armação). `janela`: só essa região da fôrma
    (`janela_das_lajes`). `sufixo` do nome e `proxima` (a última marca já usada na outra planta): a planta ampliada (D-3101)."""
    mm = escala / 1000.0
    objetos: list = []
    rotulos_viga: list = []
    _forma(objetos, edificio, pavimento.id, mm, titulos_forma, rotulos_viga)
    if janela is not None:
        _recortar(objetos, rotulos_viga, janela)
    xs, ys = [], []
    marcas: dict = {}
    croquis_borda: dict = {}                  # L.10n5: marca das barras da borda → croqui do detalhe típico
    tqs_face = (getattr(pavimento, "armadura_lajes_tqs", None) or {}).get(face)
    distribuicao: dict = {}
    das_barras: dict = {}
    papeis: dict = {}                    # FR.5a (D-1168): objeto → [laje, papel, lado] para a conferência das lajes
    barras_todas: list = []              # barras, faixas e textos de todas as lajes: o nome da laje sai delas (D-960)
    titulos_pendentes: list = []
    contornos = {laje.id: [tuple(map(float, q)) for q in laje.contorno] for laje in pavimento.lajes if len(laje.contorno) >= 3}
    insuficientes: dict = {}             # VI.11l3: linha do quadro «ARMADURA INSUFICIENTE» -> maior As necessária
    for lp in processadas:
        p = lp.painel
        faltas = faltas_de_aco(lp)
        xs += [p.x0, p.x1]
        ys += [p.y0, p.y1]
        # nome e espessura no centro da laje (TQS: NOMELAJE e DIMLAJE), onde as barras representativas não passam
        base = ((p.x0 + p.x1) / 2 - 0.3 * NOME_MM * mm * len(lp.nome), (p.y0 + p.y1) / 2)
        # S.5 (22/11/2026): fora dos shafts e furos (o centro pode cair num deles)
        larg = _largura_do_titulo_da_laje(lp.nome, mm)
        contorno = contornos.get(lp.laje_id, ())
        base = _base_do_titulo_da_laje(contorno, base, larg, mm)
        pav_vazios = [list(a.contorno) for a in getattr(pavimento, "aberturas", ()) if len(a.contorno) >= 3] + \
            [list(f) for laje in pavimento.lajes for f in laje.furos if len(f) >= 3]

        # S.5: com reforço da abertura (treliçada), as chamadas dele ocupam uma faixa em volta do shaft
        folga_v = 0.05 + (0.40 if getattr(lp, "reforcos_aberturas", None) or getattr(lp, "nervuras_armadas", None)
                          else 0.0)

        def _livre(b, barras=(), larg=larg, folga_v=folga_v, contorno=contorno):
            """0 = livre; senão o número de conflitos (abertura e fora do contorno contam como impossível)."""
            x0, y0, x1, y1 = _caixa_do_titulo_da_laje(b, larg, mm)
            if contorno and not _cabe_no_contorno((x0, y0, x1, y1), contorno):
                return 10 ** 6
            if any(x0 < max(q[0] for q in v) + folga_v and x1 > min(q[0] for q in v) - folga_v
                   and y0 < max(q[1] for q in v) + folga_v and y1 > min(q[1] for q in v) - folga_v
                   for v in pav_vazios):
                return 10 ** 6
            # pedido de 28/11/2026 (padrão do escritório, D-960): o nome da laje fora das barras, das faixas e dos
            # textos delas (folga de FAIXA_TITULO_LAJE_MM)
            return sum(_caixa_cruza_segmento((x0, y0, x1, y1), a, c, FAIXA_TITULO_LAJE_MM * mm) for a, c in barras)

        def _nome_da_laje(barras=(), p=p, lp=lp, base=base, larg=larg, _livre=_livre):
            b0, melhor = base, _livre(base, barras)
            for fx, fy in _CANDIDATOS_TITULO_LAJE if melhor else ():
                b = (p.x0 + (p.x1 - p.x0) * fx - larg / 2, p.y0 + (p.y1 - p.y0) * fy)
                n = _livre(b, barras)
                if n < melhor:
                    b0, melhor = b, n
                    if not n:
                        break
            objetos.append(_texto(N_NOME, lp.nome, b0, NOME_MM))
            objetos.append(_texto(N_NOME, f"h={round(p.h * 100):d}", (b0[0], b0[1] - 1.6 * NOME_MM * mm), DIM_MM))
        if face == dm.SUPERIOR or getattr(lp, "nervurada", None) is not None or getattr(lp, "passiva_rpus", None) is not None:
            # nervurada (fatia 6, D-500): as cubetas nas duas plantas, as barras positivas correm entre elas
            # pedido do Eng. Rodrigo (22/11/2026 12h47 Cuiabá): a negativa da treliçada mostra os blocos de EPS em
            # cinza claro, como a positiva (nível «Enchimentos», camada BLOCOEPS cor 9 / #C0C0C0)
            for c in getattr(lp, "cubetas", ()) or ():
                objetos.append(dd.ObjetoDesenho(nivel=N_ENCHIMENTO, primitiva=Primitiva(
                    "Polilinha", [tuple(q) for q in c.contorno], fechada=True)))
        if tqs_face:
            _nome_da_laje()
            continue                          # T.5N3c: os ferros da face vêm do desenho do TQS, logo abaixo
        # CT.4: na negativa, as barras de cima das nervuras transversais dos blocos com calha (as de baixo vão na montagem)
        transversais = [q for q in getattr(lp, "transversais", ()) or () if q.face == face == dm.SUPERIOR]
        for pos in [*da_planta(lp, face), *transversais]:
            # numeração por planta (como o TQS: N1, N2... na positiva e de novo na negativa), na ordem das lajes
            chave = _chave_marca(pos)
            if chave not in marcas:
                proxima += 1
                marcas[chave] = proxima
            h_dobra = (pos.trechos[0] / 100, pos.trechos[2] / 100)
            for faixa in pos.faixas:
                hd = h_dobra
                if pos.papel in (dm.NEGATIVA_BORDA, ct.PAPEL_CANTO) and faixa.lado in ("x1", "y1"):  # [viga, reta, laje]
                    hd = h_dobra[::-1]                                       # da viga; no lado 1 a viga fica em b
                ob = dd.ObjetoDesenho(nivel=N_FERRO, ferro=_ferro(faixa, pos, p, hd, marcas[chave], escala))
                if id(faixa) in faltas:
                    onde, necessaria, adotada = faltas[id(faixa)]
                    ob.ferro.texto_adicional = MARCA_FALTA
                    linha = f"{MARCA_FALTA} {lp.nome}, {onde}: N{marcas[chave]} com {f'{adotada:.1f}'.replace('.', ',')} cm²/m"
                    insuficientes[linha] = max(necessaria, insuficientes.get(linha, 0.0))
                objetos.append(ob)
                papeis[ob.id] = [lp.laje_id, pos.papel, faixa.lado]
                if pos.papel == nv.PAPEL_BORDA_LIVRE:
                    _croqui_borda_livre(croquis_borda, lp, pos, marcas)
                if ob.ferro.faixa is not None and not ob.ferro.so_relacao:   # L.10n5: barras da borda só na relação
                    barras_todas += [(tuple(faixa.eixo[0]), tuple(faixa.eixo[1])),
                                     (tuple(ob.ferro.faixa[0]), tuple(ob.ferro.faixa[1]))] + \
                        _textos_como_segmentos(ob.ferro, mm)
                # 3D (P.4e3d2c): a primeira e a última barra da faixa, na linha da distribuição
                distribuicao[ob.id] = [list(map(float, faixa.inicio)), list(map(float, faixa.fim))]
                if getattr(faixa, "barras", ()):         # D-2914: cada barra com as pontas dela (lado inclinado)
                    das_barras[ob.id] = [list(map(float, q)) for q in faixa.barras]
        titulos_pendentes.append(_nome_da_laje)
    croquis_estribos: dict = {}
    estribos_afastados: set = set()           # D-2611
    estribos_das_faixas: list = []            # D-2610: entram no fim, sem mudar o lugar dos outros textos
    if face == CISALHAMENTO:                  # fatia 7 (D-501) e D-2615: estribos das nervuras onde V > VRd1
        from estructo.aplicacoes import estribos_shaft_desenho as es_
        marcas_e: dict = {}
        novos, proxima, croquis_estribos, estribos_afastados = ferros_dos_estribos(processadas, proxima, escala, marcas_e)
        dos_shafts, proxima, simbolos = es_.na_planta(processadas, escala, proxima, croquis_estribos, marcas_e)      # CT.10: na treliçada
        objetos += dos_shafts
        barras_todas += [s for x0, y0, x1, y1 in simbolos for s in (((x0, y0), (x1, y1)), ((x0, y1), (x1, y0)))]
        estribos_das_faixas = [o for o in novos if o.ferro.simbolo_com_linha]
        objetos += [o for o in novos if not o.ferro.simbolo_com_linha]
        barras_todas += [(tuple(o.ferro.faixa[0]), tuple(o.ferro.faixa[1])) for o in novos]
        _afastar_titulos_dos_pilares(objetos, novos, {p.nome for p in edificio.pilares}, mm)
    for nome_da_laje in titulos_pendentes:
        nome_da_laje(barras_todas)
    if tqs_face:                              # T.5N3c: armação importada do TQS (ARP/ARN da planta)
        from estructo.tqs.armadura_lajes import ferros_da_planta
        objetos += [dd.ObjetoDesenho(nivel=N_FERRO, ferro=f) for f in ferros_da_planta(tqs_face, face)]
        proxima = max([proxima] + [int(f["n"]) for f in tqs_face.get("ferros", [])])
    for lp in processadas:                    # S.5: nervuras dos shafts e reforço das aberturas (treliçada)
        if face == dm.SUPERIOR and getattr(lp, "trelicada", None) is not None:
            novos, proxima = ferros_das_nervuras(lp, face, proxima, escala)
            objetos += novos
    if face in (dm.SUPERIOR, CISALHAMENTO):   # o nome do shaft dentro dele, junto da face de cima, entre as diagonais
        for a in getattr(pavimento, "aberturas", ()):
            if len(a.contorno) < 3 or not any(any(tuple(map(tuple, v)) == tuple(map(tuple, a.contorno))
                                                  for v in getattr(lp, "vazios_laje", ()) or ()) for lp in processadas):
                continue
            ax0, ax1 = min(q[0] for q in a.contorno), max(q[0] for q in a.contorno)
            ay1 = max(q[1] for q in a.contorno)
            w = largura_do_texto_mm(a.nome, DIM_MM) * mm
            objetos.append(_texto(N_NOME, a.nome, ((ax0 + ax1) / 2 - w / 2, ay1 - (DIM_MM + 1.5) * mm), DIM_MM))
    # os detalhes vão abaixo de todas as lajes da planta, também das que não foram armadas (D-2919: a L203 protendida ficava por baixo deles)
    abaixo = min([*ys, *(q[1] for c in contornos.values() for q in c)], default=0.0) - 2 * AFASTA_DETALHE_MM * mm
    if insuficientes and xs:
        linhas = [f"{t}, necessário {f'{v:.1f}'.replace('.', ',')} cm²/m" for t, v in insuficientes.items()]
        abaixo = _nota_das_faltas(objetos, linhas, min(xs), abaixo, mm) - 2 * AFASTA_DETALHE_MM * mm
    if face == dm.SUPERIOR and xs and any(getattr(lp, "vazios_laje", None) for lp in processadas):
        detalhes_dos_shafts(objetos, pavimento, processadas, escala, abaixo, min(xs))
    if croquis_estribos and xs:
        detalhes_dos_estribos(objetos, croquis_estribos, escala, abaixo, min(xs), max(xs))
    if croquis_borda and xs:
        # L.7c4b (D-1141): as faces do furo fora da dispensa também são bordas livres (o U só na relação e aqui)
        do_furo = any(getattr(fx, "face_do_furo", False) for lp in processadas if lp.armacao is not None
                      for p_ in lp.armacao.posicoes for fx in p_.faixas)
        # na protendida, as chamadas das barras do balanço passam da borda de baixo
        desce = AFASTA_DETALHE_MM * mm if any(getattr(lp, "passiva_rpus", None) is not None for lp in processadas) else 0.0
        detalhes_da_borda_livre(objetos, croquis_borda, escala, abaixo - desce, min(xs),
                                TITULO_BORDA_LIVRE_FURO if do_furo else TITULO_BORDA_LIVRE)
    _centrar_chamadas_longas([o.ferro for o in objetos if o.ferro is not None
                              and not getattr(o.ferro, "faixa_obliqua", False)], mm)
    retos = [o.ferro for o in objetos if o.ferro is not None and not getattr(o.ferro, "faixa_obliqua", False)]
    _afastar_textos_das_faixas(retos, mm)
    _afastar_textos_das_faixas_dos_titulos(retos,
                                           [o.anotacao for o in objetos if o.nivel == N_ROTULO and o.anotacao], mm)
    _faixa_de_uma_barra_no_ponto(objetos)

    def titulos():
        return [_caixa_da_anotacao(o.anotacao, mm) for o in objetos if o.anotacao is not None
                and o.anotacao.tipo == "Texto" and o.anotacao.pontos and o.anotacao.texto]
    _centrar_chamadas_no_ferro(retos, mm, titulos())
    _posicionar_chamadas_das_faixas_estreitas(objetos, mm)
    _deslocar_titulos_das_vigas(objetos, rotulos_viga, [o.ferro for o in objetos if o.ferro is not None], escala, mm)
    _posicionar_chamadas_dos_estribos(objetos, escala, processadas)
    _posicionar_chamadas_das_regioes(objetos, escala, list(contornos.values()))
    _posicionar_faixas_dos_tocos(objetos, mm, [list(f) for laje in pavimento.lajes for f in laje.furos if len(f) >= 3]
                                 + [list(a.contorno) for a in getattr(pavimento, "aberturas", ()) if len(a.contorno) >= 3])
    _pontas_na_posicao(objetos, das_barras)
    if not _TEXTOS_RAPIDOS:
        _resolver_choques_finais(objetos, mm)
        _afastar_textos_das_linhas(objetos, mm)
        _tirar_chamadas_sobre_textos(objetos, mm)
        _afastar_faixas_das_barras(objetos, mm)
        _pontas_na_posicao(objetos, das_barras)
    _afastar_nome_do_pilar_das_faixas(objetos, escala, mm)
    # D-2611: a faixa curta da nervura afastada do apoio fica no lugar, e só o hexágono dela é posto de novo, com linha de chamada
    afastados = [o for o in objetos if o.ferro is not None and id(o.ferro) in estribos_afastados]
    if estribos_das_faixas or afastados:
        for o in afastados:
            o.ferro.simbolo_com_linha = True
        _posicionar_simbolos_das_faixas_macicas([o for o in objetos if o.ferro is None or id(o.ferro) not in estribos_afastados],
                                                estribos_das_faixas + afastados, mm)
        objetos += estribos_das_faixas
    # pedido de 22/11/2026 13h01 Cuiabá: os blocos de EPS por baixo de todos os demais elementos (ordem de desenho)
    objetos.sort(key=lambda o: o.nivel != N_ENCHIMENTO)
    nome = f"{pavimento.nome} - {ROTULOS[face]}{sufixo}"
    if xs:
        x0 = min(xs)
        # o título e a escala ficam acima de tudo o que já está desenhado (forma, títulos de vigas, ferros e os textos
        # deles), com ESPACO_TITULO_MM livres entre a escala e o desenho (pedido de 22/11/2026: mais espaço)
        y1 = max(ys)
        for o in objetos:
            if o.primitiva is not None:
                y1 = max([y1] + [p[1] + (o.primitiva.raio or 0.0) for p in o.primitiva.pontos])
            elif o.anotacao is not None:
                y1 = max(y1, o.anotacao.pontos[0][1] + o.anotacao.altura_texto * mm)
            elif o.ferro is not None:
                from estructo.desenho import ferro_desenho as fd
                r = fd.representacao(o.ferro, escala, formato=fd.FORMATO_LAJE)
                # a caixa inteira do texto (girado ou com descendente), não só a linha de base + altura: sem os
                # títulos «20/20» dos pilares (09/12/2026) a chamada do ferro chega a ser o mais alto da planta
                y1 = max([y1] + [p[1] for pr in list(r.eixo) + list(r.faixa) for p in pr.pontos]
                         + [max(q[1] for q in _caixa_texto(t, mm, True)) for t in r.textos])
        base_escala = y1 + ESPACO_TITULO_MM * mm
        objetos.append(_texto(N_ESCALA, f"(ESCALA 1:{escala})", (x0, base_escala), ESCALA_MM))
        if sufixo:                            # a planta à parte: as lajes dela em linha própria, entre a escala e o título
            base_escala += 1.8 * ESCALA_MM * mm
            objetos.append(_texto(N_ESCALA, f"LAJES {sufixo.strip(' ()')}", (x0, base_escala), ESCALA_MM))
        objetos.append(_texto(N_TITULO, titulo_da_planta(pavimento, nome.removesuffix(sufixo)), (x0, base_escala + 2.2 * ESCALA_MM * mm),
                              TITULO_MM))
    doc = dd.DocumentoDesenho(tipo="armadura_laje", nome=nome, escala=escala,
                              niveis=[dd.NivelDesenho(n, t) for n, t in NIVEIS] +
                              ([dd.NivelDesenho(N_ENCHIMENTO, "Enchimentos")]
                               if any(o.nivel == N_ENCHIMENTO for o in objetos) else []), objetos=objetos)
    doc.aplicacao = {"tipo": TIPO, "formato": FORMATO_LAJE, "escala": escala, "face": face,
                     "lajes": [lp.laje_id for lp in processadas], "objetos": [o.id for o in doc.objetos],
                     "lajes_3d": [_laje_3d(lp, edificio) for lp in processadas], "distribuicao_3d": distribuicao,
                     "papeis": papeis}
    if sufixo:
        doc.aplicacao[AMPLIADA] = sufixo.strip(" ()")
    if das_barras:
        doc.aplicacao["barras_3d"] = das_barras
    if face == CISALHAMENTO:                  # sem barras de flexão: nada para o 3D nem para a conferência das barras
        for chave in ("lajes_3d", "distribuicao_3d", "papeis"):
            del doc.aplicacao[chave]
        doc.aplicacao["estribos"] = resumo_dos_estribos(processadas)      # a planta se refaz quando o cálculo deles muda
    if _TEXTOS_RAPIDOS:
        doc.aplicacao[TEXTOS_RAPIDOS] = True
    return doc


def documento_forma(edificio, pavimento, escala: int = E) -> dd.DocumentoDesenho:
    """Só a planta de referência do editor de armaduras de lajes (forma das vigas e pilares, títulos e o nome e a
    espessura de cada laje no centro), sem armaduras nem título da planta. É o fundo do editor de lajes protendidas
    (pedido do Eng. Rodrigo, 05/12/2026: «a planta [...] é idêntica à do editor de armadura de lajes»)."""
    mm = escala / 1000.0
    objetos: list = []
    rotulos_viga: list = []
    _forma(objetos, edificio, pavimento.id, mm, True, rotulos_viga)
    for laje in pavimento.lajes:
        if len(laje.contorno) < 3:
            continue
        xs, ys = [q[0] for q in laje.contorno], [q[1] for q in laje.contorno]
        cx, cy = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
        base = _base_do_titulo_da_laje(laje.contorno, (cx - 0.3 * NOME_MM * mm * len(laje.nome), cy),
                                       _largura_do_titulo_da_laje(laje.nome, mm), mm)
        objetos.append(_texto(N_NOME, laje.nome, base, NOME_MM))
        objetos.append(_texto(N_NOME, f"h={round(laje.espessura * 100):d}", (base[0], base[1] - 1.6 * NOME_MM * mm),
                              DIM_MM))
    # LP.10 (PavPlus): as cubetas da nervurada no fundo do editor, como nas plantas de armadura das nervuradas (nível
    # «Enchimentos»), para ver as nervuras por onde passam os cabos distribuídos (`lajes.pavplus`)
    from estructo.lajes import pavplus
    for x0, y0, x1, y1 in pavplus.cubetas(pavplus.nervuradas(pavimento)):
        objetos.insert(0, dd.ObjetoDesenho(nivel=N_ENCHIMENTO, primitiva=Primitiva(
            "Polilinha", [(x0, y0), (x1, y0), (x1, y1), (x0, y1)], fechada=True)))
    _deslocar_titulos_das_vigas(objetos, rotulos_viga, [], escala, mm)
    niveis = [dd.NivelDesenho(n, t) for n, t in NIVEIS]
    if any(o.nivel == N_ENCHIMENTO for o in objetos):
        niveis.append(dd.NivelDesenho(N_ENCHIMENTO, "Enchimentos"))
    doc = dd.DocumentoDesenho(tipo="armadura_laje", nome=f"{pavimento.nome} - LAJES PROTENDIDAS", escala=escala,
                              niveis=niveis, objetos=objetos)
    doc.aplicacao = {"tipo": TIPO, "formato": FORMATO_LAJE, "escala": escala, "face": dm.INFERIOR, "lajes": [],
                     "objetos": [o.id for o in doc.objetos]}
    return doc


# G.9: a armadura que o cálculo deu, na `aplicacao` da planta de lajes, que não a trazia: sem ela, a planta otimizada,
# editada ou verificada não acusava a mudança só de bitola ou de espaçamento. A edição do desenho não a muda
ARMADURA_CALCULADA = "armadura_calculada"


def _armadura_do_desenho(doc) -> list:
    """As barras do documento em qualquer ordem, sem a posição (a otimização dos textos desloca as faixas)."""
    return sorted([float(f.bitola), str(f.aco), int(f.quantidade or 0), int(f.grupos or 0),
                   round(float(f.comprimento_cm or 0.0), 1),
                   *((round(float(f.faixa[2]), 4), int(f.faixa[3])) if f.faixa else (0.0, 0))]
                  for f in (o.ferro for o in doc.objetos) if f is not None)


def documentos(projeto, edificio, grelhas=None, pavimentos=None, calculadas=None) -> tuple[list, list[str]]:
    """As plantas positiva, negativa e de cisalhamento (D-2615) de cada pavimento com lajes maciças processadas. `grelhas`: {id do pavimento:
    grelha resolvida} do processamento global; a que falta é resolvida aqui e guardada no dicionário. `calculadas`:
    {id do pavimento: `lajes.processamento.ProcessamentoLajes`}, preenchido para os Relatórios (R.4, 29/11/2026)."""
    from estructo.lajes import processamento as lpr
    if so_tqs.ativo():                 # T.7e: só com as plantas importadas do TQS, sem grelha
        from estructo.aplicacoes import lajes_so_tqs
        return lajes_so_tqs.documentos(projeto, edificio, pavimentos)
    docs, avisos = [], []
    crit = getattr(projeto, "criterios", ()) or ()
    # GD.6 (14/12/2026): também com `pavimentos` (o «Otimizar textos das lajes» encomenda os escolhidos)
    encomendas = _ENCOMENDAS if _ENCOMENDAS is not None else {}
    for pav in sorted(edificio.pavimentos, key=lambda p: p.cota):
        if not pav.lajes or (pavimentos is not None and pav.id not in pavimentos):   # `pavimentos`: só essas (refazer)
            continue
        futuro = encomendas.get((edificio.id, pav.id))
        if futuro is not None and grelhas is not None and grelhas.get(pav.id) is futuro.proc \
                and getattr(futuro, "rapidos", False) == _TEXTOS_RAPIDOS:
            res, d, a = futuro.result()               # PG.27: feito num processo de trabalho, a mesma conta
            if res is not None and calculadas is not None:
                calculadas[pav.id] = res
            docs += d
            avisos += a
            continue
        try:
            proc = grelhas.get(pav.id) if grelhas is not None else None
            if proc is None and grelhas is not None:
                from estructo.vigas import processamento as vpr
                proc = grelhas[pav.id] = vpr.resolver_grelha(projeto, edificio, pav.id)
            res = lpr.processar_pavimento(projeto, edificio, pav.id, proc=proc)
        except Exception as erro:          # grelha que não monta: o pavimento fica de fora, com aviso
            avisos.append(f"{pav.nome}: grelha não resolvida ({str(erro)[:160]})")
            continue
        if calculadas is not None:
            calculadas[pav.id] = res
        try:
            _documentos_do_pavimento(edificio, pav, res, crit, docs, avisos)
        except Exception as erro:          # noqa: BLE001 — 08/12/2026: um pavimento não derruba as lajes da obra
            avisos.append(f"{pav.nome}: plantas de lajes não geradas ({str(erro)[:160]})")
    for d in docs:
        if (d.aplicacao or {}).get("tipo") == TIPO:
            d.aplicacao[ARMADURA_CALCULADA] = _armadura_do_desenho(d)
    return docs, avisos

# D-1478 (10/12/2026, OBRA-2 × entrega): a planta de lajes que não cabe na A1 na escala dos critérios vai à escala
# seguinte de `planta_folha.ESCALAS_PLANTA` em que caiba, como as folhas 025 a 027 da entrega (A1 em 1:75); antes
# saía uma A1 vazia e a planta numa A0 de continuação
FOLHA_LAJES = "A1"
ESCALAS_PLANTA_LAJES = (50, 75, 100, 125, 150, 200, 250)       # as de `planta_folha.ESCALAS_PLANTA`


def _area_util_da_folha() -> tuple[float, float]:
    """(largura, altura) úteis (mm) da folha `FOLHA_LAJES`, à esquerda da coluna de notas."""
    from estructo.desenho import folha as fl
    from estructo.modelo.emissao import Folha
    from estructo.modelo.pranchas import CriteriosPranchas
    c = CriteriosPranchas()
    p = fl.papel_da_folha(Folha("", formato=FOLHA_LAJES), c)
    a = c.afastamento_moldura
    notas = (p.reservas or {}).get("notas")
    return (notas[0] if notas else p.moldura[2]) - p.moldura[0] - 2 * a, p.moldura[3] - p.moldura[1] - 2 * a


def _cabe_na_folha(doc) -> bool:
    """A planta de lajes `doc` cabe na área útil da folha `FOLHA_LAJES`."""
    from estructo.desenho import documento as dd
    cx = dd.caixa(doc)
    if cx is None:
        return True
    lw, lh = _area_util_da_folha()
    n = doc.escala
    return (cx[2] - cx[0]) * 1000.0 / n <= lw + 1e-6 and (cx[3] - cx[1]) * 1000.0 / n <= lh + 1e-6


# PG.34 (Eng. Rodrigo, 11/12/2026: «podemos admitir uma certa sobreposição de textos no processamento global e
# adicionar um segundo processamento na fase de detalhamento e emissão», só nas lajes): no processamento global as
# plantas de lajes saem sem os dois arranjos finos dos textos (`_resolver_choques_finais` e `_afastar_textos_das_linhas`,
# ~90 % do desenho delas), marcadas com `TEXTOS_RAPIDOS` na aplicação; o «Gerar detalhamento» e o «Emitir» (e o
# comando `otimizar_textos_lajes`) as refazem com o arranjo completo (`detalhar.otimizar_textos_lajes`), o mesmo
# desenho de sempre; a planta editada à mão fica como o usuário deixou.
TEXTOS_RAPIDOS = "textos_rapidos"
_TEXTOS_RAPIDOS = False


@contextmanager
def textos_rapidos(ativo: bool = True):
    """Enquanto dura o bloco, as plantas de lajes saem sem o arranjo fino dos textos (PG.34)."""
    global _TEXTOS_RAPIDOS
    anterior, _TEXTOS_RAPIDOS = _TEXTOS_RAPIDOS, bool(ativo)
    try:
        yield
    finally:
        _TEXTOS_RAPIDOS = anterior


def tem_textos_rapidos(doc) -> bool:
    """A planta de lajes saiu sem o arranjo fino dos textos (PG.34): falta «Otimizar textos das lajes»."""
    a = getattr(doc, "aplicacao", None)
    return isinstance(a, dict) and a.get("tipo") == TIPO and bool(a.get(TEXTOS_RAPIDOS))


# PG.27 (11/12/2026): no processamento global com processos, as plantas de cada pavimento já resolvido saem em paralelo
# (`encomendar`, chamado no começo do passo de detalhamento); `documentos` pega a planta pronta no lugar dela, na
# ordem dos pavimentos. É a mesma conta de `documentos`, pavimento a pavimento, num processo de trabalho.
_ENCOMENDAS: dict | None = None


def _pavimento_no_processo(edificio_id: str, pav_id: str, proc, rapidos: bool = False) -> tuple:
    """(processamento das lajes ou None, documentos, avisos) do pavimento: o corpo de `documentos` para ele.
    `rapidos` (PG.34): o modo dos textos de quem encomendou."""
    with textos_rapidos(rapidos):
        return _pavimento_no_processo_(edificio_id, pav_id, proc)


def _pavimento_no_processo_(edificio_id: str, pav_id: str, proc) -> tuple:
    from estructo.lajes import processamento as lpr
    from estructo.vigas import processamento as vpr
    projeto = vpr._PROJETO_DO_PROCESSO
    edificio = next(e for e in projeto.edificios if e.id == edificio_id)
    pav = next(p for p in edificio.pavimentos if p.id == pav_id)
    try:
        res = lpr.processar_pavimento(projeto, edificio, pav.id, proc=proc)
    except Exception as erro:              # noqa: BLE001 — como em `documentos`
        return None, [], [f"{pav.nome}: grelha não resolvida ({str(erro)[:160]})"]
    docs, avisos = [], []
    try:
        _documentos_do_pavimento(edificio, pav, res, getattr(projeto, "criterios", ()) or (), docs, avisos)
    except Exception as erro:              # noqa: BLE001 — como em `documentos`
        avisos.append(f"{pav.nome}: plantas de lajes não geradas ({str(erro)[:160]})")
    return res, docs, avisos


def encomendar(edificio, grelhas: dict, executor) -> dict:
    """Manda ao `executor` (processos com `vigas.processamento.iniciar_processo` do projeto) as plantas de lajes de
    cada pavimento com lajes e com a grelha já resolvida em `grelhas`, os de mais lajes primeiro. Devolve as
    encomendas para `encomendadas()`."""
    pavs = [p for p in edificio.pavimentos if p.lajes and grelhas.get(p.id) is not None]
    saida = {}
    for pav in sorted(pavs, key=lambda p: -len(p.lajes)):
        futuro = executor.submit(_pavimento_no_processo, edificio.id, pav.id, grelhas[pav.id], _TEXTOS_RAPIDOS)
        futuro.proc = grelhas[pav.id]          # a encomenda vale só para esta grelha
        futuro.rapidos = _TEXTOS_RAPIDOS       # e para este modo dos textos (PG.34)
        saida[(edificio.id, pav.id)] = futuro
    return saida


@contextmanager
def encomendadas(encomendas: dict):
    """Enquanto dura o bloco, `documentos` usa as plantas encomendadas."""
    global _ENCOMENDAS
    anterior, _ENCOMENDAS = _ENCOMENDAS, encomendas
    try:
        yield
    finally:
        _ENCOMENDAS = anterior


def _faixas_com_estribos(lp) -> list:
    """As `FaixaEstribos` da laje: da nervurada ou, na treliçada, as de junto dos shafts (CT.10)."""
    nd = getattr(lp, "nervurada", None)
    return [*(nd.faixas_estribos if nd is not None else ()), *(getattr(lp, "estribos_do_shaft", ()) or ())]


def resumo_dos_estribos(processadas) -> list:
    """D-2615: o cálculo dos estribos de cada faixa, na `aplicacao` da planta de cisalhamento. É por ele que o detalhamento
    sabe que a planta otimizada tem de ser refeita e que a editada ou verificada ficou desatualizada."""
    saida = []
    for lp in processadas:
        for fe in _faixas_com_estribos(lp):
            e = fe.estribo
            if e.quantidade > 0:
                saida.append([lp.laje_id, fe.direcao, [round(float(c), 4) for c in fe.coords], round(float(fe.faixa or 0.0), 4),
                              int(fe.nervuras), e.lado, round(float(e.inicio), 4), float(e.phi), int(e.ramos), int(e.linhas),
                              round(float(e.s), 4), int(e.quantidade), e.largura_cm, e.altura_cm, e.comprimento_cm])
    return saida


def leva_estribos(doc) -> bool:
    """O documento é uma planta positiva de lajes de antes da D-2615, com os estribos junto das barras de flexão?"""
    a = doc.aplicacao if isinstance(doc.aplicacao, dict) else {}
    return a.get("tipo") == TIPO and a.get("face") == dm.INFERIOR and any(
        o.ferro is not None and o.ferro.tipo == "estribo" for o in doc.objetos)


def tem_estribos(processadas) -> bool:
    """Alguma laje processada leva estribos (nas nervuras, nas faixas maciças ou junto do shaft da treliçada)?"""
    return any(fe.estribo.quantidade > 0 for lp in processadas for fe in _faixas_com_estribos(lp))


def separar_positiva_e_negativa(docs: list) -> None:
    """D-1548: marca para a folha positiva, a negativa ou a de cisalhamento (D-2615) (`trelicada_desenho.marcar_folha`) os documentos de lajes
    que ainda não têm folha: a planta da face inferior vai à positiva e o resto (planta negativa, tela da mesa) à
    negativa, depois dos que já estão nela. Com uma planta só, nada muda (uma folha só)."""
    from estructo.aplicacoes import trelicada_desenho as td
    folha = {id(d): (d.aplicacao or {}).get(td.FOLHA_LAJES) or
             {dm.INFERIOR: td.POSITIVA, COMPLEMENTAR: td.COMPLEMENTAR, CISALHAMENTO: td.CISALHAMENTO}.get((d.aplicacao or {}).get("face"), td.NEGATIVA)
             for d in docs}
    if len(set(folha.values())) < 2:
        return
    for chave in (td.POSITIVA, td.COMPLEMENTAR, td.NEGATIVA, td.CISALHAMENTO):
        da_folha = [d for d in docs if folha[id(d)] == chave]
        ja = [d for d in da_folha if (d.aplicacao or {}).get(td.FOLHA_LAJES)]
        marcados = {id(d) for d in ja}
        k = 1 + max(((d.aplicacao or {}).get(td.ORDEM_NA_FOLHA, 0) for d in ja), default=-1)
        for d in da_folha:
            if id(d) not in marcados:
                td.marcar_folha(d, chave, k)
                k += 1


def _documentos_do_pavimento(edificio, pav, res, crit, docs, avisos) -> None:
    """As plantas de lajes do `pav` processado (`res`), postas em `docs`, com os avisos em `avisos`. Separado de
    `documentos` (08/12/2026, OBRA-7) para que o erro de um pavimento fique nele."""
    from estructo import criterios as cr
    from estructo.desenho.montagem import chave_natural
    boas, ruins = [], []
    for lp in sorted(res.lajes.values(), key=lambda x: chave_natural(x.nome)):
        if lp.radier:                    # SE.4b: detalhado nas fundações (`radier_desenho`)
            continue
        if (getattr(lp, "alveolar", None) or getattr(lp, "pi", None)) is not None and lp.erro is None:       # PRE.8b, PRE.23: a peça tem o desenho dela
            continue
        if not lp.ok:
            avisos.append(f"{pav.nome} {lp.nome}: não detalhada ({lp.erro})")
            ruins.append(lp)
            continue
        boas.append(lp)
        avisos += [f"{pav.nome} {lp.nome}: {a}" for a in lp.avisos]
    if not boas and not ruins:
        return
    escala = int(str(cr.valor_efetivo("lajes_escala_planta", crit, edificio.norma, edificio=edificio.id,
                                      pavimento=pav.id).valor).split(":")[1])
    titulos = bool(cr.valor_efetivo("lajes_titulos_forma", crit, edificio.norma, edificio=edificio.id,
                                    pavimento=pav.id).valor)
    trel = [lp for lp in boas if getattr(lp, "trelicada", None) is not None]
    janela = janela_das_lajes(pav)
    pequena = janela is not None and max(janela[2] - janela[0], janela[3] - janela[1]) - 2 * MARGEM_RECORTE_LAJES \
        <= LADO_AMPLIAR_LAJES
    if pequena:
        escala = min(escala, ESCALA_AMPLIADA_LAJES)

    # a face inferior vinda do TQS traz a armação dele inteira: os estribos do Estructo não entram, como antes
    com_estribos = tem_estribos(boas) and not (getattr(pav, "armadura_lajes_tqs", None) or {}).get(dm.INFERIOR)

    def cabem(docs_):
        return all(_cabe_na_folha(d) for k, d in enumerate(docs_) if k == 0 or d.aplicacao["face"] == CISALHAMENTO)

    def plantas(n, lps=boas, jan=janela, sufixo="", primeiras=None):
        depois = primeiras or {}
        feitas = [documento(edificio, pav, lps, face, n, titulos, jan, sufixo, depois.get(face, 0))   # positiva primeiro, como no TQS
                  for face in (dm.INFERIOR, COMPLEMENTAR, dm.SUPERIOR)
                  if any(da_planta(lp, face) for lp in lps) and not (face == COMPLEMENTAR and (getattr(pav, "armadura_lajes_tqs", None) or {}).get(dm.INFERIOR))
                  # CT.4: laje só com as barras de cima das nervuras transversais (as de baixo saem na montagem)
                  or face == dm.SUPERIOR and any(p.face == face for lp in lps for p in lp.transversais)
                  # D-2919: com laje não armada aqui, a armação importada dela sai nas duas faces
                  or (ruins or so_tqs.ativo()) and ((getattr(pav, "armadura_lajes_tqs", None) or {}).get(face) or {}).get("ferros")]
        if ruins and not feitas:        # só lajes recusadas: a planta positiva com a fôrma, sem ferro
            feitas.append(documento(edificio, pav, [], dm.INFERIOR, n, titulos, jan))
        if com_estribos and tem_estribos(lps):        # D-2615: a planta só com os estribos, separada das de flexão
            feitas.append(documento(edificio, pav, lps, CISALHAMENTO, n, titulos, jan, sufixo, depois.get(CISALHAMENTO, 0)))
        return feitas

    def escolher(lps, janelas, escalas):
        """(escala, janela) da planta das `lps`: a primeira das `escalas` em que caiba (D-1478), em cada uma a primeira das `janelas` que couber; None quando nenhuma cabe. A escala sai de um rascunho sem o arranjo fino dos textos, que não
        muda o tamanho da planta."""
        lw, lh = _area_util_da_folha()
        for n in escalas:
            for jan in dict.fromkeys(janelas):
                cx = jan or _caixa_do_pavimento(pav)
                if cx is not None and ((cx[2] - cx[0]) * 1000.0 / n > lw or (cx[3] - cx[1]) * 1000.0 / n > lh):
                    continue                                    # nem a fôrma cabe: não precisa do rascunho
                with textos_rapidos():
                    if cabem(plantas(n, lps, jan)):
                        return n, jan
        return None
    pedida = escala
    escalas = [pedida, *(x for x in ESCALAS_PLANTA_LAJES if x > pedida)]
    # D-3101: a planta que não cabe na escala pedida é recortada na região das lajes, se isso der uma escala maior
    recorte = janela if janela is not None else janela_das_lajes(pav, FRACAO_RECORTE_FOLHA)
    escala, janela = escolher(boas, (janela, recorte), escalas) or (pedida, janela)
    ampliadas = [] if trel or getattr(pav, "armadura_lajes_tqs", None) else lajes_da_planta_ampliada(pav, boas, escala, pedida)
    ids = {lp.laje_id for lp in ampliadas}
    resto = [lp for lp in boas if lp.laje_id not in ids]
    da_ampliada = escolher(ampliadas, (_janela_de(pav, ampliadas),), [x for x in escalas if x < escala]) if ampliadas else None
    if da_ampliada is not None:
        # as recusadas ficam na planta do resto, com a tarja
        escala, janela = escolher(resto, (_janela_de(pav, [*resto, *ruins]),), escalas) or (escala, janela)
        do_pav = plantas(escala, resto, janela)
        ultimas = {d.aplicacao["face"]: max((o.ferro.marca for o in d.objetos if o.ferro is not None), default=0) for d in do_pav}
        nomes = ", ".join(lp.nome for lp in ampliadas)
        do_pav += plantas(da_ampliada[0], ampliadas, da_ampliada[1], f" ({nomes})", ultimas)
        avisos.append(f"{pav.nome}: lajes {nomes} em planta à parte, em 1:{da_ampliada[0]}")
    else:
        do_pav = plantas(escala, boas, janela)
    if escala != pedida:
        avisos.append(f"{pav.nome}: plantas de lajes em 1:{escala} (em 1:{pedida} não cabem na {FOLHA_LAJES})")
    # OBRA-3 R02 (019/020, cartão de 09/12/2026): a laje que o TQS detalhou (vigotas importadas) não leva a tarja: a
    # folha sai com o detalhamento dele
    from estructo.tqs.vigotas_tqs import CHAVE as _VT
    _tqs_inf = ((getattr(pav, "armadura_lajes_tqs", None) or {}).get(dm.INFERIOR) or {}).get(_VT) or {}
    _do_tqs = {t["laje"] for t in _tqs_inf.get("tipos", ())} if _tqs_inf.get("vigotas") else set()
    # OBRA-3 R02, Cobertura (10/12/2026): com a armação das duas faces importada do TQS (ARP/ARN), as barras da laje
    # que o Estructo não detalha (L301, L314: contorno não retangular) já saem na planta, do desenho do TQS: ela leva o
    # nome e a espessura, como as outras, e não a tarja
    _faces_tqs = getattr(pav, "armadura_lajes_tqs", None) or {}
    if all((_faces_tqs.get(f) or {}).get("ferros") for f in (dm.INFERIOR, dm.SUPERIOR)):
        _nomear_recusadas(do_pav, pav, ruins)
        ruins = []
    _tarjar_recusadas([d for d in do_pav if not d.aplicacao.get(AMPLIADA)], pav, [lp for lp in ruins if lp.nome not in _do_tqs])
    # fatia 5 (22/11/2026): treliçadas no padrão das pranchas 015 e 016 do escritório. EO.4 (Eng. Rodrigo,
    # 07/12/2026, «Sim, como a entrega real»): duas folhas, como as 027 e 028 da entrega real da OBRA-3. Na
    # positiva, UMA planta (a de montagem, com os ferros positivos das maciças juntados), a fabricação e a tabela
    # de vigotas; na negativa, a planta negativa, o aço das vigotas, os blocos e a tela
    if trel:
        from estructo.aplicacoes import trelicada_desenho as td
        tela = str(cr.valor_efetivo("lajes_trelicada_tela", crit, edificio.norma, edificio=edificio.id,
                                    pavimento=pav.id).valor)
        negativas = [d for d in do_pav if d.aplicacao.get("face") == dm.SUPERIOR]
        estribos = [d for d in do_pav if d.aplicacao.get("face") == CISALHAMENTO]
        positivas = [d for d in do_pav if d not in negativas and d not in estribos]
        # o detalhe de parede sobre laje (027/028) embaixo da coluna de quadros de cada folha
        # (EO.4) o detalhe da tela e o de parede sobre laje pelos critérios do pavimento, como a entrega real
        def _crit(chave):
            return cr.valor_efetivo(chave, crit, edificio.norma, edificio=edificio.id, pavimento=pav.id).valor
        parede = str(_crit("lajes_trelicada_parede_sobre_laje")) if not so_tqs.ativo() else "Nenhuma"
        tipicos = td.documentos_parede_sobre_laje(pav) if parede != "Nenhuma" else []
        if tipicos:
            tipicos = [d if quer else None for d, quer in
                       zip(tipicos, (parede != "Só na negativa", parede != "Só na positiva"))]
        tqs_pos = (getattr(pav, "armadura_lajes_tqs", None) or {}).get(dm.INFERIOR)
        from estructo.tqs.vigotas_tqs import CHAVE as VIGOTAS_TQS
        pos_t, neg_t = td.documentos_trelicadas(edificio, pav, trel, escala, titulos,
                                                tela if _crit("lajes_trelicada_detalhe_tela_folha") and not so_tqs.ativo() else "",
                                                tipicos=tipicos, tqs=(tqs_pos or {}).get(VIGOTAS_TQS),
                                                peso=str(_crit("lajes_trelicas_peso")))
        tqs_pos = bool(tqs_pos)
        for d in positivas:         # a armação do TQS já está inteira na montagem: dela vêm só nomes e tarjas
            td.juntar_positivas(pos_t[0], d, trel, com_ferros=not tqs_pos)
        do_pav = pos_t + negativas + neg_t + estribos
        for k, d in enumerate(pos_t):
            td.marcar_folha(d, td.POSITIVA, k)
        for k, d in enumerate(negativas + neg_t):
            td.marcar_folha(d, td.NEGATIVA, k)
        for k, d in enumerate(estribos):
            td.marcar_folha(d, td.CISALHAMENTO, k)
    # fatia 6 (Eng. Rodrigo, 22/11/2026 19h01 Cuiabá): cubeta acima de 60 cm leva armadura de mesa em tela soldada,
    # com o detalhe e o resumo da tela da treliçada (prancha 016) só para essas lajes
    mesa = [lp for lp in boas if getattr(lp, "nervurada", None) is not None and lp.nervurada.mesa]
    # 19h14: a tela de cada laje é a sugerida pelo dimensionamento da mesa à flexão (ou a fixada no critério);
    # um detalhe por tela
    por_tela: dict = {}
    for lp in mesa:
        md = lp.nervurada.mesa_dim
        if md is not None and md.tela:
            por_tela.setdefault(md.tela, []).append(lp)
    if por_tela:
        from estructo.aplicacoes import trelicada_desenho as td
        n_nerv = sum(1 for lp in boas if getattr(lp, "nervurada", None) is not None)
        for tela_n, lajes_t in sorted(por_tela.items(), key=lambda kv: td.TELAS[kv[0]][2]):
            if tela_n not in td.TELAS:
                continue
            onde = ("EXISTENTE EM TODAS AS", "LAJES NERVURADAS.") if len(lajes_t) == n_nerv else \
                ("EXISTENTE NAS LAJES", ", ".join(lp.nome for lp in lajes_t) + ".")
            nome = "Armadura de mesa das lajes nervuradas" + (f" ({tela_n})" if len(por_tela) > 1 else "")
            do_pav.append(td.documento_tela(pav, lajes_t, tela_n, escala, nome, onde))
    # D-1548 (Eng. Rodrigo, 10/12/2026 12h04 UTC): «Cada laje fica em uma folha separada. Uma para a positiva e outra
    # para a negativa», «a não ser que a laje seja muito pequena» (a da planta ampliada a 1:25, que pode dividir a
    # folha). D-2615: a de cisalhamento também na folha dela. Vale para todo pavimento, não só os de treliçadas (EO.4); a tela da mesa vai com a negativa, como a tela
    # da treliçada. Pavimentos diferentes nunca se juntam (a folha é sempre do pavimento, em `gerar_folhas`)
    if not pequena:
        separar_positiva_e_negativa(do_pav)
    # 3D (P.4e3d2d): a tela da capa de cada laje (treliçada: a do critério; nervurada com armadura de mesa: a do
    # dimensionamento da mesa)
    telas = {lp.laje_id: tela for lp in trel} if trel and not so_tqs.ativo() else {}
    telas.update({lp.laje_id: lp.nervurada.mesa_dim.tela for lp in mesa
                  if lp.nervurada.mesa_dim is not None and lp.nervurada.mesa_dim.tela})
    # a base pré-moldada da vigota (sapata, padrão 13 × 3 cm do Eng. Rodrigo): a altura do critério
    alt_base = float(cr.valor_efetivo("lajes_enchimento_altura_vigota", crit, edificio.norma, edificio=edificio.id,
                                      pavimento=pav.id).valor)
    c_fab = float(cr.valor_efetivo("lajes_trelicada_cobrimento_vigota", crit, edificio.norma, edificio=edificio.id,
                                   pavimento=pav.id).valor)
    aceitos = {k: float(cr.valor_efetivo(ch, crit, edificio.norma, edificio=edificio.id, pavimento=pav.id).valor)
               for k, ch in (("cobrimento_aceito", "lajes_cobrimento_aceito_3d"),
                             ("cobrimento_aceito_tela", "lajes_tela_cobrimento_aceito_3d"))}
    das_pecas = {lp.laje_id: lp.dimensionamento.parametros.cobrimento_vigota for lp in trel or ()          # PRE.8e (D-3310)
                 if lp.dimensionamento is not None and lp.dimensionamento.parametros.cobrimento_vigota is not None}
    for doc in do_pav:
        for l3 in (doc.aplicacao or {}).get("lajes_3d") or ():
            l3.update(aceitos)
            if l3["id"] in telas:
                l3["tela"] = telas[l3["id"]]
            if l3.get("vigotas"):
                l3["altura_base_vigota"] = alt_base
                l3["cobrimento_vigota"] = das_pecas.get(l3["id"], c_fab)
        doc.pavimento_id = pav.id
        docs.append(doc)
    pre_moldadas = [lp for lp in trel or () if lp.trelicada.montagem is not None]
    if pre_moldadas:                                 # PRE.8e: prancha própria, na pasta das peças pré-moldadas
        from estructo.aplicacoes import vigota_montagem_desenho as vmd
        docs += vmd.documentos(edificio, pav, pre_moldadas, escala, titulos)
