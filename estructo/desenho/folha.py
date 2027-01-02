"""Folha de desenho (P.7a, proposta P.7.0 validada em 13/11/2026: D-262 a D-265). Sem Qt.

A folha da lista de emissão (`modelo.emissao.Folha`) ganha conteúdo: o papel no formato da NBR 10068 com a moldura,
o carimbo no canto inferior direito e as vistas (`VistaFolha`), cada uma apontando para um documento de desenho
gravado no projeto (`Edificio.documentos`, D-262) numa escala e numa posição do papel. Unidades: mm de papel para a
folha (como `modelo.pranchas`), m para o documento.

Formatos (NBR 10068, série A, folha deitada): A0 1189 × 841, A1 841 × 594, A2 594 × 420, A3 420 × 297 e A4 297 × 210
mm (o A4 deitado é hipótese, DUVIDAS D-341; a norma o prevê em pé). Margens e carimbo: os dos critérios de pranchas
(D.2O.3; margem esquerda de 25 mm para a encadernação e 10 mm nas outras, carimbo 180 × 120 mm, D-14).

Comandos (diferença e desfazer, como os elementos): `documento_no_projeto`, `inserir_vista`, `mover_vista`,
`alterar_vista` e `apagar_vista`; apagar um documento que tem vista é recusado pela validação (a vista ficaria órfã).
"""
from __future__ import annotations

import functools
import threading
from dataclasses import dataclass, field

from estructo.modelo.emissao import FORMATOS_ESTENDIDOS, FORMATOS_FOLHA, VistaFolha

FORMATOS_MM: dict[str, tuple[float, float]] = {"A0": (1189.0, 841.0), "A1": (841.0, 594.0), "A2": (594.0, 420.0),
                                               "A3": (420.0, 297.0), "A4": (297.0, 210.0),
                                               # 07/12/2026: A0 estendido do escritório (só plantas de fôrmas)
                                               "A0-EXT1": (1200.0, 898.0), "A0-EXT2": (1400.0, 898.0),
                                               "A0-EXT3": (1600.0, 898.0)}
assert set(FORMATOS_MM) == set(FORMATOS_FOLHA) | set(FORMATOS_ESTENDIDOS)
Retangulo = tuple[float, float, float, float]      # (xmin, ymin, xmax, ymax)


class FolhaInvalida(ValueError):
    pass


# --- memória das contas da folha (E1/E2/E8, 11/12/2026) ---------------------------------------------------------------
# Abrir uma folha de 13 vistas da OBRA-7 levava 9–16 s: a conferência de conflitos (`conflitos_da_posicao`, uma vez por
# vista) refazia a caixa de cada documento (todos os objetos dele) para cada par de vistas e a relação do aço inteira
# para cada vista. Dentro de `memoria()` (uma operação só de leitura: redesenhar, conferir, propriedades, emitir) a caixa
# de cada documento e a da relação são contadas uma vez. Fora dela nada é guardado (o resultado é sempre o mesmo, só
# mais lento), e `esquecer()` (chamado por `comandos.aplicar`) joga fora o que foi guardado se o modelo mudar no meio.
_MEMO = threading.local()


# GD.12 (14/12/2026): o guardado do modelo que passa de uma operação a outra na tela (mover um detalhe na folha refazia
# a caixa de cada documento e a relação de cada um a cada comando). Vale para a `chave` dada pela tela (projeto,
# histórico, revisão do projeto: o que muda por fora do histórico chama `registrar_alteracao`) e `esquecer` o apaga
# sempre que uma diferença mexe em mais que vistas, com ou sem memória aberta (o desfazer chega por fora dela).
_PERSISTENTE: dict = {"chave": None, "modelo": {}}


class memoria:
    """Contexto em que `caixa_ocupada`, a origem da vista e a caixa da relação do aço ficam guardadas. Aninha: o
    guardado vive até o contexto de fora acabar. `chave` (só a linha da tela): o guardado do modelo continua o da
    operação anterior com a mesma chave (`_PERSISTENTE`). `estrutura` (EM.31, 24/12/2026): o dicionário de quem chama
    onde fica o de `da_estrutura`, para valer entre as folhas de um processo da emissão (a estrutura da obra dele não
    muda; se um comando a mudar, `esquecer` o esvazia)."""

    def __init__(self, chave=None, estrutura: dict | None = None):
        self.chave, self.estrutura = chave, estrutura

    def __enter__(self):
        nivel = getattr(_MEMO, "nivel", 0)
        if nivel == 0:
            modelo = {}
            if self.chave is not None:
                if _PERSISTENTE["chave"] != self.chave:
                    _PERSISTENTE["chave"], _PERSISTENTE["modelo"] = self.chave, {}
                modelo = _PERSISTENTE["modelo"]
            _MEMO.guardado, _MEMO.modelo = {}, modelo
            _MEMO.estrutura = {} if self.estrutura is None else self.estrutura
        _MEMO.nivel = nivel + 1
        return self

    def __exit__(self, *_):
        _MEMO.nivel -= 1
        if _MEMO.nivel == 0:
            _MEMO.guardado = _MEMO.modelo = _MEMO.estrutura = None
        return False


# GD.8 (14/12/2026): o que só depende dos elementos e dos documentos (não das vistas nas folhas) vale enquanto as
# diferenças aplicadas só mexem nas vistas (a montagem das folhas da OBRA-3 aplica ~1100 delas)
SO_VISTAS = frozenset({"VistaFolha"})
# GD.22 (22/12/2026): o que só depende dos elementos da estrutura (os sólidos dos quantitativos, a marca do modelo) vale
# também quando as diferenças mexem nos desenhos: os documentos das folhas e as cotas e textos das plantas
SO_DESENHOS = SO_VISTAS | {"DocumentoDesenho", "DesenhoPlanta", "CotagemPlanta"}


def esquecer(tipos=None) -> None:
    """O modelo mudou: o que a `memoria()` aberta guardou não vale mais. `tipos`: os tipos de objeto da diferença
    aplicada; só de vistas (`SO_VISTAS`), o guardado de `_guardado_do_modelo` continua valendo."""
    if getattr(_MEMO, "guardado", None):
        _MEMO.guardado = {}
    if tipos is None or not set(tipos) <= SO_VISTAS:
        if getattr(_MEMO, "modelo", None):
            _MEMO.modelo = {}
        _PERSISTENTE["chave"], _PERSISTENTE["modelo"] = None, {}
    if (tipos is None or not set(tipos) <= SO_DESENHOS) and getattr(_MEMO, "estrutura", None):
        _MEMO.estrutura.clear()         # no lugar: o dicionário pode ser o de quem abriu a memória (EM.31)


def da_estrutura(tipo: str, edificio, conta, *chave):
    """GD.22: `conta()`, que só lê os elementos da estrutura do `edificio`, guardada na `memoria()` aberta (sem ela, conta
    sempre). `chave`: o que mais muda o resultado. Quem recebe só lê; elemento ou critério mudado sem `comandos.aplicar`
    dentro da memória pede `esquecer()`."""
    m = getattr(_MEMO, "estrutura", None)
    if m is None:
        return conta()
    k = (tipo, id(edificio), *chave)
    if k not in m:
        m[k] = (edificio, conta())
    return m[k][1]


def com_memoria(f):
    """Decorador: a função (só de leitura) roda dentro de `memoria()`."""
    @functools.wraps(f)
    def envolvida(*a, **k):
        with memoria():
            return f(*a, **k)
    return envolvida


def _guardado():
    return getattr(_MEMO, "guardado", None)


def _guardado_do_modelo():
    """O guardado que só depende dos elementos e dos documentos (`esquecer` o mantém nas diferenças só de vistas)."""
    return getattr(_MEMO, "modelo", None)


_FLAGS_PADRAO = None


def documentos_por_id(edificio):
    """GD.14 (14/12/2026): {id: documento} do edifício, montado uma vez por operação na `memoria()` (a folha da OBRA-7
    o montava ~80 vezes por comando, 509 documentos de cada vez). Quem recebe só lê. Com o EM.15, monta só os
    documentos pedidos (`documentos_sob_demanda.por_id`)."""
    from estructo.modelo.documentos_sob_demanda import por_id
    m = _guardado()
    lista = edificio.documentos
    if m is None:
        return por_id(lista)
    chave = ("documentos_por_id", id(edificio))
    g = m.get(chave)
    if g is not None and g[0] is lista and g[1] == len(lista):
        return g[2]
    docs = por_id(lista)
    m[chave] = (lista, len(lista), docs)
    return docs


