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
ALTURA_TITULO_MM = 4.0                 # regra de 27/11/2026 (titulos.TITULO_DETALHE_MM)
ALTURA_ESCALA_MM = 2.0                 # «ESCALA 1:N», como o texto da escala dos detalhes
ALTURA_CHAMADA_MM = 2.5                # «DETALHE n» no original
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


def ampliados_de(edificio, documento_id: str) -> list:
    """Os ampliados que têm o documento como original, pelo número."""
    return sorted((d for d in getattr(edificio, "documentos", []) if origem_id(d) == documento_id), key=numero)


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


def titulo(n: int) -> str:
    return f"DETALHE {n}"


def documento_ampliado(original, reg, escala: int, n: int) -> dd.DocumentoDesenho:
    """O documento do ampliado da região `reg` (m do original) do documento `original`, na escala 1:`escala`."""
    from estructo.desenho import fonte_romans as fr
    x0, y0, x1, y1 = (float(v) for v in reg)
    if not (x1 > x0 and y1 > y0):
        raise ValueError("região vazia")
    tabela = dd.TIPOS_DOCUMENTO.get(original.tipo, ("formas", ""))[0]
    m = escala / 1000.0                                # m do documento por mm de papel
    doc = dd.DocumentoDesenho(
        tipo=TIPOS.get(tabela, TIPOS["formas"]), nome=f"{titulo(n).capitalize()} ({original.nome})", escala=int(escala),
        pavimento_id=getattr(original, "pavimento_id", ""),
        niveis=[dd.NivelDesenho(NIVEL_LIMITE, NOME_NIVEL_LIMITE), dd.NivelDesenho(NIVEL_TITULO, "Título"),
                dd.NivelDesenho(NIVEL_ESCALA, "Textos"), dd.NivelDesenho(NIVEL_ANOTACOES, "Cotas e notas")])
    limite = dd.ObjetoDesenho(NIVEL_LIMITE, primitiva=_retangulo((x0, y0, x1, y1)))
    rotulo = titulo(n)
    y_t = y0 - (4.0 + ALTURA_TITULO_MM) * m
    t = _txt(rotulo, x0, y_t, ALTURA_TITULO_MM, NIVEL_TITULO)
    larg = fr.largura_do_texto(rotulo, ALTURA_TITULO_MM) * m
    sub = dd.ObjetoDesenho(NIVEL_TITULO, primitiva=dt.Primitiva("Polilinha", [(x0, y_t - 1.2 * m),
                                                                               (x0 + larg, y_t - 1.2 * m)]))
    e = _txt(f"ESCALA 1:{int(escala)}", x0, y_t - (1.2 + 2.0 + ALTURA_ESCALA_MM) * m, ALTURA_ESCALA_MM, NIVEL_ESCALA)
    doc.objetos = [limite, t, sub, e]
    doc.aplicacao = {"tipo": APLICACAO, "origem": original.id, "regiao": [x0, y0, x1, y1], "numero": int(n),
                     "objetos": [o.id for o in doc.objetos]}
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


def criar_chamada(edificio, vista_id: str, reg, escala: int | None = None, criterios=None):
    """A chamada de detalhe: o documento ampliado da região `reg` (m do documento da vista) e a vista dele na mesma
    folha, no lugar livre mais perto da região. Uma diferença só (um Ctrl+Z desfaz os dois). Recusa região pequena
    (menos de `TAMANHO_MINIMO_MM` de papel), desenho que é ele mesmo um ampliado, perspectiva e falta de lugar."""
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
    doc = documento_ampliado(original, (x0, y0, x1, y1), escala, proximo_numero(edificio))
    caixa = fl.caixa_ocupada(doc)
    largura, altura = (caixa[2] - caixa[0]) * 1000.0 / escala, (caixa[3] - caixa[1]) * 1000.0 / escala
    centro = fl.para_papel(v, ((x0 + x1) / 2, (y0 + y1) / 2))
    pos = lugar_perto(edificio, folha, largura, altura, centro, c)
    if pos is None:
        raise cm.ComandoRecusado(f"o {titulo(doc.aplicacao['numero']).lower()} a 1:{escala} não cabe na folha "
                                 f"{folha.titulo} (escolha outra escala ou libere espaço)")
    cria_doc = fl.documento_no_projeto(edificio, doc)
    vista = VistaFolha(folha.id, doc.id, escala, (float(pos[0]), float(pos[1])), (caixa[0], caixa[1]),
                       nome=f"{doc.nome} 1:{escala}")
    cria_vista = cm.criar(edificio, vista)
    return cm.Diferenca(f"Chamada de {titulo(doc.aplicacao['numero']).lower()}", edificio.id,
                        criados=cria_doc.criados + cria_vista.criados)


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


