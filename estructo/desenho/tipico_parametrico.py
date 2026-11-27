"""Detalhe típico paramétrico (P.6h3b). Sem Qt.

Pedido do Eng. Rodrigo de 27/11/2026 (thread «Fluxo cortina de estacas»): «adicione os detalhes típicos e sequência
executiva», «exatamente como no modelo». O modelo é o desenho do escritório (as pranchas de cortina dele), que não vai
para o repositório (dados de cliente e material do escritório): entra na biblioteca de detalhes típicos do escritório
(`desenho.detalhes_tipicos`) pela importação de uma região do DXF (`de_regiao_dxf`), com:

- campos nos textos, «{NOME}», trocados pelos valores do projeto ao detalhar (`preencher`): o texto do modelo que muda
  de obra para obra (a faixa de estacas, a escavação, a ficha, os níveis) vira campo na importação (`trocas`);
- tabelas que crescem com os dados (`parametros["tabelas"]`): o cabeçalho fica como está no modelo; as linhas de dados
  do modelo saem e entram as do projeto, com a mesma altura de linha, as mesmas colunas e o texto centrado na célula
  (a primeira coluna mesclada nas linhas seguidas de mesmo valor, como «GERAL» no modelo); o que está abaixo da tabela
  na mesma coluna do desenho desce (ou sobe) o tanto que a tabela cresceu.

Coordenadas do detalhe em m (como `detalhes_tipicos`), com a origem no canto de baixo à esquerda da região importada.
"""
from __future__ import annotations

import copy
import math
import re
import uuid

from estructo.desenho import detalhes_tipicos as dt

EPS = 1e-4                  # m (0,1 mm do objeto): as coordenadas do DXF chegam com resíduo da conversão de unidades
LARGURA_LETRA = 0.8          # largura média da letra / altura (a mesma estimativa de `folha.caixa_ocupada`)
CAMPO = re.compile(r"\{([A-Z0-9_]+)\}")


# ------------------------------------------------------------------------------------------------- importação


def transladar(detalhe: dt.DetalheTipico, dx: float, dy: float) -> None:
    for p in detalhe.primitivas:
        p.pontos = [(x + dx, y + dy) for x, y in p.pontos]
    for a in detalhe.anotacoes:
        a.pontos = [(x + dx, y + dy) for x, y in a.pontos]
    for f in detalhe.ferros:
        f.pontos = [(x + dx, y + dy) for x, y in f.pontos]


def trocar_textos(detalhe: dt.DetalheTipico, trocas) -> dict[str, int]:
    """Troca, em cada texto, cada `antes` (trecho exato; «=TEXTO», o texto inteiro) por `depois`; devolve quantas vezes cada `antes` foi achado
    (a importação recusa troca que não achou nada: o modelo mudou)."""
    achados = {antes: 0 for antes, _ in trocas}
    for a in detalhe.anotacoes:
        if a.tipo != "Texto" or not a.texto:
            continue
        for antes, depois in trocas:
            if antes.startswith("="):                       # «=TEXTO»: só o texto inteiro («VAR» sozinho)
                if a.texto.strip() == antes[1:]:
                    a.texto = depois
                    achados[antes] += 1
            elif antes in a.texto:
                a.texto = a.texto.replace(antes, depois)
                achados[antes] += 1
    return achados


COR_CINZA_CLARO = "#C0C0C0"  # cor 9 do CAD, a do EPS da treliçada (camada BLOCOEPS)
NIVEL_CINZA_CLARO = "Enchimento: hachura cinza clara do modelo"