def _flags_da_folha(criterios) -> tuple[bool, bool]:
    """O que de `criterios` muda `na_folha`: (relação por elemento, notas dos detalhes)."""
    global _FLAGS_PADRAO
    if criterios is None:
        if _FLAGS_PADRAO is None:
            from estructo.modelo.pranchas import CriteriosPranchas
            c = CriteriosPranchas()
            _FLAGS_PADRAO = (bool(c.relacao_por_elemento), bool(c.notas_dos_detalhes))
        return _FLAGS_PADRAO
    return (bool(criterios.relacao_por_elemento), bool(criterios.notas_dos_detalhes))


def _do_documento(tipo: str, doc, criterios, conta):
    """`conta()` guardada por documento (identidade do objeto, da lista de objetos e de níveis, escala) na memória.
    GD.12 (14/12/2026): no guardado do modelo, que uma diferença só de vistas (mover um detalhe na folha) não apaga;
    um documento alterado pelos comandos ganha listas novas (`comandos._copiar_campos`) e a conta se refaz."""
    m = _guardado_do_modelo()
    if m is None:
        return conta()
    chave = (tipo, id(doc), _flags_da_folha(criterios))
    g = m.get(chave)
    if g is not None and g[0] is doc and g[1] is doc.objetos and g[2] is doc.niveis and g[3] == doc.escala:
        return g[4]
    r = conta()
    m[chave] = (doc, doc.objetos, doc.niveis, doc.escala, r)
    return r


def _da_folha(tipo: str, edificio, folha, criterios, conta):
    """`conta()` guardada por (edifício, folha, critérios) e pelas vistas da folha na memória."""
    m = _guardado()
    if m is None:
        return conta()
    vistas = tuple((v.id, v.documento_id, tuple(v.posicao), v.escala, tuple(v.origem),
                    tuple(v.recorte) if v.recorte else None) for v in edificio.vistas_folha if v.folha_id == folha.id)
    chave = (tipo, id(edificio), id(folha), id(criterios))
    assinatura = (getattr(folha, "formato", None), getattr(folha, "conteudo", None), len(edificio.documentos), vistas)
    g = m.get(chave)
    if g is not None and g[0] is edificio and g[1] is folha and g[2] is criterios and g[3] == assinatura:
        return g[4]
    r = conta()
    m[chave] = (edificio, folha, criterios, assinatura, r)
    return r


@dataclass(frozen=True)
class Papel:
    """O papel montado: tamanho, moldura (o retângulo de dentro das margens), carimbo e área útil (a moldura sem o
    carimbo, em dois retângulos: a faixa acima do carimbo e a faixa à esquerda dele, que se sobrepõem no canto)."""
    formato: str
    largura: float
    altura: float
    moldura: Retangulo
    carimbo: Retangulo
    faixas_livres: tuple[Retangulo, Retangulo]
    reservas: dict = None          # nome → retângulo: «notas», «corte» e «detalhes_tipicos» (as que os critérios pedem)
    faixa: bool = False            # MET.22e: o carimbo é a faixa no pé da folha (`carimbo.desenhar_faixa`)


def e_armadura(conteudo: str) -> bool:
    """Prancha de armadura: conteúdo «Armação de …» (pilares, vigas, lajes, fundações) e a de escadas e reservatórios
    (P.6g2: a prancha de escada do escritório é de armação, com a tabela e o resumo de aço)."""
    c = str(conteudo or "")
    return c.startswith("Armação") or c == "Escadas e reservatórios"


def com_observacoes(conteudo: str, criterios=None) -> bool:
    """O quadro de OBSERVAÇÕES do carimbo do escritório sai na prancha: as de armação, menos pilares e vigas quando os
    critérios `observacoes_pilares` / `observacoes_vigas` estão desligados (EO.5b, como a entrega da OBRA-3)."""
    if not e_armadura(conteudo):
        return False
    from estructo.modelo.pranchas import CriteriosPranchas
    c = criterios or CriteriosPranchas()
    if conteudo == "Armação de pilares":
        return bool(getattr(c, "observacoes_pilares", False))
    if conteudo in ("Armação de vigas", "Armação de vigas protendidas"):
        return bool(getattr(c, "observacoes_vigas", False))
    return True


FORMATOS_COM_FAIXA = ("A4", "A3")                       # da fabricação metálica: o carimbo inteiro tomaria a folha da peça
LARGURA_DA_FAIXA, ALTURA_DA_FAIXA = 265.0, 24.0        # mm; no A4 a faixa vai de lado a lado da moldura


def papel_da_folha(folha, criterios=None) -> Papel:
    area = tuple(getattr(folha, "area_corte", ()) or ())
    if len(area) == 2:                 # 27/11/2026: a área do corte ajustada nesta folha (até A4)
        from dataclasses import replace

        from estructo.modelo.pranchas import CriteriosPranchas
        criterios = replace(criterios or CriteriosPranchas(), largura_corte=float(area[0]),
                            altura_corte=float(area[1]))
    p = papel(folha.formato, criterios, getattr(folha, "conteudo", ""))
    if getattr(folha, "planta_no_pe", False) and p.reservas and "detalhes_tipicos" in p.reservas:
        # EO.2 (07/12/2026): a planta de fôrmas desce até o pé da folha; os detalhes típicos vão ao lado dela
        from dataclasses import replace
        p = replace(p, reservas={k: r for k, r in p.reservas.items() if k != "detalhes_tipicos"})
    return p


def papel(formato: str, criterios=None, conteudo: str = "") -> Papel:
    from estructo.modelo.pranchas import CriteriosPranchas
    if formato not in FORMATOS_MM:
        raise FolhaInvalida(f"formato {formato!r} (um de {', '.join(FORMATOS_MM)})")
    c = criterios or CriteriosPranchas()
    w, h = FORMATOS_MM[formato]
    moldura = (c.margem_esquerda, c.margem_demais, w - c.margem_demais, h - c.margem_demais)
    faixa = conteudo == CONTEUDO_DA_PASTA["metalicas"] and formato in FORMATOS_COM_FAIXA
    ls, hs = (min(LARGURA_DA_FAIXA, moldura[2] - moldura[0]), ALTURA_DA_FAIXA) if faixa else tamanho_do_carimbo(c, moldura)
    if moldura[2] - moldura[0] < ls or moldura[3] - moldura[1] < hs:
        raise FolhaInvalida(f"o carimbo de {ls:g} × {hs:g} mm não cabe na moldura do {formato}")
    carimbo = (moldura[2] - ls, moldura[1], moldura[2], moldura[1] + hs)
    acima = (moldura[0], carimbo[3], moldura[2], moldura[3])
    esquerda = (moldura[0], moldura[1], carimbo[0], moldura[3])
    reservas = _reservas(moldura, carimbo, c, e_armadura(conteudo), com_observacoes(conteudo, c))
    if conteudo == "Perspectivas":       # G.10: a folha das perspectivas não tem corte nem detalhes típicos no pé
        reservas = {k: r for k, r in reservas.items() if k == "notas"}
    elif conteudo in ("Cortes", CONTEUDO_DA_PASTA["metalicas"]):           # EO.2 (07/12/2026): a folha dos cortes do edifício é toda dos cortes, como
        reservas = {}                    # na entrega real (OBRA-3, folhas 031/032), sem notas, corte nem típicos; a metálica também (MET.22)
    elif conteudo == CONTEUDO_VIGAS_PROTENDIDAS and getattr(c, "notas_vigas_protendidas", None):
        # OBRA-3 R02, folha 016 (09/12/2026): a coluna do carimbo inteira é das notas das protendidas, como a entrega
        reservas = dict(reservas, notas=(carimbo[0], carimbo[3], moldura[2], moldura[3]))
        pe = float(getattr(c, "altura_pe_vigas_protendidas", 0.0) or 0.0)
        if pe > 0:           # o pé da folha (atenções, notas de protensão, ancoragens) é dos típicos
            reservas["detalhes_tipicos"] = (moldura[0], moldura[1], carimbo[0], min(moldura[1] + pe, moldura[3]))
    return Papel(formato, w, h, moldura, carimbo, (acima, esquerda), reservas, faixa)


