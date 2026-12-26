"""Chamada de detalhe ampliado nas folhas de emissão (pedido do Eng. Rodrigo de 04/12/2026 18h58–19h02 Cuiabá). Sem Qt.

No editor da folha, o engenheiro desenha um retângulo numa região de um desenho da folha (planta de fôrmas, detalhe de
armadura) e cria a chamada: a região fica marcada no desenho original e o detalhe ampliado entra na mesma folha, no
lugar livre mais perto do original, como um desenho próprio que se move à vontade. Serve para regiões congestionadas:
no ampliado se acrescentam cotas, notas e hachuras.

- O ampliado é um documento do projeto (`tipo` «ampliado_formas» ou «ampliado_armaduras», pela tabela de camadas do
  original) que guarda em `aplicacao` o id do original, a região (m do documento, as mesmas coordenadas do original) e
  o número da chamada. O traçado do original NÃO é copiado: o desenho é vivo (o original muda, o ampliado muda junto)
  e não há ferro em duplicidade (os ferros do original continuam só nele; a relação do aço conta os objetos, e o
  ampliado só tem anotações). O mesmo desenho continua sem entrar duas vezes nas folhas.
- Escala: a do original dividida pela ampliação dos critérios de pranchas (`ampliacao_chamada`, 2 por padrão:
  1:50 → 1:25), na escala usual mais próxima sem ampliar menos; a janela deixa trocar.
- Desenho (NBR 10067, detalhe ampliado: a região circundada por linha estreita contínua e identificada; o detalhe com
  a mesma identificação e a escala): no original, o retângulo da região em linha estreita contínua com «DETALHE n»
  acima do canto esquerdo (e «VER FOLHA …» quando o ampliado está em outra folha); no ampliado, o traçado do original
  recortado na região (XCLIP), o mesmo retângulo como limite e, embaixo, «DETALHE n» (4 mm, sublinhado, regra de
  27/11/2026) e «ESCALA 1:N» (2 mm, sem negrito). Os textos do original mantêm a altura impressa no ampliado
  (hipótese D-1100: como nas vistas ampliadas dos CADs, a anotação não cresce com a escala).
"""
from __future__ import annotations

import math

from estructo.desenho import detalhes_tipicos as dt
from estructo.desenho import documento as dd

APLICACAO = "detalhe_ampliado"
TIPOS = {"formas": "ampliado_formas", "armaduras": "ampliado_armaduras"}
NIVEL_LIMITE, NIVEL_TITULO, NIVEL_ESCALA, NIVEL_ANOTACOES = 1, 124, 7, 3
NOME_NIVEL_LIMITE = "Limite do detalhe"
# linha de interrupção do ampliado (pedido do Eng. Rodrigo, 04/12/2026 19h37 Cuiabá: «linhas de interrupção cinza
# médio»): NBR 8403, linha de ruptura longa = contínua estreita com zigue-zague, posto onde o desenho cruza o limite
COR_RUPTURA = 8                       # ACI 8, cinza médio
CAMADA_RUPTURA = "INTERRUPCAO"        # camada própria: a folha (PDF e tela) deixa esta com a cor dela
ZIGUE_MM = (4.0, 2.5)                 # largura e altura (para cada lado) do zigue-zague, mm de papel
JUNTAR_CRUZAMENTOS_MM = 15.0          # cruzamentos mais perto que isto (mm de papel) ganham um zigue-zague só
MARGEM_RUPTURA_MM = 1.0               # o zigue-zague não começa no canto
ALTURA_TITULO_MM = 4.0                 # regra de 27/11/2026 (titulos.TITULO_DETALHE_MM): «DET. A - …» e a letra
ALTURA_ESCALA_MM = 2.5                 # «1:25» embaixo da linha do título e o número da folha no círculo
ALTURA_CHAMADA_MM = 2.0                # «VER FOLHA …» (não usado no padrão do escritório; reservado)
RAIO_TITULO_MM = 6.0                   # o círculo do título (letra em cima, número da folha embaixo)
HEXAGONO_MM = (13.0, 10.0)             # largura (pontas à esquerda e à direita) × altura do hexágono da planta
AFASTAMENTO_HEXAGONO_MM = (9.0, 7.0)   # do canto da região ao hexágono (linha de chamada inclinada)
SETA_MM = (3.0, 1.0)                   # comprimento × largura da ponta da linha de chamada
AFASTAMENTO_MM = 1.5                   # texto × linha (regra de 22/11/2026: texto nunca colado na linha)
TAMANHO_MINIMO_MM = 5.0                # menor lado da região, mm de papel na escala do original
AMPLIACAO_PADRAO = 2.0
ESCALAS_USUAIS = (1, 2, 5, 10, 15, 20, 25, 50, 75, 100, 125, 150, 200, 250, 500, 1000)
PASSO_LUGAR_MM = 5.0


# --- leitura ---------------------------------------------------------------------------------------------------------
def e_ampliado(doc) -> bool:
    return (getattr(doc, "aplicacao", None) or {}).get("tipo") == APLICACAO


def origem_id(doc) -> str:
    return str((doc.aplicacao or {}).get("origem", "")) if e_ampliado(doc) else ""


def regiao(doc) -> tuple[float, float, float, float]:
    return tuple(float(v) for v in doc.aplicacao["regiao"])


def numero(doc) -> int:
    return int(doc.aplicacao.get("numero", 0))


def letra(n: int) -> str:
    """A, B, …, Z, AA, AB… (a identificação do detalhe, padrão do escritório: «DET. A»)."""
    saida = ""
    n = int(n)
    while n > 0:
        n, r = divmod(n - 1, 26)
        saida = chr(65 + r) + saida
    return saida or "A"


def descricao(doc) -> str:
    return str((doc.aplicacao or {}).get("descricao", "")) if e_ampliado(doc) else ""


def numero_da_folha(edificio, folha_id: str) -> str:
    """O número da folha como no carimbo (a ordem na lista de emissão, três algarismos: «006»); "" sem folha."""
    inicio = max(int(getattr(edificio, "primeira_folha", 1) or 1), 1)        # 17/12/2026, como o carimbo
    k = next((i for i, f in enumerate(getattr(edificio, "folhas", []), inicio) if f.id == folha_id), None)
    return f"{k:03d}" if k is not None else ""


