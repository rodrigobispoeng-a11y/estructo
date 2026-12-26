"""Cadastro de detalhe típico pela importação de DXF (J.20b, pedido de 11/11/2026 20h22). Sem Qt; usa o ezdxf (MIT).

O DXF de um detalhe está em tamanho real, na unidade do desenho ($INSUNITS: mm, cm ou m; sem unidade, a escolhida pelo
usuário, padrão cm, como os desenhos do TQS). O detalhe guarda metros do objeto (estructo.desenho.detalhes_tipicos):
- coordenadas: p_m = (p − canto) × u, com u = metros por unidade e o canto de baixo à esquerda da geometria
  como origem do detalhe;
- altura de texto: h_mm de papel = h × u × 1000 / escala (texto de 5 cm num detalhe a 1:20 sai com 2,5 mm).

Entram: LINE, LWPOLYLINE e POLYLINE (com os arcos dos bulges), CIRCLE, ARC, ELLIPSE e SPLINE (aproximadas por
polilinha), TEXT e MTEXT, DIMENSION linear e alinhada, HATCH (contornos poligonais), SOLID e TRACE (hachura sólida, J.20d), INSERT e MULTILEADER
(bloco e chamada explodidos). Os códigos de texto do CAD (%%c, %%d, %%p) viram Ø, ° e ±. O resto é contado no relatório e fica de
fora (hipótese D-89).

J.20d: `importar_pasta` cadastra de uma vez uma pasta de DXFs (uma categoria por subpasta), como a biblioteca de
detalhes do escritório, e devolve uma linha de relatório por arquivo."""
from __future__ import annotations

import math
import hashlib
import re
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

from estructo.desenho import detalhes_tipicos as dt

METROS_POR_UNIDADE = {"mm": 0.001, "cm": 0.01, "m": 1.0}
_INSUNITS = {4: "mm", 5: "cm", 6: "m"}
TOLERANCIA_CURVA_M = 0.002          # erro máximo da polilinha que aproxima elipse e spline (2 mm do objeto)


def _extremos(p: dt.Primitiva) -> list[tuple[float, float]]:
    """Pontos que limitam a primitiva: vértices; círculo pelos quatro quadrantes; arco pelas pontas e pelos quadrantes
    que a varredura cruza."""
    if p.tipo not in ("Círculo", "Arco"):
        return list(p.pontos)
    (cx, cy), r = p.pontos[0], p.raio
    if p.tipo == "Círculo":
        return [(cx - r, cy), (cx + r, cy), (cx, cy - r), (cx, cy + r)]
    a0, varr = p.inicio, p.varredura
    if varr < 0:
        a0, varr = a0 + varr, -varr
    angulos = [a0, a0 + varr] + [k * math.pi / 2 for k in range(-4, 9)
                                 if a0 - 1e-12 <= k * math.pi / 2 <= a0 + varr + 1e-12]
    return [(cx + r * math.cos(a), cy + r * math.sin(a)) for a in angulos]


@dataclass
class Relatorio:
    unidade: str = "cm"
    da_unidade_do_arquivo: bool = False
    importados: Counter = field(default_factory=Counter)
    ignorados: Counter = field(default_factory=Counter)

    def resumo(self) -> str:
        partes = [f"{n} {t}" for t, n in sorted(self.importados.items())]
        texto = "Importados: " + (", ".join(partes) if partes else "nada")
        if self.ignorados:
            texto += ". Fora: " + ", ".join(f"{n} {t}" for t, n in sorted(self.ignorados.items()))
        return texto + f". Unidade: {self.unidade}" + (" (do arquivo)" if self.da_unidade_do_arquivo else "") + "."


def _tipo_linha(doc, e) -> str:
    """DT.1: o tipo de linha efetivo da entidade (o da camada quando BYLAYER)."""
    tl = str(e.dxf.get("linetype", "BYLAYER") or "BYLAYER")
    if tl.upper() in ("BYLAYER", "BYBLOCK"):
        try:
            tl = str(doc.layers.get(e.dxf.get("layer", "0")).dxf.linetype)
        except Exception:                                  # camada que não está na tabela
            tl = "CONTINUOUS"
    return tl


class _Brutos(list):
    """Os objetos lidos, cada um com a camada e a cor da entidade de onde veio (DT.1): `origem` é a da entidade atual."""
    origem: tuple = ("0", 256, "CONTINUOUS", "")

    def append(self, item) -> None:
        super().append((*item, self.origem))


FOLGA_PALAVRAS = 2.5        # alturas de texto: a maior folga entre duas palavras soltas da mesma linha que se juntam