def tamanho_do_carimbo(c, moldura=None) -> tuple[float, float]:
    """(largura, altura) do carimbo em mm: o do escritório tem as medidas da referência 004 (P.7m5), reduzidas por
    igual quando não cabem na moldura (A4; hipótese D-349); o provisório, as dos critérios (`largura_selo`,
    `altura_selo`)."""
    if getattr(c, "modelo_carimbo", "Provisório") == "Escritório":
        from estructo.desenho.carimbo import LARGURA_ESCRITORIO, altura_escritorio
        altura = altura_escritorio(c)
        k = 1.0
        if moldura is not None:
            k = min(1.0, (moldura[2] - moldura[0]) / LARGURA_ESCRITORIO, (moldura[3] - moldura[1]) / altura)
        return LARGURA_ESCRITORIO * k, altura * k
    return c.largura_selo, c.altura_selo


CONTEUDO_VIGAS_PROTENDIDAS = "Armação de vigas protendidas"      # emissao.CONTEUDO_VIGAS_PROTENDIDAS (sem importar)
NOMES_RESERVAS = {"notas": "notas", "corte": "corte esquemático", "detalhes_tipicos": "detalhes típicos"}
RESERVAS_LIVRES_PARA_O_CORTE_NOMES = (NOMES_RESERVAS["corte"], NOMES_RESERVAS["detalhes_tipicos"])   # 07/12/2026


def _reservas(moldura: Retangulo, carimbo: Retangulo, c, armadura: bool = False, observacoes: bool = True) -> dict:
    """Áreas reservadas (mm), cortadas pela moldura: notas acima do carimbo, alinhadas à direita da moldura; corte
    à esquerda do carimbo, no pé; detalhes típicos no pé, da margem esquerda até o corte (ou o carimbo). Na prancha
    de armadura valem `reservar_corte_armaduras`, `altura_detalhes_tipicos_armaduras` e `altura_notas_armaduras`."""
    saida = {}
    if c.reservar_notas and c.largura_notas > 0 and carimbo[3] < moldura[3]:
        topo = moldura[3]
        x0 = max(moldura[2] - c.largura_notas, moldura[0])
        if armadura and getattr(c, "modelo_carimbo", "") == "Escritório":
            # P.7m5: o quadro de observações da referência 006, na largura do carimbo, 2 mm acima dele
            from estructo.desenho.carimbo import ALTURA_OBSERVACOES, LARGURA_ESCRITORIO
            k = (carimbo[2] - carimbo[0]) / LARGURA_ESCRITORIO
            topo, x0 = min(carimbo[3] + ALTURA_OBSERVACOES * k, moldura[3]), carimbo[0]
            if not observacoes:      # EO.5b: sem o quadro (pilares, vigas), a reserva fica só no topo do carimbo
                topo = carimbo[3]
        elif armadura and getattr(c, "altura_notas_armaduras", 0.0) > 0:    # 15/11/2026: só o trecho das notas
            topo = min(carimbo[3] + c.altura_notas_armaduras, moldura[3])
        saida["notas"] = (x0, carimbo[3], moldura[2], topo)
    limite = carimbo[0]
    reservar_corte = c.reservar_corte_armaduras if armadura else c.reservar_corte
    altura_tipicos = c.altura_detalhes_tipicos_armaduras if armadura else c.altura_detalhes_tipicos
    if reservar_corte and c.largura_corte > 0 and c.altura_corte > 0:
        x0 = max(carimbo[0] - c.largura_corte, moldura[0])
        saida["corte"] = (x0, moldura[1], carimbo[0], min(moldura[1] + c.altura_corte, moldura[3]))
        limite = x0
    if c.reservar_detalhes_tipicos and altura_tipicos > 0 and limite > moldura[0]:
        saida["detalhes_tipicos"] = (moldura[0], moldura[1], limite, min(moldura[1] + altura_tipicos, moldura[3]))
    return saida


def _nivel_de_notas(doc, numero: int) -> bool:
    n = doc.nivel(numero) if hasattr(doc, "nivel") else None
    return n is not None and n.nome.strip().lower().startswith("nota")


def na_folha(doc, criterios=None):
    """O documento como entra na folha: sem as tabelas de ferros e resumos dele, que na prancha ficam só na tabela
    geral (pedido do Eng. Rodrigo de 14/11/2026 04h13 UTC), e sem as notas (nível «Notas», pedido das 04h27). Com
    «Relação por elemento» e «Notas de cada detalhe» ligados nos critérios, cada um volta."""
    import copy
    from estructo.modelo.pranchas import CriteriosPranchas
    c = criterios or CriteriosPranchas()
    tirar_tabela = not c.relacao_por_elemento
    tirar_notas = not c.notas_dos_detalhes
    from estructo.desenho.tarja_igualado import N_TARJA_FORA     # a tarja «Desenho fora do projeto» nunca vai à folha
    objetos = [o for o in getattr(doc, "objetos", [])
               if not (tirar_tabela and o.tabela is not None) and not (tirar_notas and _nivel_de_notas(doc, o.nivel))
               and o.nivel != N_TARJA_FORA]
    if len(objetos) == len(getattr(doc, "objetos", [])):
        return doc
    saida = copy.copy(doc)
    saida.objetos = objetos
    return saida


LARGURA_LETRA = 0.8        # largura média da letra Romans com o espaço, em alturas (como `ferramentas_ferro`)


def caixa_ocupada(doc, criterios=None):
    return _do_documento("ocupada", doc, criterios, lambda: _caixa_ocupada(doc, criterios))


def _caixa_ocupada(doc, criterios=None):
    """A caixa (m) que o documento ocupa na folha: a dos objetos (`documento.caixa`) mais o comprimento dos textos
    horizontais além da direita e a altura deles acima, e o comprimento dos textos em pé acima (27/11/2026: o título «ARMAÇÃO DAS ESTACAS…» e as notas do detalhe
    do FundaCalc passavam da caixa, que conta só o ponto de inserção do texto, e a vista seguinte caía em cima). O canto
    de baixo à esquerda não muda: a origem da vista (`_referencia`) é a mesma."""
    import math as _m

    from estructo.desenho import documento as dd
    from estructo.desenho.fonte_romans import largura_do_texto
    d = na_folha(doc, criterios)
    c = dd.caixa(d)
    if c is None:
        return None
    x1, y1 = c[2], c[3]
    k = getattr(doc, "escala", 50) / 1000.0
    metalica = (getattr(doc, "aplicacao", None) or {}).get("tipo") == "estrutura_metalica"
    for o in d.visiveis():
        a = o.anotacao
        if a is None or a.tipo != "Texto" or not a.texto or not a.pontos:
            continue
        alt = (a.altura_texto or 2.5) * k
        larg = LARGURA_LETRA * alt * max(len(linha) for linha in a.texto.splitlines() or [""])
        if metalica:               # AS.2z: a nota comprida em maiúsculas passa da média das letras e caía no desenho ao lado
            larg = max(larg, max(largura_do_texto(linha, alt) for linha in a.texto.splitlines() or [""]))
        x, y = a.pontos[0]
        sen = _m.sin(a.angulo or 0.0)
        if abs(sen) < 1e-6:
            x1, y1 = max(x1, x + larg), max(y1, y + alt)
        elif sen > 1.0 - 1e-6:              # em pé, lido de baixo para cima (as notas em pé do detalhe do FundaCalc)
            y1 = max(y1, y + larg)
    return (c[0], c[1], x1, y1)


def _referencia(doc) -> tuple[float, float]:
    from estructo.desenho import documento as dd

    def conta():
        c = dd.caixa(na_folha(doc))
        return (c[0], c[1]) if c is not None else (0.0, 0.0)
    return _do_documento("referencia", doc, None, conta)


