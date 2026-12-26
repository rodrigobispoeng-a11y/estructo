"""Planta de fôrmas e corte esquemático como desenhos da folha (pedido do Eng. Rodrigo, 27/11/2026 12h35 Cuiabá, opção
«Desenhos na folha (como os detalhes)»). Sem Qt; ezdxf (MIT).

Antes, a folha de fôrmas era só um contêiner: a planta entrava direto no DXF e no PDF na hora de Emitir (P.7l) e o
corte esquemático não entrava em lugar nenhum. Agora os dois viram documentos do projeto com vista na folha, como os
detalhes de armadura: aparecem na aba da folha, movem, trocam de escala e entram nos conflitos.

O traçado vem da tela (a planta sai da cena da vista da planta e o corte, do desenho dos Dados do edifício), então o
documento guarda o DXF pronto (mm do modelo, comprimido em `aplicacao["dxf"]`) e um retângulo na caixa dele, que dá o
tamanho à montagem e aos conflitos. `saida_folha.dxf_da_vista` devolve esse DXF no lugar do desenho dos objetos. Quem
gera o DXF (a tela) também o refaz quando a planta muda (`trocar_dxf`), por exemplo antes de emitir.
"""
from __future__ import annotations

import base64
import functools
import io
import zlib

from estructo.desenho import detalhes_tipicos as dt
from estructo.desenho import documento as dd

TIPO_PLANTA = "planta_formas"
TIPO_CORTE = "corte_esquematico"
TIPO_TABELA = "tabela_consumo"          # 07/12/2026: o «CONSUMO PREVISTO DE MATERIAIS» da planta, sobre o carimbo
CAMADAS_TABELA = ("NOTA-CAIXA", "NOTA-TEXTO")     # as camadas da tabela na planta (as de `saida_folha.tabela_embaixo`)
TIPO_NOTAS = "notas_formas"              # 07/12/2026: as notas do template particular do escritório
TIPO_SIMBOLOGIA = "simbologia_formas"    # 07/12/2026: a simbologia do template, sob a tabela de consumo
TIPO_CORTE_EDIFICIO = "corte_edificio"   # EO.2 (07/12/2026): os cortes do edifício (`cortes_edificio`)
TIPO_LOCACAO_GERAL = "locacao_geral"     # EO.3 (07/12/2026): a locação geral dos eixos em relação ao terreno (002)
TIPO_PLANTA_CARGAS = "planta_cargas"     # 13/12/2026: a tabela geral de cargas (planta de cargas do TQS) na locação
APLICACAO = "desenho_da_tela"           # aplicacao["tipo"] dos dois
NIVEL_CAIXA = 1
NOME_NIVEL_CAIXA = "Caixa do desenho (não sai)"
# escalas que o corte pode tomar para caber na área reservada (a maior que couber)
ESCALAS_CORTE = (50, 75, 100, 125, 150, 200, 250, 300, 400, 500, 600, 750, 1000)
# escalas para a planta que não cabe na escala da vista (hipótese: a seguinte da lista; D-645)
ESCALAS_PLANTA = (50, 75, 100, 125, 150, 200, 250)


def e_desenho_da_tela(doc) -> bool:
    return (getattr(doc, "aplicacao", None) or {}).get("tipo") == APLICACAO


def e_planta(doc) -> bool:
    return e_desenho_da_tela(doc) and doc.tipo == TIPO_PLANTA


def e_corte(doc) -> bool:
    return e_desenho_da_tela(doc) and doc.tipo == TIPO_CORTE


def e_tabela(doc) -> bool:
    return e_desenho_da_tela(doc) and doc.tipo == TIPO_TABELA


class PlantaSemTabela:
    """GD.19 (22/12/2026): a planta da tela sem as entidades da tabela de consumo, só para ler e gravar: o mesmo
    documento, sem copiá-lo. Antes a planta inteira era gravada e lida de volta duas vezes (~1/6 do «Gerar
    detalhamento» da OBRA-3) só para apagar a tabela de uma cópia e a planta da outra. O `dxf` não pode mudar até a gravação, nem ser gravado por duas
    linhas ao mesmo tempo."""

    def __init__(self, dxf, fora) -> None:
        self._dxf, ids = dxf, {id(e) for e in fora}
        self._ficam = [e for e in dxf.modelspace() if id(e) not in ids]

    @property
    def header(self):
        return self._dxf.header

    def modelspace(self):
        from ezdxf.query import EntityQuery
        return EntityQuery(self._ficam)

    def write(self, fluxo) -> None:
        _gravar_so(self._dxf, self._ficam, fluxo)


def _gravar_so(dxf, entidades, fluxo) -> None:
    """O DXF gravado no `fluxo` só com as `entidades` no espaço do modelo; o documento volta como estava."""
    espaco = dxf.modelspace().entity_space
    todas = espaco.entities
    espaco.entities = list(entidades)
    try:
        dxf.write(fluxo)
    finally:
        espaco.entities = todas


def separar_tabela(dxf):
    """Pedido do Eng. Rodrigo (07/12/2026 12h53 Cuiabá: «deixe a tabela de quantitativos alinhada sobre o carimbo»):
    a planta da tela traz a tabela de consumo à direita do desenho; na folha ela vira um desenho à parte. Devolve
    (planta sem a tabela, para ler e gravar; tabela, num documento novo); sem tabela (ou só tabela), (o mesmo `dxf`,
    None)."""
    planta, da_tabela = sem_a_tabela(dxf)
    return planta, tabela_a_parte(dxf, da_tabela)


def sem_a_tabela(dxf) -> tuple:
    """(a planta sem a tabela de consumo, para ler e gravar; as entidades da tabela); sem tabela, (o mesmo `dxf`, [])."""
    regiao = _regiao_da_tabela(dxf)
    if regiao is None:
        return dxf, []
    da_tabela = [e for e in dxf.modelspace() if _na_tabela(e, regiao)]
    planta = PlantaSemTabela(dxf, da_tabela)
    return (planta, da_tabela) if len(planta.modelspace()) else (dxf, [])


