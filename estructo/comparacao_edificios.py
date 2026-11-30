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

import base64
import json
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
    aco_por_bitola: dict = field(default_factory=dict)
    uso: str = ""                        # tipologia do edifício (Residencial, Comercial…)
    por_tipo: dict = field(default_factory=dict)   # tipo de pavimento → {area, concreto, forma, aco, n}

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
    por_tipo: dict = {}
    for p in c.pavimentos:
        t = por_tipo.setdefault(p.tipo or p.nome, {"area": 0.0, "concreto": 0.0, "forma": 0.0, "aco": 0.0, "n": 0})
        t["area"] += p.area
        t["concreto"] += p.concreto_total
        t["forma"] += p.forma_total
        t["aco"] += p.aco_total
        t["n"] += p.repeticoes
    return IndicesEdificio(edificio.nome, origem, len(c.pavimentos), c.area, c.concreto, c.forma, c.aco,
                           c.concreto_por_grupo(), forma, dict(c.aco_por_grupo), dict(c.aco_por_bitola),
                           getattr(edificio, "uso", "") or "", por_tipo)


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


# uma cor por edifício em todos os gráficos da comparação (a referência na cor de destaque do tema)
CORES_EDIFICIOS = ("#1E7F78", "#C08A2E", "#3B6EA8", "#7A4FB0", "#C62828", "#5B6574")
LARGURA_DESVIO = 220           # px, a barra de diferença (centro = referência)
LADO_RADAR = 360               # px (altura; a largura soma MARGEM_RADAR de cada lado para os rótulos)
MARGEM_RADAR = 80


def cor_do_edificio(k: int) -> str:
    return CORES_EDIFICIOS[k % len(CORES_EDIFICIOS)]


def eixos_do_perfil(lista: list[IndicesEdificio]) -> list[tuple[str, str]]:
    """(rótulo, chave) dos eixos do radar e das barras de diferença: os índices gerais e a taxa de armadura de cada
    grupo que algum edifício já tem detalhado."""
    eixos = [("Espessura média", "espessura"), ("Fôrmas m²/m²", "taxa_forma"), ("Aço kg/m²", "aco_por_area"),
             ("Aço kg/m³", "aco_por_volume")]
    eixos += [(f"{g} kg/m³", f"grupo:{g}") for g in GRUPOS if any(i.taxa_do_grupo(g) is not None for i in lista)]
    return eixos


def valor_do_eixo(i: IndicesEdificio, chave: str) -> float | None:
    return i.taxa_do_grupo(chave[6:]) if chave.startswith("grupo:") else getattr(i, chave)


def perfil(lista: list[IndicesEdificio]) -> tuple[list[str], list[list[float | None]]]:
    """Radar: cada eixo dividido pelo maior valor entre os edifícios (o maior fica na borda, 1,0); sem valor, None
    (o ponto vai ao centro e o rótulo diz «sem detalhe»)."""
    eixos = eixos_do_perfil(lista)
    series: list[list[float | None]] = [[] for _ in lista]
    for _rot, chave in eixos:
        vals = [valor_do_eixo(i, chave) for i in lista]
        maior = max((v for v in vals if v is not None), default=0.0)
        for k, v in enumerate(vals):
            series[k].append(None if v is None or maior <= 0 else v / maior)
    return [r for r, _c in eixos], series


def radar(lista: list[IndicesEdificio], lado: int = LADO_RADAR) -> str:
    """Imagem do radar (`radar:<lado>/<json em base64>`, desenhada pela janela)."""
    rotulos, series = perfil(lista)
    dados = {"eixos": rotulos, "series": [{"cor": cor_do_edificio(k), "v": v} for k, v in enumerate(series)]}
    b64 = base64.urlsafe_b64encode(json.dumps(dados).encode()).decode()
    return f'<img src="radar:{lado}/{b64}" width="{lado + 2 * MARGEM_RADAR}" height="{lado}">'


def desvio(d: float | None, limite: float, largura: int = LARGURA_DESVIO) -> str:
    """Barra de diferença centrada na referência (`desvio:<largura>/<d>/<limite>`): à direita (âmbar) acima, à
    esquerda (verde) abaixo; passando do limite, a barra para na borda com um traço."""
    if d is None:
        return "—"
    return f'<img src="desvio:{largura}/{d:.4f}/{max(limite, 1e-6):.4f}" width="{largura}" height="12">'