def ampliados_de(edificio, documento_id: str) -> list:
    """Os ampliados que têm o documento como original, pelo número. EM.15 (14/12/2026): pelo campo `aplicacao` sem
    montar os outros documentos (no processo da emissão, a 1ª folha montava todos para achar as chamadas). GD.14
    (14/12/2026): na `folha.memoria`, os de todos os originais numa passada só por operação (a chave de cada desenho
    da folha perguntava por todos)."""
    from estructo.desenho import folha as fl
    from estructo.modelo.documentos_sob_demanda import campo_do_item, itens_crus
    lista = getattr(edificio, "documentos", [])
    m = fl._guardado()
    if m is None or not documento_id:
        from estructo.modelo.documentos_sob_demanda import documentos_onde

        def do_original(aplicacao) -> bool:
            return isinstance(aplicacao, dict) and aplicacao.get("tipo") == APLICACAO \
                and str(aplicacao.get("origem", "")) == documento_id
        return sorted(documentos_onde(lista, "aplicacao", do_original), key=numero)
    chave = ("ampliados", id(edificio))
    g = m.get(chave)
    if g is None or g[0] is not lista or g[1] != len(lista):
        por_origem: dict = {}
        for k, x in enumerate(itens_crus(lista)):
            a = campo_do_item(x, "aplicacao")
            if isinstance(a, dict) and a.get("tipo") == APLICACAO:
                o = str(a.get("origem", ""))
                if o:
                    por_origem.setdefault(o, []).append(lista[k])
        g = m[chave] = (lista, len(lista), {k: sorted(v, key=numero) for k, v in por_origem.items()})
    return list(g[2].get(documento_id, ()))


def proximo_numero(edificio) -> int:
    return 1 + max((numero(d) for d in getattr(edificio, "documentos", []) if e_ampliado(d)), default=0)


def escala_ampliada(escala_original: int, ampliacao: float = AMPLIACAO_PADRAO) -> int:
    """1:N do ampliado: N/ampliação, ou a escala usual mais próxima abaixo dela (amplia pelo menos o pedido; 1:75 com 2
    → 1:25). Sem escala usual abaixo, o inteiro mais próximo (mínimo 1)."""
    alvo = escala_original / max(float(ampliacao), 1.0)
    usuais = [e for e in ESCALAS_USUAIS if e <= alvo + 1e-9]
    return usuais[-1] if usuais else max(1, round(alvo))


# --- o documento -----------------------------------------------------------------------------------------------------
def _txt(texto, x, y, altura_mm, nivel):
    from estructo.modelo.elementos import DesenhoPlanta
    return dd.ObjetoDesenho(nivel, anotacao=DesenhoPlanta(tipo="Texto", pontos=[(x, y)], texto=texto,
                                                          altura_texto=altura_mm))


def _retangulo(r) -> dt.Primitiva:
    x0, y0, x1, y1 = r
    return dt.Primitiva("Polilinha", [(x0, y0), (x1, y0), (x1, y1), (x0, y1)], fechada=True)


def titulo(n: int, desc: str = "") -> str:
    """«DET. A - DESCRIÇÃO» (pedido do Eng. Rodrigo, 04/12/2026 19h16 Cuiabá); sem descrição, «DET. A»."""
    d = " ".join(str(desc or "").split()).upper()
    return f"DET. {letra(n)}" + (f" - {d}" if d else "")


def _centrado(texto, cx, base, altura_mm, m, nivel):
    from estructo.desenho import fonte_romans as fr
    return _txt(texto, cx - fr.largura_do_texto(texto, altura_mm) * m / 2, base, altura_mm, nivel)


def documento_ampliado(original, reg, escala: int, n: int, desc: str = "", folha: str = "") -> dd.DocumentoDesenho:
    """O documento do ampliado da região `reg` (m do original) do documento `original`, na escala 1:`escala`: o limite
    da região e, embaixo à esquerda, o título do escritório (imagem do Eng. Rodrigo de 04/12/2026): círculo cortado
    ao meio pela linha do título, com a letra em cima e o número da folha (`folha`, «006») embaixo; à direita, sobre a
    linha, «DET. A - DESCRIÇÃO» (4 mm) e, embaixo dela, «1:25». A folha se acerta na saída (`folha_no_titulo`)."""
    from estructo.desenho import fonte_romans as fr
    x0, y0, x1, y1 = (float(v) for v in reg)
    if not (x1 > x0 and y1 > y0):
        raise ValueError("região vazia")
    tabela = dd.TIPOS_DOCUMENTO.get(original.tipo, ("formas", ""))[0]
    m = escala / 1000.0                                # m do documento por mm de papel
    doc = dd.DocumentoDesenho(
        tipo=TIPOS.get(tabela, TIPOS["formas"]), nome=f"Det. {letra(n)} ({original.nome})", escala=int(escala),
        pavimento_id=getattr(original, "pavimento_id", ""),
        niveis=[dd.NivelDesenho(NIVEL_LIMITE, NOME_NIVEL_LIMITE), dd.NivelDesenho(NIVEL_TITULO, "Título"),
                dd.NivelDesenho(NIVEL_ESCALA, "Textos"), dd.NivelDesenho(NIVEL_ANOTACOES, "Cotas e notas")])
    limite = dd.ObjetoDesenho(NIVEL_LIMITE, primitiva=_retangulo((x0, y0, x1, y1)))
    r = RAIO_TITULO_MM * m
    cx, cy = x0 + r, y0 - 5.0 * m - r
    circulo = dd.ObjetoDesenho(NIVEL_ESCALA, primitiva=dt.Primitiva("Círculo", [(cx, cy)], raio=r))
    rotulo = titulo(n, desc)
    xt = cx + r + 1.5 * m
    fim = xt + fr.largura_do_texto(rotulo, ALTURA_TITULO_MM) * m + 2.0 * m
    linha = dd.ObjetoDesenho(NIVEL_ESCALA, primitiva=dt.Primitiva("Polilinha", [(cx - r, cy), (fim, cy)]))
    a = _centrado(letra(n), cx, cy + 1.2 * m, ALTURA_TITULO_MM, m, NIVEL_TITULO)
    f = _centrado(folha or "000", cx, cy - 1.2 * m - ALTURA_ESCALA_MM * m, ALTURA_ESCALA_MM, m, NIVEL_ESCALA)
    t = _txt(rotulo, xt, cy + 1.2 * m, ALTURA_TITULO_MM, NIVEL_TITULO)
    e = _txt(f"1:{int(escala)}", xt, cy - 1.2 * m - ALTURA_ESCALA_MM * m, ALTURA_ESCALA_MM, NIVEL_ESCALA)
    doc.objetos = [limite, circulo, linha, a, f, t, e]
    doc.aplicacao = {"tipo": APLICACAO, "origem": original.id, "regiao": [x0, y0, x1, y1], "numero": int(n),
                     "descricao": str(desc or ""), "objetos": [o.id for o in doc.objetos], "texto_folha": f.id}
    return doc