def tabela_a_parte(dxf, da_tabela):
    """As entidades `da_tabela` do `dxf` num documento novo; None sem elas."""
    if not da_tabela:
        return None
    import ezdxf
    s = io.StringIO()
    _gravar_so(dxf, da_tabela, s)
    return ezdxf.read(io.StringIO(s.getvalue()))


TITULO_TABELA = "CONSUMO PREVISTO DE MATERIAIS"       # `quantitativos_planta.tracos_da_tabela`


def _regiao_da_tabela(dxf):
    """A caixa (mm do modelo) da tabela de consumo: o retângulo da camada das notas logo abaixo do título dela, com o
    título. As outras notas da planta (nas mesmas camadas) ficam na planta (07/12/2026, folha do Tipo)."""
    from estructo.desenho.caixa_ezdxf import bbox
    camadas = {c.upper() for c in CAMADAS_TABELA}
    msp = dxf.modelspace()
    titulo = next((e for e in msp.query("TEXT") if e.dxf.text.strip().upper() == TITULO_TABELA
                   and e.dxf.layer.upper() in camadas), None)
    if titulo is None:
        return None
    ct = bbox.extents([titulo], fast=True)
    quadro, melhor = None, None          # o quadro do título (07/12/2026) e a tabela logo abaixo dele
    for e in msp.query("LWPOLYLINE"):
        if e.dxf.layer.upper() not in camadas or not e.closed:
            continue
        c = bbox.extents([e], fast=True)
        if not (c.extmin.x - 1e-6 <= ct.center.x <= c.extmax.x + 1e-6):
            continue
        if c.extmin.y <= ct.extmin.y + 1e-6 and c.extmax.y >= ct.extmax.y - 1e-6:
            if quadro is None or c.size.y < quadro.size.y:
                quadro = c
        elif c.extmax.y <= ct.extmin.y + 1e-6 and (melhor is None or c.extmax.y > melhor.extmax.y):
            melhor = c
    if melhor is None:
        return None
    topo = max(ct.extmax.y, quadro.extmax.y if quadro is not None else ct.extmax.y)
    folga = 1e-3 * max(melhor.size.x, 1.0)
    return (min(melhor.extmin.x, ct.extmin.x) - folga, melhor.extmin.y - folga,
            max(melhor.extmax.x, ct.extmax.x) + folga, topo + folga)


def _na_tabela(e, regiao) -> bool:
    from estructo.desenho.caixa_ezdxf import bbox
    if e.dxf.layer.upper() not in {c.upper() for c in CAMADAS_TABELA}:
        return False
    c = bbox.extents([e], fast=True)
    return c.has_data and regiao[0] <= c.extmin.x and c.extmax.x <= regiao[2] and regiao[1] <= c.extmin.y \
        and c.extmax.y <= regiao[3]


def esticar_tabela(tabela, largura: float) -> None:
    """Pedido do Eng. Rodrigo (07/12/2026 13h20 Cuiabá: «mantenha a largura da tabela na mesma largura do carimbo»): a
    tabela (mm do modelo) estica até `largura`, da esquerda dela; as linhas e o centro de cada texto vão na proporção
    e as letras ficam do mesmo tamanho. Mais larga que `largura`, fica como está."""
    from estructo.desenho.fonte_romans import largura_do_texto
    x0, _y0, x1, _y1 = _caixa_das_linhas(tabela)
    if largura <= (x1 - x0) + 1e-6 or x1 - x0 <= 1e-9:
        return
    f = largura / (x1 - x0)

    def novo(x):
        return x0 + (x - x0) * f
    for e in tabela.modelspace():
        if e.dxftype() == "LINE":
            e.dxf.start = (novo(e.dxf.start.x), e.dxf.start.y, e.dxf.start.z)
            e.dxf.end = (novo(e.dxf.end.x), e.dxf.end.y, e.dxf.end.z)
        elif e.dxftype() == "LWPOLYLINE":
            e.set_points([(novo(p[0]), p[1], *p[2:]) for p in e.get_points("xyseb")], format="xyseb")
        elif e.dxftype() == "TEXT":
            meia = largura_do_texto(e.dxf.text, e.dxf.height) / 2
            x = novo(e.dxf.insert.x + meia) - meia
            e.dxf.insert = (x, e.dxf.insert.y, e.dxf.insert.z)
            if e.dxf.hasattr("align_point"):
                e.dxf.align_point = (x, e.dxf.align_point.y, e.dxf.align_point.z)


def tabela_da_planta(edificio, planta_doc):
    """O documento da tabela de consumo que acompanha a planta `planta_doc` (o mesmo pavimento), ou None."""
    return next((d for d in edificio.documentos if e_tabela(d) and d.pavimento_id == planta_doc.pavimento_id
                 and (d.aplicacao or {}).get("planta") == planta_doc.id), None)


def posicao_da_tabela(folha, largura_mm: float, altura_mm: float, criterios=None,
                      edificio=None) -> tuple[float, float] | None:
    """O canto inferior esquerdo (mm de papel) da tabela logo acima do carimbo, rente à direita dele e a meio
    afastamento da moldura acima dele. None se a folha não tem carimbo."""
    from estructo.desenho import folha as fl
    from estructo.modelo.pranchas import CriteriosPranchas
    c = criterios or CriteriosPranchas()
    p = fl.papel_da_folha(folha, c)
    if p.carimbo is None:
        return None
    a = c.afastamento_moldura / 2
    from estructo.desenho import template_escritorio as te
    if edificio is not None and te.leva_notas(edificio, folha, c):
        # 07/12/2026: com o template do escritório, a tabela vai sobre a faixa escura da simbologia, como no template
        from estructo.desenho.carimbo import LARGURA_ESCRITORIO
        k = (p.carimbo[2] - p.carimbo[0]) / LARGURA_ESCRITORIO
        return (p.carimbo[2] - largura_mm, p.carimbo[1] + te.FAIXA_SIMBOLOGIA[1] * k)
    return (p.carimbo[2] - largura_mm, p.carimbo[3] + a)