def legenda_edificios(lista: list[IndicesEdificio]) -> str:
    itens = [f"<span style='color:{cor_do_edificio(k)}'>■</span> {escape(i.nome)} <small>· {escape(i.origem)}</small>"
             for k, i in enumerate(lista)]
    return f"<p class='sub' style='margin:2px 0 6px 0'>{' &nbsp; '.join(itens)}</p>"


def seta(d: float | None) -> str:
    """Seta ao lado do índice comparado (pedido do Eng. Rodrigo, 28/11/2026, 14h24 Cuiabá: «setas ao lado dos índices
    dos comparados, mostrando se estão acima ou abaixo»): ▲ acima da referência (âmbar: consome mais), ▼ abaixo
    (verde), = o que arredonda a 0 %."""
    from estructo.relatorios_resultados import COR
    if d is None:
        return ""
    p = round(d * 100)
    if p == 0:
        return f" <span style='color:{COR['secundario']}'>=</span>"
    return (f" <span style='color:{COR['aviso']}'>▲</span>" if p > 0
            else f" <span style='color:{COR['ok']}'>▼</span>")


def _dif(d: float) -> str:
    """« ▲ (+12 %)» depois do valor; o que arredonda a zero sai «= (0 %)», sem sinal."""
    from estructo.relatorios_resultados import COR
    p = round(d * 100)
    return seta(d) + f" <span style='color:{COR['secundario']}'>({'0' if p == 0 else f'{p:+d}'} %)</span>"


INDICES = (("Área dos pavimentos (m²)", "area", 1), ("Concreto (m³)", "concreto", 2), ("Fôrmas (m²)", "forma", 1),
           ("Aço detalhado (kg)", "aco", 0), ("Espessura média (cm)", "espessura", 1),
           ("Taxa de fôrmas (m²/m²)", "taxa_forma", 2), ("Taxa de aço (kg/m²)", "aco_por_area", 1),
           ("Taxa de aço (kg/m³)", "aco_por_volume", 1))
GRAFICOS = (("Espessura média (cm)", "espessura", 1), ("Taxa de fôrmas (m²/m²)", "taxa_forma", 2),
            ("Taxa de aço (kg/m²)", "aco_por_area", 1), ("Taxa de aço (kg/m³)", "aco_por_volume", 1))


def _visuais(lista: list[IndicesEdificio]) -> list[str]:
    """As formas visuais da comparação (pedido do Eng. Rodrigo, 28/11/2026, 14h24 Cuiabá: «veja que outras formas
    mais visuais poderiam ser apresentadas»): o perfil em radar (todos os índices de uma vez, cada edifício um
    polígono) e as barras de diferença para a referência (quanto cada índice está acima ou abaixo)."""
    from estructo import relatorios_resultados as rr
    rotulos, _s = perfil(lista)
    saida = ["<h2>Perfil dos edifícios</h2>", legenda_edificios(lista),
             f"<table cellspacing='0'><tr><td valign='top'>{radar(lista)}</td>"
             f"<td valign='top' style='padding-left:16px'><p class='nota'>Cada eixo é um índice, dividido pelo maior "
             f"valor entre os edifícios (o maior fica na borda). Polígono maior = edifício que consome mais. Grupo "
             f"sem detalhe de armadura vai ao centro.</p></td></tr></table>"]
    ref = lista[0]
    eixos = eixos_do_perfil(lista)
    difs = [[diferenca(valor_do_eixo(i, c), valor_do_eixo(ref, c)) for _r, c in eixos] for i in lista[1:]]
    # escala de ±10 % a ±50 %: uma diferença enorme não achata as pequenas; o que passa da borda ganha o traço
    limite = min(max([abs(d) for linha in difs for d in linha if d is not None] + [0.10]), 0.50)
    linhas = []
    for j, (rot, _c) in enumerate(eixos):
        linha = [escape(rot)]
        for k, i in enumerate(lista[1:]):
            d = difs[k][j]
            if d is None:
                linha.append("—")
                continue
            p = round(d * 100)
            linha.append(f"<table cellspacing='0' cellpadding='0'><tr><td>{desvio(d, limite)}</td>"
                         f"<td width='70' align='right' style='padding-left:6px; white-space:nowrap'>"
                         f"{seta(d).strip()} {'0' if p == 0 else f'{p:+d}'} %</td></tr></table>")
        linhas.append(linha)
    cab = ["Índice"] + [f"<span style='color:{cor_do_edificio(k + 1)}'>■</span> {escape(i.nome)}<br>"
                        f"<small>{escape(i.origem)}</small>" for k, i in enumerate(lista[1:])]
    saida += [f"<h2>Diferença para a referência ({escape(ref.nome)})</h2>",
              rr._tabela(cab, linhas, ["left"] + ["left"] * (len(lista) - 1)),
              rr._notas(f"Centro = referência; à direita (âmbar) acima, à esquerda (verde) abaixo; a borda vale "
                        f"±{round(limite * 100)} % (o que passa dela termina num traço na borda).")]
    return saida