# --- comando ---------------------------------------------------------------------------------------------------------
def _ocupados(edificio, folha, c, sem=()) -> list:
    from estructo.desenho import folha as fl
    docs = {d.id: d for d in edificio.documentos}
    saida = []
    for v in fl.vistas_da_folha(edificio, folha.id):
        r = fl.caixa_no_papel(v, docs[v.documento_id]) if v.documento_id in docs and v.id not in sem else None
        if r is not None:
            saida.append((r[0] - c.espacamento_horizontal, r[1] - c.espacamento_vertical,
                          r[2] + c.espacamento_horizontal, r[3] + c.espacamento_vertical))
    relacao = fl.caixa_da_relacao(edificio, folha, c)
    if relacao is not None:
        from estructo.desenho import relacao_prancha as rp
        col = rp.coluna(folha, c)
        saida.append((relacao[0] - c.espacamento_horizontal, col[1], col[2], relacao[3] + c.espacamento_vertical))
    return saida


def lugar_perto(edificio, folha, largura: float, altura: float, alvo: tuple[float, float], criterios=None):
    """Canto inferior esquerdo (mm) do lugar livre da folha mais perto do ponto `alvo` (o centro da região no papel):
    dentro da moldura com o afastamento, fora do carimbo, das reservas, das outras vistas (com o espaçamento dos
    critérios) e da relação do aço. None se não couber."""
    from estructo.desenho import folha as fl
    from estructo.modelo.pranchas import CriteriosPranchas
    c = criterios or CriteriosPranchas()
    p = fl.papel_da_folha(folha, c)
    ocupados = _ocupados(edificio, folha, c)
    a = c.afastamento_moldura
    x0, y0, x1, y1 = p.moldura[0] + a, p.moldura[1] + a, p.moldura[2] - a, p.moldura[3] - a
    melhor, dist = None, math.inf
    y = y0
    while y + altura <= y1 + 1e-9:
        x = x0
        while x + largura <= x1 + 1e-9:
            d = math.hypot(x + largura / 2 - alvo[0], y + altura / 2 - alvo[1])
            if d < dist:
                r = (x, y, x + largura, y + altura)
                if fl.cabe(r, p) and not any(fl._cruza(r, o) for o in ocupados):
                    melhor, dist = (x, y), d
            x += PASSO_LUGAR_MM
        y += PASSO_LUGAR_MM
    return melhor


def regiao_do_papel(vista, doc, canto_a, canto_b) -> tuple[float, float, float, float]:
    """O retângulo desenhado na folha (mm de papel, dois cantos quaisquer) em m do documento, cortado na caixa da
    vista."""
    from estructo.desenho import folha as fl
    a, b = fl.do_papel(vista, canto_a), fl.do_papel(vista, canto_b)
    r = (min(a[0], b[0]), min(a[1], b[1]), max(a[0], b[0]), max(a[1], b[1]))
    caixa = tuple(vista.recorte) if vista.recorte else fl.caixa_ocupada(doc)
    if caixa:
        r = (max(r[0], caixa[0]), max(r[1], caixa[1]), min(r[2], caixa[2]), min(r[3], caixa[3]))
    return r


def criar_chamada(edificio, vista_id: str, reg, escala: int | None = None, criterios=None, desc: str = ""):
    """A chamada de detalhe: o documento ampliado da região `reg` (m do documento da vista) e a vista dele na mesma
    folha, no lugar livre mais perto da região; sem lugar, fora do papel à direita (em conflito até ser movido).
    Uma diferença só (um Ctrl+Z desfaz os dois). Recusa região pequena (menos de `TAMANHO_MINIMO_MM` de papel),
    desenho que é ele mesmo um ampliado e perspectiva."""
    from estructo.desenho import folha as fl
    from estructo.desenho import perspectivas_folha as pf
    from estructo.modelo import comandos as cm
    from estructo.modelo.emissao import VistaFolha
    from estructo.modelo.pranchas import CriteriosPranchas
    c = criterios or CriteriosPranchas()
    v = next((x for x in edificio.vistas_folha if x.id == vista_id), None)
    original = next((d for d in edificio.documentos if v is not None and d.id == v.documento_id), None)
    folha = next((f for f in edificio.folhas if v is not None and f.id == v.folha_id), None)
    if v is None or original is None or folha is None:
        raise cm.ComandoRecusado("vista que não existe")
    if e_ampliado(original):
        raise cm.ComandoRecusado("o desenho já é um detalhe ampliado")
    if pf.e_perspectiva(original):
        raise cm.ComandoRecusado("a perspectiva tem os detalhes ampliados próprios (estilo da perspectiva)")
    x0, y0, x1, y1 = (float(t) for t in reg)
    if min(x1 - x0, y1 - y0) * 1000.0 / v.escala < TAMANHO_MINIMO_MM - 1e-9:
        raise cm.ComandoRecusado(f"região pequena: o menor lado precisa de {TAMANHO_MINIMO_MM:g} mm na folha")
    escala = int(escala or escala_ampliada(v.escala, getattr(c, "ampliacao_chamada", AMPLIACAO_PADRAO)))
    if not 1 <= escala <= dd.ESCALA_MAX:
        raise cm.ComandoRecusado(f"escala 1:{escala} fora de 1:1 a 1:{dd.ESCALA_MAX}")
    doc = documento_ampliado(original, (x0, y0, x1, y1), escala, proximo_numero(edificio), desc,
                             numero_da_folha(edificio, folha.id))
    caixa = fl.caixa_ocupada(doc)
    largura, altura = (caixa[2] - caixa[0]) * 1000.0 / escala, (caixa[3] - caixa[1]) * 1000.0 / escala
    centro = fl.para_papel(v, ((x0 + x1) / 2, (y0 + y1) / 2))
    pos = lugar_perto(edificio, folha, largura, altura, centro, c)
    fora = pos is None
    if fora:
        # sem lugar livre: fica fora do papel, à direita, em conflito (vermelho, trava a emissão) até o engenheiro
        # movê-lo, trocar a escala ou liberar espaço; recusar faria perder o retângulo desenhado
        p = fl.papel_da_folha(folha, c)
        pos = (p.largura + c.espacamento_horizontal, max(p.moldura[3] - altura, 0.0))
    cria_doc = fl.documento_no_projeto(edificio, doc)
    vista = VistaFolha(folha.id, doc.id, escala, (float(pos[0]), float(pos[1])), (caixa[0], caixa[1]),
                       nome=f"{doc.nome} 1:{escala}")
    cria_vista = cm.criar(edificio, vista)
    texto = f"Chamada do det. {letra(doc.aplicacao['numero'])}" + (FORA_DA_FOLHA if fora else "")
    return cm.Diferenca(texto, edificio.id, criados=cria_doc.criados + cria_vista.criados)