def _texto_dxf(dxf) -> str:
    s = io.StringIO()
    dxf.write(s)
    return base64.b64encode(zlib.compress(s.getvalue().encode("utf-8"), 6)).decode("ascii")


texto_do_dxf = _texto_dxf              # U.15e: o mesmo texto guardado, para o desenho da prancha no memorial


def dxf_do_documento(doc):
    """O DXF guardado (mm do modelo), um documento ezdxf novo a cada chamada."""
    return dxf_do_texto((doc.aplicacao or {})["dxf"])


class _FluxoQueCede(io.StringIO):
    """EM.9 (13/12/2026): o texto do DXF lido numa linha de fundo (`estructo_ui.folha.preparo_folhas`) cede a vez à
    tela a cada `LINHAS` linhas (`estructo.prioridade.ceder`); o documento lido é o mesmo."""
    LINHAS = 4000

    def __init__(self, texto: str) -> None:
        super().__init__(texto)
        self._n = 0

    def readline(self, *a):
        self._n += 1
        if self._n >= self.LINHAS:
            from estructo.prioridade import ceder
            self._n = 0
            ceder()
        return super().readline(*a)


def dxf_do_texto(texto: str):
    """O DXF do texto guardado (`_texto_dxf`), um documento ezdxf novo a cada chamada."""
    import ezdxf

    from estructo.desenho import leitura_dxf
    from estructo.prioridade import de_baixa_prioridade
    conteudo = zlib.decompress(base64.b64decode(texto)).decode("utf-8")
    return ezdxf.read(_FluxoQueCede(conteudo)) if de_baixa_prioridade() else leitura_dxf.ler(conteudo)      # EM.30


CAIXA_FIXA = "ESTRUCTO_CAIXA"      # 07/12/2026: a caixa do desenho dita por quem o fez (o quadro do template)


def _caixa_das_linhas(tabela) -> tuple[float, float, float, float]:
    """D-1745 (Eng. Rodrigo, 11/12/2026: «Tabela de consumo de materiais deve ocupar a largura do carimbo»): a largura
    da tabela é a das linhas dela. Numa tabela de poucas colunas (a da fundação: blocos e total) o título passa das
    linhas, e esticar pela caixa com o título deixava as linhas mais curtas que o carimbo."""
    from estructo.desenho.caixa_ezdxf import bbox
    linhas = [e for e in tabela.modelspace() if e.dxftype() in ("LINE", "LWPOLYLINE")]
    e = bbox.extents(linhas, fast=True) if linhas else None
    if e is None or not e.has_data or e.extmax.x - e.extmin.x <= 1e-9:
        return _caixa_mm(tabela)
    return (e.extmin.x, e.extmin.y, e.extmax.x, e.extmax.y)


def _que_dao_a_caixa(entidades) -> list:
    """GD.23: as entidades sem as inserções repetidas que não mudam a caixa: de um mesmo bloco, com a mesma rotação e
    escala, só as das pontas em x e em y (a caixa de cada uma é a mesma, deslocada pelo ponto de inserção). OBRA-7: as
    3445 cubetas da garagem abriam o bloco uma a uma, ~7 s por medida."""
    outras, pontas = [], {}
    for e in entidades:
        if (e.dxftype() != "INSERT" or e.attribs or e.mcount > 1
                or tuple(e.dxf.extrusion) not in ((0.0, 0.0, 1.0), (0.0, 0.0, -1.0))):     # fora do plano xy
            outras.append(e)
            continue
        d, p = e.dxf, e.dxf.insert
        chave = (d.name, d.rotation, d.xscale, d.yscale, d.zscale, tuple(d.extrusion), p.z)
        atual = pontas.get(chave)
        if atual is None:
            pontas[chave] = [e, e, e, e]
            continue
        for k, melhor in enumerate((p.x < atual[0].dxf.insert.x, p.x > atual[1].dxf.insert.x,
                                    p.y < atual[2].dxf.insert.y, p.y > atual[3].dxf.insert.y)):
            if melhor:
                atual[k] = e
    return outras + [e for grupo in pontas.values() for e in {id(x): x for x in grupo}.values()]


def _caixa_mm(dxf) -> tuple[float, float, float, float]:
    from estructo.desenho.caixa_ezdxf import bbox
    fixa = dxf.header.custom_vars.get(CAIXA_FIXA)
    if fixa:
        try:
            x0, y0, x1, y1 = (float(v) for v in fixa.split(";"))
            return (x0, y0, x1, y1)
        except (TypeError, ValueError):
            pass
    outras, retas = _separar_retas(_que_dao_a_caixa(dxf.modelspace()))
    e = bbox.extents(outras, fast=True)
    caixas = [(e.extmin.x, e.extmin.y, e.extmax.x, e.extmax.y)] if e.has_data else []
    if retas:
        # `float`: a polilinha do ezdxf dá números do numpy, e a caixa vai para o documento e para a folha
        caixas.append(tuple(float(f(retas[i::2])) for f, i in ((min, 0), (min, 1), (max, 0), (max, 1))))
    if not caixas:
        raise ValueError("o desenho está vazio")
    return (min(c[0] for c in caixas), min(c[1] for c in caixas), max(c[2] for c in caixas), max(c[3] for c in caixas))


def _separar_retas(entidades) -> tuple[list, list[float]]:
    """GD.32 (24/12/2026): (as entidades que o ezdxf mede, os x e y alternados dos vértices das outras). As linhas e as
    polilinhas só de retas, sem largura e no plano xy, têm a caixa dos vértices: o ezdxf montava um caminho para cada uma
    (OBRA-7, locação: 19 mil, ~0,5 s por medida)."""
    outras, xy = [], []
    for e in entidades:
        tipo = e.dxftype()
        if tipo == "LINE":
            a, b = e.dxf.start, e.dxf.end
            xy += (a.x, a.y, b.x, b.y)
        elif (tipo == "LWPOLYLINE" and len(e) > 1 and not e.has_width and not e.has_arc
              and tuple(e.dxf.extrusion) == (0.0, 0.0, 1.0)):
            for x, y in e.get_points("xy"):
                xy += (x, y)
        else:
            outras.append(e)
    return outras, xy


