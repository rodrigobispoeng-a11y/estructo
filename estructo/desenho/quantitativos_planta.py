"""Quantitativos de fôrmas e concreto na planta de fôrmas (pedido do Eng. Rodrigo, 28/11/2026: «nas plantas de
emissão, vincule os quantitativos de formas e concreto com os valores extraídos do edifício»; «os quantitativos ficam
nas plantas de fôrmas, separados por viga, pilar, laje etc.»).

Os valores saem do modelo a cada geração da planta (emitir refaz a planta pelo modelo), dos mesmos sólidos da vista 3D
com os encontros recortados (`geometria.encontros.recortar_encontros`, pilar > viga > laje): o concreto do nó conta
uma vez só, no elemento de maior prioridade. Uma ocorrência do pavimento (a planta é uma só para as repetições); o
total das repetições vai na última linha.

Regras de fôrma (hipóteses do escritório até a conferência com o TQS, D-747, conservadoras onde há dúvida):
- pilar: perímetro × altura do lance (sem descontar as faces encostadas nas vigas, a favor da segurança da compra),
  contado só do nível do pavimento de baixo até o do pavimento, como o TQS (01-TERREO.LST da OBRA-3 R02, 09/12/2026:
  P1 19/30 com 0,98 m² e 0,06 m³ no Térreo, pé-direito de 1,00 m; os pilares nascem 0,40 m abaixo, no topo das
  sapatas, e esse trecho não entra na tabela do pavimento; hipótese D-1334);
- viga: fundo (área em planta, já sem os pilares) + duas laterais de comprimento L = área/b (entre as faces dos
  apoios); cada face desconta a espessura da laje que encosta nela, e a face externa da viga de borda fica com a
  altura cheia (como o TQS, conferido no EST-TESTE-VALIDACAO em 29/11/2026);
- laje: fundo (área em planta, sem as vigas e os pilares); as bordas livres ficam de fora. A treliçada não leva
  fôrma: as vigotas e o enchimento (EPS ou cerâmica) fecham o fundo, como o TQS («H» com fôrma 0,00 no
  02-SUPERIOR.LST da OBRA-14 e da OBRA-3 R02, 19/12/2026, D-2370; pedido do Eng. Rodrigo). Na nervurada com cubetas
  (PavPlus e afins), a região das cubetas não tem fôrma (a cubeta é a fôrma; o TQS também não conta, informação do
  Eng. Rodrigo em 28/11/2026): sai a célula de intereixo_x × intereixo_y em volta de cada vazio, e só a parte maciça
  (faixas, capitéis, bordas) entra;
- escada: fundo (área em planta);
- sapata: laterais do rodapé (perímetro × altura da borda h0), como a «Área de Formas» do TQS Fundações (DIMSAP.LST
  da OBRA-3 R02, 08/12/2026: S1 80 × 80 × 40, h0 30 → 3,2 × 0,30 = 0,96 m²); a parte inclinada não leva fôrma;
  com vigas de rigidez, também as laterais delas acima da base (SE.3f2b);
- bloco e viga alavanca: laterais (perímetro × altura);
- cálice do pré-moldado: as duas faces do colarinho e as paredes do furo, além da fôrma da fundação (PRE.14b, D-3620);
- muro e cortina: só o concreto (fôrma pela memória do muro).
Volume do prisma: V = A·h (área pela fórmula do agrimensor, O'Rourke, Computational Geometry in C, 2ª ed., 1.3).
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from estructo.desenho import planta_dxf as pd
from estructo.geometria import poligonos as pg
from estructo.modelo.elementos import LAJES_DE_PAINEIS

GRUPOS = ("Pilares", "Vigas", "Lajes", "Escadas", "Fundações", "Muros e cortinas")
GRUPO_DO_TIPO = {"Pilar": "Pilares", "Consolo": "Pilares", "Viga": "Vigas", "Laje": "Lajes", "Escada": "Escadas", "Sapata": "Fundações",
                 "Bloco": "Fundações", "Tubulão": "Fundações", "VigaAlavanca": "Fundações", "Muro": "Muros e cortinas",
                 "Cortina": "Muros e cortinas"}


@dataclass
class Quantitativo:
    pavimento: str
    repeticoes: int
    linhas: list = field(default_factory=list)       # (grupo, fôrma m², concreto m³), na ordem de GRUPOS
    area: float = 0.0          # m², área do pavimento: a projeção em planta das peças (a base das taxas do TQS)
    nomes: dict = field(default_factory=dict)        # grupo → o nome da coluna na tabela, quando não é o do grupo

    @property
    def forma(self) -> float:
        return sum(f for _g, f, _c in self.linhas)

    @property
    def concreto(self) -> float:
        return sum(c for _g, _f, c in self.linhas)


def _perimetro(p) -> float:
    """Contorno e furos fechados (a fôrma do furo também conta)."""
    return sum(pg.comprimento(list(a) + [a[0]]) for a in (p.contorno, *p.furos))


def _toca_em_planta(a, b, folga: float = 0.0) -> bool:
    return a[0] <= b[3] + folga and a[3] >= b[0] - folga and a[1] <= b[4] + folga and a[4] >= b[1] - folga


def _sapata(edificio, elemento_id: str):
    for pav in edificio.pavimentos:
        for s in getattr(pav, "sapatas", []):
            if s.id == elemento_id:
                return s
    return None


def _largura_da_viga(edificio, elemento_id: str) -> float | None:
    for pav in edificio.pavimentos:
        for v in pav.vigas:
            if v.id == elemento_id:
                return float(v.b)
    return None


def regiao_das_cubetas(laje):
    """A região nervurada da laje em planta (shapely): a união das células intereixo_x × intereixo_y centradas em cada
    vazio, giradas pelo ângulo das nervuras; None sem vazios."""
    import math

    from shapely.geometry import Polygon
    from shapely.ops import unary_union
    nerv = getattr(laje, "nervura", None)
    if nerv is None or not getattr(nerv, "vazios", None):
        return None
    ax, ay = nerv.forma.intereixo_x / 2, nerv.forma.intereixo_y / 2
    c, s = math.cos(math.radians(nerv.angulo or 0.0)), math.sin(math.radians(nerv.angulo or 0.0))
    celulas = []
    for v in nerv.vazios:
        x, y = v.centro
        celulas.append(Polygon([(x + u * c - w * s, y + u * s + w * c)
                                for u, w in ((-ax, -ay), (ax, -ay), (ax, ay), (-ax, ay))]))
    return unary_union(celulas)


def _fundo_sem_cubetas(p, laje) -> float:
    """Área do fundo da peça de laje (já recortada pelas vigas e pilares) fora da região das cubetas."""
    regiao = regiao_das_cubetas(laje) if laje is not None else None
    if regiao is None:
        return p.area_base
    from shapely.geometry import Polygon
    peca = Polygon(p.contorno, [list(f) for f in p.furos])
    return peca.difference(regiao).area


def _solidos(edificio) -> list:
    """Os sólidos do edifício antes dos encontros, sem os vazios das lajes: eles não recortam ninguém nem contam aqui, e
    são quase todos (OBRA-7: 23 mil de 25 mil)."""
    from estructo.desenho.folha import da_estrutura
    from estructo.geometria.solidos import PilarDeAco, solidos_do_edificio
    solidos = da_estrutura("solidos", edificio, lambda: solidos_do_edificio(edificio))
    # MET.20b: a barra de aço não tem fôrma nem concreto
    aco = {v.id for pav in edificio.pavimentos for v in pav.vigas if v.perfil} | {b.id for b in edificio.barras_metalicas}
    return [p for lista in solidos.values() for p in lista
            if p.tipo not in ("Cubeta", "Enchimento") and p.elemento_id not in aco and not isinstance(p, PilarDeAco)]


def _recortados(edificio, pavimento_id: str, solidos=None) -> list:
    """As peças da 1ª ocorrência do pavimento, com os encontros recortados."""
    from estructo.desenho.folha import da_estrutura
    return da_estrutura("recortados", edificio,
                        lambda: _recortar(pavimento_id, solidos if solidos is not None else _solidos(edificio)),
                        pavimento_id)


def _recortar(pavimento_id: str, solidos) -> list:
    """GD.31 (24/12/2026): só os elementos do pavimento são recortados (`recortar_encontros` com `somente`, a conta da
    edição no 3D, igual à do edifício inteiro). Cada processo das folhas de fôrmas recortava o edifício todo."""
    from estructo.geometria.encontros import recortar_encontros

    def dele(p) -> bool:
        return p.pavimento_id == pavimento_id and p.ocorrencia == 1
    somente = {p.elemento_id for p in solidos if dele(p)}
    if not somente:
        return []
    return [p for lista in recortar_encontros(solidos, somente).values() for p in lista
            if p.tipo in GRUPO_DO_TIPO and dele(p)]


def quantitativos_do_edificio(edificio) -> dict:
    """{id do pavimento: Quantitativo}, com os sólidos montados uma vez só para o edifício."""
    solidos = _solidos(edificio)
    return {pav.id: quantitativos_do_pavimento(edificio, pav.id, solidos) for pav in edificio.pavimentos}


def _area_em_planta(pecas) -> float:
    """Área da projeção em planta (união das bases): a «área do pavimento» das taxas (m³/m², kg/m²)."""
    from shapely.geometry import Polygon
    from shapely.ops import unary_union
    poligonos = []
    for p in pecas:
        try:
            pol = Polygon(p.contorno, [list(f) for f in p.furos])
            poligonos.append(pol if pol.is_valid else pol.buffer(0))
        except (ValueError, TypeError):
            continue
    return unary_union(poligonos).area if poligonos else 0.0


def _laterais_da_viga(viga, comprimento: float, lajes, espessuras: dict | None = None) -> float:
    """Fôrma das duas laterais da viga, como o TQS (conferido no EST-TESTE-VALIDACAO em 29/11/2026, D-747): cada
    face mede L × h, e o trecho da face em que uma laje encosta desconta a espessura dela (a laje dá a fôrma do topo).
    Na viga de borda a face externa fica com h cheio. Lateral = 2·L·h − Σ (comprimento encostado × e da laje), com o
    comprimento encostado limitado a 2·L (as pontas, nos apoios, não contam). `espessuras` (id da laje → m) dá a
    espessura TOTAL da laje: na treliçada e na nervurada o sólido que encosta é só a capa, mas a face da viga também
    fica coberta na altura da vigota/enchimento (D-2370; TQS, 02-SUPERIOR.LST da OBRA-14, 19/12/2026: V102 lateral =
    L·(2h − 2e) com e = 16 cm da treliçada, não a capa de 4 cm)."""
    from shapely.geometry import LineString, MultiLineString, Polygon
    total = 2.0 * comprimento * viga.altura
    if not lajes or comprimento <= 0:
        return total
    # só as faces laterais: as arestas do contorno mais compridas que a largura (as pontas ficam nos apoios)
    pts = list(viga.contorno)
    b = viga.area_base / comprimento
    arestas = [(a, c) for a, c in zip(pts, pts[1:] + pts[:1])
               if ((c[0] - a[0]) ** 2 + (c[1] - a[1]) ** 2) ** 0.5 > 1.5 * b]
    if not arestas:
        return total
    borda = MultiLineString([LineString([a, c]) for a, c in arestas])
    encostado = []
    for q in lajes:
        try:
            pol = Polygon(q.contorno, [list(f) for f in q.furos]).buffer(0.02)
        except (ValueError, TypeError):
            continue
        e = (espessuras or {}).get(q.elemento_id) or q.altura
        e = min(e, q.z1 - viga.z0)         # laje mais baixa que o fundo da viga: só o trecho que encosta na face
        encostado.append((borda.intersection(pol).length, e))
    soma = sum(c for c, _e in encostado)
    fator = min(1.0, 2.0 * comprimento / soma) if soma > 0 else 0.0
    return max(total - sum(c * fator * min(e, viga.altura) for c, e in encostado), 0.0)


def _forma_da_peca(edificio, p, lajes, lajes_do_modelo) -> float:
    """Fôrma (m²) de uma peça recortada, pelas regras do cabeçalho do módulo."""
    from estructo.geometria.solidos import Prisma
    from estructo.geometria.solidos_calice import FundacaoComCalice
    if isinstance(p, FundacaoComCalice):                  # PRE.14b: a da fundação maciça mais a do cálice
        macica = Prisma(p.id, p.elemento_id, p.tipo, p.pavimento_id, p.ocorrencia, p.contorno, (), p.z0, p.topo)
        return p.forma + _forma_da_peca(edificio, macica, lajes, lajes_do_modelo)
    if p.tipo == "Sapata":
        s_ = _sapata(edificio, p.elemento_id)
        if s_ is not None and s_.contorno:
            h0 = float(getattr(s_, "altura_borda", 0.0) or 0.0) or float(s_.altura)
            from estructo.modelo.sapatas import forma_das_vigas_de_rigidez
            return pg.comprimento(list(s_.contorno) + [s_.contorno[0]]) * min(h0, float(s_.altura)) + forma_das_vigas_de_rigidez(s_)
        return _perimetro(p) * p.altura
    if p.tipo == "Consolo":                               # P.12e1c: as duas laterais, a ponta e o fundo
        f = next(f for pav in edificio.pavimentos for c in pav.consolos if c.id == p.elemento_id
                 for f in edificio.familias_consolo if f.id == c.familia_id)
        return 2.0 * f.volume / f.b + f.b * (f.h_ponta + math.hypot(f.comprimento, f.h_misula))
    if p.tipo in ("Pilar", "Bloco", "VigaAlavanca"):
        return _perimetro(p) * p.altura
    if p.tipo == "Viga":
        b = _largura_da_viga(edificio, p.elemento_id) or 0.0
        comprimento = p.area_base / b if b > 0 else 0.0
        # a laje encosta na face quando o topo dela fica dentro da altura da viga, também na viga mais alta que a laje
        # (TQS: V107/V115 da OBRA-14; exceção não explicada: V111 sobre a L112 rebaixada, D-2370); a capa da treliçada
        # encosta na quina, daí a folga em planta
        vizinhas = [q for q in lajes if ":nervuras:" not in q.id and ":faixa:" not in q.id and _toca_em_planta(q.caixa, p.caixa, 0.02)
                    and p.z0 + 0.02 < q.z1 <= p.z1 + 0.02]
        espessuras = {i: float(lj.espessura) for i, lj in lajes_do_modelo.items()}
        return p.area_base + _laterais_da_viga(p, comprimento, vizinhas, espessuras)
    if p.tipo == "Laje":
        laje = lajes_do_modelo.get(p.elemento_id)
        if laje is not None and laje.tipo == "Treliçada":
            return 0.0                          # vigotas e enchimento são a fôrma (D-2370, como o TQS)
        if laje is not None and laje.tipo in LAJES_DE_PAINEIS:
            return p.area_base if ":faixa:" in p.id else 0.0     # PRE.8: o painel é a fôrma da capa
        if ":nervuras:" not in p.id:            # o fundo uma vez só: a capa (a nervura fica sob ela)
            return _fundo_sem_cubetas(p, lajes_do_modelo.get(p.elemento_id))
        return 0.0
    if p.tipo == "Escada":
        return p.area_base
    return 0.0


@dataclass
class QuantElemento:
    """Fôrma e concreto de um elemento numa planta (1ª ocorrência), para o resumo de materiais por elemento (R.6b)."""
    pavimento_id: str
    elemento_id: str
    tipo: str                  # Pilar, Viga, Laje…
    forma: float = 0.0         # m²
    concreto: float = 0.0      # m³


def _no_pe_direito(edificio, pavimento, pecas) -> list:
    """Os pilares da planta cortados embaixo no nível do pavimento de baixo (o pé-direito, como o TQS: cabeçalho do
    módulo, D-1334); as outras peças passam iguais. O pavimento mais baixo fica como está."""
    from dataclasses import replace

    from estructo.geometria.solidos import SolidoMalha
    abaixo = [float(q.cota) for q in edificio.pavimentos if float(q.cota) < float(pavimento.cota) - 1e-6]
    if not abaixo:
        return list(pecas)
    piso = max(abaixo)
    saida = []
    for p in pecas:
        if p.tipo == "Pilar" and p.z0 < piso - 1e-6 < p.z1 and not isinstance(p, SolidoMalha):
            p = replace(p, z0=piso)
        saida.append(p)
    return saida


def quantitativos_por_elemento(edificio) -> list[QuantElemento]:
    """Os mesmos números da planta de fôrmas, separados por elemento (pedido do Eng. Rodrigo, 29/11/2026: «e quanto
    ao resumo de materiais por elemento?»). A soma por grupo é a de `quantitativos_do_pavimento`."""
    solidos = _solidos(edificio)
    saida: dict = {}
    for pav in edificio.pavimentos:
        pecas = _no_pe_direito(edificio, pav, _recortados(edificio, pav.id, solidos))
        lajes = [p for p in pecas if p.tipo == "Laje"]
        lajes_do_modelo = {lj.id: lj for lj in pav.lajes}
        for p in pecas:
            q = saida.setdefault((pav.id, p.elemento_id), QuantElemento(pav.id, p.elemento_id, p.tipo))
            q.concreto += p.volume
            q.forma += _forma_da_peca(edificio, p, lajes, lajes_do_modelo)
    return list(saida.values())


def quantitativos_do_pavimento(edificio, pavimento_id: str, solidos=None) -> Quantitativo:
    """Fôrma (m²) e concreto (m³) por grupo de elementos da planta de fôrmas do pavimento (1ª ocorrência). `solidos`: os
    `_solidos` do edifício, quando quem chama já os tem."""
    pav = next(p for p in edificio.pavimentos if p.id == pavimento_id)
    pecas = _no_pe_direito(edificio, pav, _recortados(edificio, pavimento_id, solidos))
    lajes = [p for p in pecas if p.tipo == "Laje"]
    lajes_do_modelo = {lj.id: lj for lj in pav.lajes}
    forma = dict.fromkeys(GRUPOS, 0.0)
    concreto = dict.fromkeys(GRUPOS, 0.0)
    for p in pecas:
        g = GRUPO_DO_TIPO[p.tipo]
        concreto[g] += p.volume
        forma[g] += _forma_da_peca(edificio, p, lajes, lajes_do_modelo)
    linhas = [(g, forma[g], concreto[g]) for g in GRUPOS if concreto[g] > 1e-9 or forma[g] > 1e-9]
    # EO.1/OBRA-3 R02 (entrega 002, 08/12/2026): na planta de locação a tabela diz «FUNDAÇÃO» na primeira célula e a
    # coluna leva o que a fundação tem («SAPATAS», «BLOCOS»), não o nome do pavimento nem «FUNDAÇÕES»
    from estructo.modelo.emissao import TIPO_FUNDACAO
    nome, nomes = pav.nome, {}
    if getattr(pav, "tipo", "") == TIPO_FUNDACAO:
        nome = "Fundação"
        tipos = {p.tipo for p in pecas if GRUPO_DO_TIPO[p.tipo] == "Fundações"}
        if tipos == {"Sapata"}:
            nomes["Fundações"] = "Sapatas"
        elif tipos == {"Bloco"}:
            nomes["Fundações"] = "Blocos"
        elif tipos == {"Tubulão"}:
            nomes["Fundações"] = "Tubulões"
    return Quantitativo(nome, int(getattr(pav, "repeticoes", 1) or 1), linhas,
                        _area_em_planta([p for p in pecas if ":nervuras:" not in p.id]), nomes)


def com_nome_da_entrega(edificio, pavimento_id: str, q: Quantitativo) -> Quantitativo:
    """OBRA-3 R02 folha 010 (09/12/2026): na planta de fôrmas a primeira célula da tabela diz «PAVIMENTO TÉRREO», como
    a entrega 009 (o nome curto do pavimento, `formas_entrega.nome_curto`); a Fundação segue com «FUNDAÇÃO»."""
    from dataclasses import replace

    from estructo.desenho.formas_entrega import nome_curto
    from estructo.modelo.emissao import TIPO_FUNDACAO
    pav = next((p for p in edificio.pavimentos if p.id == pavimento_id), None)
    if pav is None or getattr(pav, "tipo", "") == TIPO_FUNDACAO:
        return q
    return replace(q, pavimento=f"Pavimento {nome_curto(pav)}")


def somar(principal: Quantitativo, outros: list, nome: str) -> Quantitativo:
    """EO.3 (D-1323, entrega 012 da OBRA-3): a tabela da folha com um pavimento encartado soma os dois por grupo, com
    o nome dos dois na primeira célula («PAV. SUPERIOR/HALL»)."""
    forma = {g: f for g, f, _c in principal.linhas}
    concreto = {g: c for g, _f, c in principal.linhas}
    for q in outros:
        for g, f, c in q.linhas:
            forma[g] = forma.get(g, 0.0) + f
            concreto[g] = concreto.get(g, 0.0) + c
    linhas = [(g, forma.get(g, 0.0), concreto.get(g, 0.0)) for g in GRUPOS if g in forma]
    return Quantitativo(nome, principal.repeticoes, linhas, principal.area + sum(q.area for q in outros),
                        dict(principal.nomes))


# --------------------------------------------------------------------------------------------- tabela na planta
# Modelo da tabela: o «CONSUMO PREVISTO DE MATERIAIS» das plantas de fôrmas do escritório (privado/REF-PRANCHAS,
# 28/11/2026): uma coluna por grupo de elementos, linhas «Volume Concreto (m3)» e «Área de Fôrmas (m2)», o pavimento
# na primeira célula, valores centrados, «-» onde não há. Medidas no papel tiradas do DXF da referência na 1:50.
COLUNA_ROTULO_MM = 48.0
COLUNA_MM = 22.0
LINHA_MM = 7.0
TITULO_MM = 4.0
CABECALHO_MM = 2.8
TEXTO_MM = 2.5
AFASTAMENTO_MM = 20.0                  # da planta até a tabela


def _n(v: float, casas: int) -> str:
    return f"{v:,.{casas}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def _texto_centrado(texto: str, cx: float, base: float, altura: float, espessura=None):
    from estructo.desenho.fonte_romans import largura_do_texto
    return pd.Traco("Nota", "texto", "texto", (((cx - largura_do_texto(texto, altura) / 2, base),),), texto=texto,
                    altura=altura, espessura_mm=espessura)


def tracos_da_tabela(q: Quantitativo, canto: tuple[float, float], escala: float) -> list:
    """A tabela como traços da planta (m do modelo), com o canto superior esquerdo em `canto`; `escala` 1:N dá o
    tamanho no papel. Colunas: os grupos com valor e o TOTAL; com repetições, o total do pavimento vezes N vai numa
    terceira linha."""
    k = escala / 1000.0                                     # m do modelo por mm de papel
    x0, y0 = canto
    colunas = [q.nomes.get(g, g).upper() for g, _f, _c in q.linhas] + ["TOTAL"]
    concreto = [_n(c, 2) if c > 1e-9 else "-" for _g, _f, c in q.linhas] + [_n(q.concreto, 2)]
    forma = [_n(f, 2) if f > 1e-9 else "-" for _g, f, _c in q.linhas] + [_n(q.forma, 2)]
    rotulo = q.pavimento.upper() + (f" (×{q.repeticoes})" if q.repeticoes > 1 else "")
    linhas = [("Volume Concreto (m3)", concreto), ("Área de Fôrmas (m2)", forma)]
    if q.repeticoes > 1:
        linhas.append((f"Concreto × {q.repeticoes} (m3)", ["-"] * (len(colunas) - 1)
                       + [_n(q.concreto * q.repeticoes, 2)]))
        linhas.append((f"Fôrmas × {q.repeticoes} (m2)", ["-"] * (len(colunas) - 1) + [_n(q.forma * q.repeticoes, 2)]))
    # 07/12/2026 (emissão de ponta a ponta): «MUROS E CORTINAS» passava da coluna de 22 mm e cobria a vizinha; a
    # coluna cresce até caber o título e os valores, com 2 mm de folga de cada lado
    from estructo.desenho.fonte_romans import largura_do_texto
    # 10/12/2026 (OBRA-3 R02, folha 023): o rótulo do pavimento é escrito na altura do cabeçalho, não na dos valores;
    # medido em 2,5 mm, «PAVIMENTO COBERTURA» saía da coluna e da tabela, ficava na planta e a derrubava para 1:75
    larg_rotulo = max([COLUNA_ROTULO_MM, largura_do_texto(rotulo, CABECALHO_MM) + 4.0]
                      + [largura_do_texto(r, TEXTO_MM) + 4.0 for r, _v in linhas])
    xs = [x0, x0 + larg_rotulo * k]
    for j, c in enumerate(colunas):
        textos = [largura_do_texto(c, CABECALHO_MM)] + [largura_do_texto(v[j], TEXTO_MM) for _r, v in linhas]
        xs.append(xs[-1] + max(COLUNA_MM, max(textos) + 4.0) * k)
    n = len(linhas) + 1
    y = [y0 - i * LINHA_MM * k for i in range(n + 1)]
    # 07/12/2026 (Eng. Rodrigo: «adicione um quadro ao redor do título da tabela»): o título numa faixa emoldurada de
    # uma linha de altura, logo acima da tabela e com a largura dela
    topo = y0 + LINHA_MM * k
    saida = [_texto_centrado("CONSUMO PREVISTO DE MATERIAIS", (xs[0] + xs[-1]) / 2,
                             y0 + (LINHA_MM - TITULO_MM) / 2 * k, TITULO_MM * k, 0.3),
             pd.Traco("Nota", "caixa", "linha", (((xs[0], y0), (xs[-1], y0), (xs[-1], topo), (xs[0], topo)),),
                      fechada=True)]
    saida.append(pd.Traco("Nota", "caixa", "linha", (((xs[0], y[0]), (xs[-1], y[0]), (xs[-1], y[-1]),
                                                      (xs[0], y[-1])),), fechada=True))
    for yy in y[1:-1]:
        saida.append(pd.Traco("Nota", "caixa", "linha", (((xs[0], yy), (xs[-1], yy)),)))
    for xx in xs[1:-1]:
        saida.append(pd.Traco("Nota", "caixa", "linha", (((xx, y[0]), (xx, y[-1])),)))
    base = y[1] + (LINHA_MM - CABECALHO_MM) / 2 * k
    saida.append(_texto_centrado(rotulo, (xs[0] + xs[1]) / 2, base, CABECALHO_MM * k))
    for j, c in enumerate(colunas):
        saida.append(_texto_centrado(c, (xs[j + 1] + xs[j + 2]) / 2, base, CABECALHO_MM * k))
    for i, (r, valores) in enumerate(linhas, start=1):
        base = y[i + 1] + (LINHA_MM - TEXTO_MM) / 2 * k
        saida.append(_texto_centrado(r, (xs[0] + xs[1]) / 2, base, TEXTO_MM * k))
        for j, v in enumerate(valores):
            saida.append(_texto_centrado(v, (xs[j + 1] + xs[j + 2]) / 2, base, TEXTO_MM * k))
    return saida


def tabela_ao_lado(tracos, q: Quantitativo, escala: float) -> list:
    """A tabela à direita da planta, alinhada pelo topo, a `AFASTAMENTO_MM` de papel do desenho."""
    xs = [x for t in tracos for anel in t.pontos for (x, _y) in anel]
    ys = [y for t in tracos for anel in t.pontos for (_x, y) in anel]
    if not xs or not q.linhas:
        return []
    return tracos_da_tabela(q, (max(xs) + AFASTAMENTO_MM * escala / 1000.0, max(ys)), escala)