FORA_DA_FOLHA = " (sem lugar livre: fora da folha, à direita)"


def avisos(edificio) -> list[str]:
    """Ampliado cujo original saiu do projeto: fica só o limite e as anotações."""
    ids = {d.id for d in edificio.documentos}
    return [f"{d.nome}: o desenho de origem não está mais no projeto." for d in edificio.documentos
            if e_ampliado(d) and origem_id(d) not in ids]


# --- desenho ---------------------------------------------------------------------------------------------------------
def assinatura(doc, edificio) -> tuple:
    """O que muda o desenho do documento além dele mesmo (para os caches da tela): no ampliado, o original; no
    original, as chamadas dele (região, número, folha)."""
    if edificio is None:
        return ()
    if e_ampliado(doc):
        o = next((d for d in edificio.documentos if d.id == origem_id(doc)), None)
        return ("o",) if o is None else ("o", o.id, o.revisao, len(o.objetos), o.escala,
                                         hash((o.aplicacao or {}).get("dxf", "")))
    return tuple((d.id, tuple(regiao(d)), numero(d), _folha_de(edificio, d.id)) for d in ampliados_de(edificio, doc.id))


def _folha_de(edificio, documento_id: str) -> str:
    return next((v.folha_id for v in getattr(edificio, "vistas_folha", []) if v.documento_id == documento_id), "")


def _caixa_do_texto(e) -> tuple[float, float, float, float]:
    from estructo.desenho import fonte_romans as fr
    h = e.dxf.height
    x, y = e.dxf.insert.x, e.dxf.insert.y
    w = fr.largura_do_texto(e.dxf.text, h)
    if abs(e.dxf.get("rotation", 0.0)) % 180 > 45:
        return (x - h, y, x, y + w)
    return (x, y, x + w, y + h)


def grupos_de_textos(textos, perto: float = 0.8) -> list[list]:
    """Os textos que formam um rótulo (título e dimensão do elemento, «P6» e «30/60»): caixas que ficam a menos de
    `perto` × a maior altura uma da outra, ligadas em cadeia."""
    caixas = [_caixa_do_texto(t) for t in textos]
    pai = list(range(len(textos)))

    def raiz(i):
        while pai[i] != i:
            pai[i] = pai[pai[i]]
            i = pai[i]
        return i
    for i, a in enumerate(caixas):
        for j in range(i + 1, len(caixas)):
            b = caixas[j]
            folga = perto * max(textos[i].dxf.height, textos[j].dxf.height)
            if a[0] - folga <= b[2] and b[0] - folga <= a[2] and a[1] - folga <= b[3] and b[1] - folga <= a[3]:
                pai[raiz(i)] = raiz(j)
    grupos: dict[int, list] = {}
    for i, t in enumerate(textos):
        grupos.setdefault(raiz(i), []).append(t)
    return list(grupos.values())


def _textos_na_escala(dxf, fator: float, reg_mm=None) -> None:
    """Os textos do original mantêm a altura impressa na escala do ampliado (D-1100): altura × fator, com fator =
    N do ampliado / N do original; o padrão das linhas de papel (ltscale = N) também. Pedido de 04/12/2026 20h10
    («deixe o título e a dimensão dos elementos mais próximos, da mesma forma que aparecem em planta»): os textos de
    um mesmo rótulo (`grupos_de_textos`) também se aproximam na mesma razão, em volta do ponto de inserção do maior
    deles (o título), e o rótulo sai no ampliado com o arranjo da planta. Só os textos perto da região (`reg_mm`)
    entram nos grupos; os de fora o recorte esconde."""
    msp = dxf.modelspace()
    textos = []
    for e in msp:
        t = e.dxftype()
        if t == "TEXT" and e.dxf.text.strip():
            textos.append(e)
        elif t == "MTEXT":
            e.dxf.char_height = e.dxf.char_height * fator
            if e.dxf.hasattr("width"):
                e.dxf.width = e.dxf.width * fator
        elif e.dxf.hasattr("ltscale") and e.dxf.ltscale != 1.0:
            e.dxf.ltscale = e.dxf.ltscale * fator
    if reg_mm is not None and textos:
        x0, y0, x1, y1 = reg_mm
        m = 10.0 * max(t.dxf.height for t in textos)
        perto = [t for t in textos if (lambda c: c[0] <= x1 + m and c[2] >= x0 - m and c[1] <= y1 + m
                                       and c[3] >= y0 - m)(_caixa_do_texto(t))]
        for grupo in grupos_de_textos(perto):
            if len(grupo) < 2:
                continue
            ancora = max(grupo, key=lambda t: t.dxf.height).dxf.insert
            for t in grupo:
                for campo in ("insert", "align_point"):
                    if t.dxf.hasattr(campo):
                        p = t.dxf.get(campo)
                        t.dxf.set(campo, (ancora.x + (p.x - ancora.x) * fator, ancora.y + (p.y - ancora.y) * fator,
                                          p.z))
    for e in textos:
        e.dxf.height = e.dxf.height * fator
    for e in msp:
        if e.dxftype() == "ATTRIB":
            e.dxf.height = e.dxf.height * fator


