"""EM.24 (22/12/2026): os blocos que saem iguais em todas as folhas (o carimbo do template e a tarja «não liberado»)
gravados e desenhados uma vez por processo. São ~1.200 entidades por folha, um terço das que a OBRA-3 grava: cada
folha as escrevia no DXF e as explodia e desenhava no PDF de novo. Sem Qt.

O guardado só vale para o mesmo conteúdo: a chave traz os atributos e a geometria de cada entidade do bloco, as layers,
os tipos de linha e os estilos de texto dele no documento, a inserção (lugar, escala, propriedades) e as cores e penas
da impressão. O que a chave não sabe descrever (outro tipo de entidade, XDATA, bloco dentro do bloco) segue o caminho
normal."""
from __future__ import annotations

import io
from collections import OrderedDict
from contextlib import contextmanager

SIMPLES = frozenset({"SOLID", "LINE", "TEXT", "CIRCLE", "ARC"})      # só os atributos do `dxf` descrevem a entidade
FORA_DA_CHAVE = frozenset({"handle", "owner", "_entity"})
_TEXTOS: dict = {}                 # entidade simples (conteúdo) → o texto dela no DXF depois do handle e do dono
_PDF: OrderedDict = OrderedDict()  # chave do bloco no papel → operadores do PDF
MAXIMO_TEXTOS, MAXIMO_PDF = 20_000, 24


def nomes_fixos() -> tuple[str, ...]:
    from estructo.desenho import tarja_liberacao as tl
    from estructo.desenho import template_escritorio as te
    return te.NOME_BLOCO_CARIMBO, tl.NOME_BLOCO


def _sem_anexos(e) -> bool:
    return not (e.xdata or e.appdata or e.reactors or e.extension_dict or e.proxy_graphic)


def _atributos(e) -> tuple:
    """Os atributos pelo `repr` (todas as casas): 1 e 1.0, ou 0.0 e -0.0, são iguais na comparação e não no arquivo."""
    return e.DXFTYPE, repr([kv for kv in e.dxf.__dict__.items() if kv[0] not in FORA_DA_CHAVE])


def _conteudo(e):
    """A entidade como chave (sem handle nem dono), ou None quando há nela algo que a chave não descreve."""
    if not _sem_anexos(e):
        return None
    tipo = e.DXFTYPE
    if tipo in SIMPLES:
        return _atributos(e)
    if tipo == "LWPOLYLINE":
        return _atributos(e), e.lwpoints.values.tobytes()
    if tipo == "MTEXT":
        return (_atributos(e), e.text) if not e.has_columns else None
    if tipo == "SPLINE":
        return (_atributos(e), repr([list(map(tuple, v)) for v in (e.control_points, e.fit_points)]),
                repr([list(e.knots), list(e.weights)]))
    # (a sólida do template traz um degradê vazio, `kind` 0; o degradê de verdade fica no caminho normal)
    if tipo == "HATCH" and e.pattern is None and (e.gradient is None or e.gradient.kind == 0):
        caminhos = []
        for p in e.paths.paths:
            d = p.__dict__
            caminhos.append((type(p).__name__, repr([(k, v) for k, v in d.items() if k != "edges"]),
                             repr([(type(a).__name__, list(a.__dict__.items())) for a in d.get("edges", ())])))
        return _atributos(e), tuple(caminhos), repr(e.seeds), repr(e.gradient and sorted(vars(e.gradient).items()))
    return None


