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


def desenhista(canvas, dxf, regra: tuple):
    """O `Frontend` do ezdxf que repete, nas inserções dos blocos fixos, os operadores do PDF da primeira vez."""
    from ezdxf.addons.drawing import Frontend
    from ezdxf.render import hatching
    fixos = set(nomes_fixos())

    class _Desenhista(Frontend):
        def draw_entity(self, entity, properties) -> None:
            if entity.dxftype() != "INSERT" or entity.is_virtual or entity.dxf.name not in fixos:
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