def _caixa_objeto(c_mm) -> dd.ObjetoDesenho:
    x0, y0, x1, y1 = (v / 1000.0 for v in c_mm)
    ret = dt.Primitiva("Polilinha", [(x0, y0), (x1, y0), (x1, y1), (x0, y1)], fechada=True)
    return dd.ObjetoDesenho(NIVEL_CAIXA, primitiva=ret)


def caixa_do_desenho(dxf) -> tuple[float, float, float, float]:
    """GD.7 (14/12/2026): a caixa (m) que `dd.caixa(documento(..., dxf, ...))` daria, sem gravar o texto do DXF (o
    corte esquemático era gravado inteiro em cada escala tentada só para medir o tamanho)."""
    return caixa_do_documento(_caixa_mm(dxf))


def caixa_do_documento(caixa_mm) -> tuple[float, float, float, float]:
    """A caixa (m) do documento de um desenho de caixa `caixa_mm` (mm do modelo)."""
    return dd.caixa_objeto(_caixa_objeto(caixa_mm))


def documento(tipo: str, nome: str, dxf, escala: int, pavimento_id: str = "", caixa_mm=None,
              guardado: dict | None = None) -> dd.DocumentoDesenho:
    """O documento do desenho `dxf` (ezdxf, mm do modelo) na `escala`. `caixa_mm`: a `_caixa_mm(dxf)` já medida por quem
    chama (GD.21). `guardado`: o `_texto_e_assinatura(dxf)` já feito por quem chama (GD.26)."""
    if tipo not in (TIPO_PLANTA, TIPO_CORTE, TIPO_TABELA, TIPO_NOTAS, TIPO_SIMBOLOGIA, TIPO_CORTE_EDIFICIO,
                    TIPO_LOCACAO_GERAL, TIPO_PLANTA_CARGAS):
        raise ValueError(f"tipo {tipo!r}")
    caixa = _caixa_objeto(caixa_mm or _caixa_mm(dxf))
    doc = dd.DocumentoDesenho(tipo=tipo, nome=nome, escala=int(escala), pavimento_id=pavimento_id,
                              niveis=[dd.NivelDesenho(NIVEL_CAIXA, NOME_NIVEL_CAIXA)], objetos=[caixa])
    doc.aplicacao = {"tipo": APLICACAO, "objetos": [caixa.id], **(guardado or _texto_e_assinatura(dxf))}
    return doc


@functools.lru_cache(maxsize=8)
def _assinatura_do_texto(texto: str) -> str:
    """`_assinatura` do DXF guardado no texto (EM.7, 11/12/2026: ler o texto da planta da OBRA-7 leva ~1 s; a
    emissão o lia de novo a cada conferência)."""
    return _assinatura(dxf_do_texto(texto))


@functools.lru_cache(maxsize=8)
def _sem_regiao_da_tabela(texto: str) -> bool:
    return _regiao_da_tabela(dxf_do_texto(texto)) is None


def _assinatura_guardada(aplicacao) -> str:
    """A `_assinatura` do DXF guardado: a gravada junto (EM.15, se o texto é o mesmo de quando foi gravada) ou a do
    texto lido."""
    texto = aplicacao["dxf"]
    junto = aplicacao.get("assinatura")
    # EM.19: a assinatura gravada vale só na versão de agora da conta (a de antes não arredondava)
    if (isinstance(junto, (list, tuple)) and len(junto) == 3 and junto[2] == VERSAO_ASSINATURA
            and junto[0] == _sha1_do_texto(texto)):
        return junto[1]
    return _assinatura_do_texto(texto)


def _sha1_do_texto(texto: str) -> str:
    import hashlib
    return hashlib.sha1(texto.encode("ascii")).hexdigest()


def _texto_e_assinatura(dxf, assinatura: str | None = None) -> dict:
    """EM.15 (14/12/2026): o texto guardado e a assinatura dele, para a conferência da emissão seguinte não ler o
    texto de volta (1,9 s nas 6 plantas da OBRA-3). `assinatura`: a `_assinatura(dxf)` já contada por quem chama."""
    texto = _texto_dxf(dxf)
    return {"dxf": texto, "assinatura": [_sha1_do_texto(texto), assinatura or _assinatura(dxf), VERSAO_ASSINATURA]}


def mesmo_desenho(doc, dxf, separada=None, contada: list | None = None) -> bool:
    """O desenho guardado é igual ao `dxf` (as entidades, sem cabeçalho nem identificadores). `separada`: o
    `separar_tabela(dxf)` já feito por quem chama (EM.7: a emissão separa uma vez para conferir e trocar). `contada`
    (EM.31): a lista que recebe a assinatura do `dxf` sem a tabela de consumo (a do inteiro, se ele não tem tabela),
    para o `trocar_dxf` do mesmo desenho não a contar de novo."""
    guardado = _assinatura_guardada(doc.aplicacao or {})     # E3 (11/12/2026): lido uma vez só
    if e_planta(doc):
        if separada is not None:
            if guardado == _assinatura(separada[0]):
                return True
        else:
            # EM.15 (14/12/2026): a planta sem a tabela conferida no próprio `dxf`, sem separar (a assinatura não
            # depende da leitura do texto): separar só quando for trocar
            regiao = _regiao_da_tabela(dxf)
            if regiao is not None:
                fora = [e for e in dxf.modelspace() if not _na_tabela(e, regiao)]
                sem_tabela = _assinatura_das(fora) if fora else None
                if contada is not None and sem_tabela:
                    contada.append(sem_tabela)
                if sem_tabela == guardado:
                    return True
    inteiro = _assinatura(dxf)
    if contada is not None and not contada and separada is None:
        contada.append(inteiro)
    return guardado == inteiro