# --- DXF --------------------------------------------------------------------------------------------------------------
def _escrever(entidades, tagwriter) -> None:
    from ezdxf.lldxf.tagwriter import TagWriter
    versao = tagwriter.dxfversion
    for e in entidades:
        if e.DXFTYPE not in SIMPLES or not _sem_anexos(e):
            e.export_dxf(tagwriter)
            continue
        chave = (versao, _atributos(e))
        partes = _TEXTOS.get(chave)
        if partes is None:
            texto = io.StringIO()
            e.export_dxf(TagWriter(texto, versao, tagwriter.write_handles))
            cabeca = f"  0\n{e.DXFTYPE}\n  5\n{e.dxf.handle}\n330\n{e.dxf.owner}\n"
            texto = texto.getvalue()
            if not texto.startswith(cabeca):
                tagwriter.write_str(texto)
                continue
            if len(_TEXTOS) >= MAXIMO_TEXTOS:
                _TEXTOS.clear()
            partes = _TEXTOS[chave] = texto[len(cabeca):]
        tagwriter.write_str(f"  0\n{e.DXFTYPE}\n  5\n{e.dxf.handle}\n330\n{e.dxf.owner}\n{partes}")


@contextmanager
def gravacao_rapida(dxf):
    """Enquanto o `dxf` é gravado, as entidades simples dos blocos fixos saem do texto já escrito (só o handle e o dono
    são os do documento)."""
    espacos = [dxf.blocks.get(n).entity_space for n in nomes_fixos() if n in dxf.blocks]
    for s in espacos:
        s.export_dxf = lambda tagwriter, s=s: _escrever(iter(s), tagwriter)
    try:
        yield
    finally:
        for s in espacos:
            del s.export_dxf


# --- PDF --------------------------------------------------------------------------------------------------------------
def _chave_do_bloco(dxf, insercao, propriedades, regra: tuple):
    """A chave do bloco inserido no papel, ou None (algo que ela não descreve)."""
    bloco = dxf.blocks.get(insercao.dxf.name)
    if bloco is None or insercao.attribs or not _sem_anexos(insercao):
        return None
    conteudo, layers, estilos, tipos = [], {"0"}, set(), {"BYLAYER", "BYBLOCK"}
    layers.add(insercao.dxf.get("layer", "0"))
    for e in bloco:
        c = _conteudo(e)
        if c is None:
            return None
        conteudo.append(c)
        d = e.dxf.__dict__
        layers.add(d.get("layer", "0"))
        if "linetype" in d:
            tipos.add(d["linetype"])
        if e.DXFTYPE in ("TEXT", "MTEXT"):
            estilos.add(d.get("style", "Standard"))
    ents = [dxf.layers.get(n) if n in dxf.layers else None for n in sorted(layers)]
    tipos |= {l.dxf.get("linetype", "CONTINUOUS") for l in ents if l is not None}
    linhas = [(n, repr(dxf.linetypes.get(n).pattern_tags.tags)) for n in sorted(tipos) if n in dxf.linetypes]
    # (o estilo sem arquivo de fonte guarda a família no XDATA)
    tabelas = [(_atributos(x), repr(x.xdata and x.xdata.data)) if x is not None else None
               for x in ents + [dxf.styles.get(n) if n in dxf.styles else None for n in sorted(estilos)]]
    base = bloco.block.dxf.get("base_point")
    return (tuple(conteudo), tuple(tabelas), tuple(sorted(layers)), tuple(sorted(estilos)), tuple(linhas), repr(base),
            _atributos(insercao), repr(sorted(vars(propriedades).items(), key=lambda kv: kv[0])), regra,
            tuple(repr(dxf.header.get(v)) for v in ("$LTSCALE", "$CELTSCALE", "$MEASUREMENT", "$INSUNITS",
                                                     "$PDMODE", "$PDSIZE")))


# EM.30 (24/12/2026): a planta de fôrmas da OBRA-7 tem até 3.445 inserções da mesma cubeta (dois contornos de 68 pontos,
# um tracejado), e a de locação, 6.000 retas; copiá-las, levá-las ao papel e tracejá-las uma a uma no ezdxf era mais da
# metade do PDF. As retas e as polilinhas retas saem de uma chamada ao núcleo Rust, com os mesmos números, e o bloco só de
# polilinhas retas (a cubeta) é lido uma vez por documento. A caneta e o padrão da linha são os que o ezdxf resolve, lidos
# uma vez para cada conjunto de atributos. O que não for desse feitio (arco, largura, espelho, recorte) segue o ezdxf.
def _polilinha_reta(e) -> bool:
    d = e.dxf
    return (len(e.lwpoints) >= 2 and not e.lwpoints.values[:, 2:].any() and not d.get("const_width", 0.0)
            and not d.get("elevation", 0.0))


