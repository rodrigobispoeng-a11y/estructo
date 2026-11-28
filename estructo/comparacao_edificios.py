"""Comparação de consumo entre edifícios (pedido do Eng. Rodrigo, 28/11/2026, 14h16 Cuiabá: «gere uma opção de
comparação entre edifícios; por exemplo, comparar consumos entre vários edifícios escolhidos»).

Os índices de cada edifício saem do mesmo cálculo do Resumo estrutural (`estructo.consumo`), por isso os números batem
com a planta de fôrmas e com o resumo. Para comparar edifícios de tamanhos diferentes, os gráficos usam índices por área
de pavimento e por volume de concreto (como o resumo estrutural do TQS), não os totais:
- espessura média = concreto / área (cm); por grupo, a parcela do grupo na espessura;
- taxa de fôrmas = fôrma / área (m²/m²);
- taxa de aço = aço / área (kg/m²) e aço / concreto (kg/m³); por grupo, aço do grupo / concreto do grupo.
O primeiro edifício escolhido é a referência das diferenças em %.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from html import escape

from estructo.consumo import consumo_do_edificio
from estructo.desenho.quantitativos_planta import GRUPOS


@dataclass
class IndicesEdificio:
    nome: str
    origem: str                          # «este projeto» ou o nome do arquivo .estr
    pavimentos: int
    area: float                          # m², todas as repetições
    concreto: float                      # m³
    forma: float                         # m²
    aco: float                           # kg, só dos detalhes gerados
    concreto_por_grupo: dict = field(default_factory=dict)
    forma_por_grupo: dict = field(default_factory=dict)
    aco_por_grupo: dict = field(default_factory=dict)

    @property
    def chave(self) -> str:
        return f"{self.origem}::{self.nome}"

    @property
    def espessura(self) -> float | None:          # cm
        return self.concreto / self.area * 100 if self.area > 0 else None

    @property
    def taxa_forma(self) -> float | None:         # m²/m²
        return self.forma / self.area if self.area > 0 else None

    @property
    def aco_por_area(self) -> float | None:       # kg/m²
        return self.aco / self.area if self.area > 0 and self.aco > 0 else None

    @property
    def aco_por_volume(self) -> float | None:     # kg/m³
        return self.aco / self.concreto if self.concreto > 0 and self.aco > 0 else None

    def espessura_do_grupo(self, g: str) -> float:
        return self.concreto_por_grupo.get(g, 0.0) / self.area * 100 if self.area > 0 else 0.0

    def forma_do_grupo(self, g: str) -> float:
        return self.forma_por_grupo.get(g, 0.0) / self.area if self.area > 0 else 0.0

    def taxa_do_grupo(self, g: str) -> float | None:
        c, a = self.concreto_por_grupo.get(g, 0.0), self.aco_por_grupo.get(g, 0.0)
        return a / c if c > 0 and a > 0 else None


def indices_do_edificio(edificio, origem: str = "este projeto") -> IndicesEdificio:
    c = consumo_do_edificio(edificio)
    forma: dict = {}
    for p in c.pavimentos:
        for g, v in p.forma.items():
            forma[g] = forma.get(g, 0.0) + v
    return IndicesEdificio(edificio.nome, origem, len(c.pavimentos), c.area, c.concreto, c.forma, c.aco,
                           c.concreto_por_grupo(), forma, dict(c.aco_por_grupo))


def diferenca(valor: float | None, referencia: float | None) -> float | None:
    """Diferença relativa à referência (o primeiro edifício), em fração."""
    if valor is None or referencia is None or referencia == 0:
        return None
    return valor / referencia - 1.0


# ------------------------------------------------------------------------------------------------ página
def _rotulo(i: IndicesEdificio) -> str:
    """Nome com a origem embaixo (versões do mesmo edifício costumam ter o mesmo nome)."""
    from estructo.relatorios_resultados import COR
    return f"{escape(i.nome)} <span style='color:{COR['secundario']}; font-size:8pt'>· {escape(i.origem)}</span>"


def _dif(d: float) -> str:
    """« (+12 %)» depois do valor; o que arredonda a zero sai «(0 %)», sem sinal."""
    from estructo.relatorios_resultados import COR
    p = round(d * 100)
    return f" <span style='color:{COR['secundario']}'>({'0' if p == 0 else f'{p:+d}'} %)</span>"
INDICES = (("Área dos pavimentos (m²)", "area", 1), ("Concreto (m³)", "concreto", 2), ("Fôrmas (m²)", "forma", 1),
           ("Aço detalhado (kg)", "aco", 0), ("Espessura média (cm)", "espessura", 1),
           ("Taxa de fôrmas (m²/m²)", "taxa_forma", 2), ("Taxa de aço (kg/m²)", "aco_por_area", 1),
           ("Taxa de aço (kg/m³)", "aco_por_volume", 1))
GRAFICOS = (("Espessura média (cm)", "espessura", 1), ("Taxa de fôrmas (m²/m²)", "taxa_forma", 2),
            ("Taxa de aço (kg/m²)", "aco_por_area", 1), ("Taxa de aço (kg/m³)", "aco_por_volume", 1))


def pagina_comparacao(lista: list[IndicesEdificio]) -> str:
    """Página «Comparar edifícios» dos Relatórios (HTML do domínio; os recursos `pilha:` e `barra:` a janela desenha)."""
    from estructo import relatorios_resultados as rr
    corpo = ["<h1>Comparar edifícios</h1>",
             "<p class='sub'><a href='acao:comparar/'>Escolher os edifícios…</a> · índices por área e por volume de "
             "concreto, para comparar edifícios de tamanhos diferentes</p>"]
    if len(lista) < 1:
        corpo.append("<p class='sub'>Nenhum edifício escolhido. Use «Escolher os edifícios…» para marcar os edifícios "
                     "deste projeto e acrescentar os de outros projetos (.estr).</p>")
        return rr._pagina("".join(corpo))
    ref = lista[0]
    # 1) tabela: um edifício por coluna; da 2ª em diante, a diferença para a referência
    cab = ["Índice"] + [f"{escape(i.nome)}<br><small>{escape(i.origem)}"
                        f"{' · referência' if k == 0 else ''}</small>" for k, i in enumerate(lista)]
    linhas = []
    for titulo, attr, casas in INDICES:
        linha = [titulo]
        for k, i in enumerate(lista):
            v = getattr(i, attr)
            if v is None or (attr == "aco" and v <= 0):
                linha.append("—")
                continue
            texto = rr._n(v, casas)
            d = diferenca(v, getattr(ref, attr)) if k else None
            if d is not None:
                texto += _dif(d)
            linha.append(texto)
        linhas.append(linha)
    linhas.append(["Pavimentos"] + [str(i.pavimentos) for i in lista])
    corpo += ["<h2>Índices</h2>", rr._tabela(cab, linhas, ["left"] + ["right"] * len(lista))]
    # 2) gráficos de barras: um por índice, um edifício por linha, na mesma escala
    cores = [rr.COR["destaque"]] + [rr.COR["secundario"]] * (len(lista) - 1)
    for titulo, attr, casas in GRAFICOS:
        valores = [getattr(i, attr) for i in lista]
        maior = max((v for v in valores if v is not None), default=0.0)
        if maior <= 0:
            continue
        linhas = [[_rotulo(i), rr.barra(v / maior, rr._n(v, casas), largura=rr.LARGURA_PILHA, cor=cores[k],
                                            largura_texto=60) if v is not None else "—"]
                  for k, (i, v) in enumerate(zip(lista, valores))]
        corpo += [f"<h3>{titulo}</h3>", rr._tabela(["Edifício", titulo], linhas, ["left", "left"])]
    # 3) composição por grupo: a espessura média e as fôrmas por m² empilhadas por grupo
    grupos = [g for g in GRUPOS if any(i.concreto_por_grupo.get(g, 0) > 0 for i in lista)]
    escala = max((i.espessura or 0.0) for i in lista) or 1.0
    linhas = [[_rotulo(i), rr.pilha([(i.espessura_do_grupo(g), rr.COR_GRUPO[g]) for g in grupos], escala),
               rr._n(i.espessura, 1) if i.espessura is not None else "—"] for i in lista]
    corpo += ["<h3>Concreto por grupo (espessura média, cm)</h3>", rr.legenda(grupos),
              rr._tabela(["Edifício", "Por grupo", "Total (cm)"], linhas, ["left", "left", "right"])]
    escala = max((i.taxa_forma or 0.0) for i in lista) or 1.0
    linhas = [[_rotulo(i), rr.pilha([(i.forma_do_grupo(g), rr.COR_GRUPO[g]) for g in grupos], escala),
               rr._n(i.taxa_forma, 2) if i.taxa_forma is not None else "—"] for i in lista]
    corpo += ["<h3>Fôrmas por grupo (m²/m²)</h3>", rr.legenda(grupos),
              rr._tabela(["Edifício", "Por grupo", "Total (m²/m²)"], linhas, ["left", "left", "right"])]
    # 4) taxa de armadura por grupo (kg/m³): edifícios nas colunas
    grupos_aco = [g for g in GRUPOS if any(i.taxa_do_grupo(g) is not None for i in lista)]
    if grupos_aco:
        linhas = []
        for g in grupos_aco:
            linha = [f"<span style='color:{rr.COR_GRUPO[g]}'>■</span> {escape(g)}"]
            for k, i in enumerate(lista):
                t = i.taxa_do_grupo(g)
                texto = rr._n(t, 1) if t is not None else "—"
                d = diferenca(t, ref.taxa_do_grupo(g)) if k else None
                if d is not None:
                    texto += _dif(d)
                linha.append(texto)
            linhas.append(linha)
        corpo += ["<h3>Taxa de armadura por grupo (kg/m³)</h3>",
                  rr._tabela(["Grupo"] + [escape(i.nome) for i in lista], linhas, ["left"] + ["right"] * len(lista))]
    corpo.append(rr._notas("Mesmos números do Resumo estrutural de cada edifício (planta de fôrmas e detalhes de "
                           "armadura gerados); o aço só aparece em quem já tem detalhamento, e «—» quer dizer «sem "
                           "detalhe», não zero.",
                           "Diferenças em % contra o primeiro edifício escolhido (a referência).",
                           "Fôrmas pelo critério da D-747 (a conferir com o TQS)."))
    return rr._pagina("".join(corpo))