def _sem_padrao(e) -> dict:
    """Os atributos da entidade sem os que estão no valor padrão do DXF (EM.15, 14/12/2026): o desenho feito na hora e o
    lido do texto gravado são o mesmo desenho, mas a leitura põe ou tira o padrão (cor 256 da HATCH, alinhamento 0 do
    TEXT, versão da DIMENSION), e a assinatura deles tem de ser a mesma para a assinatura guardada valer."""
    definicoes = e.DXFATTRIBS
    saida = {}
    for k, v in e.dxfattribs().items():
        if k in ("handle", "owner"):
            continue
        d = definicoes.get(k)
        padrao = getattr(d, "default", None) if d is not None else None
        if padrao is not None:
            try:
                if v == padrao:
                    continue
            except (TypeError, ValueError):
                pass
        saida[k] = v
    return saida


def _assinatura(dxf) -> str:
    return _assinatura_das(dxf.modelspace())


VERSAO_ASSINATURA = 2       # EM.19 (14/12/2026): números arredondados e hachuras pelas arestas


def _arred(v):
    """EM.19 (14/12/2026): o valor com os números a 6 casas (mm do modelo). A planta refeita ao emitir e a guardada ao
    gerar o detalhamento são o mesmo desenho, mas a conta por outro caminho deixa ruído na 11ª casa (33474,99999999999
    × 33475,0 numa hachura da OBRA-7) e a troca de 4 s por folha corria à toa."""
    if isinstance(v, (bool, str)) or v is None:
        return v
    if isinstance(v, (int, float)):            # 90 e 90.0 (o ângulo da aresta lido do texto) são o mesmo número
        return round(float(v), 6) + 0.0
    if isinstance(v, (tuple, list)) or hasattr(v, "__iter__") and type(v).__name__ in ("Vec2", "Vec3"):
        return tuple(_arred(c) for c in v)
    return v


def _repr_arred(v) -> str:
    """`repr(_arred(v))`, sem os passos do meio nos tipos de quase todos os atributos (EM.31)."""
    t = type(v)
    if t is str:
        return repr(v)
    if t is float or t is int:
        return repr(round(float(v), 6) + 0.0)
    if t.__name__ == "Vec3":        # pelo nome: a janela principal nasce sem importar o ezdxf (IU.F45)
        return repr((round(v.x, 6) + 0.0, round(v.y, 6) + 0.0, round(v.z, 6) + 0.0))
    return repr(_arred(v))


def _caminho_da_hachura(c):
    """O contorno da hachura como valores: os vértices da polilinha ou as arestas (tipo e atributos). EM.19: antes
    era o `repr` das arestas, que traz o endereço do objeto, e a hachura de arestas nunca era «a mesma»."""
    vertices = getattr(c, "vertices", None)
    if vertices is not None:
        return ("p", _arred(list(vertices)), bool(getattr(c, "is_closed", True)))
    return ("e", tuple((type(a).__name__, tuple(sorted((k, _arred(x)) for k, x in vars(a).items())))
                       for a in getattr(c, "edges", ())))


def _assinatura_das(entidades) -> str:
    import hashlib
    h = hashlib.sha1()
    for e in entidades:
        atributos = _sem_padrao(e)
        extra = ""
        if e.dxftype() == "LWPOLYLINE":
            extra = repr([tuple(round(c, 6) + 0.0 for c in p) for p in e.get_points()])
        elif e.dxftype() == "POLYLINE":
            extra = repr([tuple(round(c, 6) + 0.0 for c in v.dxf.location) for v in e.vertices])
        elif e.dxftype() == "HATCH":
            extra = repr([_caminho_da_hachura(c) for c in e.paths])
        h.update(repr((e.dxftype(), sorted((k, _repr_arred(v)) for k, v in atributos.items()), extra)).encode("utf-8"))
    return h.hexdigest()


def fator_largura(doc) -> float:
    """07/12/2026: a largura do corte esquemático na folha (1 = a do desenho; menor = mais fino, com os mesmos textos)."""
    try:
        return float((getattr(doc, "aplicacao", None) or {}).get("fator_largura", 1.0))
    except (TypeError, ValueError):
        return 1.0


# --- EM.19 (14/12/2026): a marca da entrada do desenho ------------------------------------------------------------
# Refazer as 15 plantas de fôrmas da OBRA-7 a cada emissão custava ~90 s de processador, quase sempre para achar o
# mesmo desenho. O desenho refeito guarda a marca do que o fez (o modelo, a escala, a locação, o programa); a emissão
# seguinte com a mesma marca não refaz. Qualquer mudança no modelo muda a marca de todos (conservador: a planta de um
# pavimento mostra os pilares que nascem e morrem nele e as cotas do edifício).
# SF.3 (23/12/2026): os desenhos do edifício inteiro, refeitos do modelo com a folha (atualizar e emitir), sem a tela
TIPOS_DO_EDIFICIO = (TIPO_CORTE_EDIFICIO, TIPO_LOCACAO_GERAL)
FORA_DA_ENTRADA = ("documentos", "folhas", "vistas_folha", "vistas_salvas")     # o que o refazer não lê
_REVISAO = __import__("re").compile(r'"revisao": -?\d+(?:, )?')


class MarcaDoModelo(str):
    """EM.21: a marca do modelo inteiro (o texto) e, em `por_pavimento`, a de cada pavimento para a planta dele: o
    modelo sem os desenhos (cotas, textos) dos outros pavimentos e sem os registros da cotagem automática deles. A
    planta de um pavimento só desenha os desenhos dele (`VistaPlanta._desenhos_do_pavimento`); o «Gerar detalhamento»
    lança as cotas automáticas pavimento a pavimento depois de desenhar as plantas dos anteriores. EM.25: `estrutura`, a
    marca sem os desenhos de nenhum pavimento, para o corte esquemático e as notas, que não os leem."""
    por_pavimento: dict
    estrutura: str


_COTA_AUTO = __import__("re").compile(r'"cota_auto": "[^"]*"(?:, )?')