def _juntar_palavras(brutos: _Brutos, mm_papel: float) -> None:
    """DT.1: o TQS grava as chamadas palavra por palavra («N2», «ø», «6.3», «C/15» em TEXTs separados, com espaços entre
    eles); com a altura padrão elas se encostariam. Palavras da mesma camada, altura e ângulo, na mesma linha de base e
    a menos de `FOLGA_PALAVRAS` alturas uma da outra viram um texto só, separadas por um espaço."""
    from estructo.desenho.fonte_romans import largura_do_texto
    textos = [k for k, (tipo, obj, _o) in enumerate(brutos) if tipo == "anot" and obj.tipo == "Texto"]
    grupos: dict[tuple, list[int]] = {}
    for k in textos:
        _t, obj, (camada, *_r) = brutos[k]
        grupos.setdefault((camada, round(obj.altura_texto, 2), round(obj.angulo % (2 * math.pi), 2)), []).append(k)
    apagar = set()
    for (_c, _h, ang), ks in grupos.items():
        d, n = (math.cos(ang), math.sin(ang)), (-math.sin(ang), math.cos(ang))
        h_un = _h / mm_papel                                 # altura em unidades do desenho

        def chave(k):
            (x, y) = brutos[k][1].pontos[0]
            return (round((x * n[0] + y * n[1]) / (0.2 * h_un)), x * d[0] + y * d[1])
        ks.sort(key=chave)
        atual = None
        for k in ks:
            obj = brutos[k][1]
            (x, y) = obj.pontos[0]
            s_, t_ = x * d[0] + y * d[1], x * n[0] + y * n[1]
            if atual is not None:
                ka, fim, t_a = atual
                if abs(t_ - t_a) <= 0.2 * h_un and -0.2 * h_un <= s_ - fim <= FOLGA_PALAVRAS * h_un:
                    base = brutos[ka][1]
                    base.texto = f"{base.texto} {obj.texto}"
                    apagar.add(k)
                    atual = (ka, s_ + largura_do_texto(obj.texto, _h) / mm_papel, t_a)
                    continue
            atual = (k, s_ + largura_do_texto(obj.texto, _h) / mm_papel, t_)
    if apagar:
        brutos[:] = [b for k, b in enumerate(brutos) if k not in apagar]


POCHE_PASSO_MM = 0.4          # DT.2c: linhas paralelas a até 0,4 mm de papel umas das outras pintam o miolo
POCHE_MINIMO = 6              # linhas no conjunto


def _poches(brutos: _Brutos, mm_papel: float) -> int:
    """DT.2c (revisão do Eng. Rodrigo, 07/12/2026: «o selante preto do piso deve sair preto»): no DXF do escritório o
    preenchimento preto é feito de linhas paralelas coladas (o selante do piso, na camada da hachura do concreto),
    que a pena cinza da hachura deixava claro. Cada conjunto de 6 ou mais linhas paralelas a até 0,4 mm de papel
    umas das outras vira uma hachura sólida preta (nível 153, sólida 100 %) do contorno delas. Devolve quantas."""
    from estructo.modelo.elementos import DesenhoPlanta
    passo = POCHE_PASSO_MM / mm_papel
    grupos: dict = {}
    for k, (tipo, obj, origem) in enumerate(brutos):
        if tipo != "prim" or obj.tipo != "Linha" or len(obj.pontos) != 2:
            continue
        (x1, y1), (x2, y2) = obj.pontos
        comp = math.hypot(x2 - x1, y2 - y1)
        if comp <= 1e-9:
            continue
        ang = math.atan2(y2 - y1, x2 - x1) % math.pi
        grupos.setdefault((origem[0], round(math.degrees(ang) * 2) % 360), []).append((k, ang))
    apagar, novas = set(), []
    for (_camada, _a), itens in grupos.items():
        if len(itens) < POCHE_MINIMO:
            continue
        pai = {k: k for k, _ in itens}

        def raiz(k):
            while pai[k] != k:
                pai[k] = pai[pai[k]]
                k = pai[k]
            return k
        for i, (k1, _a1) in enumerate(itens):
            for k2, _a2 in itens[i + 1:]:
                if _distancia_segmentos(brutos[k1][1].pontos, brutos[k2][1].pontos) <= passo:
                    pai[raiz(k1)] = raiz(k2)
        conjuntos: dict = {}
        for k, _ in itens:
            conjuntos.setdefault(raiz(k), []).append(k)
        for ks in conjuntos.values():
            if len(ks) < POCHE_MINIMO:
                continue
            ang = itens[0][1]
            ux, uy = math.cos(ang), math.sin(ang)
            nx, ny = -uy, ux                              # normal das linhas: o afastamento entre elas
            faixas: dict = {}
            for k in ks:
                (x1, y1), (x2, y2) = brutos[k][1].pontos
                off = round((x1 * nx + y1 * ny) / (0.05 * passo))
                s1, s2 = sorted((x1 * ux + y1 * uy, x2 * ux + y2 * uy))
                a_, b_ = faixas.get(off, (s1, s2))
                faixas[off] = (min(a_, s1), max(b_, s2))
            ordem = sorted(faixas)
            corridas, atual = [], [ordem[0]]
            for o1, o2 in zip(ordem, ordem[1:]):
                (a1, b1), (a2, b2) = faixas[o1], faixas[o2]
                if (o2 - o1) * 0.05 * passo > passo * 1.01 or min(b1, b2) <= max(a1, a2):
                    corridas.append(atual)
                    atual = []
                atual.append(o2)
            corridas.append(atual)
            for corrida in corridas:
                if len(corrida) < POCHE_MINIMO:
                    continue                              # poucas linhas: traço partido ou hachura comum
                # o contorno segue as pontas das linhas (miolo preenchido como no original, também fora do convexo)
                lado_a = [(faixas[o][0], o * 0.05 * passo) for o in corrida]
                lado_b = [(faixas[o][1], o * 0.05 * passo) for o in reversed(corrida)]
                contorno = [(s_ * ux + d_ * nx, s_ * uy + d_ * ny) for s_, d_ in lado_a + lado_b]
                area = abs(sum(p_[0] * q_[1] - q_[0] * p_[1]
                               for p_, q_ in zip(contorno, contorno[1:] + contorno[:1]))) / 2
                if area <= passo * passo * POCHE_MINIMO:
                    continue
                apagar.update(k for k in ks if round((brutos[k][1].pontos[0][0] * nx + brutos[k][1].pontos[0][1]
                                                      * ny) / (0.05 * passo)) in set(corrida))
                novas.append(("anot", DesenhoPlanta(tipo="Hachura", pontos=contorno, padrao_hachura="Sólida",
                                                    cor="#000000"), ("153", 256, "CONTINUOUS", "SOLID")))
    if apagar:
        brutos[:] = [b for k, b in enumerate(brutos) if k not in apagar]
        for x in novas:
            list.append(brutos, x)
    return len(novas)