def cruzamentos_do_limite(segmentos, reg_mm) -> dict[str, list[float]]:
    """Onde o desenho cruza cada lado do limite (mm do modelo): {"baixo"|"direita"|"cima"|"esquerda": [posição ao
    longo do lado]}. Só conta o segmento que atravessa o lado (uma ponta dentro, a outra fora, ou cruzando a reta do
    lado dentro do trecho); o que corre por cima do lado não conta."""
    x0, y0, x1, y1 = reg_mm
    saida = {"baixo": [], "direita": [], "cima": [], "esquerda": []}
    for (ax, ay), (bx, by) in segmentos:
        for lado, horizontal, c, lo, hi in (("baixo", True, y0, x0, x1), ("cima", True, y1, x0, x1),
                                            ("esquerda", False, x0, y0, y1), ("direita", False, x1, y0, y1)):
            pa, pb = (ay, by) if horizontal else (ax, bx)           # coordenada perpendicular ao lado
            if (pa - c) * (pb - c) >= 0 or pa == pb:
                continue
            t = (c - pa) / (pb - pa)
            q = (ax + t * (bx - ax)) if horizontal else (ay + t * (by - ay))
            if lo < q < hi:
                saida[lado].append(q)
    return saida


def _grupos(valores, juntar) -> list[tuple[float, float]]:
    grupos = []
    for v in sorted(valores):
        if grupos and v - grupos[-1][1] <= juntar:
            grupos[-1] = (grupos[-1][0], v)
        else:
            grupos.append((v, v))
    return grupos


def linha_de_ruptura(reg_mm, cruzamentos, k: float) -> list[tuple[float, float]]:
    """O contorno fechado do ampliado (mm do modelo, k = mm do modelo por mm de papel): os quatro lados retos, com um
    zigue-zague (NBR 8403, ruptura longa) no meio de cada grupo de cruzamentos do desenho com o lado. Volta anti-
    horária a partir do canto de baixo à esquerda."""
    x0, y0, x1, y1 = reg_mm
    w, h = ZIGUE_MM[0] * k, ZIGUE_MM[1] * k
    margem = MARGEM_RUPTURA_MM * k + w / 2
    # lado: (início, fim, ponto(s), normal para fora, sentido)
    lados = (("baixo", x0, x1, lambda s: (s, y0), (0.0, -1.0), 1), ("direita", y0, y1, lambda s: (x1, s), (1.0, 0.0), 1),
             ("cima", x1, x0, lambda s: (s, y1), (0.0, 1.0), -1), ("esquerda", y1, y0, lambda s: (x0, s), (-1.0, 0.0), -1))
    pts = []
    for nome, ini, fim, ponto, (nx, ny), sentido in lados:
        pts.append(ponto(ini))
        centros = []
        for a, b in _grupos(cruzamentos.get(nome, []), JUNTAR_CRUZAMENTOS_MM * k):
            m = min(max((a + b) / 2, min(ini, fim) + margem), max(ini, fim) - margem)
            if not centros or abs(m - centros[-1]) >= w * 1.5:
                centros.append(m)
        for m in sorted(centros, reverse=sentido < 0):
            for desl, alt in ((-w / 2, 0.0), (-w / 6, h), (w / 6, -h), (w / 2, 0.0)):
                x, y = ponto(m + sentido * desl)
                pts.append((x + nx * alt, y + ny * alt))
    return pts


def id_do_limite(doc) -> str:
    """O id do objeto gerado do limite (o retângulo da região): o primeiro dos objetos do ampliado; "" fora dele."""
    return str(next(iter((doc.aplicacao or {}).get("objetos") or []), "")) if e_ampliado(doc) else ""


def contorno_de_interrupcao(doc, segmentos) -> list[tuple[float, float]]:
    """A linha de interrupção do ampliado em m do documento (as coordenadas do editor): o mesmo contorno que a folha
    desenha (`ruptura_no_dxf`), com zigue-zague onde o desenho do original (`segmentos`, mm do modelo) cruza o
    limite. CD.3 (05/12/2026): o editor do ampliado mostra esta linha no lugar do retângulo reto."""
    reg = tuple(v * 1000.0 for v in regiao(doc))
    pts = linha_de_ruptura(reg, cruzamentos_do_limite(segmentos, reg), float(doc.escala))
    return [(x / 1000.0, y / 1000.0) for x, y in pts]


def ruptura_no_dxf(destino, doc, segmentos, criterios=None) -> None:
    """Troca o retângulo do limite (objeto gerado) pela linha de interrupção cinza médio com zigue-zague onde o
    desenho do original (`segmentos`, mm do modelo) atravessa o limite."""
    from estructo.desenho import dxf_documento as dx
    ident = id_do_limite(doc) or None
    msp = destino.modelspace()
    for e in list(msp):
        x = dx._ler_xdata(e) if e.dxftype() in ("LWPOLYLINE", "POLYLINE") else None
        if ident and x and x[-1] == ident:
            msp.delete_entity(e)
    if CAMADA_RUPTURA not in destino.layers:
        destino.layers.add(CAMADA_RUPTURA, color=COR_RUPTURA)
    pts = [(x * 1000.0, y * 1000.0) for x, y in contorno_de_interrupcao(doc, segmentos)]
    msp.add_lwpolyline(pts, close=True, dxfattribs={"layer": CAMADA_RUPTURA, "color": COR_RUPTURA,
                                                    "linetype": "CONTINUOUS"})