def para_papel(vista: VistaFolha, ponto) -> tuple[float, float]:
    """Ponto do documento (m) no papel (mm): posição + (p − origem) × 1000 / N."""
    k = 1000.0 / vista.escala
    return (vista.posicao[0] + (ponto[0] - vista.origem[0]) * k, vista.posicao[1] + (ponto[1] - vista.origem[1]) * k)


def do_papel(vista: VistaFolha, ponto) -> tuple[float, float]:
    k = vista.escala / 1000.0
    return (vista.origem[0] + (ponto[0] - vista.posicao[0]) * k, vista.origem[1] + (ponto[1] - vista.posicao[1]) * k)


def caixa_no_papel(vista: VistaFolha, doc) -> Retangulo | None:
    """O retângulo (mm) que a vista ocupa: o recorte, ou a caixa do documento, levado ao papel."""
    r = tuple(vista.recorte) if vista.recorte else caixa_ocupada(doc)
    if r is None:
        return None
    a, b = para_papel(vista, (r[0], r[1])), para_papel(vista, (r[2], r[3]))
    return (a[0], a[1], b[0], b[1])


def _dentro(r: Retangulo, de: Retangulo, tol: float = 1e-6) -> bool:
    return r[0] >= de[0] - tol and r[1] >= de[1] - tol and r[2] <= de[2] + tol and r[3] <= de[3] + tol


def _cruza(a: Retangulo, b: Retangulo, tol: float = 1e-6) -> bool:
    return a[0] < b[2] - tol and b[0] < a[2] - tol and a[1] < b[3] - tol and b[1] < a[3] - tol


def cabe_relacao(r: Retangulo, p: Papel) -> bool:
    """A tabela geral do aço: dentro da moldura, fora do carimbo e das reservas, menos a coluna de notas, onde ela
    fica na prancha de armadura."""
    return _dentro(r, p.moldura) and not _cruza(r, p.carimbo) and not any(
        _cruza(r, a) for k, a in (p.reservas or {}).items() if k != "notas")


def cabe(r: Retangulo, p: Papel) -> bool:
    """O retângulo fica dentro da moldura, fora do carimbo e fora das áreas reservadas."""
    return _dentro(r, p.moldura) and not _cruza(r, p.carimbo) and not any(_cruza(r, a) for a in (p.reservas or {}).values())


def onde_cai(r: Retangulo, p: Papel) -> list[str]:
    """O que o retângulo invade: «fora da moldura», «carimbo» e o nome das áreas reservadas."""
    saida = [] if _dentro(r, p.moldura) else ["fora da moldura"]
    saida += ["carimbo"] if _cruza(r, p.carimbo) else []
    return saida + [NOMES_RESERVAS[k] for k, a in (p.reservas or {}).items() if _cruza(r, a)]


@com_memoria
def problemas_da_folha(edificio, folha, criterios=None) -> list[str]:
    """Avisos de montagem da folha (não bloqueiam): vista fora da moldura ou sobre o carimbo, vistas sobrepostas."""
    docs = documentos_por_id(edificio)
    p = papel_da_folha(folha, criterios)
    relacao = caixa_da_relacao(edificio, folha, criterios)
    caixas = []
    saida = []
    for v in vistas_da_folha(edificio, folha.id):
        r = caixa_no_papel(v, docs[v.documento_id]) if v.documento_id in docs else None
        if r is None:
            continue
        invadidos = onde_cai(r, p)
        if getattr(docs[v.documento_id], "tipo", "") == "detalhe_tipico" and _dentro(r, (p.reservas or {}).get(
                "detalhes_tipicos", (0.0, 0.0, -1.0, -1.0))):
            invadidos = [i for i in invadidos if i != NOMES_RESERVAS["detalhes_tipicos"]]   # o lugar dele (25/11)
        if getattr(docs[v.documento_id], "tipo", "") == "corte_esquematico":
            # 07/12/2026: o corte fica em qualquer lugar da área útil (a reserva dele e a dos detalhes típicos são
            # espaço vazio); só as notas, o carimbo, a moldura e os outros desenhos o travam
            invadidos = [i for i in invadidos if i not in RESERVAS_LIVRES_PARA_O_CORTE_NOMES]
        aplic = getattr(docs[v.documento_id], "aplicacao", None) or {}
        if _da_perspectiva(docs[v.documento_id]):       # 28/11/2026: pelas imagens e molduras, não pela caixa
            partes = _partes(v, docs[v.documento_id])
            invadidos = [i for i in invadidos if i == "fora da moldura"
                         or any(i in onde_cai(x, p) for x in partes)]
        if aplic.get("tipo") == "perspectiva_nota" or aplic.get("coluna_das_notas") \
                or _da_perspectiva(docs[v.documento_id]):
            invadidos = [i for i in invadidos if i != NOMES_RESERVAS["notas"]]              # o lugar dela (G.10)
        if invadidos:
            saida.append(f"{v.nome or 'Vista'} na folha {folha.titulo}: {', '.join(invadidos)}.")
        from estructo.desenho import chamada_detalhe as ch
        if ch.e_ampliado(docs[v.documento_id]) and ch.origem_id(docs[v.documento_id]) not in docs:
            saida.append(f"{v.nome or 'Vista'}: o desenho de origem da chamada não está mais no projeto.")
        if relacao is not None and _cruza(r, relacao):
            saida.append(f"{v.nome or 'Vista'} sobrepõe a relação do aço na folha {folha.titulo}.")
        for nome, outra, w in caixas:
            if _cruza(r, outra) and _sobrepoe(v, docs[v.documento_id], w, docs[w.documento_id]):
                saida.append(f"{v.nome or 'Vista'} sobrepõe {nome} na folha {folha.titulo}.")
        caixas.append((v.nome or "vista", r, v))
    return saida


def caixa_da_relacao(edificio, folha, criterios=None) -> Retangulo | None:
    """P.7d: o retângulo (mm) da relação e do resumo do aço da folha (None sem ferro)."""
    from estructo.desenho import relacao_prancha as rp

    def conta():
        d = rp.desenho(edificio, folha, criterios)
        return rp.caixa(d) if d is not None else None
    return _da_folha("relacao", edificio, folha, criterios, conta)


def _caixas_da_relacao(edificio, folha, criterios=None) -> list:
    """As caixas (mm) de cada tabela da relação do aço da folha (`relacao_prancha.caixas`), guardadas na memória."""
    from estructo.desenho import relacao_prancha as rp
    return _da_folha("caixas_relacao", edificio, folha, criterios,
                     lambda: rp.caixas(rp.desenho(edificio, folha, criterios)))


def vistas_da_folha(edificio, folha_id: str) -> list[VistaFolha]:
    return [v for v in edificio.vistas_folha if v.folha_id == folha_id]


def lugar_livre(edificio, folha, largura: float, altura: float, criterios=None,
                evitar=(), voltar_ao_topo: bool = True) -> tuple[float, float] | None:
    """Canto inferior esquerdo (mm) do primeiro lugar livre para um retângulo de largura × altura, varrendo a área
    útil de cima para baixo e da esquerda para a direita, com o espaçamento dos critérios entre as vistas (a
    montagem automática pelos critérios é a P.7e). `evitar`: retângulos a mais tratados como ocupados (a P.7e passa
    a relação do aço já crescida com a vista nova). `voltar_ao_topo` (só nas linhas): sem lugar depois do último
    detalhe, procura do alto da folha; a montagem passa False (ordem estrita, nada volta a preencher um vão de
    cima). None se não couber."""
    from estructo.modelo.pranchas import ORDENACOES, CriteriosPranchas
    c = criterios or CriteriosPranchas()
    p = papel_da_folha(folha, c)
    docs = documentos_por_id(edificio)
    ocupados = []
    for v in vistas_da_folha(edificio, folha.id):
        r = caixa_no_papel(v, docs[v.documento_id]) if v.documento_id in docs else None
        if r is not None:
            ocupados.append((r[0] - c.espacamento_horizontal, r[1] - c.espacamento_vertical,
                             r[2] + c.espacamento_horizontal, r[3] + c.espacamento_vertical))
    relacao = caixa_da_relacao(edificio, folha, criterios)
    if relacao is not None:       # P.7d/P.7e: a relação do aço e a coluna dela abaixo, onde ela cresce
        from estructo.desenho import relacao_prancha as rp
        col = rp.coluna(folha, criterios)
        ocupados.append((relacao[0] - c.espacamento_horizontal, col[1], col[2], relacao[3] + c.espacamento_vertical))
    for r in evitar:
        ocupados.append((r[0] - c.espacamento_horizontal, r[1] - c.espacamento_vertical,
                         r[2] + c.espacamento_horizontal, r[3] + c.espacamento_vertical))
    a = c.afastamento_moldura                 # afastamento mínimo dos detalhes até a moldura
    x0, y0, x1, y1 = p.moldura[0] + a, p.moldura[1] + a, p.moldura[2] - a, p.moldura[3] - a
    passo = 5.0
    if getattr(c, "distribuir_em_linhas", False) and c.ordenacao == ORDENACOES[0]:
        caixas = [caixa_no_papel(v, docs[v.documento_id]) for v in vistas_da_folha(edificio, folha.id)
                  if v.documento_id in docs]
        return _em_linhas([r for r in caixas if r is not None], largura, altura, p, ocupados,
                          (x0, y0, x1, y1), c.espacamento_vertical, passo, voltar_ao_topo)
    y = y1 - altura
    while y >= y0 - 1e-9:
        x = x0
        while x + largura <= x1 + 1e-9:
            r = (x, y, x + largura, y + altura)
            if cabe(r, p) and not any(_cruza(r, o) for o in ocupados):
                return (x, y)
            x += passo
        y -= passo
    return None