def _distancia_segmentos(a, b) -> float:
    """Menor distância entre os segmentos `a` e `b` (sem cruzamento: nas pontas)."""
    def ponto_seg(p, s):
        (ax, ay), (bx, by) = s
        dx, dy = bx - ax, by - ay
        n2 = dx * dx + dy * dy
        t = 0.0 if n2 == 0 else max(0.0, min(1.0, ((p[0] - ax) * dx + (p[1] - ay) * dy) / n2))
        return math.hypot(p[0] - ax - t * dx, p[1] - ay - t * dy)
    return min(ponto_seg(a[0], b), ponto_seg(a[1], b), ponto_seg(b[0], a), ponto_seg(b[1], a))


# textos que ficam centrados quando a altura muda (os números das cotas); os outros crescem a partir da esquerda
def _padronizar(brutos: _Brutos, mm_papel: float, chamadas: bool = True, juntar: bool = True) -> None:
    """DT.1: o nível de fôrmas de cada objeto (no fim da origem) e a altura padrão dos textos (`padrao_tipicos`). O
    texto que muda de altura mantém a esquerda da linha de base; o das cotas (camadas de cota), o centro."""
    from estructo.desenho import padrao_tipicos as pt
    from estructo.desenho.fonte_romans import largura_do_texto
    centrados = {pt.CAMADAS_FORMA[c] for c in ("COTAS", "DIMVIGA", "DIMPIL", "DIMLAJE", "COTEXTOS")}
    if juntar:          # DT.5c: o desenho do próprio Estructo grava cada texto inteiro (as cotas coladas não se juntam)
        _juntar_palavras(brutos, mm_papel)
    from estructo.desenho.chamadas_tipicos import converter
    if chamadas:
        converter(brutos, mm_papel)                      # DT.2b: linhas de chamada do DXF → chamadas nativas
    _poches(brutos, mm_papel)                            # DT.2c: preenchimento em linhas juntas → sólido preto
    tipos_da_camada: dict[str, Counter] = {}
    for _t, _obj, origem in brutos:
        tipos_da_camada.setdefault(origem[0], Counter())[origem[3]] += 1
    hachuras = {c for c, n in tipos_da_camada.items() if set(n) == {"LINE"} and n["LINE"] >= pt.MINIMO_HACHURA}
    for k, (tipo, obj, (camada, cor, tipo_linha, _dxf)) in enumerate(brutos):
        texto = tipo == "anot" and obj.tipo == "Texto"
        chamada = tipo == "anot" and obj.tipo == "Chamada"       # DT.2b: no nível do texto dela, altura da fôrma
        nivel = pt.nivel_da_camada(camada, texto=texto or chamada, cor=cor, tipo_linha=tipo_linha,
                                   hachura=camada in hachuras)
        if chamada:
            obj.altura_texto = pt.altura_padrao(obj.altura_texto, nivel)
            obj.tamanho_seta = pt.SETA_CHAMADA_TIPICOS_MM             # DT.2c: seta como a do original
        if (tipo == "anot" and obj.tipo == "Hachura" and obj.padrao_hachura == "Sólida"
                and nivel in pt.NIVEIS_SOLIDO_PRETO and not obj.cor):
            obj.cor = "#000000"                                      # DT.2c: sólido preto como no original
        if texto:
            antes = obj.altura_texto
            novo = pt.altura_padrao(antes, nivel)
            if nivel in centrados and abs(novo - antes) > 1e-9:
                folga = (largura_do_texto(obj.texto, novo) - largura_do_texto(obj.texto, antes)) / 2 / mm_papel
                (x, y), a = obj.pontos[0], obj.angulo
                obj.pontos = [(x - folga * math.cos(a), y - folga * math.sin(a))]
            obj.altura_texto = novo
            nivel = pt.nivel_do_texto(nivel, antes)
        brutos[k] = (tipo, obj, (camada, cor, nivel))