def de_regiao_dxf(origem, caixa, nome: str, categoria: str, escala: int, unidade: str = "cm", trocas=(),
                  tabelas=(), descricao: str = "", cinza_claro=(), condicionais=()) -> dt.DetalheTipico:
    """O detalhe típico paramétrico de uma região do DXF: as entidades inteiras dentro de `caixa` = (x0, y0, x1, y1),
    nas unidades do desenho (as que cruzam a borda, como a moldura, ficam de fora). `trocas`: [(texto do modelo,
    texto com campo)]. `tabelas`: [{"nome", "colunas": [x...], "y_dados": y da linha de baixo do cabeçalho,
    "linhas_modelo": linhas de dados do modelo, "altura_linha", "altura_texto_mm", "mesclar_primeira": bool,
    "x_desloca": (x0, x1) da faixa que desce junto}] nas unidades do desenho. `cinza_claro`: [(x0, y0, x1, y1)] onde a
    hachura sólida do modelo fica cinza claro (pedido do Eng. Rodrigo, 27/11/2026: o arrasamento das estacas vinha
    preto, «deixe hachura cinza clara»); as pontas de seta fora dessas caixas continuam pretas. `condicionais`:
    [{"campo", "valores", "caixa": (x0, y0, x1, y1), "sobe"}]: o que está inteiro na caixa só fica quando o campo tem um
    dos valores (pedido de 27/11/2026: o preenchimento entre as estacas «varia se é estaca espaçada, justaposta ou
    secante»); quando sai, o que está abaixo da caixa, na faixa x dela, sobe `sobe` (unidades do desenho)."""
    import ezdxf
    from ezdxf import bbox

    from estructo.desenho import importar_dxf_detalhe as imp
    doc = origem if hasattr(origem, "modelspace") else ezdxf.readfile(str(origem))
    x0, y0, x1, y1 = caixa
    dentro = []
    for e in doc.modelspace():
        try:
            b = bbox.extents([e])
        except Exception:                                  # entidade que o ezdxf não mede: fora
            continue
        if b.has_data and b.extmin.x >= x0 and b.extmax.x <= x1 and b.extmin.y >= y0 and b.extmax.y <= y1:
            dentro.append(e)
    detalhe, _rel = imp.importar(doc, nome, categoria, escala, unidade=unidade, entidades=dentro, no_canto=False)
    u = imp.METROS_POR_UNIDADE[unidade]
    transladar(detalhe, -x0 * u, -y0 * u)
    claras = set()
    for cx0, cy0, cx1, cy1 in cinza_claro:
        a0, b0, a1, b1 = (cx0 - x0) * u, (cy0 - y0) * u, (cx1 - x0) * u, (cy1 - y0) * u
        for k, a in enumerate(detalhe.anotacoes):
            if (a.tipo == "Hachura" and a.padrao_hachura == "Sólida"
                    and all(a0 <= x <= a1 and b0 <= y <= b1 for x, y in a.pontos)):
                a.cor = COR_CINZA_CLARO
                claras.add(k)
    if claras:
        # num nível de categoria «enchimentos» (`saida_folha.categoria_do_nivel`): no DXF a camada e a cor 9 dos
        # enchimentos dos critérios, no PDF cinza claro e por baixo das linhas, como o EPS da treliçada
        niveis = detalhe.niveis or [[1, "Geral"]]
        base = detalhe.nivel_objetos or [1] * (len(detalhe.primitivas) + len(detalhe.anotacoes) + len(detalhe.ferros))
        n_clara = max(n for n, _ in niveis) + 1
        detalhe.niveis = [list(n) for n in niveis] + [[n_clara, NIVEL_CINZA_CLARO]]
        np_ = len(detalhe.primitivas)
        detalhe.nivel_objetos = [n_clara if np_ <= i < np_ + len(detalhe.anotacoes) and i - np_ in claras else n
                                 for i, n in enumerate(base)]
    achados = trocar_textos(detalhe, trocas)
    faltam = [antes for antes, n in achados.items() if n == 0]
    if faltam:
        raise ValueError(f"{nome}: textos do modelo não achados: {faltam}")
    specs = []
    for t in tabelas:
        s = dict(t)
        s["colunas"] = [(x - x0) * u for x in t["colunas"]]
        s["y_dados"] = (t["y_dados"] - y0) * u
        s["altura_linha"] = t["altura_linha"] * u
        s["x_desloca"] = [(x - x0) * u for x in t.get("x_desloca", (t["colunas"][0], t["colunas"][-1]))]
        specs.append(s)
    conds = []
    for cnd in condicionais:
        cx0, cy0, cx1, cy1 = cnd["caixa"]
        conds.append({"campo": cnd["campo"], "valores": list(cnd["valores"]),
                      "caixa": [(cx0 - x0) * u, (cy0 - y0) * u, (cx1 - x0) * u, (cy1 - y0) * u],
                      "sobe": float(cnd.get("sobe", 0.0)) * u})
    detalhe.descricao = descricao
    detalhe.parametros = {"tabelas": specs, "condicionais": conds}
    return detalhe


# ------------------------------------------------------------------------------------------------- preenchimento