def _em_linhas(caixas, largura, altura, p, ocupados, area, esp_v, passo, voltar_ao_topo=True):
    """Pedido de 15/11/2026 01h34 Cuiabá: os detalhes em linhas alinhadas pelo topo, em ordem crescente da esquerda
    para a direita e de cima para baixo. A linha atual é a do último detalhe na ordem de leitura (o mesmo topo); o novo entra à
    direita dele, no primeiro lugar livre da linha. Sem lugar, abre a linha de baixo: topo = a base mais baixa da linha
    atual menos o espaçamento vertical. O espaçamento horizontal já está nos `ocupados`. None se não couber."""
    x0, y0, x1, y1 = area

    def na_linha(topo, x):
        y = topo - altura
        if y < y0 - 1e-9:
            return None
        while x + largura <= x1 + 1e-9:
            r = (x, y, x + largura, topo)
            if cabe(r, p) and not any(_cruza(r, o) for o in ocupados):
                return (x, y)
            x += passo
        return None
    def descendo(topo, x):
        while topo - altura >= y0 - 1e-9:
            pos = na_linha(topo, x)
            if pos is not None:
                return pos
            da_linha = [r for r in caixas if abs(r[3] - topo) < 1e-6]
            base = min((r[1] for r in da_linha), default=topo - passo)
            topo, x = min(base - esp_v, topo - passo), x0
        return None
    if not caixas:
        return descendo(y1, x0)
    ultima = min(caixas, key=lambda r: (round(r[3], 6), -r[2]))   # o último na ordem de leitura
    # depois do último não coube (por exemplo, uma vista posta à mão no pé da folha): procura do alto da folha
    # OBRA-3 R02, folha 011 (Eng. Rodrigo, 08/12/2026: ordem crescente, da esquerda para a direita e de cima para
    # baixo): na montagem o detalhe que vem depois não volta ao alto da folha preencher o vão (V28 entrava depois da
    # V16); sem lugar depois do último, vai para a folha de continuação
    pos = descendo(ultima[3], ultima[2])
    return pos if pos is not None or not voltar_ao_topo else descendo(y1, x0)


# --- comandos (diferença e desfazer) ---------------------------------------------------------------------------------
def documento_no_projeto(edificio, doc):
    """Grava um documento de desenho no projeto (D-262): o documento solto passa a morar no `.estr`."""
    from estructo.desenho import documento as dd
    from estructo.modelo import comandos as cm
    erros = dd.validar(doc)
    if erros:
        raise cm.ComandoRecusado("; ".join(erros))
    if any(d.id == doc.id for d in edificio.documentos):
        raise cm.ComandoRecusado(f"o documento {doc.nome} já está no projeto")
    return cm.criar(edificio, doc)


def inserir_vista(edificio, folha_id: str, documento_id: str, escala: int | None = None,
                  posicao: tuple[float, float] | None = None, criterios=None):
    """Vista nova do documento na folha: escala do documento (ou a dada) e, sem posição, o primeiro lugar livre da
    área útil (recusa se não couber). A origem é o canto inferior esquerdo da caixa do documento."""
    from estructo.modelo import comandos as cm
    folha = next((f for f in edificio.folhas if f.id == folha_id), None)
    doc = next((d for d in edificio.documentos if d.id == documento_id), None)
    if folha is None or doc is None:
        raise cm.ComandoRecusado("folha ou documento que não existe")
    # pedido do Eng. Rodrigo (26/11/2026 22h16 Cuiabá): o mesmo desenho não entra duas vezes nas folhas
    ja = next((v for v in edificio.vistas_folha if v.documento_id == documento_id), None)
    if ja is not None:
        onde = next((f.titulo for f in edificio.folhas if f.id == ja.folha_id), "outra folha")
        raise cm.ComandoRecusado(f"{doc.nome} já está na folha {onde}")
    escala = int(escala or doc.escala)
    origem = _referencia(doc)
    if posicao is None:
        c = caixa_ocupada(doc) or (0.0, 0.0, 0.0, 0.0)
        largura, altura = (c[2] - c[0]) * 1000.0 / escala, (c[3] - c[1]) * 1000.0 / escala
        posicao = lugar_livre(edificio, folha, largura, altura, criterios)
        if posicao is None:
            raise cm.ComandoRecusado(f"{doc.nome} a 1:{escala} não cabe na folha {folha.titulo}")
    vista = VistaFolha(folha_id, documento_id, escala, (float(posicao[0]), float(posicao[1])), origem,
                       nome=f"{doc.nome} 1:{escala}")
    return _sem_tarja_fora(edificio, documento_id, cm.criar(edificio, vista))


def mover_vista(edificio, vista_id: str, dx: float, dy: float):
    from estructo.modelo import comandos as cm
    v = cm.localizar(edificio, vista_id)[3]
    return cm.alterar(edificio, vista_id, posicao=(v.posicao[0] + dx, v.posicao[1] + dy))


def alterar_vista(edificio, vista_id: str, **campos):
    """Escala, posição, origem, recorte e nome; trocar a escala mantém o centro da vista no papel."""
    from estructo.modelo import comandos as cm
    v = cm.localizar(edificio, vista_id)[3]
    if "escala" in campos and "posicao" not in campos and campos["escala"] != v.escala:
        doc = next((d for d in edificio.documentos if d.id == v.documento_id), None)
        r = caixa_no_papel(v, doc) if doc is not None else None
        if r is not None:
            cx, cy = (r[0] + r[2]) / 2, (r[1] + r[3]) / 2
            centro_doc = do_papel(v, (cx, cy))
            k = 1000.0 / int(campos["escala"])
            campos["posicao"] = (cx - (centro_doc[0] - v.origem[0]) * k, cy - (centro_doc[1] - v.origem[1]) * k)
    if campos.get("escala", v.escala) != v.escala and "nome" not in campos and v.nome.endswith(f"1:{v.escala}"):
        campos["nome"] = v.nome[: -len(f"1:{v.escala}")] + f"1:{int(campos['escala'])}"
    return cm.alterar(edificio, vista_id, **campos)


def apagar_vista(edificio, vista_id: str, fora_do_projeto: bool = True):
    """Tira a vista da folha. Pedido de 25/11/2026: o detalhe de armadura que fica sem nenhuma vista (fora da
    emissão, confirmado pelo usuário) ganha a tarja «Desenho fora do projeto», na mesma diferença (um Ctrl+Z volta
    os dois). O detalhe típico, que é só uma cópia da biblioteca, não ganha tarja."""
    import copy

    from estructo.desenho import tarja_igualado as tj
    from estructo.modelo import comandos as cm
    dif = cm.apagar(edificio, [vista_id])
    v = cm.localizar(edificio, vista_id)[3]
    doc = next((d for d in edificio.documentos if d.id == v.documento_id), None)
    outras = [x for x in edificio.vistas_folha if x.documento_id == v.documento_id and x.id != vista_id]
    if not fora_do_projeto or doc is None or outras or doc.tipo == "detalhe_tipico" or tj.fora_do_projeto(doc):
        return dif
    novo = copy.deepcopy(doc)
    if not tj.tarjar_fora(novo):
        return dif
    marca = cm.alterar(edificio, doc.id, niveis=novo.niveis, objetos=novo.objetos, folha_de_origem=v.folha_id)
    return cm.Diferenca(f"Tirar {v.nome or 'a vista'} da folha (desenho fora do projeto)", edificio.id,
                        alterados=marca.alterados, apagados=dif.apagados)