def _texto(obj) -> str:
    import json
    from dataclasses import asdict
    texto = json.dumps(asdict(obj) if not isinstance(obj, list) else [asdict(x) for x in obj], sort_keys=True,
                       default=repr, ensure_ascii=False)
    # EM.21: sem a revisão dos elementos (o comando que confirma o «Gerar detalhamento» dá revisão nova às cotas que
    # ele lançou, com o mesmo conteúdo) e sem a chave da cota automática (que ele apaga ao confirmar; nada a desenha)
    return _COTA_AUTO.sub("", _REVISAO.sub("", texto))


def _sha(base, *textos) -> str:
    """O resumo da `base` (`_resumo_da_estrutura`, que fica como está) seguida dos `textos`."""
    h = base.copy()
    for t in textos:
        h.update(t.encode("utf-8"))
        h.update(b"\0")
    return h.hexdigest()


def entrada_da_estrutura(projeto, edificio, extra=None) -> MarcaDoModelo:
    """EM.25 (23/12/2026): só a marca do corte e das notas (`MarcaDoModelo.estrutura`), sem ler os desenhos dos
    pavimentos: o «Gerar detalhamento» marca o corte a cada formato que a folha tenta."""
    base, _desenhos, _cotagens = _resumo_da_estrutura(projeto, edificio, extra)
    marca = MarcaDoModelo(_sha(base))
    marca.por_pavimento, marca.estrutura = {}, str(marca)
    return marca


def entrada_do_modelo(projeto, edificio, extra=None) -> MarcaDoModelo:
    """A marca do modelo de onde a tela refaz as plantas, cortes e notas das folhas: o projeto (critérios, estilos) e
    o edifício sem os desenhos das folhas, a versão do programa e `extra` (a tabela de camadas das Configurações).
    Conta uma vez por emissão (OBRA-7: ~0,4 s). Ver `MarcaDoModelo` para a marca de cada pavimento."""
    base, desenhos, cotagens = _resumo_da_estrutura(projeto, edificio, extra)
    partes = {pid: _texto(ds) + _texto([c for c in cotagens if c.pavimento_id == pid])
              for pid, ds in desenhos.items()}
    resto = _texto([c for c in cotagens if c.pavimento_id not in partes])
    marca = MarcaDoModelo(_sha(base, resto, *partes.values()))
    marca.por_pavimento = {pid: _sha(base, resto, parte) for pid, parte in partes.items()}
    marca.estrutura = _sha(base)
    return marca


def _resumo_da_estrutura(projeto, edificio, extra) -> tuple:
    """(o resumo sha1 do texto do modelo sem os desenhos, {id do pavimento: os desenhos dele}, as cotagens automáticas)."""
    import copy

    import estructo
    leve = copy.copy(edificio)
    for chave in FORA_DA_ENTRADA:
        if hasattr(leve, chave):
            setattr(leve, chave, [])
    pavimentos = list(getattr(leve, "pavimentos", None) or [])
    desenhos = {}
    sem_desenhos = []
    for pav in pavimentos:
        desenhos[pav.id] = list(getattr(pav, "desenhos", None) or [])
        c = copy.copy(pav)
        if hasattr(c, "desenhos"):
            c.desenhos = []
        sem_desenhos.append(c)
    cotagens = list(getattr(leve, "cotagens", None) or [])
    leve.pavimentos = sem_desenhos
    if hasattr(leve, "cotagens"):
        leve.cotagens = []
    sem = copy.copy(projeto)
    sem.edificios = []
    if hasattr(sem, "revisao"):
        sem.revisao = 0
    try:
        versao = estructo.__version__
    except (AttributeError, OSError, ValueError, RuntimeError):   # sem versão conhecida, nenhuma marca vale
        import uuid
        versao = uuid.uuid4().hex
    # GD.22: o texto dos elementos é o mesmo entre as plantas de um «Gerar detalhamento» (só entram desenhos e cotas);
    # GD.26: guardado já resumido (o texto da OBRA-7 tem dezenas de MB, resumido de novo a cada desenho marcado)
    from estructo.desenho.folha import da_estrutura

    def resumo():
        import hashlib
        h = hashlib.sha1(repr([versao, _texto(sem), _texto(leve), repr(extra)]).encode("utf-8"))
        h.update(b"\0")
        return h
    base = da_estrutura("marca", edificio, resumo, id(projeto), versao, repr(extra), repr(getattr(leve, "cortes", None)))
    return base, desenhos, cotagens


def chave_de_entrada(entrada: str | None, doc, vista, folha) -> str | None:
    """A marca do desenho `doc` da `vista` da `folha` refeito do modelo de marca `entrada` (None: sem marca)."""
    if not entrada:
        return None
    import hashlib
    if doc.tipo == TIPO_PLANTA and doc.pavimento_id:                    # EM.21: a planta pela marca do pavimento
        entrada = (getattr(entrada, "por_pavimento", None) or {}).get(doc.pavimento_id, entrada)
    elif doc.tipo in (TIPO_CORTE, TIPO_NOTAS, TIPO_CORTE_EDIFICIO):              # EM.25: não leem os desenhos de nenhum pavimento
        # (a locação geral lê o terreno, uma referência externa do pavimento: vai com a marca inteira)
        entrada = getattr(entrada, "estrutura", None) or entrada
    partes = (str(entrada), doc.tipo, doc.pavimento_id or "", int(vista.escala or 0), getattr(folha, "locacao", "") or "",
              round(fator_largura(doc), 9) if e_corte(doc) else 1.0)
    if doc.tipo == TIPO_NOTAS:                      # EM.25: as notas também vêm do arquivo do template
        from estructo.desenho import template_escritorio as te
        c = te.caminho()
        partes += (c.stat().st_mtime_ns, c.stat().st_size) if c is not None else (None,)
    return hashlib.sha1(repr(partes).encode("utf-8")).hexdigest()


def refeito_com_a_marca(doc, chave: str | None) -> bool:
    """O desenho guardado foi refeito do mesmo modelo (a mesma marca): não precisa refazer."""
    return chave is not None and (getattr(doc, "aplicacao", None) or {}).get("entrada") == chave