def recorte_no_dxf(destino, original, reg, fator: float, criterios=None, tabelas=None, k: float | None = None) -> list:
    """O traçado do original (o DXF dele na folha, mm do modelo) num bloco inserido em `destino` com o XCLIP da
    região: o CAD, a tela e o PDF mostram só o que cai dentro do limite."""
    from ezdxf import xclip
    from ezdxf.addons.importer import Importer

    from estructo.desenho import saida_folha as sf
    fonte = sf.dxf_da_vista(original, criterios, tabelas, imagens=False)
    _textos_na_escala(fonte, fator, tuple(v * 1000.0 for v in reg))
    nome = f"AMPLIADO_{original.id}"[:250]
    j = 1
    while nome in destino.blocks:
        j += 1
        nome = f"AMPLIADO_{original.id}_{j}"[:250]
    bloco = destino.blocks.new(nome)
    segmentos = _obstaculos(fonte.modelspace())[0]
    imp = Importer(fonte, destino)
    imp.import_entities(fonte.modelspace(), target_layout=bloco)
    imp.import_tables("*")
    imp.finalize()
    ins = destino.modelspace().add_blockref(nome, (0.0, 0.0))
    x0, y0, x1, y1 = (v * 1000.0 for v in reg)
    if k:       # 04/12/2026 20h10: o recorte segue a linha de interrupção (com o zigue-zague), não o retângulo
        contorno = linha_de_ruptura((x0, y0, x1, y1), cruzamentos_do_limite(segmentos, (x0, y0, x1, y1)), k)
    else:
        contorno = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    xclip.XClip(ins).set_block_clipping_path(contorno)
    # o recorte vai para trás das anotações do ampliado (cotas, notas e hachuras novas ficam por cima): elas voltam
    # para o fim da lista, que é a ordem do desenho
    msp = destino.modelspace()
    for e in [x for x in msp if x is not ins]:
        msp.unlink_entity(e)
        msp.add_entity(e)
    return segmentos


def recortes_importados(fonte_layout, alvo_layout) -> None:
    """O `Importer` do ezdxf não leva o XCLIP (dicionário de extensão) das inserções: depois de importar as entidades
    de `fonte_layout` para `alvo_layout`, na mesma ordem, o recorte de cada INSERT é refeito na cópia."""
    from ezdxf import xclip
    fontes = [e for e in fonte_layout if e.dxftype() == "INSERT"]
    alvos = [e for e in alvo_layout if e.dxftype() == "INSERT"]
    for a, b in zip(fontes, alvos):
        c = xclip.XClip(a)
        if c.has_clipping_path:
            xclip.XClip(b).set_block_clipping_path(list(c.get_block_clipping_path().vertices))


def hexagono(cx: float, cy: float, w: float, h: float) -> list[tuple[float, float]]:
    """O hexágono da chamada (pontas à esquerda e à direita, lados de cima e de baixo horizontais)."""
    q = w / 4.0
    return [(cx - w / 2, cy), (cx - q, cy + h / 2), (cx + q, cy + h / 2), (cx + w / 2, cy), (cx + q, cy - h / 2),
            (cx - q, cy - h / 2)]


def marcas_no_dxf(destino, doc, edificio, criterios=None) -> None:
    """No original, cada chamada dele, no padrão do escritório (imagem do Eng. Rodrigo de 04/12/2026 19h14 Cuiabá): o
    retângulo da região em linha estreita contínua; a linha de chamada inclinada, com seta cheia no canto do
    retângulo, até o hexágono cortado ao meio, com a letra do detalhe em cima e o número da folha em que o detalhe
    está embaixo («A» / «006»). O hexágono vai para o primeiro canto (acima à direita, acima à esquerda, abaixo à
    direita, abaixo à esquerda) em que ele e a linha não tocam linha nem texto do desenho (regra de 22/11/2026).
    mm do modelo, medidas de papel × N do original."""
    from estructo.desenho import fonte_romans as fr
    from estructo.desenho import saida_folha as sf
    chamadas = ampliados_de(edificio, doc.id) if edificio is not None else []
    if not chamadas:
        return
    msp = destino.modelspace()
    segmentos, caixas = _obstaculos(msp)
    camada = _camada_das_marcas(destino, criterios)
    if sf.ESTILO_ROMANS not in destino.styles:
        destino.styles.add(sf.ESTILO_ROMANS, font="romans.shx")
    k = float(doc.escala)                               # mm do modelo por mm de papel
    w, h = HEXAGONO_MM[0] * k, HEXAGONO_MM[1] * k
    dx, dy = AFASTAMENTO_HEXAGONO_MM[0] * k, AFASTAMENTO_HEXAGONO_MM[1] * k
    tipo_retangulo = tipo_de_linha(destino, getattr(criterios, "linha_regiao_chamada", "Tracejada"))
    for a in chamadas:
        x0, y0, x1, y1 = (v * 1000.0 for v in regiao(a))
        segmentos += [((x0, y0), (x1, y0)), ((x1, y0), (x1, y1)), ((x1, y1), (x0, y1)), ((x0, y1), (x0, y0))]
        msp.add_lwpolyline([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], close=True,
                           dxfattribs={"layer": camada, "linetype": tipo_retangulo,
                                       "ltscale": k / _ltscale_global(destino)})
        # (canto da região, centro do hexágono, ponta do hexágono de onde sai a linha)
        candidatos = []
        for sx, sy in ((1, 1), (-1, 1), (1, -1), (-1, -1)):
            canto = (x1 if sx > 0 else x0, y1 if sy > 0 else y0)
            centro = (canto[0] + sx * (dx + w / 2), canto[1] + sy * (dy + h / 2))
            ponta = (centro[0] - sx * w / 2, centro[1])
            candidatos.append((canto, centro, ponta))
        folga = 0.5 * k

        def livre(c):
            canto, centro, ponta = c
            r = (centro[0] - w / 2 - folga, centro[1] - h / 2 - folga, centro[0] + w / 2 + folga,
                 centro[1] + h / 2 + folga)
            linha_ok = not any(_cruzam(ponta, canto, p, q) for p, q in segmentos if canto not in (p, q))
            return linha_ok and not any(segmento_toca(p, q, r) for p, q in segmentos) and \
                not any(_caixas_cruzam(r, b) for b in caixas)
        canto, centro, ponta = next((c for c in candidatos if livre(c)), candidatos[0])
        cx, cy = centro
        caixas.append((cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2))
        segmentos.append((ponta, canto))
        msp.add_lwpolyline(hexagono(cx, cy, w, h), close=True, dxfattribs={"layer": camada})
        msp.add_line((cx - w / 2, cy), (cx + w / 2, cy), dxfattribs={"layer": camada})
        # a linha de chamada até a base da seta, e a seta cheia com a ponta no canto
        import math as _m
        comp, larg = SETA_MM[0] * k, SETA_MM[1] * k
        ang = _m.atan2(canto[1] - ponta[1], canto[0] - ponta[0])
        base = (canto[0] - comp * _m.cos(ang), canto[1] - comp * _m.sin(ang))
        nx, ny = -_m.sin(ang) * larg / 2, _m.cos(ang) * larg / 2
        msp.add_line(ponta, base, dxfattribs={"layer": camada})
        msp.add_solid([canto, (base[0] + nx, base[1] + ny), (base[0] - nx, base[1] - ny)],
                      dxfattribs={"layer": camada})
        rotulos = ((letra(numero(a)), ALTURA_TITULO_MM, cy + (h / 2 - ALTURA_TITULO_MM * k) / 2),
                   (numero_da_folha(edificio, _folha_de(edificio, a.id)) or "---", ALTURA_ESCALA_MM,
                    cy - h / 2 + (h / 2 - ALTURA_ESCALA_MM * k) / 2))
        for texto, alt, base_y in rotulos:
            t = msp.add_text(texto, height=alt * k, dxfattribs={"layer": camada, "style": sf.ESTILO_ROMANS})
            t.dxf.insert = (cx - fr.largura_do_texto(texto, alt) * k / 2, base_y)