def custo_por_m2(i: IndicesEdificio, precos) -> dict:
    """R$/m² de pavimento por material (mesmos preços para todos os edifícios: a comparação é de consumo)."""
    from estructo.consumo import custo
    if i.area <= 0:
        return {}
    return {m: v / i.area for m, v in custo(i.concreto, i.forma, i.aco, precos).items()}


def _custo_e_bitolas(lista: list[IndicesEdificio], precos) -> list[str]:
    from estructo import relatorios_resultados as rr
    from estructo.consumo import COR_CUSTO, ordenar_bitolas
    saida = []
    if precos is not None:
        custos = [custo_por_m2(i, precos) for i in lista]
        totais = [sum(c.values()) if c else None for c in custos]
        escala = max((t for t in totais if t), default=0.0)
        if escala > 0:
            linhas = []
            for k, (i, c, t) in enumerate(zip(lista, custos, totais)):
                texto = rr._reais(t) if t else "—"
                if k and t:
                    texto += seta(diferenca(t, totais[0]))
                linhas.append([_rotulo(i), rr.pilha([(c.get(m, 0.0), COR_CUSTO[m]) for m in COR_CUSTO], escala),
                               texto])
            leg = " &nbsp; ".join(f"<span style='color:{COR_CUSTO[m]}'>■</span> {m}" for m in COR_CUSTO)
            saida += ["<h3>Custo estimado por m² de pavimento (R$/m²)</h3>",
                      f"<p class='sub' style='margin:2px 0 6px 0'>{leg}</p>",
                      rr._tabela(["Edifício", "Por material", "Total (R$/m²)"], linhas, ["left", "left", "right"])]
    bitolas = ordenar_bitolas({b for i in lista for b in i.aco_por_bitola})
    if bitolas:
        totais = [sum(i.aco_por_bitola.values()) for i in lista]
        partes = [[i.aco_por_bitola.get(b, 0.0) / t if t > 0 else 0.0 for i, t in zip(lista, totais)]
                  for b in bitolas]
        maior = max((f for linha in partes for f in linha), default=0.0) or 1.0   # a maior parte enche a barra
        linhas = []
        for b, fs in zip(bitolas, partes):
            linha = [f"φ {b.replace('.', ',')}"]
            for k, f in enumerate(fs):
                linha.append(rr.barra(f / maior, rr._pct(f), largura=90, cor=cor_do_edificio(k), largura_texto=40)
                             if f > 0 else "—")
            linhas.append(linha)
        saida += ["<h3>Aço por bitola (parte do aço de cada edifício)</h3>",
                  rr._tabela(["Bitola (mm)"] + [f"<span style='color:{cor_do_edificio(k)}'>■</span> {escape(i.nome)}"
                                                for k, i in enumerate(lista)], linhas,
                             ["left"] + ["left"] * len(lista))]
    return saida


# --------------------------------------------------------------------------- por pavimento, dispersão, evolução
def _b64(dados: dict) -> str:
    return base64.urlsafe_b64encode(json.dumps(dados).encode()).decode()


def tipos_de_pavimento(lista: list[IndicesEdificio]) -> list[str]:
    """Tipos de pavimento na ordem em que aparecem (de cima para baixo), sem repetir."""
    vistos: list[str] = []
    for i in lista:
        for t in i.por_tipo:
            if t not in vistos:
                vistos.append(t)
    return vistos