def _sem_tarja_fora(edificio, documento_id: str, dif):
    """A vista nova do documento que estava fora do projeto: a tarja sai na mesma diferença (25/11/2026)."""
    import copy

    from estructo.desenho import tarja_igualado as tj
    from estructo.modelo import comandos as cm
    doc = next((d for d in edificio.documentos if d.id == documento_id), None)
    if doc is None or not tj.fora_do_projeto(doc):
        return dif
    novo = copy.deepcopy(doc)
    tj.tirar_tarja_fora(novo)
    tira = cm.alterar(edificio, doc.id, niveis=novo.niveis, objetos=novo.objetos, folha_de_origem="")
    return cm.Diferenca(dif.descricao, edificio.id, criados=dif.criados, alterados=tira.alterados)


def voltar_para_folha(edificio, documento_id: str, criterios=None):
    """Botão direito no desenho fora do projeto (⛔) da árvore, pedido de 25/11/2026: o desenho volta para a folha de
    onde saiu e a folha é reorganizada pela regra da montagem (ordem natural da numeração, `montagem.redistribuir`),
    de modo que ele cai na sequência em que estava. A tarja sai e a folha de origem é esquecida. Uma diferença só (um
    Ctrl+Z desfaz tudo). Recusa sem folha de origem, com a folha apagada ou quando ele não cabe mais nela."""
    from estructo.desenho import montagem as mt
    from estructo.modelo import comandos as cm
    doc = next((d for d in edificio.documentos if d.id == documento_id), None)
    if doc is None or not doc.folha_de_origem:
        raise cm.ComandoRecusado("o desenho não tem folha de origem (use «Pôr em folha nova»)")
    folha = next((f for f in edificio.folhas if f.id == doc.folha_de_origem), None)
    if folha is None:
        raise cm.ComandoRecusado(f"a folha de origem de {doc.nome} não existe mais (use «Pôr em folha nova»)")
    ins = inserir_vista(edificio, folha.id, documento_id, posicao=(0.0, 0.0), criterios=criterios)
    vista = next(e.objeto for e in ins.criados if e.tipo == "VistaFolha")
    cm.aplicar(edificio, ins)
    try:
        r = mt.redistribuir(edificio, folha.id, criterios)
    finally:
        cm.reverter(edificio, ins)
    if vista.id in r.nao_couberam:
        raise cm.ComandoRecusado(f"{doc.nome} não cabe mais na folha {folha.titulo} (use «Pôr em folha nova»)")
    final = next((e.depois for e in r.diferenca.alterados if e.id == vista.id), vista)
    criados = tuple(cm.Entrada(e.id, e.tipo, e.pavimento_id, e.indice, final if e.id == vista.id else e.objeto)
                    for e in ins.criados)
    outros = tuple(e for e in r.diferenca.alterados if e.id != vista.id)
    return cm.Diferenca(f"Voltar {doc.nome} para a folha {folha.titulo}", edificio.id, criados=criados,
                        alterados=ins.alterados + outros)


def folha_nova_para(edificio, documento_id: str, criterios=None):
    """«Pôr em folha nova» (pedido de 25/11/2026): a folha que recebe o desenho fora do projeto. O conteúdo vem da
    categoria do desenho (vigas → «Armação de vigas»...), o nome do padrão de nomenclatura dos critérios
    (`emissao.titulo_sugerido`) e o formato do primeiro da lista de preferência do conteúdo em que o desenho cabe
    (`emissao.formatos_preferidos`; nenhum cabe → o primeiro, e a inserção recusa). Pavimento: o do desenho (vazio
    nas pastas do edifício). Não muda o edifício: a tela põe a folha e depois a vista."""
    from estructo.desenho import arvore_detalhes as ad
    from estructo.modelo import comandos as cm
    from estructo.modelo import emissao as em
    doc = next((d for d in edificio.documentos if d.id == documento_id), None)
    if doc is None:
        raise cm.ComandoRecusado("documento que não existe")
    pasta = ad.pasta_efetiva(doc)
    conteudo = CONTEUDO_DA_PASTA.get(pasta, "Detalhes")
    nomes = {p.id: p.nome for p in edificio.pavimentos}
    pav = "" if pasta in ad.PASTAS_DO_EDIFICIO or doc.pavimento_id not in nomes else doc.pavimento_id
    escritorio = getattr(criterios, "modelo_carimbo", "") == "Escritório"
    titulo = em.titulo_sugerido(conteudo, nomes.get(pav, ""), edificio.folhas, escritorio, pav, criterios)
    c = caixa_ocupada(doc) or (0.0, 0.0, 0.0, 0.0)
    largura, altura = (c[2] - c[0]) * 1000.0 / doc.escala, (c[3] - c[1]) * 1000.0 / doc.escala
    formatos = em.formatos_preferidos(conteudo, criterios)
    for formato in formatos:
        folha = em.Folha(titulo, conteudo, formato, pav)
        if lugar_livre(edificio, folha, largura, altura, criterios) is not None:
            return folha
    return em.Folha(titulo, conteudo, formatos[0], pav)


# a categoria do desenho na árvore → o conteúdo da folha nova
CONTEUDO_DA_PASTA = {"vigas": "Armação de vigas", "lajes": "Armação de lajes", "pilares": "Armação de pilares",
                     "fundacoes": "Armação de fundações", "contencoes": "Armação de fundações",
                     "escadas": "Escadas e reservatórios", "desenhos": "Detalhes",
                     "pre_moldados": "Peças pré-moldadas", "metalicas": "Estrutura metálica"}



# --- alinhamento ao mover (pedido de 25/11/2026) ---------------------------------------------------------------------
@dataclass
class Alinhamento:
    """O ajuste (mm de papel) que encosta o retângulo movido no alinhamento dos vizinhos e as linhas auxiliares a
    mostrar: (x0, y0, x1, y1) de cada guia, cobrindo o retângulo e o vizinho alinhado."""
    dx: float = 0.0
    dy: float = 0.0
    guias: list = field(default_factory=list)


def alinhar(r: Retangulo, outros, tolerancia: float) -> Alinhamento:
    """Alinhamento do retângulo `r` (o desenho sendo movido) com os `outros` desenhos da folha, como as guias
    inteligentes dos programas de desenho. Em x, as bordas esquerda e direita e o centro de `r` contra as mesmas
    referências de cada vizinho (alinhado com o desenho acima ou abaixo); em y, a base, o topo e o centro (alinhado
    com o desenho à esquerda ou à direita). Em cada direção vale o par mais próximo dentro da `tolerancia` (mm);
    o ajuste é a diferença. Sem par dentro da tolerância, a direção não muda."""
    def refs(a, b):
        return (a, (a + b) / 2.0, b)

    def melhor(proprias, de_outro):
        achado = None
        for o in outros:
            for k, alvo in enumerate(de_outro(o)):
                for j, p in enumerate(proprias):
                    d = alvo - p
                    if abs(d) <= tolerancia + 1e-9 and (achado is None or abs(d) < abs(achado[0]) - 1e-9):
                        achado = (d, alvo, o)
        return achado

    ax = melhor(refs(r[0], r[2]), lambda o: refs(o[0], o[2]))
    ay = melhor(refs(r[1], r[3]), lambda o: refs(o[1], o[3]))
    dx = ax[0] if ax else 0.0
    dy = ay[0] if ay else 0.0
    guias = []
    if ax:                       # guia vertical em x = alvo, do vizinho até o retângulo já ajustado
        _, x, o = ax
        guias.append((x, min(o[1], r[1] + dy), x, max(o[3], r[3] + dy)))
    if ay:                       # guia horizontal em y = alvo
        _, y, o = ay
        guias.append((min(o[0], r[0] + dx), y, max(o[2], r[2] + dx), y))
    return Alinhamento(dx, dy, guias)