def marcar_entrada(edificio, documento_id: str, chave: str):
    """Diferença que só grava a marca no documento (o desenho refeito saiu igual ao guardado)."""
    from estructo.modelo import comandos as cm
    doc = next(d for d in edificio.documentos if d.id == documento_id)
    return cm.alterar(edificio, doc.id, aplicacao={**(doc.aplicacao or {}), "entrada": chave})


def trocar_dxf(edificio, documento_id: str, dxf, escala: int | None = None, fator: float | None = None,
               separada=None, entrada: str | None = None, assinatura: str | None = None):
    """Diferença que troca o desenho guardado (a planta mudou ou foi refeita noutra escala): o mesmo documento, a
    caixa nova e, com `escala`, a escala do documento. A largura do corte (`fator_largura`) fica a do documento, a
    não ser que `fator` diga outra (07/12/2026). `separada`: o `separar_tabela(dxf)` já feito (EM.7); a tabela dele
    é esticada aqui. `entrada` (EM.19): a marca do que refez o desenho (`chave_de_entrada`); sem ela, a marca sai.
    `assinatura` (EM.31): a que o `mesmo_desenho` do mesmo `dxf` contou (`contada`)."""
    from estructo.modelo import comandos as cm
    doc = next((d for d in edificio.documentos if d.id == documento_id), None)
    if doc is None or not e_desenho_da_tela(doc):
        raise cm.ComandoRecusado("documento que não é planta nem corte da folha")
    tabela_doc = tabela_da_planta(edificio, doc) if e_planta(doc) else None
    if tabela_doc is not None:
        # 07/12/2026: a planta refeita traz a tabela de consumo; ela vai para o desenho dela, sobre o carimbo (a planta
        # de uma folha montada antes, sem o desenho da tabela, continua com ela ao lado)
        dxf, tabela = separada if separada is not None else separar_tabela(dxf)
        if tabela is not None:
            dif = _trocar_dxf_simples(edificio, doc, dxf, escala, fator, entrada, assinatura)
            largura = (tabela_doc.aplicacao or {}).get("largura_mm")
            if largura:                        # a largura do carimbo, no papel, na escala nova (ou na do documento)
                esticar_tabela(tabela, float(largura) * float(escala or tabela_doc.escala))
            extra = _trocar_dxf_simples(edificio, tabela_doc, tabela, escala, None)
            return cm.Diferenca(dif.descricao, edificio.id, alterados=dif.alterados + extra.alterados)
    elif e_planta(doc) and _sem_regiao_da_tabela((doc.aplicacao or {})["dxf"]):
        # 10/12/2026 (OBRA-3 R02, folha 014): a planta encartada (Cob. Hall) não tem desenho de tabela próprio (o
        # consumo dela soma na tabela do Superior) e foi montada sem a tabela; refeita ao emitir, ela voltava com a
        # tabela ao lado, a caixa crescia 7 m e a folha travava por sobreposição. Sem a tabela, como foi montada.
        dxf, _tabela = separada if separada is not None else separar_tabela(dxf)
    elif e_planta(doc):
        assinatura = None               # a tabela fica no desenho: a contada, sem ela, não serve
    return _trocar_dxf_simples(edificio, doc, dxf, escala, fator, entrada, assinatura)


def _trocar_dxf_simples(edificio, doc, dxf, escala, fator, entrada=None, assinatura=None):
    from estructo.modelo import comandos as cm
    caixa = _caixa_objeto(_caixa_mm(dxf))
    campos = {"objetos": [caixa], "aplicacao": {**{k: v for k, v in (doc.aplicacao or {}).items()
                                                   if k in ("planta", "coluna_das_notas", "largura_mm",
                                                            "corte_id", "corte", "series", "reacoes")},
                                                "tipo": APLICACAO, "objetos": [caixa.id],
                                                **_texto_e_assinatura(dxf, assinatura)}}
    fator = fator_largura(doc) if fator is None else float(fator)
    if abs(fator - 1.0) > 1e-9:
        campos["aplicacao"]["fator_largura"] = fator
    if escala is not None:
        campos["escala"] = int(escala)
    if entrada:
        campos["aplicacao"]["entrada"] = entrada
    return cm.alterar(edificio, doc.id, **campos)


def trocar_escala(edificio, vista_id: str, escala: int, dxf=None):
    """Pedido do Eng. Rodrigo (27/11/2026 12h50 Cuiabá): trocar a escala da planta na folha aumenta os textos na
    proporção. A tela refaz o desenho na escala nova (`dxf`, textos com a mesma altura impressa) e esta diferença
    troca a escala da vista e o desenho guardado numa ação só (um Ctrl+Z volta os dois). Sem `dxf`, só a escala."""
    from estructo.desenho import folha as fl
    from estructo.modelo import comandos as cm
    dif = fl.alterar_vista(edificio, vista_id, escala=int(escala))
    if dxf is None:
        return dif
    v = cm.localizar(edificio, vista_id)[3]
    troca = trocar_dxf(edificio, v.documento_id, dxf, escala)
    alterados = dif.alterados + troca.alterados
    doc = next((d for d in edificio.documentos if d.id == v.documento_id), None)
    tabela_doc = tabela_da_planta(edificio, doc) if doc is not None and e_planta(doc) else None
    if tabela_doc is not None:
        # a tabela acompanha a escala da planta (o mesmo tamanho impresso)
        for tv in [x for x in edificio.vistas_folha if x.documento_id == tabela_doc.id]:
            alterados += fl.alterar_vista(edificio, tv.id, escala=int(escala)).alterados
    return cm.Diferenca(f"Escala 1:{int(escala)}", edificio.id, alterados=alterados)


def trocar_largura(edificio, vista_id: str, fator: float, dxf):
    """07/12/2026 (pedido do Eng. Rodrigo): o corte esquemático da vista mais fino ou mais largo (`fator`, de
    `FATOR_LARGURA_MINIMO` a 1), refeito pela tela (`dxf`); a escala e os textos ficam. Uma ação no desfazer."""
    from estructo.modelo import comandos as cm
    v = cm.localizar(edificio, vista_id)[3]
    dif = trocar_dxf(edificio, v.documento_id, dxf, fator=fator)
    return cm.Diferenca(f"Largura do corte {round(fator * 100)} %", edificio.id, alterados=dif.alterados)