def _reta(e) -> bool:
    """A LINE ou a polilinha reta, no plano e sem anexos."""
    tipo = e.DXFTYPE
    return ((tipo == "LINE" or tipo == "LWPOLYLINE" and _polilinha_reta(e)) and "extrusion" not in e.dxf.__dict__
            and _sem_anexos(e))


def _pontos(polilinha) -> list:
    return list(map(tuple, polilinha.lwpoints.values[:, :2].tolist()))


_FORA_DA_CANETA = FORA_DA_CHAVE | {"start", "end", "count", "flags", "thickness"}


class _Linhas:
    """As retas de um documento desenhadas no `canvas` pelo núcleo (`n`), com as canetas já lidas."""

    def __init__(self, desenho, nucleo) -> None:
        self.desenho, self.n = desenho, nucleo
        self.fundo = desenho.pipeline.backend
        self.blocos: dict = {}                               # (bloco, propriedades da inserção) → BlocoDePolilinhas
        etapa = desenho.pipeline._pipeline
        while not hasattr(etapa, "pattern"):                 # a etapa do ezdxf que traceja as linhas
            etapa = etapa.next_stage
        self.padrao = etapa.pattern

    def matriz(self, insercao):
        """(a, b, c, d, e, f) da inserção no papel, ou None: fora do plano, espelhada, múltipla, com anexos ou recorte."""
        if (insercao.attribs or insercao.mcount > 1 or not _sem_anexos(insercao) or insercao.block() is None
                or self.desenho.pipeline.clipping_portal.is_active):
            return None
        m = tuple(insercao.matrix44())
        if m[2] or m[6] or m[8] or m[9] or m[10] <= 0.0 or m[0] * m[5] - m[1] * m[4] <= 0.0:
            return None
        return m[0], m[1], m[4], m[5], m[12], m[13]

    def caneta(self, e):
        """(operadores da caneta, padrão da linha) da entidade como o ezdxf a resolve, ou None se ela não aparece."""
        d, tubo, codigo = self.desenho, self.desenho.pipeline, self.fundo.c._code
        p = d.ctx.resolve_all(e)
        d.exec_property_override(e, p)
        if not p.is_visible:
            return None
        tubo.enter_entity(e, p)
        n = len(codigo)
        self.fundo._caneta(tubo.get_backend_properties(p))
        texto = "\n".join(codigo[n:])
        del codigo[n:]
        return texto, [] if len(p.linetype_pattern) < 2 else [float(t) for t in self.padrao(p)]

    def _ler_bloco(self, insercao, propriedades):
        bloco = insercao.block()
        if bloco is None or not len(bloco) or not all(e.DXFTYPE == "LWPOLYLINE" and _reta(e) for e in bloco):
            return None
        self.desenho.ctx.push_state(propriedades)
        try:
            lidas = [(e, self.caneta(e)) for e in bloco]
            return self.n.BlocoDePolilinhas([(_pontos(e), bool(e.closed), *c) for e, c in lidas if c is not None])
        except ValueError:                                   # padrão de linha que o núcleo não traceja
            return None
        finally:
            self.desenho.ctx.pop_state()

    def bloco_de_polilinhas(self, insercao, p) -> bool:
        """A inserção de um bloco só de polilinhas retas; False para o ezdxf desenhar."""
        chave = (insercao.dxf.name, p.layer, p.color, p.pen, p.linetype_name, p.linetype_scale, p.lineweight,
                 tuple(p.linetype_pattern))
        if chave not in self.blocos:
            self.blocos[chave] = self._ler_bloco(insercao, p)
        bloco = self.blocos[chave]
        m = self.matriz(insercao) if bloco is not None else None
        texto = bloco.no_papel(m, self.fundo.k) if m is not None else None
        if texto:
            self.fundo.c._code.append(texto)
        return texto is not None

    def insercao(self, insercao, propriedades) -> bool:
        """A inserção de um bloco qualquer: as retas pelo núcleo e o resto pelo ezdxf, na ordem do bloco; False para o
        ezdxf desenhar tudo."""
        m = self.matriz(insercao)
        if m is None:
            return False
        from ezdxf.explode import virtual_block_reference_entities
        d, k, codigo = self.desenho, self.fundo.k, self.fundo.c._code
        so_uma, canetas = _InsercaoDeUma(insercao), {}
        d.ctx.push_state(propriedades)
        try:
            for e in insercao.block():
                if _reta(e):
                    chave = (e.DXFTYPE, *[kv for kv in e.dxf.__dict__.items() if kv[0] not in _FORA_DA_CANETA])
                    if chave not in canetas:
                        canetas[chave] = self.caneta(e)
                    if canetas[chave] is None:
                        continue
                    caneta, padrao = canetas[chave]
                    if e.DXFTYPE == "LINE":
                        a, b = e.dxf.start, e.dxf.end
                        texto = self.n.reta_pdf(caneta, (a.x, a.y), (b.x, b.y), padrao, m, k)
                    else:
                        texto = self.n.polilinha_pdf(caneta, _pontos(e), bool(e.closed), padrao, m, k)
                    if texto is not None:
                        codigo.append(texto)
                        continue
                so_uma.entidade = e
                d.draw_entities(virtual_block_reference_entities(so_uma, skipped_entity_callback=d.skip_entity))
        finally:
            d.ctx.pop_state()
        return True


