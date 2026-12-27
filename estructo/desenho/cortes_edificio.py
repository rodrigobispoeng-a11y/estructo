"""Cortes do edifício como folhas (EO.2, pedido do Eng. Rodrigo de 07/12/2026: categoria «Cortes» no Gerar
detalhamento, com as folhas de cortes do edifício). Sem Qt; ezdxf (MIT).

A entrega real da OBRA-3 tem duas folhas de cortes (031 «Cortes A-B» e 032 «Cortes C-D»): a seção vertical do
edifício inteiro, com o que o plano corta (vigas, lajes, nervuras, fundações) e o que se vê além dele (pilares, vigas e
lajes ao fundo), o nome dos elementos e os níveis à direita. Aqui:

- os cortes são os do edifício (`Edificio.cortes`, tipo «edificio»: linha a → b na planta, a vista para a esquerda
  de a → b até a `profundidade`); sem nenhum, `cortes_automaticos` propõe dois (A-A na direção x e B-B na direção y,
  pelo meio do edifício, olhando para o lado de maior extensão), que a tela grava no modelo como os cortes lançados à
  mão (a EO.3 desenha as marcas nas plantas a partir de `Edificio.cortes`);
- a geometria vem dos sólidos do modelo (`geometria.solidos.solidos_do_edificio`, ADR-0006): o trecho de cada prisma
  sobre a linha de corte é a seção cortada [u0, u1] × [z0, z1] (`corte_rebatido.intervalos_dentro`); a parte dentro
  da faixa entre o plano e a profundidade é a vista (`corte_rebatido._trechos_u`), sem remoção de linhas ocultas
  (como o corte do TQS em arame, hipótese D-1331);
- o desenho é um DXF em mm do modelo (x = u, y = cota absoluta), guardado como os desenhos da tela
  (`planta_folha.documento`, tipo `TIPO`), com o título «CORTE A-A» e a escala embaixo e os níveis à direita.

Não muda o edifício: devolve documentos e cortes; quem chama grava pelos comandos (MCP, PLANEJAMENTO 10.1).
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from estructo import corte_rebatido as cr

TIPO = "corte_edificio"
CONTEUDO = "Cortes"
ESCALAS = (50, 75, 100, 125, 150, 200)
ALTURA_TITULO_MM = 4.0             # o título dos detalhes (regra de 27/11/2026)
ALTURA_ESCALA_MM = 2.5
ALTURA_NOME_MM = 1.8               # nomes dos elementos (como os da planta de fôrmas)
ALTURA_NIVEL_MM = 2.0
FOLGA_LINHA = 1.0                  # m: a linha de corte automática passa além do edifício
NIVEL_COMPRIMENTO = 2.0            # m (do modelo, em 1:50 = 40 mm): a linha do nível à direita do corte
NIVEL_AFASTAMENTO = 1.5            # m entre o fim do desenho e a linha do nível
# D-1479 (10/12/2026, OBRA-2 × entrega 031/032): a estaca entra no corte só com o trecho de cima, aberto embaixo (na
# entrega, 37,7 mm em 1:50 = 1,9 m abaixo do bloco); inteira, a estaca de 10 m ou mais fazia o corte cair para 1:100
ESTACA_NO_CORTE = 1.9              # m
# a largura útil de meia folha A1 para um corte (dois cortes por folha, um sobre o outro, como a 031): a largura toda
# da área útil (841 − 25 − 10 − 2 × 10 = 786 mm; antes 600) e metade da altura
LARGURA_CORTE_MM = 786.0
ALTURA_CORTE_MM = 260.0
# camadas dos textos e da hachura (cores ACI e espessuras em centésimos de mm). A seção cortada e a vista têm camada,
# cor e espessura nos critérios de pranchas (`CriteriosPranchas.camada_corte_secao`..., lidas da entrega real, D-1332)
CAMADAS = {"CORTE-HACHURA": (9, 13), "CORTE-NOME": (3, 18), "CORTE-NIVEL": (1, 18), "CORTE-NIVEL-TRACO": (7, 18),
           "CORTE-TITULO": (3, 35), "CORTE-INTERRUPCAO": (7, 18)}
NIVEL_INICIO_MM = 1.0              # mm de papel entre o desenho e o começo da linha vermelha do nível
NIVEL_TRIANGULO_MM = 1.8          # mm de papel: altura do triângulo vermelho da marca de nível (entrega 031)
NIVEL_TRACO_MM = 1.5               # mm de papel de cada traço (e de cada vão) do tracejado do nível


def lineweight_dxf(espessura_mm: float) -> int:
    """O lineweight padrão do DXF (centésimos de mm) mais perto da espessura impressa pedida: o DXF só aceita os
    valores da tabela (0,35, 0,40, 0,20...), a 0,381 da pena do escritório vira 0,40."""
    from ezdxf.lldxf.const import VALID_DXF_LINEWEIGHTS
    alvo = float(espessura_mm) * 100.0
    return min((v for v in VALID_DXF_LINEWEIGHTS if v > 0), key=lambda v: (abs(v - alvo), v))


def camadas_do_corte(criterios=None) -> dict[str, tuple[str, int, int]]:
    """{"secao" | "vista": (nome da camada, cor ACI, lineweight)} pelos critérios de pranchas."""
    from estructo.modelo.pranchas import CriteriosPranchas
    c = criterios if criterios is not None else CriteriosPranchas()
    padrao = CriteriosPranchas()

    def campo(nome):
        return getattr(c, nome, getattr(padrao, nome))
    return {"secao": (campo("camada_corte_secao"), int(campo("cor_corte_secao")),
                      lineweight_dxf(campo("espessura_corte_secao"))),
            "vista": (campo("camada_corte_vista"), int(campo("cor_corte_vista")),
                      lineweight_dxf(campo("espessura_corte_vista")))}
ESTILO = "Romans"


@dataclass
class Retangulo:
    elemento_id: str
    tipo: str
    u0: float
    u1: float
    z0: float
    z1: float
    d: float = 0.0          # m: distância do plano de corte à face mais próxima (0 = cortado ou encostado no plano)
    topos: tuple = ()       # m: topo de cada lance juntado (`_juntar_lances`), onde vai o nome do pilar
    poligono: tuple = ()    # rampa (VI.10e4): o contorno (u, z), convexo; vazio = o retângulo

    @property
    def cantos(self) -> tuple:
        return self.poligono or ((self.u0, self.z0), (self.u1, self.z0), (self.u1, self.z1), (self.u0, self.z1))


def _do_poligono(elemento_id: str, tipo: str, poligono, d: float = 0.0) -> Retangulo:
    us, zs = zip(*poligono)
    return Retangulo(elemento_id, tipo, min(us), max(us), min(zs), max(zs), d, poligono=tuple(poligono))


def _na_janela(r: Retangulo, u0: float, u1: float, z0: float, z1: float, sobe: float = 0.0) -> Retangulo | None:
    """A parte da rampa dentro da janela, levada `sobe` m para cima; None se não sobra nada."""
    from shapely.geometry import Polygon, box
    parte = Polygon(r.poligono).intersection(box(u0, z0, u1, z1))
    if parte.geom_type != "Polygon" or parte.area <= 1e-6:
        return None
    return _do_poligono(r.elemento_id, r.tipo, [(u, z + sobe) for u, z in list(parte.exterior.coords)[:-1]], r.d)


@dataclass
class GeometriaCorte:
    comprimento: float
    cortados: list = field(default_factory=list)       # Retangulo: o que o plano corta
    vistos: list = field(default_factory=list)         # Retangulo: o que se vê além do plano
    niveis: list = field(default_factory=list)         # (cota, nome) das ocorrências dos pavimentos
    # D-1600: o trecho [za, zb] de cotas tirado do desenho (as repetições do meio do pavimento tipo), o vão que fica
    # no lugar dele e o texto da interrupção; None = o corte inteiro. As caixas já vêm na cota do desenho (`y`)
    interrupcao: tuple | None = None

    def y(self, cota: float) -> float:
        """A cota real → a altura no desenho (m): acima da interrupção desce o trecho tirado e sobe o vão."""
        if self.interrupcao is None or cota <= self.interrupcao[0]:
            return cota
        za, zb, vao, _t = self.interrupcao
        return cota - (zb - za) + vao if cota >= zb else za + vao * (cota - za) / (zb - za)


# --- cortes automáticos ------------------------------------------------------------------------------------------------
def _pontos_em_planta(edificio) -> list[tuple[float, float]]:
    pts = [(float(p.x), float(p.y)) for p in edificio.pilares]
    for pav in edificio.pavimentos:
        for lj in pav.lajes:
            pts += [(float(x), float(y)) for x, y in (getattr(lj, "contorno", None) or ())]
    return pts


def cortes_automaticos(edificio, usados=()) -> list:
    """Quatro cortes do edifício (D-1331), como a entrega real da OBRA-3 (folhas 031 A-B e 032 C-D): «A» e «C» na
    direção x, a 1/3 e 2/3 da extensão em y, e «B» e «D» na direção y, a 1/3 e 2/3 da extensão em x, olhando para o
    lado de maior extensão a partir da linha, com a profundidade até a borda do edifício. As letras pulam as `usadas`."""
    from estructo.modelo import CortePlanta
    pts = _pontos_em_planta(edificio)
    if len(pts) < 2:
        return []
    x0, x1 = min(p[0] for p in pts), max(p[0] for p in pts)
    y0, y1 = min(p[1] for p in pts), max(p[1] for p in pts)
    if x1 - x0 <= 1e-6 or y1 - y0 <= 1e-6:
        return []
    letras = iter(c for c in "ABCDEFGHIJKLMNOPQRSTUVWXYZ" if c not in set(usados))
    f = FOLGA_LINHA
    saida = []
    for t in (1 / 3, 2 / 3):
        yc = _meio_livre(edificio, y0 + t * (y1 - y0), "y")
        xc = _meio_livre(edificio, x0 + t * (x1 - x0), "x")
        # a esquerda de a → b é a vista: a → b para +x olha para +y; a → b para −y olha para +x. Olha para o lado
        # maior a partir da linha
        if y1 - yc >= yc - y0:
            saida.append(CortePlanta(next(letras), (x0 - f, yc), (x1 + f, yc), "edificio", round(y1 - yc + f, 3)))
        else:
            saida.append(CortePlanta(next(letras), (x1 + f, yc), (x0 - f, yc), "edificio", round(yc - y0 + f, 3)))
        if x1 - xc >= xc - x0:
            saida.append(CortePlanta(next(letras), (xc, y1 + f), (xc, y0 - f), "edificio", round(x1 - xc + f, 3)))
        else:
            saida.append(CortePlanta(next(letras), (xc, y0 - f), (xc, y1 + f), "edificio", round(xc - x0 + f, 3)))
    return saida


def _meio_livre(edificio, valor: float, eixo: str) -> float:
    """O meio do edifício, afastado 30 cm de um eixo de pilar que caia sobre ele (o corte não corre ao longo da face
    de um pilar, onde a seção fica ambígua)."""
    cotas = [float(p.x if eixo == "x" else p.y) for p in edificio.pilares]
    for _ in range(10):
        perto = [c for c in cotas if abs(c - valor) < 0.30]
        if not perto:
            return round(valor, 3)
        valor = max(perto) + 0.30
    return round(valor, 3)


# --- geometria ---------------------------------------------------------------------------------------------------------
def geometria(edificio, corte, solidos=None, interromper: bool = True) -> GeometriaCorte:
    """O que o corte corta e o que ele vê (m: u ao longo de a → b, z cota absoluta). Profundidade 0 = até a borda do
    edifício."""
    from estructo.desenho.folha import da_estrutura
    from estructo.geometria.cortina_3d import TIPOS_TIRANTE
    from estructo.geometria.solidos import RampaNaVista, solidos_do_edificio
    from estructo.geometria.solidos_calice import em_faixas
    a, b = tuple(corte.a), tuple(corte.b)
    comprimento = math.dist(a, b)
    g = GeometriaCorte(comprimento)
    if comprimento <= 1e-6:
        return g
    prof = float(getattr(corte, "profundidade", 0.0) or 0.0)
    if prof <= 1e-6:
        pts = _pontos_em_planta(edificio)
        d = ((b[0] - a[0]) / comprimento, (b[1] - a[1]) / comprimento)
        n = (-d[1], d[0])
        prof = max([(p[0] - a[0]) * n[0] + (p[1] - a[1]) * n[1] for p in pts] + [0.0]) + 0.5
    d, n, faixa = cr._faixa_da_vista(a, b, prof)
    if solidos is None:                     # GD.31: os mesmos nos vários cortes e nos quantitativos de uma operação
        solidos = da_estrutura("solidos", edificio, lambda: solidos_do_edificio(edificio))
    for ident, prismas in solidos.items():
        for pr in em_faixas(prismas):
            if pr.tipo in TIPOS_TIRANTE:          # CA3D: os tirantes inclinados não entram no corte do edifício
                continue
            contorno = tuple(getattr(pr, "contorno", ()) or ())
            if pr.tipo == "Tubulão":              # SE.6b1: o corte mostra só o fuste (o alto do tubulão), não a base alargada
                contorno = tuple((x, y) for x, y, z in pr.vertices if abs(z - pr.z1) < 1e-6)
            if len(contorno) < 3 or pr.z1 - pr.z0 <= 1e-6:
                continue
            furos = tuple(getattr(pr, "furos", ()) or ())
            if isinstance(pr, RampaNaVista):
                for u0, u1 in cr.intervalos_dentro(a, b, contorno, furos):
                    (f0, t0), (f1, t1) = cr.cotas_na_linha(pr, a, b, u0), cr.cotas_na_linha(pr, a, b, u1)
                    g.cortados.append(_do_poligono(ident, pr.tipo, ((u0, f0), (u1, f1), (u1, t1), (u0, t0))))
                if poligono := cr.silhueta_da_rampa(pr, faixa, a, d):
                    dist = max(0.0, min((p[0] - a[0]) * n[0] + (p[1] - a[1]) * n[1] for p in contorno))
                    g.vistos.append(_do_poligono(ident, pr.tipo, poligono, dist))
                continue
            for u0, u1 in cr.intervalos_dentro(a, b, contorno, furos):
                g.cortados.append(Retangulo(ident, pr.tipo, u0, u1, pr.z0, pr.z1))
            trechos = cr._trechos_u(contorno, faixa, a, d, comprimento, furos)
            if trechos:
                # a face mais próxima do observador (para esconder o que ela tapa, como o corte do TQS)
                dist = max(0.0, min((p[0] - a[0]) * n[0] + (p[1] - a[1]) * n[1] for p in contorno))
                for u0, u1 in trechos:
                    g.vistos.append(Retangulo(ident, pr.tipo, u0, u1, pr.z0, pr.z1, dist))
    vistos = {}                               # os pedaços de mesma caixa (lances, nervuras) uma vez só, o mais perto
    for r in g.vistos:
        k = (r.elemento_id, round(r.u0, 3), round(r.u1, 3), round(r.z0, 3), round(r.z1, 3))
        if k not in vistos or r.d < vistos[k].d:
            vistos[k] = r
    g.vistos = _encurtar_estacas(_juntar_lances(list(vistos.values())))
    g.cortados = _encurtar_estacas(_recortar_lajes(_juntar_em_u(g.cortados)))
    vistos_niveis = set()
    for inst in sorted(edificio.instancias(), key=lambda i: i.cota):
        k = round(inst.cota, 3)
        if k not in vistos_niveis:
            vistos_niveis.add(k)
            g.niveis.append((inst.cota, inst.nome))
    if interromper:
        interromper_repeticoes(g, edificio)
    return g


def _encurtar_estacas(rets: list) -> list:
    """D-1479: a estaca (e o fuste do tubulão, SE.6b1) fica com `ESTACA_NO_CORTE` abaixo do topo dela (o resto não entra no corte)."""
    for r in rets:
        if r.tipo in ("Estaca", "Tubulão") and r.z1 - r.z0 > ESTACA_NO_CORTE:
            r.z0 = r.z1 - ESTACA_NO_CORTE
    return rets


# D-1600 (10/12/2026, OBRA-7 × entrega 801–803): o pavimento tipo que se repete muitas vezes sai interrompido no corte,
# «INTERRUPÇÃO PAV. TIPO 04 AO PAV. TIPO 13»: a primeira e a última ocorrência ficam, as do meio saem e no lugar delas
# fica um vão com o texto
REPETICOES_PARA_INTERROMPER = 4    # repetições do mesmo pavimento a partir das quais o corte se interrompe (hipótese)
FOLGA_INTERRUPCAO = 0.5            # m acima da laje da 1ª ocorrência (e da penúltima) onde o desenho é cortado
VAO_INTERRUPCAO_PES = 3.0          # o vão da interrupção, em pés-direitos do pavimento


def trecho_interrompido(edificio) -> tuple[float, float, float, str] | None:
    """(za, zb, vão, texto) do pavimento com mais repetições (pelo menos `REPETICOES_PARA_INTERROMPER`): tira de
    logo acima da 1ª ocorrência até logo acima da penúltima. None sem repetição bastante."""
    insts = sorted(edificio.instancias(), key=lambda i: i.cota)
    por_pav: dict = {}
    for i in insts:
        por_pav.setdefault(i.pavimento_id, []).append(i)
    ocorr = max(por_pav.values(), key=len, default=[])
    if len(ocorr) < REPETICOES_PARA_INTERROMPER:
        return None
    pe = ocorr[1].cota - ocorr[0].cota
    za, zb = ocorr[0].cota + FOLGA_INTERRUPCAO, ocorr[-2].cota + FOLGA_INTERRUPCAO
    texto = f"INTERRUPÇÃO PAV. {ocorr[1].nome} AO PAV. {ocorr[-2].nome}"
    return za, zb, VAO_INTERRUPCAO_PES * pe, texto


def interromper_repeticoes(g: GeometriaCorte, edificio) -> None:
    """Tira de `g` o trecho de `trecho_interrompido`: as caixas que o cruzam ficam em dois pedaços, as de dentro
    saem, as de cima descem; os níveis de dentro saem (os outros guardam a cota real, o desenho usa `g.y`)."""
    from dataclasses import replace
    t = trecho_interrompido(edificio)
    if t is None:
        return
    za, zb, vao, _texto = t
    desce = (zb - za) - vao

    def cortar(rets):
        saida = []
        for r in rets:
            if r.z1 <= za + 1e-9:
                saida.append(r)
                continue
            if r.poligono:
                longe = 1e6
                saida += [p for p in (_na_janela(r, -longe, longe, -longe, za), _na_janela(r, -longe, longe, zb, longe, -desce))
                          if p is not None]
                continue
            if r.z0 < za:
                saida.append(replace(r, z1=za, topos=tuple(x for x in r.topos if x <= za)))
            if r.z1 > zb:
                z0 = max(r.z0, zb)
                saida.append(replace(r, z0=z0 - desce, z1=r.z1 - desce,
                                     topos=tuple(x - desce for x in r.topos if x >= zb)))
        return saida
    g.cortados = cortar(g.cortados)
    g.vistos = cortar(g.vistos)
    g.niveis = [(c, n) for c, n in g.niveis if c <= za or c >= zb]
    g.interrupcao = t


def _juntar_lances(rets: list) -> list:
    """Os trechos de um mesmo elemento com a mesma faixa em u que se encostam em z (os lances de um pilar) viram um
    retângulo só: o corte do TQS não traça a junta entre lances."""
    grupos: dict = {}
    saida = [r for r in rets if r.poligono]
    for r in (r for r in rets if not r.poligono):
        grupos.setdefault((r.elemento_id, r.tipo, round(r.u0, 3), round(r.u1, 3)), []).append(r)
    for lista in grupos.values():
        lista.sort(key=lambda r: r.z0)
        atual = lista[0]
        for r in lista[1:]:
            if r.z0 <= atual.z1 + 1e-3:
                atual = Retangulo(atual.elemento_id, atual.tipo, atual.u0, atual.u1, atual.z0, max(atual.z1, r.z1),
                                  min(atual.d, r.d), (*(atual.topos or (atual.z1,)), r.z1))
            else:
                saida.append(atual)
                atual = r
        saida.append(atual)
    return saida


def _recortar_lajes(rets: list) -> list:
    """A laje (e o enchimento) cortada para na face da viga ou do pilar cortado, como no TQS (folha 031): o trecho da
    laje que cai dentro da seção da viga sai, e a viga fica inteira, sem as linhas da laje atravessando."""
    duros = [r for r in rets if r.tipo not in ("Laje", "Enchimento")]
    saida = [r for r in rets if r.tipo not in ("Laje", "Enchimento")]
    for r in rets:
        if r.tipo not in ("Laje", "Enchimento"):
            continue
        if r.poligono:                   # só a viga ou o pilar que toca a rampa ali, não a caixa dela
            buracos = [(v.u0, v.u1) for v in duros if _na_janela(r, v.u0, v.u1, v.z0, v.z1) is not None]
            saida += [p for u0, u1 in _menos(r.u0, r.u1, buracos) if (p := _na_janela(r, u0, u1, r.z0 - 1, r.z1 + 1))]
            continue
        buracos = [(v.u0, v.u1) for v in duros if v.z0 < r.z1 - 1e-6 and r.z0 + 1e-6 < v.z1
                   and v.u0 < r.u1 and r.u0 < v.u1]
        for u0, u1 in _menos(r.u0, r.u1, buracos):
            saida.append(Retangulo(r.elemento_id, r.tipo, u0, u1, r.z0, r.z1, r.d, r.topos))
    return saida


def _juntar_em_u(rets: list) -> list:
    """Os pedaços cortados de um mesmo elemento com a mesma altura que se encostam em u (as nervuras e as faixas de
    uma laje) viram uma seção só: a entrega não traça a divisão das nervuras na laje cortada."""
    grupos: dict = {}
    saida = [r for r in rets if r.poligono]
    for r in (r for r in rets if not r.poligono):
        grupos.setdefault((r.elemento_id, r.tipo, round(r.z0, 3), round(r.z1, 3)), []).append(r)
    for lista in grupos.values():
        lista.sort(key=lambda r: r.u0)
        atual = lista[0]
        for r in lista[1:]:
            if r.u0 <= atual.u1 + 1e-3:
                atual = Retangulo(atual.elemento_id, atual.tipo, atual.u0, max(atual.u1, r.u1), atual.z0, atual.z1)
            else:
                saida.append(atual)
                atual = r
        saida.append(atual)
    return saida


NOME_PILAR_ABAIXO = 0.65   # m: o nome do pilar abaixo do topo do lance (laje e viga em cima), como na 031


def com_hachura(r, cortados) -> bool:
    """A seção cortada leva o cinza? Vigas, pilares, fundações: sim. Enchimento (EPS, cubeta): não. Laje: só a
    nervura, o pedaço que fica abaixo do topo da própria laje (a capa e a laje maciça ficam brancas)."""
    # Eng. Rodrigo, 10/12/2026 (033/034 × 031/032 da entrega: «seções do corte que estão ficando sem hachura»): todo
    # concreto cortado leva o cinza, a capa e a laje maciça também (L104, L306, L314 da entrega); só o EPS fica branco
    return r.tipo != "Enchimento"


EPS_D = 1e-3      # m: o que está a menos de 1 mm de profundidade de outro não o tapa


def _caixa_em_cantos(t) -> tuple:
    return (t[0], t[1]), (t[2], t[1]), (t[2], t[3]), (t[0], t[3])


def _trecho_dentro(p, q, poligono, tol: float = 1e-6) -> tuple[float, float] | None:
    """O trecho (m, a partir de p) do segmento pq no interior do polígono convexo; None fora dele ou sobre a borda."""
    comp = math.dist(p, q)
    if comp <= tol:
        return None
    area = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(poligono, (*poligono[1:], poligono[0])))
    s0, s1 = 0.0, comp
    for a, b in zip(poligono, (*poligono[1:], poligono[0])):
        lado = math.copysign(math.dist(a, b), area)
        if abs(lado) <= tol:
            continue
        # distância de p e de q à reta do lado, positiva para dentro
        dp, dq = (((b[0] - a[0]) * (x[1] - a[1]) - (b[1] - a[1]) * (x[0] - a[0])) / lado for x in (p, q))
        if dp <= tol and dq <= tol:
            return None
        if (dp < 0.0) != (dq < 0.0):
            corte = comp * dp / (dp - dq)
            s0, s1 = (max(s0, corte), s1) if dp < 0.0 else (s0, min(s1, corte))
    return (s0, s1) if s1 - s0 > tol else None


def linhas_visiveis(g: GeometriaCorte) -> list[tuple[float, float, float, float]]:
    """Os segmentos (u0, z0, u1, z1, em m) das arestas dos retângulos vistos que o observador enxerga: cada aresta
    menos o que fica DENTRO (interior aberto) de um retângulo cortado ou de um visto mais próximo do plano. Aresta que
    coincide com o contorno de quem tapa continua visível (o contorno é de quem está na frente também)."""
    moles = ("Laje", "Enchimento")
    tapam = [(r.u0, r.z0, r.u1, r.z1, -1.0, r.tipo, r.poligono) for r in g.cortados] + [
        (r.u0, r.z0, r.u1, r.z1, r.d, r.tipo, r.poligono) for r in g.vistos]
    saida = []
    tol = 1e-6
    for r in g.vistos:
        # na mesma profundidade, a viga e o pilar vistos tapam a laje vista (a laje não entra na viga, 07/12 18h52)
        frente = [t for t in tapam if t[4] < r.d - EPS_D or (t[4] < 0 and r.d >= 0)
                  or (r.tipo in moles and t[5] not in moles and t[4] <= r.d + 0.05)]
        frente = [t for t in frente if t[0] < r.u1 + tol and r.u0 - tol < t[2] and t[1] < r.z1 + tol
                  and r.z0 - tol < t[3]]
        if r.poligono:
            for p, q in zip(r.poligono, (*r.poligono[1:], r.poligono[0])):
                comp = math.dist(p, q)
                buracos = [x for t in frente if (x := _trecho_dentro(p, q, t[6] or _caixa_em_cantos(t))) is not None]
                for b0, b1 in _menos(0.0, comp, buracos):
                    saida.append(tuple(p[i] + (q[i] - p[i]) * b / comp for b in (b0, b1) for i in (0, 1)))
            continue
        for horizontal, fixo, a0, a1 in ((True, r.z0, r.u0, r.u1), (True, r.z1, r.u0, r.u1),
                                         (False, r.u0, r.z0, r.z1), (False, r.u1, r.z0, r.z1)):
            buracos = []
            for t in frente:
                if t[6]:
                    p, q = ((a0, fixo), (a1, fixo)) if horizontal else ((fixo, a0), (fixo, a1))
                    if (x := _trecho_dentro(p, q, t[6])) is not None:
                        buracos.append((a0 + x[0], a0 + x[1]))
                elif horizontal and t[1] + tol < fixo < t[3] - tol:
                    buracos.append((t[0], t[2]))
                elif not horizontal and t[0] + tol < fixo < t[2] - tol:
                    buracos.append((t[1], t[3]))
            for b0, b1 in _menos(a0, a1, buracos):
                saida.append((b0, fixo, b1, fixo) if horizontal else (fixo, b0, fixo, b1))
    # a mesma aresta de dois retângulos (lances, lajes vizinhas) uma vez só
    return list(dict.fromkeys(tuple(round(v, 4) for v in s) for s in saida))


def _tapa_cortado(g: GeometriaCorte, r, caixa) -> bool:
    """O texto na `caixa` (m) cai sobre outra seção cortada (o nome da viga fora dela não pisa em pilar ou laje)?"""
    u0, z0, u1, z1 = caixa
    return any(x is not r and x.u0 < u1 and u0 < x.u1 and x.z0 < z1 and z0 < x.z1 for x in g.cortados)


def _tapado(g: GeometriaCorte, r, u: float, z: float) -> bool:
    """O ponto (u, z) do visto `r` fica dentro de um cortado ou de um visto mais perto do plano."""
    return any(t.u0 < u < t.u1 and t.z0 < z < t.z1 for t in g.cortados) or any(
        t.d < r.d - EPS_D and t.u0 < u < t.u1 and t.z0 < z < t.z1 for t in g.vistos)


def _menos(a0: float, a1: float, buracos) -> list[tuple[float, float]]:
    """[a0, a1] menos a união dos intervalos abertos `buracos` (trechos de menos de 1 mm somem)."""
    partes = [(a0, a1)]
    for b0, b1 in sorted(buracos):
        novas = []
        for p0, p1 in partes:
            if b1 <= p0 or b0 >= p1:
                novas.append((p0, p1))
                continue
            if b0 > p0:
                novas.append((p0, b0))
            if b1 < p1:
                novas.append((b1, p1))
        partes = novas
    return [(p0, p1) for p0, p1 in partes if p1 - p0 > 1e-3]


def _nomes(edificio) -> dict[str, str]:
    from estructo.modelo.elementos import nome_exibido
    # o título do TQS quando há (VP101 da V901, PB4 do P904; cartão do Eng. Rodrigo, 09/12/2026)
    from estructo.modelo.conjuntos_metalicos import pilares_da_fundacao
    nomes = {p.id: nome_exibido(p) for p in pilares_da_fundacao(edificio)}
    for pav in edificio.pavimentos:
        for chave in ("vigas", "lajes", "escadas", "blocos", "sapatas", "tubuloes", "muros", "vigas_alavanca", "cortinas",
                      "paredes"):
            for x in getattr(pav, chave, ()) or ():
                nomes[x.id] = (nome_exibido(x) if getattr(x, "nome", "") else "") or ""
    return nomes


# --- desenho -----------------------------------------------------------------------------------------------------------
def _cota(v: float) -> str:
    return f"{v:.2f}".replace(".", ",")


def dxf_do_corte(edificio, corte, escala: int = 50, g: GeometriaCorte | None = None, criterios=None):
    """O DXF do corte em mm do modelo (x = u, y = cota): seções cortadas com contorno grosso e hachura cinza, a vista
    em traço fino, os nomes, os níveis à direita e o título com a escala embaixo."""
    import ezdxf
    from ezdxf.enums import TextEntityAlignment
    from shapely.geometry import Polygon
    g = g if g is not None else geometria(edificio, corte)
    dxf = ezdxf.new("R2018")
    dxf.header["$INSUNITS"] = 4
    if ESTILO not in dxf.styles:
        dxf.styles.add(ESTILO, font="romans.shx")
    for nome, (cor, peso) in CAMADAS.items():
        dxf.layers.add(nome, color=cor, lineweight=peso)
    cam = camadas_do_corte(criterios)
    for nome, cor, peso in cam.values():
        if nome not in dxf.layers:
            dxf.layers.add(nome, color=cor, lineweight=peso)
    secao, vista = cam["secao"][0], cam["vista"][0]
    msp = dxf.modelspace()
    k = 1000.0                                            # m → mm do modelo
    mm = float(escala)                                    # mm do modelo por mm de papel

    def caixa(r, camada):
        msp.add_lwpolyline([(u * k, z * k) for u, z in r.cantos],
                           close=True, dxfattribs={"layer": camada})

    def texto(t, x, y, h_mm, camada, alinhar=TextEntityAlignment.MIDDLE_CENTER, rot=0.0):
        e = msp.add_text(t, height=h_mm * mm, dxfattribs={"layer": camada, "style": ESTILO, "rotation": rot})
        e.set_placement((x, y), align=alinhar)
        return e

    # pedido do Eng. Rodrigo (07/12/2026 17h10 Cuiabá): o corte é OPACO como o do TQS; da vista só sai o que o
    # observador enxerga, o que está atrás de um elemento cortado ou de um visto mais perto some
    for x0, y0, x1, y1 in linhas_visiveis(g):
        msp.add_line((x0 * k, y0 * k), (x1 * k, y1 * k), dxfattribs={"layer": vista})
    # como o corte do TQS (folha 031, pedido de 07/12/2026 18h44 Cuiabá): cinza só nas vigas, pilares, fundações e
    # nervuras cortadas; a laje (capa e maciça) e o enchimento ficam brancos, só com o contorno. A hachura vai antes
    # do contorno, senão cobre metade da espessura dele
    for r in g.cortados:
        if com_hachura(r, g.cortados):
            h = msp.add_hatch(color=256, dxfattribs={"layer": "CORTE-HACHURA"})
            h.paths.add_polyline_path([(u * k, z * k) for u, z in r.cantos], is_closed=True)
    for r in g.cortados:
        caixa(r, secao)
    # nomes: os cortados (vigas, lajes, fundações) no meio da seção; os pilares vistos, no meio de cada trecho; sem
    # sobrepor um nome a outro (regra dos textos afastados, 22/11/2026)
    nomes = _nomes(edificio)
    ocupados: list[tuple[float, float, float, float]] = []
    h_nome = ALTURA_NOME_MM * mm

    def livre(x0, y0, x1, y1):
        return not any(x0 < o[2] and o[0] < x1 and y0 < o[3] and o[1] < y1 for o in ocupados)

    feitos = set()
    # o pedaço mais largo de cada elemento cortado recebe o nome (a laje nervurada é cortada em muitas nervuras)
    cortados = sorted((r for r in g.cortados if r.tipo != "Pilar"), key=lambda r: -(r.u1 - r.u0))
    # os pilares vistos do mais perto ao mais longe; o que está atrás de outro (no meio dele) não leva nome
    pilares = sorted((r for r in g.vistos if r.tipo == "Pilar"), key=lambda r: r.d)
    candidatos = [(r, None) for r in cortados]
    # como a folha 031 do TQS: o nome do pilar em cada lance, logo abaixo da laje de cima, junto da face esquerda
    for r in pilares:
        topos = sorted({round(t, 3) for t in (r.topos or (r.z1,))})
        candidatos += [(r, c) for c in topos]
    for r, topo in candidatos:
        pilar = topo is not None
        nome = nomes.get(r.elemento_id, "")
        if not nome:
            continue
        # Eng. Rodrigo (10/12/2026, cortes 033/034): o pilar visto leva o título uma vez só, no primeiro lance livre
        chave = ("pilar", nome) if pilar else (nome, round(r.z1, 1))
        if chave in feitos:
            continue
        w = len(nome) * 0.8 * h_nome
        if pilar:
            cy = (topo - NOME_PILAR_ABAIXO) * k
            if cy < r.z0 * k + h_nome or _tapado(g, r, (r.u0 + r.u1) / 2, cy / k):
                continue
            cx = r.u0 * k + w / 2 + 0.2 * h_nome
        else:
            cx, cy = (r.u0 + r.u1) / 2 * k, (r.z0 + r.z1) / 2 * k
            if (r.z1 - r.z0) * k < 1.4 * h_nome:         # laje fina: o nome logo acima
                cy = r.z1 * k + 0.9 * h_nome
            if r.poligono:                               # rampa: acima da face de cima, no meio do vão
                inclinacao = (r.z1 - r.z0) / (r.u1 - r.u0)
                espessura = Polygon(r.poligono).area / (r.u1 - r.u0)
                cy += espessura / 2 * k + 0.9 * h_nome + inclinacao * w / 2
        lugares = [(cx, cy)]
        if r.tipo == "Viga":
            # Eng. Rodrigo (10/12/2026, cortes 033/034): o nome da viga de preferência no canto inferior direito da
            # seção cortada, logo à direita da face e junto do fundo, como a 031 da entrega; senão o lugar de antes
            lugares.insert(0, (r.u1 * k + 0.3 * h_nome + w / 2, r.z0 * k + 0.8 * h_nome))
        for cx, cy in lugares:
            x0, y0, x1, y1 = cx - w / 2, cy - h_nome / 2, cx + w / 2, cy + h_nome / 2
            if livre(x0, y0, x1, y1) and (pilar or r.tipo != "Viga" or (cx, cy) == lugares[-1]
                                          or not _tapa_cortado(g, r, (x0 / k, y0 / k, x1 / k, y1 / k))):
                break
        else:
            continue
        ocupados.append((x0 - 0.3 * h_nome, y0 - 0.3 * h_nome, x1 + 0.3 * h_nome, y1 + 0.3 * h_nome))
        feitos.add(chave)
        texto(nome, cx, cy, ALTURA_NOME_MM, "CORTE-NOME")
    todos = g.cortados + g.vistos
    if not todos:
        return dxf
    u_min = min(r.u0 for r in todos) * k
    u_max = max(r.u1 for r in todos) * k
    z_min = min(r.z0 for r in todos) * k
    # níveis à direita: linha e cota de cada piso (como os níveis vermelhos da folha 031 da entrega real)
    xa = u_max + NIVEL_AFASTAMENTO * k
    xb = xa + NIVEL_COMPRIMENTO * k
    # OBRA-3 R02 (10/12/2026, lado a lado com a 031/032 da entrega): a linha vermelha do nível sai de junto do desenho
    # até a linha vertical, segue tracejada em preto até a marca, a marca é um triângulo vermelho cheio e a cota fica
    # sublinhada em cima dele
    xv = xa + 0.25 * NIVEL_COMPRIMENTO * k
    for cota, _nome in g.niveis:
        y = g.y(cota) * k
        msp.add_line((u_max + NIVEL_INICIO_MM * mm, y), (xv, y), dxfattribs={"layer": "CORTE-NIVEL"})
        x = xv
        while x < xb - 1e-6:                     # tracejado em segmentos (o mesmo no CAD e no PDF)
            msp.add_line((x + NIVEL_TRACO_MM * mm / 2, y), (min(x + 1.5 * NIVEL_TRACO_MM * mm, xb), y),
                         dxfattribs={"layer": "CORTE-NIVEL-TRACO"})
            x += 2 * NIVEL_TRACO_MM * mm
        tri = NIVEL_TRIANGULO_MM * mm
        marca = [(xb - 2 * tri, y), (xb - 2.5 * tri, y + tri), (xb - 1.5 * tri, y + tri)]
        msp.add_lwpolyline(marca, close=True, dxfattribs={"layer": "CORTE-NIVEL"})
        h = msp.add_hatch(color=256, dxfattribs={"layer": "CORTE-NIVEL"})
        h.paths.add_polyline_path(marca, is_closed=True)
        # o sublinhado e a cota alinhados à direita, na ponta direita do triângulo (Eng. Rodrigo, 10/12/2026)
        rotulo = _cota(cota)
        xr = xb - 1.5 * tri
        texto(rotulo, xr, y + tri + 0.8 * mm, ALTURA_NIVEL_MM, "CORTE-NIVEL", TextEntityAlignment.BOTTOM_RIGHT)
        largura = len(rotulo) * 0.75 * ALTURA_NIVEL_MM * mm + 0.5 * mm
        msp.add_line((xr - largura, y + tri + 0.4 * mm), (xr, y + tri + 0.4 * mm), dxfattribs={"layer": "CORTE-NIVEL"})
    # a altura de piso a piso numa linha vertical junto dos níveis, com o valor girado (como na folha 031 real)
    cotas = sorted({round(c, 3) for c, _n in g.niveis})
    if len(cotas) > 1:
        t = 0.6 * mm                              # o traço a 45° em cada nível, como a cota da entrega
        for z in cotas:
            msp.add_line((xv - t, g.y(z) * k - t), (xv + t, g.y(z) * k + t), dxfattribs={"layer": "CORTE-NIVEL"})
        for z0, z1 in zip(cotas, cotas[1:]):
            if g.interrupcao is not None and z0 <= g.interrupcao[0] and z1 >= g.interrupcao[1]:
                continue                          # D-1600: a linha e a medida não atravessam a interrupção
            msp.add_line((xv, g.y(z0) * k), (xv, g.y(z1) * k), dxfattribs={"layer": "CORTE-NIVEL"})
            texto(_cota(z1 - z0), xv - 0.8 * mm, (g.y(z0) + g.y(z1)) / 2 * k, ALTURA_NIVEL_MM, "CORTE-NIVEL",
                  TextEntityAlignment.BOTTOM_CENTER, 90.0)
    if g.interrupcao is not None:
        # D-1600: as duas linhas tracejadas da interrupção de ponta a ponta do desenho e o texto no meio do vão
        za, _zb, vao, rotulo = g.interrupcao
        for y in (za * k, (za + vao) * k):
            x = u_min
            while x < u_max - 1e-6:
                msp.add_line((x, y), (min(x + 2 * NIVEL_TRACO_MM * mm, u_max), y),
                             dxfattribs={"layer": "CORTE-INTERRUPCAO"})
                x += 3 * NIVEL_TRACO_MM * mm
        texto(rotulo, (u_min + u_max) / 2, (za + vao / 2) * k, ALTURA_NIVEL_MM, "CORTE-INTERRUPCAO")
    titulo = f"CORTE {corte.titulo}-{corte.titulo}"
    yt = z_min - 8.0 * mm
    texto(titulo, u_min, yt, ALTURA_TITULO_MM, "CORTE-TITULO", TextEntityAlignment.BOTTOM_LEFT)
    texto(f"ESCALA 1:{escala}", u_min, yt - 2.0 * mm, ALTURA_ESCALA_MM, "CORTE-TITULO", TextEntityAlignment.TOP_LEFT)
    return dxf


ESCALAS_CORTE = (50, 75)           # Eng. Rodrigo (10/12/2026): cortes em 1:50 ou 1:75, no máximo


def escala_que_cabe(g: GeometriaCorte, largura_mm: float, altura_mm: float, escalas=ESCALAS) -> int:
    """A primeira de `escalas` em que o corte (com os níveis e o título) cabe em largura × altura de papel; nenhuma,
    a última."""
    todos = g.cortados + g.vistos
    if not todos:
        return escalas[0]
    w = (max(r.u1 for r in todos) - min(r.u0 for r in todos) + NIVEL_AFASTAMENTO + NIVEL_COMPRIMENTO) * 1000.0
    h = (max(r.z1 for r in todos) - min(r.z0 for r in todos)) * 1000.0
    for e in escalas:
        if w / e <= largura_mm and h / e + 16.0 <= altura_mm:
            return e
    return escalas[-1]


def documento(edificio, corte, escala: int | None = None, criterios=None):
    """O documento do corte (desenho pronto, `planta_folha.documento`) com o id e a letra do corte em `aplicacao`. Sem
    `escala`, a que cabe em meia folha A1 útil (dois cortes por folha, como a 031 da entrega real)."""
    from estructo.desenho import planta_folha as plf
    g = geometria(edificio, corte)
    if escala is None:
        # Eng. Rodrigo (10/12/2026, OBRA-7): o corte no máximo em 1:75 (D-1600); a área é a da D-1479 (786 mm)
        escala = escala_que_cabe(g, LARGURA_CORTE_MM, ALTURA_CORTE_MM, ESCALAS_CORTE)
    dxf = dxf_do_corte(edificio, corte, escala, g, criterios)
    doc = plf.documento(TIPO, f"Corte {corte.titulo}-{corte.titulo}", dxf, escala)
    doc.aplicacao["corte_id"] = corte.id
    doc.aplicacao["corte"] = corte.titulo
    return doc


def refeito(edificio, doc, escala: int, criterios=None):
    """SF.3 (23/12/2026): o desenho do corte do documento `doc` refeito do modelo de agora, na escala da vista; None se
    o corte não está mais no edifício (o desenho guardado fica). ValueError se ele não pega mais nenhum elemento."""
    corte_id = (doc.aplicacao or {}).get("corte_id")
    corte = next((c for c in edificio.cortes if c.id == corte_id), None)
    if corte is None:
        return None
    g = geometria(edificio, corte)
    if not g.cortados and not g.vistos:
        raise ValueError(f"o corte {corte.titulo} não pega nenhum elemento")
    return dxf_do_corte(edificio, corte, int(escala), g, criterios)


def e_corte_do_edificio(doc) -> bool:
    from estructo.desenho import planta_folha as plf
    return plf.e_desenho_da_tela(doc) and doc.tipo == TIPO


def folha_do_corte(edificio, corte_id: str):
    """A folha onde está o desenho do corte `corte_id` (para a marca do corte nas plantas levar o número da folha,
    EO.3); None se o corte não está em folha."""
    docs = {d.id for d in edificio.documentos
            if e_corte_do_edificio(d) and (d.aplicacao or {}).get("corte_id") == corte_id}
    ids = {v.folha_id for v in edificio.vistas_folha if v.documento_id in docs}
    return next((f for f in edificio.folhas if f.id in ids), None)
