"""Quantitativos de fôrmas e concreto na planta de fôrmas (pedido do Eng. Rodrigo, 28/11/2026: «nas plantas de
emissão, vincule os quantitativos de formas e concreto com os valores extraídos do edifício»; «os quantitativos ficam
nas plantas de fôrmas, separados por viga, pilar, laje etc.»).

Os valores saem do modelo a cada geração da planta (emitir refaz a planta pelo modelo), dos mesmos sólidos da vista 3D
com os encontros recortados (`geometria.encontros.recortar_encontros`, pilar > viga > laje): o concreto do nó conta
uma vez só, no elemento de maior prioridade. Uma ocorrência do pavimento (a planta é uma só para as repetições); o
total das repetições vai na última linha.

Regras de fôrma (hipóteses do escritório até a conferência com o TQS, D-747, conservadoras onde há dúvida):
- pilar: perímetro × altura do lance (sem descontar as faces encostadas nas vigas, a favor da segurança da compra);
- viga: fundo (área em planta, já sem os pilares) + duas laterais de comprimento L = área/b com a altura da viga
  menos a espessura da laje mais grossa que encosta nela (a laje dá a fôrma do topo da lateral);
- laje: fundo (área em planta, sem as vigas e os pilares); as bordas livres ficam de fora;
- escada: fundo (área em planta);
- sapata, bloco e viga alavanca: laterais (perímetro × altura);
- muro e cortina: só o concreto (fôrma pela memória do muro).
Volume do prisma: V = A·h (área pela fórmula do agrimensor, O'Rourke, Computational Geometry in C, 2ª ed., 1.3).
"""
from __future__ import annotations

from dataclasses import dataclass, field

from estructo.desenho import planta_dxf as pd
from estructo.geometria import poligonos as pg

GRUPOS = ("Pilares", "Vigas", "Lajes", "Escadas", "Fundações", "Muros e cortinas")
GRUPO_DO_TIPO = {"Pilar": "Pilares", "Viga": "Vigas", "Laje": "Lajes", "Escada": "Escadas", "Sapata": "Fundações",
                 "Bloco": "Fundações", "VigaAlavanca": "Fundações", "Muro": "Muros e cortinas",
                 "Cortina": "Muros e cortinas"}


@dataclass
class Quantitativo:
    pavimento: str
    repeticoes: int
    linhas: list = field(default_factory=list)       # (grupo, fôrma m², concreto m³), na ordem de GRUPOS

    @property
    def forma(self) -> float:
        return sum(f for _g, f, _c in self.linhas)

    @property
    def concreto(self) -> float:
        return sum(c for _g, _f, c in self.linhas)


def _perimetro(p) -> float:
    """Contorno e furos fechados (a fôrma do furo também conta)."""
    return sum(pg.comprimento(list(a) + [a[0]]) for a in (p.contorno, *p.furos))


def _toca_em_planta(a, b) -> bool:
    return a[0] <= b[3] and a[3] >= b[0] and a[1] <= b[4] and a[4] >= b[1]


def _largura_da_viga(edificio, elemento_id: str) -> float | None:
    for pav in edificio.pavimentos:
        for v in pav.vigas:
            if v.id == elemento_id:
                return float(v.b)
    return None