def campos_do_detalhe(detalhe: dt.DetalheTipico) -> set[str]:
    return {m for a in detalhe.anotacoes if a.tipo == "Texto" and a.texto for m in CAMPO.findall(a.texto)}


def _caixa(o):
    from estructo.desenho import documento as dd
    return dd.caixa_objeto(o)


def _texto(objetos, nivel, texto, centro, altura_mm, escala):
    from estructo.desenho import documento as dd
    from estructo.modelo.elementos import DesenhoPlanta
    h = altura_mm * escala / 1000.0
    w = LARGURA_LETRA * h * len(texto)
    objetos.append(dd.ObjetoDesenho(nivel, anotacao=DesenhoPlanta(
        tipo="Texto", pontos=[(centro[0] - w / 2, centro[1] - h / 2)], texto=texto, altura_texto=altura_mm)))


def _linha(objetos, nivel, a, b):
    from estructo.desenho import documento as dd
    objetos.append(dd.ObjetoDesenho(nivel, primitiva=dt.Primitiva("Linha", [tuple(a), tuple(b)])))


def _mover(o, dy):
    if o.primitiva is not None:
        o.primitiva.pontos = [(x, y + dy) for x, y in o.primitiva.pontos]
    if o.anotacao is not None:
        o.anotacao.pontos = [(x, y + dy) for x, y in o.anotacao.pontos]
    if o.ferro is not None:
        o.ferro.pontos = [(x, y + dy) for x, y in o.ferro.pontos]


def _tirar(doc, caixa, sobe: float) -> None:
    """Tira o que está inteiro na caixa; o que está abaixo dela, na faixa x dela, sobe `sobe`."""
    x0, y0, x1, y1 = caixa
    fica = []
    for o in doc.objetos:
        c = _caixa(o)
        if c is not None and x0 - EPS <= c[0] and c[2] <= x1 + EPS:
            if y0 - EPS <= c[1] and c[3] <= y1 + EPS:
                continue
            if sobe and c[3] <= y0 + EPS:
                _mover(o, sobe)
        fica.append(o)
    doc.objetos = fica


def _tabela(doc, spec: dict, linhas: list[list[str]]) -> None:
    """Troca as linhas de dados do modelo pelas `linhas` (ver o cabeçalho do módulo)."""
    cols, yt, h = spec["colunas"], spec["y_dados"], spec["altura_linha"]
    xa, xb = cols[0], cols[-1]
    y_fim_modelo = yt - int(spec["linhas_modelo"]) * h
    y_fim = yt - max(1, len(linhas)) * h
    dy = y_fim - y_fim_modelo
    tol = 0.05 * h                                           # as medidas da configuração vêm arredondadas do desenho
    nivel = next((o.nivel for o in doc.objetos if o.primitiva is not None), 1)
    fica = []
    for o in doc.objetos:
        c = _caixa(o)
        if c is None:
            fica.append(o)
            continue
        na_tabela = xa - tol <= c[0] and c[2] <= xb + tol
        if na_tabela and c[3] < yt - tol and c[1] >= y_fim_modelo - tol:
            continue                                         # dado do modelo (textos e linhas): sai
        p = o.primitiva
        if (na_tabela and p is not None and p.tipo == "Linha" and abs(p.pontos[0][0] - p.pontos[1][0]) < EPS
                and abs(c[1] - y_fim_modelo) < tol):
            # vertical da grade que desce do cabeçalho: termina no novo fim
            p.pontos = [(x, y if y > c[1] + EPS else y_fim) for x, y in p.pontos]
        elif c[3] <= y_fim_modelo + tol and spec["x_desloca"][0] - tol <= c[0] and c[2] <= spec["x_desloca"][1] + tol:
            _mover(o, dy)                                    # o que vem abaixo da tabela, na mesma faixa
        fica.append(o)
    doc.objetos = fica
    alt = float(spec.get("altura_texto_mm", 2.5))
    mesclar = bool(spec.get("mesclar_primeira", False))
    k = 0
    while k < len(linhas):
        fim = k + 1
        while mesclar and fim < len(linhas) and linhas[fim][0] == linhas[k][0]:
            fim += 1
        y_topo, y_base = yt - k * h, yt - fim * h
        _texto(doc.objetos, nivel, linhas[k][0], ((cols[0] + cols[1]) / 2, (y_topo + y_base) / 2), alt, doc.escala)
        for j in range(k, fim):
            yj = yt - (j + 1) * h
            # a linha de baixo da linha j: inteira no fim do grupo, sem a 1ª coluna dentro do grupo mesclado
            _linha(doc.objetos, nivel, (cols[0] if j == fim - 1 else cols[1], yj), (xb, yj))
            for c, valor in enumerate(linhas[j][1:], start=1):
                if c + 1 < len(cols):
                    _texto(doc.objetos, nivel, valor, ((cols[c] + cols[c + 1]) / 2, yj + h / 2), alt, doc.escala)
        k = fim


