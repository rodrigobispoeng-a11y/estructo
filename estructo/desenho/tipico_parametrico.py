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
    (a importação recusa troca que não achou nada: o modelo mudou). Troca com 3º elemento, `(x0, y0, x1, y1)` nas
    coordenadas do detalhe, só vale para o texto com o ponto de inserção dentro dela (P.6h8d: o mesmo texto em dois
    lugares com valores diferentes, como a carga de trabalho de cada linha de tirantes)."""
    achados = {t[0]: 0 for t in trocas}
    for a in detalhe.anotacoes:
        cota = a.tipo in ("Cota linear", "Cota alinhada")
        if cota:
            # P.6h8d: a cota do modelo também troca (o texto dela; «=<>», a medida viva, que mede o desenho do
            # modelo e não o projeto): só por texto inteiro
            original = a.texto or "<>"
            for t in trocas:
                if not t[0].startswith("=") or original != t[0][1:]:
                    continue
                if len(t) > 2 and t[2] is not None:
                    x0, y0, x1, y1 = t[2]
                    if not (x0 <= a.pontos[0][0] <= x1 and y0 <= a.pontos[0][1] <= y1):
                        continue
                a.texto = t[1]
                achados[t[0]] += 1
                break
            continue
        if a.tipo != "Texto" or not a.texto:
            continue
        for t in trocas:
            antes, depois = t[0], t[1]
            if len(t) > 2 and t[2] is not None:
                x0, y0, x1, y1 = t[2]
                x, y = a.pontos[0]
                if not (x0 <= x <= x1 and y0 <= y <= y1):
                    continue
            if antes.startswith("="):                       # «=TEXTO»: só o texto inteiro («VAR» sozinho)
                if a.texto.strip() == antes[1:]:
                    a.texto = depois
                    achados[antes] += 1
            elif antes in a.texto:
                a.texto = a.texto.replace(antes, depois)
                achados[antes] += 1
    return achados


def _blocos_de_texto(detalhe: dt.DetalheTipico, blocos) -> dict[str, float]:
    """P.6h8d: cada bloco {"campo", "caixa"} (coordenadas do detalhe) troca os textos com a inserção dentro da caixa
    (um parágrafo do modelo, como a «solução para o trecho» ou a sequência de escavação) por um texto só, «{CAMPO}»,
    no lugar da primeira linha; o valor do campo desce linha a linha (`preencher`), com a entrelinha do modelo.
    Devolve {campo: {"passo": entrelinha em m, "linhas": linhas do parágrafo do modelo}}."""
    descem = {}
    for b in blocos:
        x0, y0, x1, y1 = b["caixa"]
        dentro = [a for a in detalhe.anotacoes if a.tipo == "Texto" and a.texto
                  and x0 <= a.pontos[0][0] <= x1 and y0 <= a.pontos[0][1] <= y1]
        if not dentro:
            raise ValueError(f"bloco {b['campo']}: nenhum texto do modelo na caixa")
        dentro.sort(key=lambda a: (-a.pontos[0][1], a.pontos[0][0]))
        ys = sorted({round(a.pontos[0][1], 6) for a in dentro}, reverse=True)
        primeira = dentro[0]
        passo = (ys[0] - ys[1]) if len(ys) > 1 else ENTRELINHA * float(primeira.altura_texto or 2.5) * detalhe.escala / 1000.0
        x_esq = min(a.pontos[0][0] for a in dentro if abs(a.pontos[0][1] - ys[0]) < 1e-6)
        ids = {id(a) for a in dentro[1:]}
        _tirar_anotacoes(detalhe, ids)
        h_m = float(primeira.altura_texto or 2.5) * detalhe.escala / 1000.0
        if passo > 0 and passo < ENTRELINHA * h_m - EPS:
            # entrelinha do modelo menor que a do texto (no DET-TIRANTES, 25 cm para letra de 25 cm: as linhas se
            # encostam): a letra diminui para caber na entrelinha, o parágrafo fica do tamanho do modelo
            primeira.altura_texto = passo / ENTRELINHA * 1000.0 / detalhe.escala
        primeira.texto = "{" + b["campo"] + "}"
        primeira.pontos = [(x_esq, primeira.pontos[0][1])] + list(primeira.pontos[1:])
        n_linhas = round((ys[0] - ys[-1]) / passo) + 1 if passo > 0 else len(ys)
        descem[b["campo"]] = {"passo": passo, "linhas": int(n_linhas)}
    return descem


def _tirar_anotacoes(detalhe: dt.DetalheTipico, ids: set) -> None:
    """Tira anotações (por id do objeto) mantendo `nivel_objetos` (primitivas, anotações, ferros) alinhado."""
    if not ids:
        return
    np_ = len(detalhe.primitivas)
    fica = [k for k, a in enumerate(detalhe.anotacoes) if id(a) not in ids]
    if detalhe.nivel_objetos:
        niv = detalhe.nivel_objetos
        detalhe.nivel_objetos = niv[:np_] + [niv[np_ + k] for k in fica] + niv[np_ + len(detalhe.anotacoes):]
    detalhe.anotacoes = [detalhe.anotacoes[k] for k in fica]


COR_CINZA_CLARO = "#C0C0C0"  # cor 9 do CAD, a do EPS da treliçada (camada BLOCOEPS)
NIVEL_CINZA_CLARO = "Enchimento: hachura cinza clara do modelo"


def de_regiao_dxf(origem, caixa, nome: str, categoria: str, escala: int, unidade: str = "cm", trocas=(),
                  tabelas=(), descricao: str = "", cinza_claro=(), condicionais=(), blocos=(),
                  estacas_planta=(), alturas=()) -> dt.DetalheTipico:
    """O detalhe típico paramétrico de uma região do DXF: as entidades inteiras dentro de `caixa` = (x0, y0, x1, y1),
    nas unidades do desenho (as que cruzam a borda, como a moldura, ficam de fora). `trocas`: [(texto do modelo,
    texto com campo)]. `tabelas`: [{"nome", "colunas": [x...], "y_dados": y da linha de baixo do cabeçalho,
    "linhas_modelo": linhas de dados do modelo, "altura_linha", "altura_texto_mm", "mesclar_primeira": bool,
    "x_desloca": (x0, x1) da faixa que desce junto}] nas unidades do desenho. `cinza_claro`: [(x0, y0, x1, y1)] onde a
    hachura sólida do modelo fica cinza claro (pedido do Eng. Rodrigo, 27/11/2026: o arrasamento das estacas vinha
    preto, «deixe hachura cinza clara»); as pontas de seta fora dessas caixas continuam pretas. `condicionais`:
    [{"campo", "valores", "caixa": (x0, y0, x1, y1), "sobe"}]: o que está inteiro na caixa só fica quando o campo tem um
    dos valores (pedido de 27/11/2026: o preenchimento entre as estacas «varia se é estaca espaçada, justaposta ou
    secante»); quando sai, o que está abaixo da caixa, na faixa x dela, sobe `sobe` (unidades do desenho). Uma troca
    pode ter caixa: `(antes, depois, (x0, y0, x1, y1))`, só para os textos dentro dela. `blocos`: [{"campo", "caixa"}]:
    o parágrafo do modelo na caixa vira um campo que desce linha a linha (`_blocos_de_texto`). `estacas_planta`:
    [{"caixa", "y", "x0", "x1", "raio"}]: fileira de estacas em planta de um croqui, redesenhada pelo passo do projeto
    (`_estacas_em_planta`). `alturas`: [{"caixa", "altura_mm"}]: os textos com a inserção na caixa passam a essa
    altura de papel, cada linha mantendo o centro (pedido de 28/11/2026: cabeçalho da tabela do item 4 com 3 mm)."""
    import ezdxf
    from estructo.desenho.caixa_ezdxf import bbox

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
    def _cx(c):
        return None if c is None else ((c[0] - x0) * u, (c[1] - y0) * u, (c[2] - x0) * u, (c[3] - y0) * u)
    for al in alturas:
        cx0, cy0, cx1, cy1 = _cx(al["caixa"])
        for a in detalhe.anotacoes:
            if a.tipo == "Texto" and a.texto and cx0 <= a.pontos[0][0] <= cx1 and cy0 <= a.pontos[0][1] <= cy1:
                antes = float(a.altura_texto or 0.0)
                depois = float(al["altura_mm"])
                meio = LARGURA_LETRA * (antes - depois) * escala / 1000.0 * len(a.texto) / 2.0
                a.pontos = [(a.pontos[0][0] + meio, a.pontos[0][1])] + list(a.pontos[1:])
                a.altura_texto = depois
    descem = _blocos_de_texto(detalhe, [{"campo": b["campo"], "caixa": _cx(b["caixa"])} for b in blocos])
    trocas = [(t[0], t[1], _cx(t[2]) if len(t) > 2 else None) for t in trocas]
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
    fileiras = [{"caixa": list(_cx(f["caixa"])), "y": (f["y"] - y0) * u, "x0": (f["x0"] - x0) * u,
                 "x1": (f["x1"] - x0) * u, "raio": f["raio"] * u,
                 "afasta": [list(_cx(c)) for c in f.get("afasta", [])], "folga": float(f.get("folga", 0.0)) * u}
                for f in estacas_planta]
    detalhe.parametros = {"tabelas": specs, "condicionais": conds, "descem": descem, "estacas_planta": fileiras}
    return detalhe


# ------------------------------------------------------------------------------------------------- preenchimento


def campos_do_detalhe(detalhe: dt.DetalheTipico) -> set[str]:
    return {m for a in detalhe.anotacoes if a.tipo in TIPOS_COM_CAMPO and a.texto for m in CAMPO.findall(a.texto)}


TIPOS_COM_CAMPO = ("Texto", "Cota linear", "Cota alinhada")


def _caixa(o):
    from estructo.desenho import documento as dd
    return dd.caixa_objeto(o)


def _texto(objetos, nivel, texto, centro, altura_mm, escala):
    from estructo.desenho import documento as dd
    from estructo.modelo.elementos import DesenhoPlanta
    h = altura_mm * escala / 1000.0
    if "\n" in texto:                                       # célula em mais de uma linha (P.6h8d): centradas
        linhas = texto.split("\n")
        passo = ENTRELINHA * h
        for k, t in enumerate(linhas):
            _texto(objetos, nivel, t.strip(), (centro[0], centro[1] + ((len(linhas) - 1) / 2 - k) * passo),
                   altura_mm, escala)
        return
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
        if (na_tabela and p is not None and p.tipo in ("Linha", "Polilinha") and abs(c[1] - y_fim_modelo) < tol
                and c[3] > yt - tol and (p.tipo == "Polilinha" or abs(p.pontos[0][0] - p.pontos[1][0]) < EPS)):
            # vertical da grade (ou a moldura fechada, P.6h8d) que desce do cabeçalho: termina no novo fim
            p.pontos = [(x, y if y > c[1] + tol else y_fim) for x, y in p.pontos]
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


TAB = 4.0          # recuo do «\\t» no início da linha, em alturas de texto (8.1 sob o 8 no modelo da atirantada)


def _descer_linhas(o, desce: dict, escala: float) -> list:
    """P.6h8d: valor de campo de bloco (`_blocos_de_texto`) com «\\n»: a primeira linha fica no lugar e as seguintes
    descem a entrelinha do modelo cada (o parágrafo, de cima para baixo). Linha vazia deixa o espaço, salvo quando o
    valor tem mais linhas que o parágrafo do modelo (aí as vazias saem, para caber no lugar dele). «\\t» no início
    recua a linha `TAB` alturas de texto."""
    a = o.anotacao
    linhas = a.texto.split("\n")
    if len(linhas) > int(desce.get("linhas", len(linhas))):
        linhas = [t for t in linhas if t.strip()]
    passo = float(desce["passo"])
    recuo = TAB * float(a.altura_texto or 0.0) * escala / 1000.0
    nx, ny = math.sin(a.angulo or 0.0), -math.cos(a.angulo or 0.0)
    dx, dy = math.cos(a.angulo or 0.0), math.sin(a.angulo or 0.0)
    x0, y0 = a.pontos[0]
    saida = []
    for k, txt in enumerate(linhas):
        if not txt.strip():
            continue
        r = recuo * (len(txt) - len(txt.lstrip("\t")))
        c = o if k == 0 else copy.deepcopy(o)
        c.anotacao.texto = txt.strip()
        c.anotacao.pontos = [(x0 + k * passo * nx + r * dx, y0 + k * passo * ny + r * dy)] + list(a.pontos[1:])
        if k and hasattr(c, "id"):
            c.id = uuid.uuid4().hex[:12]
        if k:
            saida.append(c)
    if not linhas[0].strip():
        a.texto = ""
    return saida


def preencher(detalhe: dt.DetalheTipico, campos: dict, tabelas: dict | None = None, nome: str | None = None):
    """O `DocumentoDesenho` do detalhe com os campos trocados e as tabelas preenchidas ({nome da tabela: linhas}).
    Campo sem valor fica como está («{NOME}»), para aparecer na conferência."""
    from estructo.desenho import documento as dd
    doc = dd.de_detalhe(detalhe)
    doc.id = uuid.uuid4().hex[:12]
    doc.objetos = [copy.deepcopy(o) for o in doc.objetos]
    if nome:
        doc.nome = nome
    descem = (detalhe.parametros or {}).get("descem", {}) or {}
    novos = []
    for o in doc.objetos:
        a = o.anotacao
        if a is not None and a.tipo in TIPOS_COM_CAMPO and a.texto and "{" in a.texto:
            desce = next((descem[c] for c in CAMPO.findall(a.texto) if c in descem), None)
            a.texto = CAMPO.sub(lambda m: str(campos[m.group(1)]) if m.group(1) in campos else m.group(0), a.texto)
            if desce is not None:
                novos += _descer_linhas(o, desce, doc.escala)
    doc.objetos.extend(novos)
    _quebrar_linhas(doc)
    for cnd in (detalhe.parametros or {}).get("condicionais", []):
        if campos.get(cnd["campo"]) not in cnd["valores"]:
            _tirar(doc, cnd["caixa"], cnd["sobe"])
    for spec in (detalhe.parametros or {}).get("tabelas", []):
        if tabelas and spec["nome"] in tabelas:
            _tabela(doc, spec, tabelas[spec["nome"]])
    passo = campos.get(CAMPO_PASSO_ESTACAS)
    if passo:
        for f in (detalhe.parametros or {}).get("estacas_planta", []):
            _estacas_em_planta(doc, f, float(passo))
    return doc


CAMPO_PASSO_ESTACAS = "PASSO_ESTACAS"     # espaçamento entre eixos / diâmetro (justaposta 1, espaçada > 1, secante < 1)


def _estacas_em_planta(doc, f: dict, passo_rel: float) -> None:
    """P.6h8d (pedido do Eng. Rodrigo, 28/11/2026: «ajuste a indicação das estacas em planta»): a fileira de estacas do
    croqui sai no passo do projeto (entre eixos = passo_rel × diâmetro do desenho): os círculos do modelo na linha `y`
    entre `x0` e `x1` saem e entram outros, a partir da estaca cortada da ponta direita (o arco em `x1`, que fica)
    para a esquerda até `x0`; as chamadas que apontavam para o centro de uma estaca vão para o centro da mais próxima.
    `afasta`: caixas de chamadas (a seta «SOLO» do modelo, que aponta o solo atrás das estacas) que sobem até ficar a
    `folga` das estacas novas quando alguma delas chega mais perto que isso."""
    from estructo.desenho import documento as dd
    r, y, xa, xb = f["raio"], f["y"], f["x0"], f["x1"]
    tol = 0.05 * r
    velhos, fica = [], []
    for o in doc.objetos:
        p = o.primitiva
        if (p is not None and p.tipo == "Círculo" and abs(p.raio - r) <= tol and abs(p.pontos[0][1] - y) <= tol
                and xa - tol <= p.pontos[0][0] <= xb - r):
            velhos.append(p.pontos[0])
            nivel = o.nivel
            continue
        fica.append(o)
    if not velhos:
        return
    doc.objetos = fica
    p = 2.0 * r * passo_rel
    novos, k = [], 1
    while xb - k * p >= xa - tol:
        novos.append((xb - k * p, y))
        k += 1
    for c in novos:
        doc.objetos.append(dd.ObjetoDesenho(nivel, primitiva=dt.Primitiva("Círculo", [c], raio=r)))
    for cx0, cy0, cx1, cy1 in f.get("afasta", []):
        grupo = [o for o in doc.objetos if (c := _caixa(o)) is not None and cx0 - EPS <= c[0] and c[2] <= cx1 + EPS
                 and cy0 - EPS <= c[1] and c[3] <= cy1 + EPS]
        pts = [pt for o in grupo for q in (o.primitiva, o.anotacao) if q is not None for pt in q.pontos]
        falta = max((r + f.get("folga", 0.0) - math.dist(pt, c) for pt in pts for c in novos), default=0.0)
        if falta > 0:
            for o in grupo:
                _mover(o, falta)
    for o in doc.objetos:                                   # chamadas para o centro de uma estaca do modelo
        q = o.primitiva
        if q is None or q.tipo not in ("Linha", "Polilinha"):
            continue
        q.pontos = [min(novos, key=lambda c: math.dist(c, pt)) if any(math.dist(pt, v) <= tol for v in velhos)
                    else pt for pt in q.pontos]


__all__ = ["de_regiao_dxf", "preencher", "campos_do_detalhe", "trocar_textos", "transladar"]