def quantitativos_do_pavimento(edificio, pavimento_id: str) -> Quantitativo:
    """Fôrma (m²) e concreto (m³) por grupo de elementos da planta de fôrmas do pavimento (1ª ocorrência)."""
    from estructo.geometria.encontros import recortar_encontros
    from estructo.geometria.solidos import solidos_do_edificio
    pav = next(p for p in edificio.pavimentos if p.id == pavimento_id)
    todos = [p for lista in solidos_do_edificio(edificio).values() for p in lista]
    recortados = recortar_encontros(todos)
    pecas = [p for lista in recortados.values() for p in lista
             if p.pavimento_id == pavimento_id and p.ocorrencia == 1 and p.tipo in GRUPO_DO_TIPO]
    lajes = [p for p in pecas if p.tipo == "Laje"]
    forma = dict.fromkeys(GRUPOS, 0.0)
    concreto = dict.fromkeys(GRUPOS, 0.0)
    for p in pecas:
        g = GRUPO_DO_TIPO[p.tipo]
        concreto[g] += p.volume
        if p.tipo in ("Pilar", "Sapata", "Bloco", "VigaAlavanca"):
            forma[g] += _perimetro(p) * p.altura
        elif p.tipo == "Viga":
            b = _largura_da_viga(edificio, p.elemento_id) or 0.0
            e = max((q.altura for q in lajes if _toca_em_planta(q.caixa, p.caixa)
                     and q.z1 >= p.z1 - 0.02 and q.z0 <= p.z1), default=0.0)
            comprimento = p.area_base / b if b > 0 else 0.0
            forma[g] += p.area_base + 2.0 * comprimento * max(p.altura - e, 0.0)
        elif p.tipo in ("Laje", "Escada"):
            forma[g] += p.area_base
    linhas = [(g, forma[g], concreto[g]) for g in GRUPOS if concreto[g] > 1e-9 or forma[g] > 1e-9]
    return Quantitativo(pav.nome, int(getattr(pav, "repeticoes", 1) or 1), linhas)


# --------------------------------------------------------------------------------------------- tabela na planta
LARGURAS_MM = (34.0, 24.0, 24.0)       # colunas (papel): elemento, fôrma, concreto
LINHA_MM = 6.0
TEXTO_MM = 2.0
AFASTAMENTO_MM = 20.0                  # da planta até a tabela


def _n(v: float, casas: int) -> str:
    return f"{v:,.{casas}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def tracos_da_tabela(q: Quantitativo, canto: tuple[float, float], escala: float) -> list:
    """A tabela como traços da planta (m do modelo), com o canto superior esquerdo em `canto`; `escala` 1:N dá o
    tamanho no papel (texto de 2,0 mm, como os textos da planta)."""
    k = escala / 1000.0                                     # m do modelo por mm de papel
    x0, y0 = canto
    xs = [x0]
    for w in LARGURAS_MM:
        xs.append(xs[-1] + w * k)
    linhas = [("Elemento", "Fôrma (m²)", "Concreto (m³)")]
    linhas += [(g, _n(f, 2), _n(c, 2)) for g, f, c in q.linhas]
    linhas.append(("Total", _n(q.forma, 2), _n(q.concreto, 2)))
    if q.repeticoes > 1:
        linhas.append((f"Total × {q.repeticoes}", _n(q.forma * q.repeticoes, 2), _n(q.concreto * q.repeticoes, 2)))
    saida = [pd.Traco("Nota", "texto", "texto", (((x0, y0 + 2.5 * k),),),
                      texto=f"QUANTITATIVOS — {q.pavimento.upper()}", altura=2.5 * k, espessura_mm=0.3)]
    n = len(linhas)
    y = [y0 - i * LINHA_MM * k for i in range(n + 1)]
    caixa = (((xs[0], y[0]), (xs[-1], y[0]), (xs[-1], y[-1]), (xs[0], y[-1])),)
    saida.append(pd.Traco("Nota", "caixa", "linha", caixa, fechada=True))
    for yy in y[1:-1]:
        saida.append(pd.Traco("Nota", "caixa", "linha", (((xs[0], yy), (xs[-1], yy)),)))
    for xx in xs[1:-1]:
        saida.append(pd.Traco("Nota", "caixa", "linha", (((xx, y[0]), (xx, y[-1])),)))
    for i, linha in enumerate(linhas):
        base = y[i + 1] + (LINHA_MM - TEXTO_MM) / 2 * k
        for j, txt in enumerate(linha):
            saida.append(pd.Traco("Nota", "texto", "texto", (((xs[j] + 1.5 * k, base),),), texto=txt,
                                  altura=TEXTO_MM * k))
    return saida


def tabela_ao_lado(tracos, q: Quantitativo, escala: float) -> list:
    """A tabela à direita da planta, alinhada pelo topo, a `AFASTAMENTO_MM` de papel do desenho."""
    xs = [x for t in tracos for anel in t.pontos for (x, _y) in anel]
    ys = [y for t in tracos for anel in t.pontos for (_x, y) in anel]
    if not xs or not q.linhas:
        return []
    return tracos_da_tabela(q, (max(xs) + AFASTAMENTO_MM * escala / 1000.0, max(ys)), escala)
