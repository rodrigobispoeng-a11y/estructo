"""Fonte Romans de traço único do Estructo (pedido do Eng. Rodrigo de 16/11/2026: todos os textos dos desenhos em
Romans, na tela, no DXF e no PDF, como nos exemplos do escritório). Sem Qt.

`fontes/romans.lff` sai da Roman Simplex de Hershey (a origem do romans.shx), gerada por `tools/gerar_romans_lff.py`.
O DXF grava o estilo «Romans» com romans.shx (o CAD usa a dele); a tela e o PDF desenham os traços deste arquivo:
- tela: `tracos_do_texto` (polilinhas com a base em y = 0 e a altura das maiúsculas pedida);
- PDF (desenho do ezdxf): `registrar_no_ezdxf` põe a pasta na busca de fontes do ezdxf e resolve romans.shx para o
  LFF antes de procurar uma TrueType.
"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

PASTA_FONTES = Path(__file__).resolve().parent / "fontes"
ARQUIVO_LFF = PASTA_FONTES / "romans.lff"
NOME_NA_TELA = "Romans"          # família da tela que se desenha com estes traços


PONTO_ALTO = {"·": 0.4, "⋅": 0.4}     # caractere → altura do ponto (fração das maiúsculas)


@lru_cache(maxsize=1)
def _glifos():
    from ezdxf.fonts import lff
    return lff.GlyphCache(lff.loads(ARQUIVO_LFF.read_text(encoding="utf-8")))


@lru_cache(maxsize=4096)
def _tracos(texto: str) -> tuple[tuple[tuple[tuple[float, float], ...], ...], float]:
    g = _glifos()
    k = 1.0 / g.font_measurements.cap_height
    polis = []
    x = 0.0
    for ch in texto:
        codigo = ord(ch)
        if ch == " ":
            x += g.space_width
            continue
        dy = 0.0
        if g.font.get(codigo) is None and ch in PONTO_ALTO:
            # «tf·m/m» (pedido do Eng. Rodrigo, 23/11/2026: o ponto do meio saía «?»): o ponto final levado à meia
            # altura das maiúsculas, como o ponto de multiplicação
            codigo, dy = ord("."), PONTO_ALTO[ch] * g.font_measurements.cap_height
        if g.font.get(codigo) is None:
            codigo = ord("?")
        for pl in g.font.get(codigo).polylines:
            polis.append(tuple(((x + p[0]) * k, (p[1] + dy) * k) for p in pl))
        x += g.get_advance_width(codigo)
    if texto and texto[-1] != " ":
        x -= g.font.letter_spacing                 # sem o espaço depois da última letra
    return tuple(polis), x * k


def tracos_do_texto(texto: str, altura: float = 1.0):
    """(polilinhas, largura) do texto em uma linha, com a base em y = 0 (y para cima) e as maiúsculas da `altura`.
    Caractere fora da fonte sai como «?»."""
    polis, largura = _tracos(texto)
    if altura == 1.0:
        return polis, largura
    return tuple(tuple((x * altura, y * altura) for x, y in pl) for pl in polis), largura * altura


def largura_do_texto(texto: str, altura: float = 1.0) -> float:
    return _tracos(texto)[1] * altura


_registrado = False
_lidas_antes: tuple[str, ...] = ()       # as fontes que o ezdxf já tinha lido ao registrar


def fontes_lidas() -> tuple[str, ...]:
    """Os arquivos de fonte que o ezdxf já leu nesta sessão: a medida dos textos neles fica a da 1ª leitura."""
    from ezdxf.fonts import fonts
    return tuple(nome for nome in fonts._CachedFont._glyph_caches if not {"/", "\\"} & set(nome))


def estado_das_fontes() -> tuple[bool, tuple[str, ...]]:
    """GD.23: (as fontes já registradas, as lidas antes disso): o que outro processo precisa para medir os textos como
    este (`por_estado_das_fontes`). Uma fonte lida antes de registrar continua com a medida de antes."""
    return (True, _lidas_antes) if _registrado else (False, fontes_lidas())


def por_estado_das_fontes(estado) -> None:
    """O `estado_das_fontes` de outro processo neste; já registradas aqui, nada muda. O que outra tarefa deste processo
    tenha lido antes (o desenho dos cabos) sai: só contam as leituras do outro."""
    if _registrado:
        return
    from ezdxf.fonts import fonts
    registrado, lidas = estado
    fonte = fonts.font_manager
    for lidas_aqui in (fonts._CachedFont._glyph_caches, fonte._loaded_ttf_fonts, fonte._loaded_lff_glyph_caches,
                       fonte._loaded_shape_file_glyph_caches):
        lidas_aqui.clear()
    fonte._fallback_font_name = fonte._fallback_shape_file = fonte._fallback_lff = ""
    for nome in lidas:
        fonts.make_font(nome, 1.0)
    if registrado:
        registrar_no_ezdxf()


def registrar_no_ezdxf() -> None:
    """A pasta das fontes na busca do ezdxf e a ordem LFF, shapefile, TrueType para as .shx: o PDF desenha os textos
    de estilo romans.shx com os traços da Romans do Estructo, também na máquina sem o romans.shx do CAD."""
    global _registrado, _lidas_antes
    if _registrado:
        return
    import ezdxf
    from ezdxf.fonts import fonts
    from estructo.desenho.template_escritorio import pastas_de_fontes
    _lidas_antes = fontes_lidas()
    fonts.font_manager.scan_all([str(PASTA_FONTES)] + [str(p) for p in pastas_de_fontes()])
    # 07/12/2026: as notas do template do escritório são em Arial; sem ela (Linux), a Liberation Sans, de mesma
    # largura, no lugar da fonte genérica (mais larga: as linhas passavam da coluna das notas)
    fonts.font_manager.add_synonyms({"LiberationSans-Regular.ttf": "arial.ttf",
                                     "LiberationSans-Bold.ttf": "arialbd.ttf"}, reverse=False)
    ezdxf.options.set("drawing-addon", "shx_resolve_order", "lst")
    _registrado = True