# --- detalhe típico na folha (pedido de 25/11/2026) ------------------------------------------------------------------
def lugar_no_pe(edificio, folha, largura: float, altura: float, criterios=None) -> tuple[float, float] | None:
    """Canto inferior esquerdo (mm) do lugar do detalhe típico, no pé da folha (pedido de 25/11/2026): na área
    reservada aos detalhes típicos, se a folha tem uma e o detalhe cabe nela; senão, na área útil, varrendo de BAIXO
    para cima e da esquerda para a direita (fora do carimbo, das reservas e da relação do aço). Sempre com o
    afastamento da moldura e o espaçamento dos critérios entre as vistas. None se não couber."""
    from estructo.modelo.pranchas import CriteriosPranchas
    c = criterios or CriteriosPranchas()
    p = papel_da_folha(folha, c)
    a = c.afastamento_moldura
    docs = documentos_por_id(edificio)
    ocupados = []
    for v in vistas_da_folha(edificio, folha.id):
        r = caixa_no_papel(v, docs[v.documento_id]) if v.documento_id in docs else None
        if r is not None:
            ocupados.append((r[0] - c.espacamento_horizontal, r[1] - c.espacamento_vertical,
                             r[2] + c.espacamento_horizontal, r[3] + c.espacamento_vertical))
    relacao = caixa_da_relacao(edificio, folha, c)
    if relacao is not None:
        ocupados.append((relacao[0] - c.espacamento_horizontal, relacao[1] - c.espacamento_vertical,
                         relacao[2] + c.espacamento_horizontal, relacao[3] + c.espacamento_vertical))
    reserva = (p.reservas or {}).get("detalhes_tipicos")

    def varrer(x0, y0, x1, y1, valido):
        y = y0
        while y + altura <= y1 + 1e-9:
            x = x0
            while x + largura <= x1 + 1e-9:
                r = (x, y, x + largura, y + altura)
                if valido(r) and not any(_cruza(r, o) for o in ocupados):
                    return (x, y)
                x += 5.0
            y += 5.0
        return None
    if reserva is not None:
        pos = varrer(reserva[0] + a, reserva[1] + a, reserva[2] - a, reserva[3], lambda r: True)
        if pos is not None:
            return pos
        # D-1474 (10/12/2026, obra real): o detalhe mais alto que a reserva sobe a partir dela, na largura dela, até
        # encostar na planta (os detalhes do Térreo da OBRA-1 iam para fora do papel com o pé livre)
        pos = varrer(reserva[0] + a, reserva[1] + a, reserva[2] - a, p.moldura[3] - a, lambda r: True)
        if pos is not None:
            return pos
    m = p.moldura
    return varrer(m[0] + a, m[1] + a, m[2] - a, m[3] - a, lambda r: cabe(r, p))


FOLGA_FORA_MM = 20.0     # afastamento do detalhe que não coube, posto do lado de fora, à direita do papel


@com_memoria
def vistas_impressas(edificio, folha, criterios=None) -> list[VistaFolha]:
    """As vistas que saem na emissão (DXF e PDF), na relação do aço e na escala do carimbo: todas menos as que
    ficaram inteiras do lado de fora do papel (pedido de 25/11/2026: o detalhe típico sem lugar fica fora da folha e
    não sai)."""
    p = papel_da_folha(folha, criterios)
    docs = documentos_por_id(edificio)
    saida = []
    for v in vistas_da_folha(edificio, folha.id):
        r = caixa_no_papel(v, docs[v.documento_id]) if v.documento_id in docs else None
        if r is None or _cruza(r, (0.0, 0.0, p.largura, p.altura)):
            saida.append(v)
    return saida


def fora_do_papel(edificio, folha, criterios=None) -> list[VistaFolha]:
    impressas = {v.id for v in vistas_impressas(edificio, folha, criterios)}
    return [v for v in vistas_da_folha(edificio, folha.id) if v.id not in impressas]


def _lugar_fora(edificio, folha, largura: float, altura: float, criterios=None) -> tuple[float, float]:
    """Do lado de fora, à direita do papel, de cima para baixo depois dos que já estão lá."""
    p = papel_da_folha(folha, criterios)
    docs = documentos_por_id(edificio)
    x = p.largura + FOLGA_FORA_MM
    y = p.altura - altura
    for v in fora_do_papel(edificio, folha, criterios):
        r = caixa_no_papel(v, docs[v.documento_id]) if v.documento_id in docs else None
        if r is not None and r[0] >= p.largura:
            y = min(y, r[1] - FOLGA_FORA_MM - altura)
    return (x, y)


def adicionar_detalhes_tipicos(edificio, folha_id: str, detalhes, criterios=None):
    """«Adicionar detalhe típico» com os detalhes escolhidos na biblioteca (pedido de 25/11/2026): cada um vira um
    documento do projeto (uma cópia com id próprio) e entra como um detalhe da prancha, na escala dele, nesta ordem
    de lugar: a faixa livre do pé da folha (`lugar_no_pe`); senão, onde couber na folha (`lugar_livre`); senão, do
    lado de fora do papel, à direita (não sai na emissão nem no PDF). Uma diferença só (um Ctrl+Z desfaz tudo).
    Devolve (diferença, ids dos documentos que ficaram fora)."""
    import dataclasses

    from estructo.desenho import documento as dd
    from estructo.modelo import comandos as cm
    from estructo.modelo.emissao import _novo_id
    folha = next((f for f in edificio.folhas if f.id == folha_id), None)
    if folha is None:
        raise cm.ComandoRecusado("folha que não existe")
    feitas, fora = [], []
    try:
        for detalhe in detalhes:
            if (getattr(detalhe, "parametros", None) or {}).get("detalhe_bim"):     # detalhe BIM salvo (01/12/2026)
                from estructo.desenho.detalhe3d_folha import copia_para_folha
                doc = copia_para_folha(edificio, detalhe.parametros["detalhe_bim"])
            else:
                doc = dataclasses.replace(dd.de_detalhe(detalhe), id=_novo_id())
            criar_doc = documento_no_projeto(edificio, doc)
            cm.aplicar(edificio, criar_doc)
            feitas.append(criar_doc)
            c = caixa_ocupada(doc) or (0.0, 0.0, 0.0, 0.0)
            largura, altura = (c[2] - c[0]) * 1000.0 / doc.escala, (c[3] - c[1]) * 1000.0 / doc.escala
            posicao = (lugar_no_pe(edificio, folha, largura, altura, criterios)
                       or lugar_livre(edificio, folha, largura, altura, criterios))
            if posicao is None:
                posicao = _lugar_fora(edificio, folha, largura, altura, criterios)
                fora.append(doc.id)
            criar_vista = inserir_vista(edificio, folha_id, doc.id, posicao=posicao, criterios=criterios)
            cm.aplicar(edificio, criar_vista)
            feitas.append(criar_vista)
    finally:
        for dif in reversed(feitas):
            cm.reverter(edificio, dif)
    nomes = ", ".join(d.nome for d in detalhes)
    return cm._juntar(f"Adicionar detalhe típico {nomes}", edificio, feitas), fora


def adicionar_detalhe_tipico(edificio, folha_id: str, detalhe, criterios=None):
    """Um detalhe só (a diferença de `adicionar_detalhes_tipicos`)."""
    return adicionar_detalhes_tipicos(edificio, folha_id, [detalhe], criterios)[0]


RESERVAS_LIVRES_PARA_O_CORTE = ("corte", "detalhes_tipicos")      # 07/12/2026