def unidade_do_arquivo(doc) -> str | None:
    return _INSUNITS.get(int(doc.header.get("$INSUNITS", 0) or 0))


def _entidades(espaco):
    """As entidades, com os blocos (INSERT) e as chamadas com texto (MULTILEADER/MLEADER: linha, seta e MTEXT)
    explodidos na posição do desenho."""
    for e in espaco:
        if e.dxftype() in ("INSERT", "MULTILEADER", "MLEADER"):
            try:
                partes = list(e.virtual_entities())
            except Exception:                              # bloco que o ezdxf não explode: conta como fora
                yield e
                continue
            for p in partes:                               # DT.1: o que está na camada 0 do bloco vai na do INSERT,
                if p.dxf.get("layer", "0") == "0":         # e a cor BYBLOCK é a dele, como o CAD mostra
                    p.dxf.layer = e.dxf.get("layer", "0")
                if p.dxf.get("color", 256) == 0:
                    p.dxf.color = e.dxf.get("color", 256)
            yield from _entidades(partes)
        else:
            yield e


def _medida_fixa(e, texto: str, u: float) -> str:
    """P.6h8d: a cota do modelo com fator de escala linear próprio (DIMLFAC; no DET-TIRANTES, «T.L. = <> m» com 0,01
    num desenho em cm) mostra outra unidade que a das cotas do Estructo (cm, `cotas.UNIDADES_COTA`): o valor que o CAD
    mostra entra fixo no texto («T.L. = 6,00 m»), com as casas (DIMDEC) e o separador decimal (DIMDSEP) da cota.
    Sem fator próprio (1), o texto fica como está e a medida continua viva."""
    try:
        ov = e.override()
        estilo = e.doc.dimstyles.get(e.dxf.dimstyle) if e.doc is not None else None
        def var(nome, padrao):
            v = ov.get(nome)
            if v is None and estilo is not None:
                v = estilo.dxf.get(nome)
            return padrao if v is None else v
        fator = float(var("dimlfac", 1.0))
        if abs(fator - 1.0) <= 1e-12 or abs(fator - u * 100.0) <= 1e-9 * max(1.0, fator):
            return texto                                   # sem fator próprio, ou mostrando cm como o Estructo
        medida = float(e.get_measurement()) * fator
    except Exception:                                      # cota que o ezdxf não mede: como está
        return texto
    casas = int(var("dimdec", 2))
    valor = f"{medida:.{casas}f}"
    if int(var("dimdsep", 44) or 44) == 44:
        valor = valor.replace(".", ",")
    return (texto or "<>").replace("<>", valor)


def _linhas_do_mtext(e) -> list[tuple[str, tuple[float, float], float, float]]:
    """P.6h8d: o MTEXT em linhas como o CAD as mostra (a quebra pela largura do quadro e pelos «\\P»), cada uma com
    o ponto de inserção na linha de base, à esquerda: [(texto, (x, y), altura, ângulo)]. Pelo `MTextExplode` do ezdxf
    (palavra por palavra, juntadas por linha). Sem o ezdxf conseguir explodir: [] (entra como um texto só)."""
    import uuid as _uuid

    from ezdxf.addons import MTextExplode

    from estructo.desenho.fonte_romans import registrar_no_ezdxf
    registrar_no_ezdxf()                    # GD.24: a mesma largura das palavras em toda sessão
    doc = e.doc
    if doc is None:
        return []
    ang = math.radians(float(e.get_rotation()))
    d, n = (math.cos(ang), math.sin(ang)), (-math.sin(ang), math.cos(ang))
    nome = f"_ESTRUCTO_MTEXT_{_uuid.uuid4().hex[:8]}"
    blk = doc.blocks.new(nome)
    try:
        with MTextExplode(blk) as xpl:
            xpl.explode(e, destroy=False)
        palavras = []
        for w in blk:
            if w.dxftype() != "TEXT" or not w.plain_text().strip():
                continue
            ins = w.dxf.insert
            palavras.append((ins.x * n[0] + ins.y * n[1], ins.x * d[0] + ins.y * d[1], w.plain_text().strip(),
                             (float(ins.x), float(ins.y)), float(w.dxf.height)))
    except Exception:                                      # MTEXT que o ezdxf não explode: um texto só
        return []
    finally:
        doc.blocks.delete_block(nome, safe=False)
    if not palavras:
        return []
    palavras.sort(key=lambda w: (-w[0], w[1]))
    linhas, atual = [], [palavras[0]]
    for w in palavras[1:]:
        if abs(w[0] - atual[0][0]) <= 0.3 * max(w[4], atual[0][4]):
            atual.append(w)
        else:
            linhas.append(atual)
            atual = [w]
    linhas.append(atual)
    saida = []
    for ln in linhas:
        ln.sort(key=lambda w: w[1])
        saida.append((" ".join(w[2] for w in ln), ln[0][3], ln[0][4], ang % (2 * math.pi)))
    return saida