def _textos_na_escala(dxf, fator: float) -> None:
    """Os textos do original mantêm a altura impressa na escala do ampliado (D-1100): altura × fator, com fator =
    N do ampliado / N do original; o padrão das linhas de papel (ltscale = N) também."""
    for e in dxf.modelspace():
        t = e.dxftype()
        if t in ("TEXT", "ATTRIB"):
            e.dxf.height = e.dxf.height * fator
        elif t == "MTEXT":
            e.dxf.char_height = e.dxf.char_height * fator
            if e.dxf.hasattr("width"):
                e.dxf.width = e.dxf.width * fator
        elif e.dxf.hasattr("ltscale") and e.dxf.ltscale != 1.0:
            e.dxf.ltscale = e.dxf.ltscale * fator


def recorte_no_dxf(destino, original, reg, fator: float, criterios=None, tabelas=None) -> None:
    """O traçado do original (o DXF dele na folha, mm do modelo) num bloco inserido em `destino` com o XCLIP da
    região: o CAD, a tela e o PDF mostram só o que cai dentro do limite."""
    from ezdxf import xclip
    from ezdxf.addons.importer import Importer

    from estructo.desenho import saida_folha as sf
    fonte = sf.dxf_da_vista(original, criterios, tabelas, imagens=False)
    _textos_na_escala(fonte, fator)
    nome = f"AMPLIADO_{original.id}"[:250]
    k = 1
    while nome in destino.blocks:
        k += 1
        nome = f"AMPLIADO_{original.id}_{k}"[:250]
    bloco = destino.blocks.new(nome)
    imp = Importer(fonte, destino)
    imp.import_entities(fonte.modelspace(), target_layout=bloco)
    imp.import_tables("*")
    imp.finalize()
    ins = destino.modelspace().add_blockref(nome, (0.0, 0.0))
    x0, y0, x1, y1 = (v * 1000.0 for v in reg)
    xclip.XClip(ins).set_block_clipping_path([(x0, y0), (x1, y0), (x1, y1), (x0, y1)])
    # o recorte vai para trás das anotações do ampliado (cotas, notas e hachuras novas ficam por cima): elas voltam
    # para o fim da lista, que é a ordem do desenho
    msp = destino.modelspace()
    for e in [x for x in msp if x is not ins]:
        msp.unlink_entity(e)
        msp.add_entity(e)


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


def marcas_no_dxf(destino, doc, edificio, criterios=None) -> None:
    """No original, cada chamada dele: o retângulo da região em linha estreita contínua e «DETALHE n» acima do canto
    esquerdo (mm do modelo, altura de papel × N do original); «VER FOLHA …» embaixo quando o ampliado está em outra
    folha que a do original."""
    from ezdxf.enums import TextEntityAlignment

    from estructo.desenho import saida_folha as sf
    chamadas = ampliados_de(edificio, doc.id) if edificio is not None else []
    if not chamadas:
        return
    msp = destino.modelspace()
    camada = _camada_das_marcas(destino, criterios)
    if sf.ESTILO_ROMANS not in destino.styles:
        destino.styles.add(sf.ESTILO_ROMANS, font="romans.shx")
    k = float(doc.escala)                               # mm do modelo por mm de papel
    titulos = {f.id: f.titulo for f in getattr(edificio, "folhas", [])}
    folha_original = _folha_de(edificio, doc.id)
    for a in chamadas:
        x0, y0, x1, y1 = (v * 1000.0 for v in regiao(a))
        msp.add_lwpolyline([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], close=True,
                           dxfattribs={"layer": camada, "linetype": "CONTINUOUS"})
        t = msp.add_text(titulo(numero(a)), height=ALTURA_CHAMADA_MM * k,
                         dxfattribs={"layer": camada, "style": sf.ESTILO_ROMANS})
        t.set_placement((x0, y1 + AFASTAMENTO_MM * k), align=TextEntityAlignment.BOTTOM_LEFT)
        folha_amp = _folha_de(edificio, a.id)
        if folha_amp and folha_amp != folha_original and titulos.get(folha_amp):
            v = msp.add_text(f"VER FOLHA {titulos[folha_amp]}", height=ALTURA_ESCALA_MM * k,
                             dxfattribs={"layer": camada, "style": sf.ESTILO_ROMANS})
            v.set_placement((x0, y0 - AFASTAMENTO_MM * k), align=TextEntityAlignment.TOP_LEFT)


def _camada_das_marcas(destino, criterios) -> str:
    """A camada dos textos (TEXTARM no padrão do escritório; a dos contornos e textos nos critérios)."""
    from estructo.modelo.pranchas import CriteriosPranchas
    c = criterios or CriteriosPranchas()
    nome = getattr(c, "camada_textos", "") or "CHAMADAS"
    if nome not in destino.layers:
        destino.layers.add(nome, color=getattr(c, "cor_textos", 7) or 7)
    return nome