@com_memoria
def conflitos_da_posicao(edificio, folha, vista_id: str, posicao, criterios=None, documento_id: str = "",
                         ignorar=()) -> list[str]:
    """Pedido de 25/11/2026: o detalhe de armadura nunca fica fora da prancha, sobre outro desenho ou sobre o
    carimbo. Devolve o que a vista (ou a vista nova do `documento_id`) invadiria em `posicao` (mm de papel); vazio =
    pode. O detalhe típico ainda pode ficar inteiro do lado de fora do papel (não sai na emissão); no papel, segue a
    mesma regra, a não ser na área reservada aos detalhes típicos, que é o lugar dele."""
    import copy
    docs = documentos_por_id(edificio)
    v = next((x for x in edificio.vistas_folha if x.id == vista_id), None)
    if v is None:
        doc = docs.get(documento_id)
        if doc is None:
            return []
        v = VistaFolha(folha.id, doc.id, doc.escala, tuple(posicao), _referencia(doc), nome=doc.nome)
    else:
        v = copy.copy(v)
        v.posicao = tuple(posicao)
    doc = docs.get(v.documento_id)
    r = caixa_no_papel(v, doc) if doc is not None else None
    if r is None:
        return []
    p = papel_da_folha(folha, criterios)
    tipico = getattr(doc, "tipo", "") == "detalhe_tipico"
    if tipico and not _cruza(r, (0.0, 0.0, p.largura, p.altura)):
        return []
    saida = []
    if not _dentro(r, p.moldura):
        saida.append("fora da prancha")
    partes = _partes(v, doc)                # a perspectiva pelas imagens e molduras (28/11/2026); o resto, a caixa
    if any(_cruza(x, p.carimbo) for x in partes):
        saida.append("sobre o carimbo")
    aplic = getattr(doc, "aplicacao", None) or {}
    # G.10: a NOTA é das notas; G.10b2: a perspectiva isolada do pavimento mora na coluna das notas, acima da NOTA;
    # 28/11/2026: os detalhes ampliados das perspectivas também podem ir para o vazio da coluna das notas
    nota = aplic.get("tipo") == "perspectiva_nota" or bool(aplic.get("coluna_das_notas")) or _da_perspectiva(doc)
    # 27/11/2026: o corte é do lugar dele; 07/12/2026 (pedido do Eng. Rodrigo): e pode ficar em qualquer lugar,
    # mesmo saindo da reserva dele (com a escala maior, não cabe nela) ou passando pela dos detalhes típicos
    corte = getattr(doc, "tipo", "") == "corte_esquematico"
    # EO.3 (07/12/2026, 002 da entrega): com o corte esquemático já na folha, o detalhe típico pode usar a sobra da
    # reserva do corte (o cruzamento com o próprio corte segue barrado, pela caixa dele, abaixo)
    corte_posto = tipico and any(getattr(docs.get(o.documento_id), "tipo", "") == "corte_esquematico"
                                 for o in vistas_da_folha(edificio, folha.id) if o.id != v.id)
    for k, area in (p.reservas or {}).items():
        if _cruza(r, area) and not (tipico and k == "detalhes_tipicos") and not (nota and k == "notas") \
                and not (corte and k in RESERVAS_LIVRES_PARA_O_CORTE) and not (corte_posto and k == "corte"):
            saida.append(f"sobre a área de {NOMES_RESERVAS[k]}")
    relacao = caixa_da_relacao(edificio, folha, criterios)
    if relacao is not None and any(_cruza(x, relacao) for x in partes):
        from estructo.desenho import relacao_prancha as rp
        # 09/12/2026: na folha das protendidas a relação pode morar no vão de dentro do detalhe (pelos objetos dele)
        tabelas = _caixas_da_relacao(edificio, folha, criterios)
        if not rp._com_coluna_de_notas(folha, criterios) or any(
                _cruza(x, q) for x in rp.caixas_dos_objetos(v, doc) for q in tabelas):
            saida.append("sobre a relação do aço")
    for outra in vistas_da_folha(edificio, folha.id):
        if outra.id == v.id or outra.id in ignorar or outra.documento_id not in docs:
            continue
        o = caixa_no_papel(outra, docs[outra.documento_id])
        if o is None or not _cruza(r, o):
            continue
        if not _sobrepoe(v, doc, outra, docs[outra.documento_id]):
            continue
        saida.append(f"sobre {outra.nome or 'outro desenho'}")
    return saida


TIPOS_DA_PERSPECTIVA = ("perspectiva", "perspectiva_titulo")      # perspectivas_folha.TIPO_APLICACAO, TIPO_TITULO


def _da_perspectiva(doc) -> bool:
    return (getattr(doc, "aplicacao", None) or {}).get("tipo") in TIPOS_DA_PERSPECTIVA


def _sobrepoe(v, doc, outra, doc_outra) -> bool:
    """As caixas das duas vistas já se cruzam: é sobreposição de verdade? Entre perspectivas da mesma folha
    (28/11/2026), só se as imagens gerais se cruzam: as chamadas e os detalhes ampliados de uma passam pela caixa
    envolvente da outra, como na prancha 001. Perspectiva com outro desenho: pelas partes dela (imagens e molduras
    dos detalhes), não pela caixa envolvente."""
    a, b = _da_perspectiva(doc), _da_perspectiva(doc_outra)
    if a and b:
        return any(_cruza(x, y) for x in _caixas_de_perspectiva(v, doc)
                   for y in _caixas_de_perspectiva(outra, doc_outra))
    if a or b:
        return any(_cruza(x, y) for x in _partes(v, doc) for y in _partes(outra, doc_outra))
    return True


def _partes(vista, doc) -> list[tuple]:
    """No papel: o que a vista ocupa de fato. Perspectiva: cada imagem (a dos detalhes ampliados com a folga da
    moldura); título e demais desenhos: a caixa envolvente."""
    figs = (doc.aplicacao or {}).get("dados", {}).get("figuras", []) if _da_perspectiva(doc) else []
    if not figs:
        c = caixa_no_papel(vista, doc)
        return [c] if c is not None else []
    from estructo.desenho.perspectivas_detalhes import FOLGA_MOLDURA_MM
    saida = []
    for f in figs:
        a, b = para_papel(vista, f["caixa"][:2]), para_papel(vista, f["caixa"][2:])
        g = FOLGA_MOLDURA_MM if f.get("recorte") else 0.0
        saida.append((min(a[0], b[0]) - g, min(a[1], b[1]) - g, max(a[0], b[0]) + g, max(a[1], b[1]) + g))
    return saida


def _caixas_de_perspectiva(vista, doc) -> list[tuple]:
    """No papel: as caixas das imagens gerais da perspectiva (sem os detalhes ampliados); o título, a caixa dele."""
    figs = [f for f in (doc.aplicacao or {}).get("dados", {}).get("figuras", []) if not f.get("recorte")]
    if not figs:
        c = caixa_no_papel(vista, doc)
        return [c] if c is not None else []
    saida = []
    for f in figs:
        a, b = para_papel(vista, f["caixa"][:2]), para_papel(vista, f["caixa"][2:])
        saida.append((min(a[0], b[0]), min(a[1], b[1]), max(a[0], b[0]), max(a[1], b[1])))
    return saida


@com_memoria
def conflitos_da_folha(edificio, folha, criterios=None) -> list[str]:
    """Pedido de 25/11/2026: os conflitos que TRAVAM salvar e emitir a folha: desenho fora da prancha, sobre outro
    desenho, sobre o carimbo, sobre uma área reservada ou sobre a relação do aço (`conflitos_da_posicao` de cada
    vista onde ela está). O detalhe típico inteiro do lado de fora do papel não é conflito: ele só não sai. Cada
    sobreposição entre duas vistas aparece uma vez."""
    saida, vistos = [], set()
    nomes = {v.id: v.nome or "Vista" for v in vistas_da_folha(edificio, folha.id)}
    for v in vistas_da_folha(edificio, folha.id):
        ignorar = {i for i in vistos}
        problemas = conflitos_da_posicao(edificio, folha, v.id, v.posicao, criterios, ignorar=ignorar)
        if problemas:
            saida.append(f"{nomes[v.id]}: {', '.join(problemas)}.")
        vistos.add(v.id)
    return saida


@com_memoria
def vistas_em_conflito(edificio, folha, criterios=None) -> set:
    """Os ids das vistas com algum conflito (a tela as desenha em vermelho)."""
    ids = set()
    vistas = vistas_da_folha(edificio, folha.id)
    for v in vistas:
        if conflitos_da_posicao(edificio, folha, v.id, v.posicao, criterios):
            ids.add(v.id)
    return ids