class _InsercaoDeUma:
    """A inserção vista pelo `virtual_block_reference_entities` com uma entidade só do bloco."""

    def __init__(self, insercao) -> None:
        self.dxf, self._matriz, self.entidade = insercao.dxf, insercao.matrix44(), None

    def dxftype(self) -> str:
        return "INSERT"

    def matrix44(self):
        return self._matriz

    def block(self):
        return [self.entidade]


def desenhista(canvas, dxf, regra: tuple):
    """O `Frontend` do ezdxf que repete, nas inserções dos blocos fixos, os operadores do PDF da primeira vez, e
    desenha as retas dos blocos pelo núcleo Rust (EM.30)."""
    from ezdxf.addons.drawing import Frontend
    from ezdxf.render import hatching

    from estructo.geometria import nucleo
    fixos = set(nomes_fixos())
    rs = nucleo.modulo()
    com_nucleo = hasattr(rs, "polilinha_pdf")

    class _Desenhista(Frontend):
        linhas = None

        def draw_entity(self, entity, properties) -> None:
            if entity.dxftype() != "INSERT":
                return super().draw_entity(entity, properties)
            if entity.is_virtual or entity.dxf.name not in fixos:
                if com_nucleo:
                    self.linhas = self.linhas or _Linhas(self, rs)
                    if self.linhas.bloco_de_polilinhas(entity, properties):
                        return None
                    self.pipeline.enter_entity(entity, properties)
                    if not entity.is_virtual:
                        self.pipeline.set_current_entity_handle(entity.dxf.handle)
                    if self.linhas.insercao(entity, properties):
                        return None
                return super().draw_entity(entity, properties)
            chave = _chave_do_bloco(dxf, entity, properties, regra)
            if chave is None:
                return super().draw_entity(entity, properties)
            pronto = _PDF.get(chave)
            if pronto is not None:
                _PDF.move_to_end(chave)
                canvas._code.extend(pronto)
                return None
            n, sorteio = len(canvas._code), hatching.random.getstate()
            super().draw_entity(entity, properties)
            if hatching.random.getstate() == sorteio:       # hachura com padrão gasta o sorteio: não se repete
                _PDF[chave] = tuple(canvas._code[n:])
                while len(_PDF) > MAXIMO_PDF:
                    _PDF.popitem(last=False)
            return None
    return _Desenhista