def indice_do_tipo(i: IndicesEdificio, tipo: str, chave: str) -> float | None:
    """Espessura média (cm) ou taxa de fôrmas (m²/m²) de um tipo de pavimento, com todas as repetições."""
    t = i.por_tipo.get(tipo)
    if not t or t["area"] <= 0:
        return None
    return t["concreto"] / t["area"] * 100 if chave == "espessura" else t["forma"] / t["area"]


def _por_pavimento(lista: list[IndicesEdificio]) -> list[str]:
    """Comparação por pavimento (sugestão aceita em 28/11/2026): o mesmo tipo de pavimento lado a lado (Tipo contra
    Tipo), com a espessura média e a taxa de fôrmas; seta para a referência."""
    from estructo import relatorios_resultados as rr
    tipos = tipos_de_pavimento(lista)
    saida = []
    for titulo, chave, casas in (("Espessura média por tipo de pavimento (cm)", "espessura", 1),
                                 ("Fôrmas por tipo de pavimento (m²/m²)", "forma", 2)):
        tabela = [[indice_do_tipo(i, t, chave) for i in lista] for t in tipos]
        maior = max((v for linha in tabela for v in linha if v is not None), default=0.0) or 1.0
        linhas = []
        for t, vals in zip(tipos, tabela):
            linha = [escape(t)]
            for k, v in enumerate(vals):
                if v is None:
                    linha.append("—")
                    continue
                texto = rr._n(v, casas) + (seta(diferenca(v, vals[0])) if k else "")
                linha.append(rr.barra(v / maior, texto, largura=110, cor=cor_do_edificio(k), largura_texto=62))
            linhas.append(linha)
        saida += [f"<h3>{titulo}</h3>",
                  rr._tabela(["Pavimento"] + [f"<span style='color:{cor_do_edificio(k)}'>■</span> {escape(i.nome)}"
                                              for k, i in enumerate(lista)], linhas, ["left"] + ["left"] * len(lista))]
    return saida


def dispersao(lista: list[IndicesEdificio], base: list[dict] | None = None, largura: int = 520,
              altura: int = 300) -> str:
    """Dispersão (sugestão aceita em 28/11/2026): espessura média (x) contra taxa de aço por m² (y), um ponto por
    edifício; os da base do escritório da mesma tipologia em cinza, ao fundo."""
    pontos = [{"x": i.espessura, "y": i.aco_por_area, "cor": cor_do_edificio(k), "rot": str(k + 1)}
              for k, i in enumerate(lista) if i.espessura is not None and i.aco_por_area is not None]
    tips = {i.uso or "Sem tipologia" for i in lista}
    escolhidos = {(i.nome, i.origem) for i in lista}
    fundo = [{"x": r["indices"]["espessura"], "y": r["indices"]["aco_por_area"]} for r in (base or [])
             if r.get("tipologia") in tips and "espessura" in r["indices"] and "aco_por_area" in r["indices"]
             and (r.get("nome"), r.get("origem")) not in escolhidos]
    if not pontos:
        return ""
    dados = {"x": "Espessura média (cm)", "y": "Aço (kg/m²)", "pontos": pontos, "fundo": fundo}
    return f'<img src="dispersao:{largura}x{altura}/{_b64(dados)}" width="{largura}" height="{altura}">'


SERIES_EVOLUCAO = (("Espessura média", "espessura", "#9BB3CF"), ("Fôrmas m²/m²", "taxa_forma", "#C08A2E"),
                   ("Aço kg/m²", "aco_por_area", "#3B6EA8"), ("Custo R$/m²", "custo", "#1E7F78"))


def evolucao(lista: list[IndicesEdificio], precos=None, largura: int = 520, altura: int = 260) -> str:
    """Evolução das revisões (sugestão aceita em 28/11/2026): na ordem escolhida (R0, R1, R2…), cada índice em % do
    primeiro (100 %); uma linha por índice."""
    def valor(i, chave):
        if chave == "custo":
            return sum(custo_por_m2(i, precos).values()) if precos is not None and i.area > 0 else None
        return getattr(i, chave)

    series = []
    for rot, chave, cor in SERIES_EVOLUCAO:
        ref = valor(lista[0], chave)
        if not ref:
            continue
        series.append({"rot": rot, "cor": cor,
                       "v": [None if valor(i, chave) is None else valor(i, chave) / ref * 100 for i in lista]})
    if not series or len(lista) < 2:
        return ""
    dados = {"x": [str(k + 1) for k in range(len(lista))], "series": series}
    return f'<img src="linhas:{largura}x{altura}/{_b64(dados)}" width="{largura}" height="{altura}">'