def tipo_de_linha(destino, nome: str) -> str:
    """O tipo de linha do DXF pelo nome dos critérios (Contínua, Tracejada, Traço-ponto), criado se faltar; padrão em
    mm de papel (ltscale da entidade × $LTSCALE global = escala da vista, como os ESTILO_TQS; no PDF ele volta a 1)."""
    from estructo.desenho import saida_folha as sf
    t = sf.LINHAS_DXF.get(nome, "DASHED")
    if t == "CONTINUOUS":
        return t
    # nome próprio: a planta da tela já traz um DASHED do CAD com outro padrão (em polegadas)
    proprio = f"CHAMADA_{t}"
    if proprio not in destino.linetypes:
        total, *padrao = sf.PADROES_LINHA_MM[t]
        destino.linetypes.add(proprio, pattern=[total, *padrao])
    return proprio


def _ltscale_global(dxf) -> float:
    return float(dxf.header.get("$LTSCALE", 1.0) or 1.0)


def ltscale_na_folha(origem, bloco) -> None:
    """O retângulo tracejado da chamada leva o $LTSCALE global da vista (a planta da tela tem 500) para o próprio
    ltscale ao entrar no bloco da folha, cujo $LTSCALE é 1: o traço continua com 2,5 mm de papel no CAD e na tela."""
    g = _ltscale_global(origem)
    if g == 1.0:
        return
    for e in bloco:
        if e.dxf.get("linetype", "").upper().startswith("CHAMADA_"):
            e.dxf.ltscale = e.dxf.get("ltscale", 1.0) * g


def _cruzam(a, b, c, d) -> bool:
    """Os segmentos ab e cd se cruzam (sem contar encostar na ponta)."""
    def lado(p, q, r):
        return (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])
    d1, d2, d3, d4 = lado(c, d, a), lado(c, d, b), lado(a, b, c), lado(a, b, d)
    return d1 * d2 < 0 and d3 * d4 < 0


def folha_no_titulo(dxf, doc, edificio) -> None:
    """O número da folha no círculo do título do ampliado, o da folha em que ele está agora (a folha pode mudar de
    ordem ou o detalhe de folha depois de criado): troca o texto gravado no DXF da saída."""
    from estructo.desenho import dxf_documento as dx
    ident = (doc.aplicacao or {}).get("texto_folha")
    num = numero_da_folha(edificio, _folha_de(edificio, doc.id)) if edificio is not None else ""
    if not ident or not num:
        return
    from estructo.desenho import fonte_romans as fr
    for e in dxf.modelspace():
        if e.dxftype() != "TEXT":
            continue
        x = dx._ler_xdata(e)
        if x and x[-1] == ident and e.dxf.text != num:
            meio = e.dxf.insert[0] + fr.largura_do_texto(e.dxf.text, e.dxf.height)
            meio = e.dxf.insert[0] + (meio - e.dxf.insert[0]) / 2
            e.dxf.text = num
            e.dxf.insert = (meio - fr.largura_do_texto(num, e.dxf.height) / 2, e.dxf.insert[1])


def _obstaculos(msp) -> tuple[list, list]:
    """Segmentos (linhas, polilinhas, círculos aproximados) e caixas dos textos do desenho, mm do modelo."""
    from ezdxf import disassemble

    from estructo.desenho import fonte_romans as fr
    segs, caixas = [], []
    for e in disassemble.recursive_decompose(msp):
        t = e.dxftype()
        try:
            if t == "LINE":
                segs.append(((e.dxf.start.x, e.dxf.start.y), (e.dxf.end.x, e.dxf.end.y)))
            elif t == "LWPOLYLINE":
                pts = [(p[0], p[1]) for p in e.get_points("xy")]
                segs += list(zip(pts, pts[1:])) + ([(pts[-1], pts[0])] if e.closed and len(pts) > 2 else [])
            elif t in ("CIRCLE", "ARC"):
                c, r = e.dxf.center, e.dxf.radius
                caixas.append((c.x - r, c.y - r, c.x + r, c.y + r))
            elif t == "TEXT" and e.dxf.text.strip():
                h = e.dxf.height
                x, y = e.dxf.insert.x, e.dxf.insert.y
                w = fr.largura_do_texto(e.dxf.text, h)
                if abs(e.dxf.get("rotation", 0.0)) % 180 > 45:
                    caixas.append((x - h, y, x, y + w))
                else:
                    caixas.append((x, y, x + w, y + h))
        except (AttributeError, ValueError, TypeError):
            continue
    return segs, caixas


