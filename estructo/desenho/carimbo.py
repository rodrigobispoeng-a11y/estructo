"""Carimbo provisório por campos (P.7b, D-263; tamanho da D-14). Sem Qt.

O carimbo é desenho do Estructo, no canto inferior direito da moldura (`folha.papel`), preenchido pelos dados do
projeto e da folha: obra, cliente, local, responsáveis, título em duas linhas, escala (ou «INDICADA» quando a folha
tem vistas em escalas diferentes), data, fck, formato, «folha n/N», código pela nomenclatura e revisão, com a tabela
de revisões no alto. O layout abaixo é provisório e nosso (o modelo de folha e carimbo do escritório o substitui
quando chegar, D-14 aberta); ele é descrito para o selo de 180 × 120 mm e se estica para o selo dos critérios.

Unidades: mm de papel. O resultado (`ElementoCarimbo`, linhas e textos) é o que a saída DXF e PDF (P.7f) desenha.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

LARGURA_BASE, ALTURA_BASE = 180.0, 120.0
# célula: (rótulo, xmin, ymin, xmax, ymax) em mm do selo de 180 × 120, a partir do canto inferior esquerdo
LAYOUT: dict[str, tuple[str, float, float, float, float]] = {
    "folha": ("Folha", 0.0, 0.0, 40.0, 14.0),
    "codigo": ("Código", 40.0, 0.0, 130.0, 14.0),
    "revisao": ("Revisão", 130.0, 0.0, 180.0, 14.0),
    "escala": ("Escala", 0.0, 14.0, 45.0, 28.0),
    "data": ("Data", 45.0, 14.0, 90.0, 28.0),
    "fck": ("Concreto", 90.0, 14.0, 135.0, 28.0),
    "formato": ("Formato", 135.0, 14.0, 180.0, 28.0),
    "titulo": ("Título", 0.0, 28.0, 180.0, 48.0),
    "cliente": ("Cliente", 0.0, 48.0, 110.0, 62.0),
    "local": ("Local", 110.0, 48.0, 180.0, 62.0),
    "obra": ("Obra", 0.0, 62.0, 180.0, 78.0),
    "autores": ("Responsáveis técnicos", 0.0, 78.0, 180.0, 92.0),
    "revisoes": ("Revisões", 0.0, 92.0, 180.0, 120.0),
}
# tabela de revisões: colunas (x em mm do selo base) e linhas de 7 mm, a de cima é o cabeçalho
COLUNAS_REVISOES = (("Rev.", 0.0, 20.0), ("Data", 20.0, 55.0), ("Descrição", 55.0, 180.0))
LINHA_REVISAO = 7.0
ALTURA_ROTULO = 1.8          # mm
ALTURA_MINIMA = 1.5          # mm, abaixo disso o texto é cortado
FATOR_LARGURA = 0.7          # largura média de um caractere / altura (OpenGost Type A; estimativa)
FOLGA_X, FOLGA_Y = 1.5, 2.0  # mm, do canto inferior esquerdo da célula ao início do valor
SIGLA_DO_EDIFICIO = "GER"    # folha sem pavimento (hipótese, D-342)


@dataclass
class ElementoCarimbo:
    tipo: str                # "linha" (dois pontos) ou "texto" (ponto de inserção, alinhado à esquerda na base)
    pontos: list
    texto: str = ""
    altura: float = 0.0
    campo: str = ""
    rotulo: bool = False     # texto do rótulo da célula (não o valor)


def celulas(papel) -> dict[str, tuple[float, float, float, float]]:
    """Retângulo (mm) de cada célula no papel, esticado do selo base para o carimbo do papel."""
    x0, y0, x1, y1 = papel.carimbo
    sx, sy = (x1 - x0) / LARGURA_BASE, (y1 - y0) / ALTURA_BASE
    return {k: (x0 + a * sx, y0 + b * sy, x0 + c * sx, y0 + d * sy) for k, (_, a, b, c, d) in LAYOUT.items()}


def ajustar(texto: str, largura: float, altura: float) -> tuple[str, float]:
    """Cabe o texto na célula de `largura` mm: encolhe a altura até ALTURA_MINIMA e, abaixo disso, corta com «…».
    Largura estimada do texto = caracteres × FATOR_LARGURA × altura."""
    util = largura - 2 * FOLGA_X
    n = len(texto)
    if n == 0 or n * FATOR_LARGURA * altura <= util:
        return texto, altura
    h = util / (n * FATOR_LARGURA)
    if h >= ALTURA_MINIMA:
        return texto, h
    cabem = math.floor(util / (FATOR_LARGURA * ALTURA_MINIMA))
    return texto[: max(cabem - 1, 0)] + "…", ALTURA_MINIMA


def _sigla(edificio, pavimento_id: str) -> str:
    if not pavimento_id:
        return SIGLA_DO_EDIFICIO
    from estructo.modelo import siglas_das_ocorrencias
    tipos = {p.id: p.tipo for p in edificio.pavimentos}
    instancias = edificio.instancias()
    siglas = siglas_das_ocorrencias([tipos.get(i.pavimento_id, "Tipo") for i in instancias])
    # pavimento repetido: a sigla da primeira ocorrência (hipótese, D-342)
    return next((s for i, s in zip(instancias, siglas) if i.pavimento_id == pavimento_id), SIGLA_DO_EDIFICIO)


def _fck(edificio, folha, pavimento) -> float:
    if folha.conteudo == "Armação de fundações":
        return edificio.fck_fundacoes
    pilares = folha.conteudo == "Armação de pilares"
    if pavimento is not None:
        return edificio.fck_do_pavimento(pavimento, pilares)
    return edificio.fck_pilares if pilares else edificio.fck


def _escala(edificio, folha) -> str:
    from estructo.desenho.folha import vistas_da_folha
    escalas = {v.escala for v in vistas_da_folha(edificio, folha.id)}
    if not escalas:
        return "—"
    return f"1:{escalas.pop()}" if len(escalas) == 1 else "INDICADA"


def dados_do_carimbo(projeto, edificio, folha, criterios=None) -> dict:
    """Valor de cada campo do carimbo (texto; o título é uma lista de duas linhas, as revisões uma lista de
    (revisão, data, descrição)). «n/N» é a posição da folha na lista de emissão do edifício."""
    c = criterios or projeto.criterios_pranchas
    obra = projeto.obra
    pavimento = next((p for p in edificio.pavimentos if p.id == folha.pavimento_id), None)
    numero = next((k for k, f in enumerate(edificio.folhas, 1) if f.id == folha.id), 1)
    total = max(len(edificio.folhas), numero)
    campos_codigo = {"disciplina": c.disciplina_codigo, "pavimento": _sigla(edificio, folha.pavimento_id),
                     "numero": numero, "total": total, "formato": folha.formato}
    linhas = folha.titulo.split("\n", 1)
    if len(linhas) == 1:
        linhas.append(folha.conteudo + (f" — {pavimento.nome}" if pavimento is not None else ""))
    # o histórico da folha (P.7g), com a revisão gerada ao atualizar e ainda não emitida; a primeira linha diz «Emissão
    # inicial da prancha» (pedido de 07/11/2026). Folha emitida antes da P.7g, sem histórico: só a última revisão
    revisoes = [(r.rotulo, r.data, r.descricao) for r in getattr(folha, "revisoes", [])]
    if not revisoes and folha.revisao >= 0:
        revisoes.append((folha.rotulo_revisao, folha.data_emissao, "Emissão inicial da prancha" if folha.revisao == 0 else "Revisão"))
    local = "/".join(x for x in (obra.cidade, obra.uf) if x)
    return {
        "obra": obra.nome, "cliente": obra.cliente, "local": local, "autores": ", ".join(obra.autores),
        "titulo": linhas, "escala": _escala(edificio, folha), "data": folha.data_emissao,
        "fck": f"fck = {_fck(edificio, folha, pavimento):g} MPa", "formato": folha.formato,
        "folha": f"{numero}/{total}", "codigo": c.modelo_codigo.format(**campos_codigo),
        "revisao": folha.rotulo_revisao, "revisoes": revisoes,
    }


def _linhas_das_celulas(rets) -> list[tuple]:
    """Arestas das células sem repetir (as vizinhas dividem lado: cada aresta é cortada nos vértices das outras)."""
    xs = sorted({round(v, 6) for r in rets for v in (r[0], r[2])})
    ys = sorted({round(v, 6) for r in rets for v in (r[1], r[3])})
    segmentos = set()
    for r in rets:
        r = tuple(round(v, 6) for v in r)
        for y in (r[1], r[3]):
            cortes = [x for x in xs if r[0] <= x <= r[2]]
            segmentos |= {((a, y), (b, y)) for a, b in zip(cortes, cortes[1:])}
        for x in (r[0], r[2]):
            cortes = [y for y in ys if r[1] <= y <= r[3]]
            segmentos |= {((x, a), (x, b)) for a, b in zip(cortes, cortes[1:])}
    # junta os pedaços contíguos da mesma reta: cada aresta sai uma vez e inteira
    horizontais: dict[float, list] = {}
    verticais: dict[float, list] = {}
    for (a, b) in segmentos:
        if a[1] == b[1]:
            horizontais.setdefault(a[1], []).append((a[0], b[0]))
        else:
            verticais.setdefault(a[0], []).append((a[1], b[1]))
    saida = []
    for fixo, trechos, horizontal in ([(y, t, True) for y, t in horizontais.items()]
                                      + [(x, t, False) for x, t in verticais.items()]):
        trechos.sort()
        ini, fim = trechos[0]
        for a, b in trechos[1:] + [(math.inf, math.inf)]:
            if a <= fim + 1e-9:
                fim = max(fim, b)
                continue
            saida.append(((ini, fixo), (fim, fixo)) if horizontal else ((fixo, ini), (fixo, fim)))
            ini, fim = a, b
    return sorted(saida)


def desenhar(papel, dados: dict, criterios=None) -> list[ElementoCarimbo]:
    """Linhas e textos do carimbo no papel (mm)."""
    from estructo.modelo.pranchas import CriteriosPranchas
    c = criterios or CriteriosPranchas()
    cel = celulas(papel)
    x0, y0, x1, y1 = papel.carimbo
    sx, sy = (x1 - x0) / LARGURA_BASE, (y1 - y0) / ALTURA_BASE
    rets = list(cel.values())
    # linhas da tabela de revisões: a do cabeçalho e as das revisões, de cima para baixo, até o pé da célula
    rx0, ry0, rx1, ry1 = cel["revisoes"]
    topo_tabela = ry1 - ALTURA_ROTULO - 2.0
    n_linhas = max(int((topo_tabela - ry0 + 1e-9) // (LINHA_REVISAO * sy)), 1)
    passo = (topo_tabela - ry0) / n_linhas          # as linhas enchem a célula até o pé
    for k in range(n_linhas):
        for _, a, b in COLUNAS_REVISOES:
            rets.append((x0 + a * sx, topo_tabela - (k + 1) * passo, x0 + b * sx, topo_tabela - k * passo))
    saida = [ElementoCarimbo("linha", [a, b]) for a, b in _linhas_das_celulas(rets)]

    def texto(campo, valor, x, y, largura, altura, rotulo=False):
        t, h = ajustar(valor, largura, altura)
        if t:
            saida.append(ElementoCarimbo("texto", [(x, y)], t, h, campo, rotulo))

    for campo, (rotulo, *_r) in LAYOUT.items():
        a, b, cx, d = cel[campo]
        texto(campo, rotulo, a + FOLGA_X, d - 1.0 - ALTURA_ROTULO, cx - a, ALTURA_ROTULO, rotulo=True)
        if campo == "revisoes":
            continue
        if campo == "titulo":
            h = c.altura_titulo_carimbo
            for k, linha in enumerate(dados["titulo"][:2]):
                texto(campo, linha, a + FOLGA_X, b + FOLGA_Y + (1 - k) * (h + 2.0), cx - a, h)
        else:
            texto(campo, str(dados.get(campo, "")), a + FOLGA_X, b + FOLGA_Y, cx - a, c.altura_texto_carimbo)
    # cabeçalho e linhas da tabela de revisões (as mais recentes em cima)
    h = min(c.altura_texto_carimbo, passo - 2.0)
    linhas = [tuple(n for n, _, _ in COLUNAS_REVISOES)] + list(reversed(dados.get("revisoes", [])))[: n_linhas - 1]
    for k, linha in enumerate(linhas):
        base = topo_tabela - (k + 1) * passo + (passo - h) / 2
        for valor, (_, a, b) in zip(linha, COLUNAS_REVISOES):
            texto("revisoes", str(valor), x0 + a * sx + FOLGA_X, base, (b - a) * sx, h)
    return saida