def menor_texto_mm(dxf) -> float | None:
    """A altura do menor texto do desenho (TEXT e MTEXT, mm do modelo); None se não há texto."""
    alturas = [e.dxf.height for e in dxf.modelspace().query("TEXT ATTRIB") if e.dxf.height > 0]
    alturas += [e.dxf.char_height for e in dxf.modelspace().query("MTEXT") if e.dxf.char_height > 0]
    return min(alturas) if alturas else None


def escala_do_corte(largura_mm_modelo: float, altura_mm_modelo: float, largura_papel: float, altura_papel: float,
                    texto_mm_modelo: float | None, texto_minimo: float, escalas=ESCALAS_CORTE) -> tuple[int, bool]:
    """A escala do corte esquemático na folha (pedido de 27/11/2026 12h50): só as escalas em que o menor texto sai
    com pelo menos `texto_minimo` mm impressos (texto/N ≥ mínimo); delas, a menor em que o corte cabe na área.
    Devolve (N, cabe). Se não cabe em nenhuma, a de N maior que ainda respeita o texto, e cabe = False (o texto
    manda; quem chama acha outro lugar na folha). Sem texto, só a área conta."""
    validas = [n for n in escalas if texto_mm_modelo is None or texto_mm_modelo / n >= texto_minimo - 1e-6]
    if not validas:
        validas = [escalas[0]]
    for n in validas:
        if largura_mm_modelo / n <= largura_papel + 1e-6 and altura_mm_modelo / n <= altura_papel + 1e-6:
            return n, True
    return validas[-1], False


def em_mm(dxf, fator: float):
    """Leva o desenho (todas as entidades do espaço do modelo) à escala `fator` (1000 para um DXF em metros)."""
    from ezdxf.math import Matrix44
    m = Matrix44.scale(fator, fator, fator)
    for e in list(dxf.modelspace()):
        try:
            e.transform(m)
        except (NotImplementedError, AttributeError):
            e.destroy()
            continue
        # 04/12/2026 (lentidão da folha de fôrmas): a escala do tipo de linha acompanha o desenho. Sem isso, a linha
        # de nível pontilhada do corte esquemático (DOT a 0,02, feita para metros) virava ~29 mil pontos em mm, que a
        # tela desenhava um a um (293 mil itens na folha, 2 s por passo de zoom) e o papel mostrava quase cheia
        if e.dxf.hasattr("ltscale"):
            e.dxf.ltscale = e.dxf.ltscale * fator
    dxf.header["$INSUNITS"] = 4
    return dxf


def escala_que_cabe(largura_mm_modelo: float, altura_mm_modelo: float, largura_papel: float, altura_papel: float,
                    escalas=ESCALAS_CORTE) -> int:
    """A menor escala da lista (1:N de N menor = desenho maior) em que o desenho cabe na área; a maior se nenhuma."""
    for n in escalas:
        if largura_mm_modelo / n <= largura_papel + 1e-6 and altura_mm_modelo / n <= altura_papel + 1e-6:
            return n
    return escalas[-1]


A4_MM = (210.0, 297.0)


def cabe_em_a4(largura: float, altura: float) -> bool:
    """A área cabe numa folha A4, em pé ou deitada."""
    a, b = A4_MM
    return (largura <= a + 1e-6 and altura <= b + 1e-6) or (largura <= b + 1e-6 and altura <= a + 1e-6)


def area_do_corte(largura_mm_modelo: float, altura_mm_modelo: float, largura_base: float, altura_base: float,
                  margem: float, texto_mm_modelo: float | None, texto_minimo: float,
                  escalas=ESCALAS_CORTE) -> tuple[int, tuple[float, float], bool]:
    """Pedido do Eng. Rodrigo (27/11/2026 12h59 Cuiabá): o corte que não cabe na área reservada com o menor texto de
    `texto_minimo` mm faz a área crescer, até uma folha A4. Na maior escala 1:N que ainda respeita o texto (o menor
    acréscimo de área), a área passa a (máx(base, corte/N + 2·margem)) nas duas direções; se isso passa de A4, a escala
    seguinte da lista que caiba (o texto fica menor que o mínimo, `texto_ok` = False). Devolve (N, (largura, altura)
    da área em mm, texto_ok)."""
    validas = [n for n in escalas if texto_mm_modelo is None or texto_mm_modelo / n >= texto_minimo - 1e-6]
    inicio = escalas.index(validas[-1]) if validas else 0

    def area(n):
        return (max(largura_base, largura_mm_modelo / n + 2 * margem),
                max(altura_base, altura_mm_modelo / n + 2 * margem))
    for n in escalas[inicio:]:
        if cabe_em_a4(*area(n)):
            return n, area(n), n in validas
    return escalas[-1], area(escalas[-1]), escalas[-1] in validas



def nota_do_corte(criterios) -> tuple[str, ...]:
    """EO.1/OBRA-3 R02 (08/12/2026): o quadro de nota ao lado do corte esquemático, como nas plantas de fôrmas da
    entrega (texto do escritório, em linhas como lá; vazio = sem quadro). As espessuras vêm dos critérios."""
    if not getattr(criterios, "nota_corte", True):
        return ()

    def cm(v: float) -> str:
        return f"{v:g}".replace(".", ",") + "cm"
    return ("NOTA: OS NÍVEIS APRESENTADOS", "NESTE ESQUEMA SE REFEREM AO", "NÍVEL OSSO (N.O) DA ESTRUTURA", "",
            "ESP. REGULARIZAÇÃO DE", f"CONTRAPISO: {cm(criterios.regularizacao_contrapiso)}", "",
            "ESP. REGULARIZAÇÃO DE", f"LAJES: {cm(criterios.regularizacao_lajes)}")