def importar(origem, nome: str, categoria: str, escala: int = dt.ESCALA_PADRAO,
             unidade: str | None = None, entidades=None,
             no_canto: bool = True, padrao_forma: bool = False,
             chamadas: bool = True, juntar: bool = True) -> tuple[dt.DetalheTipico, Relatorio]:
    """`origem`: caminho do DXF ou documento do ezdxf. `unidade` manda sobre a do arquivo; sem nenhuma das duas, cm.
    P.5b (reabrir o DXF do editor): `entidades` troca o espaço do modelo por essas (uma camada, por exemplo) e
    `no_canto=False` mantém as coordenadas do arquivo (só convertidas para m), sem levar o canto para a origem; sem
    nada para importar, devolve o detalhe vazio em vez de recusar.
    DT.1 (07/12/2026): `padrao_forma` põe cada objeto no nível de fôrmas da camada de onde veio e os textos nas alturas da
    planta de fôrmas (`padrao_tipicos`); sem ele, tudo no nível 1 «Geral», como antes. `chamadas=False` (DT.5): o
    desenho já traz as chamadas nativas e as linhas do DXF não viram chamada (a cota perto do símbolo do corte virava)."""
    import ezdxf
    from estructo.modelo.elementos import DesenhoPlanta
    doc = origem if hasattr(origem, "modelspace") else ezdxf.readfile(str(Path(origem)))
    do_arquivo = unidade_do_arquivo(doc)
    rel = Relatorio(unidade=unidade or do_arquivo or "cm", da_unidade_do_arquivo=unidade is None and do_arquivo is not None)
    if rel.unidade not in METROS_POR_UNIDADE:
        raise ValueError(f"unidade desconhecida: {rel.unidade}")
    u = METROS_POR_UNIDADE[rel.unidade]
    mm_papel = u * 1000.0 / escala                       # mm de papel por unidade do desenho (alturas de texto)
    brutos = _Brutos()                                   # (tipo, dados, (camada, cor)) em unidades do desenho

    def poli(pontos, fechada=False):
        pts = [(float(p[0]), float(p[1])) for p in pontos]
        if len(pts) >= 2:
            brutos.append(("prim", dt.Primitiva("Polilinha", pts, fechada=fechada)))
            rel.importados["polilinha"] += 1

    def no_plano(e) -> bool:
        """Revisão do J.20: CIRCLE, ARC, LWPOLYLINE, TEXT e HATCH guardam as coordenadas no sistema da entidade (OCS).
        O MIRROR do AutoCAD grava extrusão (0, 0, −1): x trocado de sinal e arcos no sentido contrário. Extrusão ±Z
        entra convertida para o sistema global; inclinada (fora do plano do desenho) fica de fora."""
        z = e.dxf.get("extrusion", (0.0, 0.0, 1.0))
        if abs(abs(float(z[2])) - 1.0) > 1e-9:
            rel.ignorados[f"{e.dxftype()} (fora do plano)"] += 1
            return False
        return True

    def tem_area(pts) -> bool:
        """Mesma regra do modelo para a hachura (elementos.validar_desenho), já em metros: 2·área > 1e-12 m²."""
        dobro = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(pts, pts[1:] + pts[:1]))
        return abs(dobro) * u * u > 1e-12

    def wcs(e, p):
        q = e.ocs().to_wcs(p)
        return (float(q[0]), float(q[1]))

    def arco(e):
        if not no_plano(e):
            return
        c_ocs, r = e.dxf.center, float(e.dxf.radius)
        ini, fim = math.radians(e.dxf.start_angle), math.radians(e.dxf.end_angle)
        varr = (fim - ini) % (2 * math.pi) or 2 * math.pi
        c = wcs(e, c_ocs)
        # as pontas no sistema global; com extrusão −Z o arco corre ao contrário: começa na ponta final
        p_ini = wcs(e, (c_ocs[0] + r * math.cos(ini), c_ocs[1] + r * math.sin(ini), c_ocs[2]))
        p_fim = wcs(e, (c_ocs[0] + r * math.cos(fim), c_ocs[1] + r * math.sin(fim), c_ocs[2]))
        comeco = p_ini if float(e.dxf.get("extrusion", (0, 0, 1))[2]) > 0 else p_fim
        inicio = math.atan2(comeco[1] - c[1], comeco[0] - c[0]) % (2 * math.pi)
        brutos.append(("prim", dt.Primitiva("Arco", [c], raio=r, inicio=inicio, varredura=varr)))
        rel.importados["arco"] += 1

    for e in _entidades(doc.modelspace() if entidades is None else list(entidades)):
        t = e.dxftype()
        brutos.origem = (str(e.dxf.get("layer", "0")), int(e.dxf.get("color", 256) or 256), _tipo_linha(doc, e), t)
        if t == "LINE":
            a, b = e.dxf.start, e.dxf.end
            brutos.append(("prim", dt.Primitiva("Linha", [(a.x, a.y), (b.x, b.y)])))
            rel.importados["linha"] += 1
        elif t in ("LWPOLYLINE", "POLYLINE"):
            if t == "POLYLINE" and not e.is_2d_polyline:
                rel.ignorados[t] += 1
                continue
            if not no_plano(e):
                continue
            tem_bulge = (any(abs(b) > 1e-12 for *_x, b in e.get_points("xyseb")) if t == "LWPOLYLINE"
                         else any(abs(v.dxf.bulge) > 1e-12 for v in e.vertices))
            if not tem_bulge:
                pts = list(e.vertices_in_wcs()) if t == "LWPOLYLINE" else list(e.points_in_wcs())
                poli([(p[0], p[1]) for p in pts], bool(e.closed if t == "LWPOLYLINE" else e.is_closed))
            else:                                        # com arcos: explode em linhas e arcos (com a extrusão dela)
                for sub in e.virtual_entities():
                    if sub.dxftype() == "LINE":
                        a, b = sub.dxf.start, sub.dxf.end
                        brutos.append(("prim", dt.Primitiva("Linha", [(a.x, a.y), (b.x, b.y)])))
                        rel.importados["linha"] += 1
                    elif sub.dxftype() == "ARC":
                        arco(sub)
        elif t == "CIRCLE":
            if not no_plano(e):
                continue
            brutos.append(("prim", dt.Primitiva("Círculo", [wcs(e, e.dxf.center)], raio=float(e.dxf.radius))))
            rel.importados["círculo"] += 1
        elif t == "ARC":
            arco(e)
        elif t in ("ELLIPSE", "SPLINE"):
            pts = [(p.x, p.y) for p in e.flattening(TOLERANCIA_CURVA_M / u)]     # o ezdxf já devolve no global
            poli(pts, bool(getattr(e, "closed", False)))
        elif t in ("TEXT", "MTEXT"):
            texto = e.plain_text()                       # TEXT: %%c, %%d e %%p viram Ø, ° e ± (J.20d)
            texto = texto.replace("\t", "  ")         # 09/12/2026: o TAB das notas do TQS («-\tfck») saía «?» no PDF
            if not texto.strip():
                continue
            altura = float(e.dxf.char_height if t == "MTEXT" else e.dxf.height)
            if t == "MTEXT":                             # MTEXT já está no sistema global
                linhas = _linhas_do_mtext(e)
                if linhas:                               # uma linha de texto por linha do parágrafo (P.6h8d)
                    for texto_l, ponto_l, altura_l, ang_l in linhas:
                        brutos.append(("anot", DesenhoPlanta(tipo="Texto", texto=texto_l, pontos=[ponto_l],
                                                             altura_texto=max(0.1, altura_l * mm_papel),
                                                             angulo=ang_l)))
                        rel.importados["texto"] += 1
                    continue
                p = e.dxf.insert
                ponto, ang = (p.x, p.y), math.radians(float(e.get_rotation()))
            else:
                if not no_plano(e):
                    continue
                rot = math.radians(float(e.dxf.get("rotation", 0.0) or 0.0))
                ponto = wcs(e, e.dxf.insert)
                d = e.ocs().to_wcs((math.cos(rot), math.sin(rot), 0.0)) - e.ocs().to_wcs((0.0, 0.0, 0.0))
                ang = math.atan2(d[1], d[0]) % (2 * math.pi)
            brutos.append(("anot", DesenhoPlanta(tipo="Texto", texto=texto, pontos=[ponto],
                                                 altura_texto=max(0.1, altura * mm_papel), angulo=ang)))
            rel.importados["texto"] += 1
        elif t == "DIMENSION":
            tipo_dim = e.dimtype & 0x0F
            if tipo_dim not in (0, 1):                   # 0: linear (girada), 1: alinhada
                rel.ignorados["DIMENSION (não linear)"] += 1
                continue
            p1, p2, pos = e.dxf.defpoint2, e.dxf.defpoint3, e.dxf.defpoint
            texto = e.dxf.get("text", "") or ""
            texto = "" if texto in ("<>", " ") else texto
            texto = _medida_fixa(e, texto, u)
            if tipo_dim == 0:
                rot = float(e.dxf.get("angle", 0.0) or 0.0) % 180.0
                if abs(rot) < 1e-6 or abs(rot - 90.0) < 1e-6:
                    orient = "horizontal" if abs(rot) < 1e-6 else "vertical"
                    brutos.append(("anot", DesenhoPlanta(tipo="Cota linear", pontos=[(p1.x, p1.y), (p2.x, p2.y),
                                                         (pos.x, pos.y)], orientacao=orient, texto=texto)))
                    rel.importados["cota"] += 1
                    continue
                # linear girada: mede na direção do ângulo; vira alinhada com o segundo ponto projetado nela
                d = (math.cos(math.radians(rot)), math.sin(math.radians(rot)))
                proj = (p2.x - p1.x) * d[0] + (p2.y - p1.y) * d[1]
                if abs(proj) <= 1e-9:
                    rel.ignorados["DIMENSION (nula)"] += 1
                    continue
                brutos.append(("anot", DesenhoPlanta(tipo="Cota alinhada", pontos=[
                    (p1.x, p1.y), (p1.x + proj * d[0], p1.y + proj * d[1]), (pos.x, pos.y)], texto=texto)))
                rel.importados["cota"] += 1
                continue
            brutos.append(("anot", DesenhoPlanta(tipo="Cota alinhada", pontos=[(p1.x, p1.y), (p2.x, p2.y),
                                                 (pos.x, pos.y)], texto=texto)))
            rel.importados["cota"] += 1
        elif t == "HATCH":
            if not no_plano(e):
                continue
            solida = bool(e.dxf.solid_fill)
            # Q.9g2: o EARTH (solo do detalhe da estaca do FundaCalc) fica Terra; os outros padrões, Diagonal
            padrao = "Sólida" if solida else ("Terra" if str(e.dxf.get("pattern_name", "")).upper() == "EARTH"
                                              else "Diagonal")
            entrou = sem_area = False
            for caminho in e.paths:
                vertices = None
                if hasattr(caminho, "vertices"):         # polilinha: (x, y, bulge); com bulge é curva, fica de fora
                    if not any(len(v) > 2 and abs(v[2]) > 1e-12 for v in caminho.vertices):
                        vertices = list(caminho.vertices)
                elif caminho.edges and all(type(a).__name__ == "LineEdge" for a in caminho.edges):
                    vertices = [(a.start[0], a.start[1]) for a in caminho.edges]   # arestas retas
                elif (len(caminho.edges) == 1 and type(caminho.edges[0]).__name__ == "ArcEdge"
                      and abs(abs(caminho.edges[0].end_angle - caminho.edges[0].start_angle) - 360.0) < 1e-6):
                    # Q.9g2: círculo cheio (a barra cortada do FundaCalc), em 32 lados
                    a = caminho.edges[0]
                    vertices = [(a.center[0] + a.radius * math.cos(2 * math.pi * k / 32),
                                 a.center[1] + a.radius * math.sin(2 * math.pi * k / 32)) for k in range(32)]
                if vertices and len(vertices) >= 3 and not tem_area([(v[0], v[1]) for v in vertices]):
                    sem_area = True
                elif vertices and len(vertices) >= 3:
                    brutos.append(("anot", DesenhoPlanta(tipo="Hachura",
                                                         pontos=[wcs(e, (v[0], v[1], 0.0)) for v in vertices],
                                                         padrao_hachura=padrao,
                                                         opacidade=1.0 if solida else 0.45)))
                    entrou = True
            if entrou:
                rel.importados["hachura"] += 1
            else:
                rel.ignorados["HATCH (sem área)" if sem_area else "HATCH (contorno curvo)"] += 1
        elif t in ("SOLID", "TRACE"):                    # J.20d: área cheia de 3 ou 4 cantos
            if not no_plano(e):
                continue
            pts = []
            for v in e.wcs_vertices(close=False):        # já na ordem do contorno (o DXF troca o 3º e o 4º canto)
                q = (float(v[0]), float(v[1]))
                if not pts or math.dist(q, pts[-1]) > 1e-12:
                    pts.append(q)
            if len(pts) > 1 and math.dist(pts[0], pts[-1]) <= 1e-12:
                pts.pop()
            if len(pts) >= 3 and tem_area(pts):
                brutos.append(("anot", DesenhoPlanta(tipo="Hachura", pontos=pts, padrao_hachura="Sólida",
                                                     opacidade=1.0)))
                rel.importados["sólido"] += 1
            else:
                rel.ignorados[f"{t} (sem área)"] += 1
        else:
            rel.ignorados[t] += 1
    # canto de baixo à esquerda da geometria (as cotas e textos podem ficar fora, como no CAD); sem geometria, o das
    # anotações
    xs, ys = [], []
    for tipo, obj, _o in brutos:
        if tipo == "prim":
            for x, y in _extremos(obj):
                xs.append(x)
                ys.append(y)
    if not xs:
        for _tipo, obj, _o in brutos:
            for x, y in obj.pontos:
                xs.append(x)
                ys.append(y)
    if not xs and no_canto:
        raise ValueError("o DXF não tem nada que entre num detalhe (" + rel.resumo() + ")")
    x0, y0 = (min(xs), min(ys)) if no_canto else (0.0, 0.0)

    def m(p):
        return ((p[0] - x0) * u, (p[1] - y0) * u)
    if padrao_forma:
        _padronizar(brutos, mm_papel, chamadas, juntar)
    prims, anots, niveis_p, niveis_a = [], [], [], []
    for tipo, obj, origem in brutos:
        obj.pontos = [m(p) for p in obj.pontos]
        if tipo == "prim":
            obj.raio *= u
            prims.append(obj)
            niveis_p.append(origem[2] if len(origem) > 2 else None)
        else:
            anots.append(obj)
            niveis_a.append(origem[2] if len(origem) > 2 else None)
    detalhe = dt.DetalheTipico(nome=nome, categoria=categoria, escala=escala, primitivas=prims, anotacoes=anots,
                               descricao=f"Importado do DXF ({rel.unidade})")
    if padrao_forma and (prims or anots):
        from estructo.desenho import padrao_tipicos as pt
        por_objeto = niveis_p + niveis_a
        detalhe.niveis = [[n, pt.nome_do_nivel(n)] for n in sorted(set(por_objeto))]
        detalhe.nivel_objetos = por_objeto
        from estructo.desenho.chamadas_tipicos import afastar
        afastar(detalhe)                                 # DT.2d: chamada nenhuma sobre texto, texto nenhum sobre linha
    if not no_canto and not (prims or anots):
        return detalhe, rel                              # P.5b: camada sem nada que entre; o relatório conta o resto
    erros = dt.validar_detalhe(detalhe)
    if erros:
        raise ValueError("; ".join(erros))
    return detalhe, rel