def _camada_das_marcas(destino, criterios) -> str:
    """A camada dos textos (TEXTARM no padrão do escritório; a dos contornos e textos nos critérios)."""
    from estructo.modelo.pranchas import CriteriosPranchas
    c = criterios or CriteriosPranchas()
    nome = getattr(c, "camada_textos", "") or "CHAMADAS"
    if nome not in destino.layers:
        destino.layers.add(nome, color=getattr(c, "cor_textos", 7) or 7)
    return nome


def alterar_chamada(edificio, vista_id: str, escala: int | None = None, desc: str | None = None):
    """A escala ou a descrição do ampliado na folha: o título refeito («DET. A - DESCRIÇÃO», «1:N»; os mesmos
    objetos, textos com a mesma altura impressa) e, com escala nova, a vista acompanha, centrada onde estava; as
    anotações do engenheiro ficam como estão (a altura delas é de papel). Uma diferença só."""
    from estructo.desenho import folha as fl
    from estructo.modelo import comandos as cm
    v = cm.localizar(edificio, vista_id)[3]
    doc = next((d for d in edificio.documentos if d.id == v.documento_id), None)
    if doc is None or not e_ampliado(doc):
        raise cm.ComandoRecusado("a vista não é de um detalhe ampliado")
    escala = int(escala if escala is not None else doc.escala)
    if not 1 <= escala <= dd.ESCALA_MAX:
        raise cm.ComandoRecusado(f"escala 1:{escala} fora de 1:1 a 1:{dd.ESCALA_MAX}")
    desc = descricao(doc) if desc is None else str(desc)
    novo = documento_ampliado(doc, regiao(doc), escala, numero(doc), desc,
                              numero_da_folha(edificio, v.folha_id))
    gerados = list(doc.aplicacao.get("objetos", []))
    trocas = dict(zip(gerados, novo.objetos))
    objetos = []
    for o in doc.objetos:
        n = trocas.get(o.id)
        if n is not None:
            n.id = o.id
            objetos.append(n)
        else:
            objetos.append(o)
    aplicacao = dict(doc.aplicacao)
    aplicacao["descricao"] = desc
    aplicacao["texto_folha"] = next((o.id for o, n in zip(doc.objetos, objetos) if n.id == doc.aplicacao.get(
        "texto_folha")), doc.aplicacao.get("texto_folha"))
    dif_doc = cm.alterar(edificio, doc.id, escala=escala, objetos=objetos, aplicacao=aplicacao)
    if escala == v.escala:
        return cm.Diferenca(f"Det. {letra(numero(doc))}: {desc or 'sem descrição'}", edificio.id,
                            alterados=dif_doc.alterados)
    dif_vista = fl.alterar_vista(edificio, vista_id, escala=escala)
    return cm.Diferenca(f"Escala 1:{escala}", edificio.id, alterados=dif_doc.alterados + dif_vista.alterados)


def trocar_escala(edificio, vista_id: str, escala: int):
    return alterar_chamada(edificio, vista_id, escala=escala)


def primitivas_do_recorte(original, reg, criterios=None) -> list:
    """O traçado do original que toca a região, como primitivas (m do documento): linhas, polilinhas, círculos e arcos
    (também os de dentro de blocos). O editor do ampliado usa para os snaps (cotar os elementos do original); os
    textos, as hachuras e as cotas do original não dão snap."""
    from ezdxf import disassemble

    from estructo.desenho import saida_folha as sf
    x0, y0, x1, y1 = (float(v) for v in reg)

    def toca(pts, fechada=False):
        lados = list(zip(pts, pts[1:])) + ([(pts[-1], pts[0])] if fechada else [])
        return any(segmento_toca(a, b, (x0, y0, x1, y1)) for a, b in lados)
    fonte = sf.dxf_da_vista(original, criterios, imagens=False)
    saida = []
    for e in disassemble.recursive_decompose(fonte.modelspace()):
        t = e.dxftype()
        try:
            if t == "LINE":
                pts = [(e.dxf.start.x / 1000.0, e.dxf.start.y / 1000.0), (e.dxf.end.x / 1000.0, e.dxf.end.y / 1000.0)]
                if toca(pts):
                    saida.append(dt.Primitiva("Linha", pts))
            elif t == "LWPOLYLINE":
                pts = [(p[0] / 1000.0, p[1] / 1000.0) for p in e.get_points("xy")]
                if len(pts) >= 2 and toca(pts, bool(e.closed)):
                    saida.append(dt.Primitiva("Polilinha", pts, fechada=bool(e.closed)))
            elif t == "CIRCLE":
                c, r = e.dxf.center, e.dxf.radius / 1000.0
                cx, cy = c.x / 1000.0, c.y / 1000.0
                if _caixas_cruzam((cx - r, cy - r, cx + r, cy + r), (x0, y0, x1, y1)):
                    saida.append(dt.Primitiva("Círculo", [(cx, cy)], raio=r))
            elif t == "ARC":
                c, r = e.dxf.center, e.dxf.radius / 1000.0
                cx, cy = c.x / 1000.0, c.y / 1000.0
                if _caixas_cruzam((cx - r, cy - r, cx + r, cy + r), (x0, y0, x1, y1)):
                    a0 = math.radians(e.dxf.start_angle)
                    varre = math.radians((e.dxf.end_angle - e.dxf.start_angle) % 360.0) or 2 * math.pi
                    saida.append(dt.Primitiva("Arco", [(cx, cy)], raio=r, inicio=a0, varredura=varre))
        except (AttributeError, ValueError, TypeError):
            continue
    return saida


def _caixas_cruzam(a, b) -> bool:
    return a[0] <= b[2] and b[0] <= a[2] and a[1] <= b[3] and b[1] <= a[3]


def segmento_toca(a, b, r) -> bool:
    """O segmento ab tem algum ponto dentro do retângulo r (x0, y0, x1, y1): recorte de Liang–Barsky."""
    t0, t1 = 0.0, 1.0
    dx, dy = b[0] - a[0], b[1] - a[1]
    for p, q in ((-dx, a[0] - r[0]), (dx, r[2] - a[0]), (-dy, a[1] - r[1]), (dy, r[3] - a[1])):
        if abs(p) < 1e-15:
            if q < 0:
                return False
            continue
        t = q / p
        if p < 0:
            t0 = max(t0, t)
        else:
            t1 = min(t1, t)
        if t0 > t1:
            return False
    return True