ENTRELINHA = 1.6   # × altura do texto (espaçamento de linhas do MTEXT do CAD)


def _quebrar_linhas(doc):
    """Valor de campo com «\\n» vira textos empilhados: a última linha fica no lugar do texto do modelo (junto da linha
    de nível) e as anteriores sobem (pedido do Eng. Rodrigo, 27/11/2026: «quebre o texto em duas linhas»)."""
    novos = []
    for o in doc.objetos:
        a = o.anotacao
        if a is None or a.tipo != "Texto" or not a.texto or "\n" not in a.texto:
            continue
        linhas = a.texto.split("\n")
        a.texto = linhas[-1]
        passo = ENTRELINHA * float(a.altura_texto or 0.0) * doc.escala / 1000.0
        nx, ny = -math.sin(a.angulo or 0.0), math.cos(a.angulo or 0.0)
        x0, y0 = a.pontos[0]
        for k, txt in enumerate(reversed(linhas[:-1]), start=1):
            c = copy.deepcopy(o)
            c.anotacao.texto = txt
            c.anotacao.pontos = [(x0 + k * passo * nx, y0 + k * passo * ny)] + list(a.pontos[1:])
            if hasattr(c, "id"):
                c.id = uuid.uuid4().hex[:12]
            novos.append(c)
    doc.objetos.extend(novos)


def preencher(detalhe: dt.DetalheTipico, campos: dict, tabelas: dict | None = None, nome: str | None = None):
    """O `DocumentoDesenho` do detalhe com os campos trocados e as tabelas preenchidas ({nome da tabela: linhas}).
    Campo sem valor fica como está («{NOME}»), para aparecer na conferência."""
    from estructo.desenho import documento as dd
    doc = dd.de_detalhe(detalhe)
    doc.id = uuid.uuid4().hex[:12]
    doc.objetos = [copy.deepcopy(o) for o in doc.objetos]
    if nome:
        doc.nome = nome
    for o in doc.objetos:
        a = o.anotacao
        if a is not None and a.tipo == "Texto" and a.texto and "{" in a.texto:
            a.texto = CAMPO.sub(lambda m: str(campos[m.group(1)]) if m.group(1) in campos else m.group(0), a.texto)
    _quebrar_linhas(doc)
    # as caixas e as tabelas estão nas coordenadas do modelo: o que já subiu por uma região tirada antes (na faixa x
    # dela e abaixo dela) leva junto a caixa ou a tabela seguinte, em qualquer ordem (D-601 (a): o detalhe da ligação
    # das vigas sai na balanço e o corte AA, o corte genérico e o método executivo, com a tabela, sobem)
    subidas: list[tuple[float, float, float, float]] = []

    def _subiu(xa: float, xb: float, y: float) -> float:
        return sum(s for a, b, y0, s in subidas if a - EPS <= xa and xb <= b + EPS and y <= y0 + EPS)

    for cnd in (detalhe.parametros or {}).get("condicionais", []):
        if campos.get(cnd["campo"]) not in cnd["valores"]:
            x0, y0, x1, y1 = cnd["caixa"]
            dy = _subiu(x0, x1, y1)
            _tirar(doc, (x0, y0 + dy, x1, y1 + dy), cnd["sobe"])
            if cnd["sobe"]:
                subidas.append((x0, x1, y0, cnd["sobe"]))
    for spec in (detalhe.parametros or {}).get("tabelas", []):
        if tabelas and spec["nome"] in tabelas:
            dy = _subiu(spec["x_desloca"][0], spec["x_desloca"][1], spec["y_dados"])
            _tabela(doc, dict(spec, y_dados=spec["y_dados"] + dy), tabelas[spec["nome"]])
    return doc


__all__ = ["de_regiao_dxf", "preencher", "campos_do_detalhe", "trocar_textos", "transladar"]