def _graficos_extras(lista: list[IndicesEdificio], precos, base) -> list[str]:
    from estructo import relatorios_resultados as rr
    numeros = " &nbsp; ".join(f"<span style='color:{cor_do_edificio(k)}'>●</span> {k + 1} = {escape(i.nome)} "
                              f"<small>· {escape(i.origem)}</small>" for k, i in enumerate(lista))
    saida = []
    d = dispersao(lista, base)
    if d:
        saida += ["<h3>Dispersão: espessura média × aço por m²</h3>", f"<p class='sub'>{numeros}</p>", f"<table cellspacing='0'><tr><td>{d}</td></tr></table>",
                  rr._notas("Para a direita gasta mais concreto; para cima, mais aço. Em cinza, os edifícios da mesma "
                            "tipologia na base do escritório.")]
    ev = evolucao(lista, precos)
    if ev:
        leg = " &nbsp; ".join(f"<span style='color:{c}'>■</span> {r}" for r, _k, c in SERIES_EVOLUCAO)
        saida += ["<h3>Evolução na ordem escolhida (revisões)</h3>", f"<p class='sub'>{leg}</p>", f"<table cellspacing='0'><tr><td>{ev}</td></tr></table>",
                  rr._notas("Cada índice em % do primeiro edifício escolhido (100 %). Para acompanhar as revisões, "
                            "marque R0, R1, R2… nessa ordem.")]
    return saida


def pagina_comparacao(lista: list[IndicesEdificio], precos=None, base: list[dict] | None = None,
                      caminho_base: str = "") -> str:
    """Página «Comparar edifícios» dos Relatórios (HTML do domínio; os recursos `pilha:` e `barra:` a janela desenha)."""
    from estructo import relatorios_resultados as rr
    corpo = ["<h1>Comparar edifícios</h1>",
             "<p class='sub'><a href='acao:comparar/'>Escolher os edifícios…</a> · "
             "<a href='acao:guardar_base/'>Guardar na base do escritório</a> · <a href='acao:pdf/'>Exportar PDF</a>"
             " · índices por área e por volume de concreto, para comparar edifícios de tamanhos diferentes</p>"]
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
    if len(lista) > 1:
        corpo += _visuais(lista)
    # 2) gráficos de barras: um por índice, um edifício por linha, na mesma escala
    cores = [cor_do_edificio(k) for k in range(len(lista))]
    for titulo, attr, casas in GRAFICOS:
        valores = [getattr(i, attr) for i in lista]
        maior = max((v for v in valores if v is not None), default=0.0)
        if maior <= 0:
            continue
        ref_v = valores[0]
        linhas = [[_rotulo(i), rr.barra(v / maior, rr._n(v, casas) + (seta(diferenca(v, ref_v)) if k else ""),
                                        largura=rr.LARGURA_PILHA, cor=cores[k], largura_texto=80)
                   if v is not None else "—"]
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
    corpo += _custo_e_bitolas(lista, precos)
    if len(lista) > 1:
        corpo += _por_pavimento(lista) + _graficos_extras(lista, precos, base)
    if caminho_base:
        from estructo.base_indices import faixa_html
        corpo.append(faixa_html(ref, base or [], caminho_base))
    corpo.append(rr._notas("Custo com os preços dos critérios deste projeto para todos os edifícios (compara o "
                           "consumo, não a cotação de cada obra).",
                           "Mesmos números do Resumo estrutural de cada edifício (planta de fôrmas e detalhes de "
                           "armadura gerados); o aço só aparece em quem já tem detalhamento, e «—» quer dizer «sem "
                           "detalhe», não zero.",
                           "Diferenças em % contra o primeiro edifício escolhido (a referência): ▲ acima, ▼ abaixo, = igual (arredondado a 1 %).",
                           "Fôrmas pelo critério da D-747 (a conferir com o TQS)."))
    return rr._pagina("".join(corpo))