# --- J.20d: pasta inteira ----------------------------------------------------------------------------------------------

@dataclass
class LinhaRelatorio:
    arquivo: str            # caminho relativo à pasta, com /
    categoria: str
    nome: str
    situacao: str           # importado, repetido, já existe ou erro
    resumo: str


def categoria_da_pasta(nome: str) -> str:
    """Nome da subpasta → categoria: sem o prefixo DETALHES-/DETALHE-/DET- nem número no fim, em caixa de frase
    (DETALHES-LAJES → Lajes, DET-PISO_2 → Piso)."""
    n = re.sub(r"^(detalhes?|det)[-_ ]+", "", nome.strip(), flags=re.IGNORECASE)
    n = re.sub(r"[-_ ]*\d+$", "", n)
    n = re.sub(r"[-_]+", " ", n).strip() or nome.strip()
    return n[:1].upper() + n[1:].lower()


def importar_pasta(pasta, biblioteca: dt.BibliotecaDetalhes, escala: int = dt.ESCALA_PADRAO,
                   unidade: str | None = None, categorias: dict[str, str] | None = None,
                   padrao_forma: bool = False) -> list[LinhaRelatorio]:
    """Cadastra na `biblioteca` cada DXF de `pasta` (e subpastas). Categoria: a da subpasta de 1º nível
    (`categorias` manda; senão `categoria_da_pasta`); arquivo solto na raiz vai para a categoria da própria pasta.
    Nome do detalhe: o do arquivo sem extensão. Arquivo idêntico byte a byte a outro já lido nesta chamada fica de
    fora (repetido); nome que já existe na categoria também; DXF ilegível vira linha de erro e a leitura segue."""
    raiz = Path(pasta)
    categorias = categorias or {}
    vistos: dict[str, str] = {}
    linhas: list[LinhaRelatorio] = []
    arquivos = sorted((f for f in raiz.rglob("*") if f.is_file() and f.suffix.lower() == ".dxf"),
                      key=lambda f: f.relative_to(raiz).as_posix())
    for f in arquivos:
        rel_txt = f.relative_to(raiz).as_posix()
        partes = f.relative_to(raiz).parts
        pasta_cat = partes[0] if len(partes) > 1 else raiz.name
        cat = categorias.get(pasta_cat) or categoria_da_pasta(pasta_cat)
        nome = f.stem
        try:
            resumo_hash = hashlib.sha256(f.read_bytes()).hexdigest()
        except OSError as erro:
            linhas.append(LinhaRelatorio(rel_txt, cat, nome, "erro", str(erro)))
            continue
        if resumo_hash in vistos:
            linhas.append(LinhaRelatorio(rel_txt, cat, nome, "repetido", f"igual a {vistos[resumo_hash]}"))
            continue
        vistos[resumo_hash] = rel_txt
        if any(d.nome.lower() == nome.lower() and d.categoria == cat for d in biblioteca.detalhes):
            linhas.append(LinhaRelatorio(rel_txt, cat, nome, "já existe", f"{nome} já está em {cat}"))
            continue
        try:
            detalhe, rel = importar(f, nome, cat, escala, unidade, padrao_forma=padrao_forma)
            dt.adicionar(biblioteca, detalhe)
        except Exception as erro:                        # DXF corrompido: o ezdxf tem exceções próprias
            linhas.append(LinhaRelatorio(rel_txt, cat, nome, "erro", str(erro) or type(erro).__name__))
            continue
        linhas.append(LinhaRelatorio(rel_txt, cat, nome, "importado", rel.resumo()))
    return linhas
