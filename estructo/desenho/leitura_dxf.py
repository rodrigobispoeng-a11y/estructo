"""EM.30 (24/12/2026): o DXF guardado das plantas lido mais depressa. O `ezdxf.read` passa cada par código/valor por três
geradores (linhas, conversão, grupos); aqui os pares do texto inteiro são convertidos num laço só e entregues ao mesmo
montador de documentos do ezdxf, com as mesmas etiquetas. Só para texto que o próprio ezdxf escreveu; qualquer coisa fora
do comum (comentário, coordenada solta, número mal escrito, seção sem fim) volta ao `ezdxf.read`. Sem Qt."""
from __future__ import annotations

import io


def _grupos(texto: str):
    """As entidades do texto (`Tags`, da etiqueta de código 0 até a seguinte), com o EOF; ValueError no que não é comum."""
    from ezdxf.lldxf.tags import Tags
    from ezdxf.lldxf.types import BINARY_DATA, POINT_CODES, TYPE_TABLE, DXFBinaryTag, DXFTag, DXFVertex
    linhas = texto.split("\n")
    fim = len(linhas) // 2
    codigos, valores = list(map(int, linhas[:2 * fim:2])), linhas[1::2]
    if 999 in codigos or not fim or codigos[0] != 0:
        raise ValueError("DXF com comentário ou sem a primeira seção")
    tipo = TYPE_TABLE.get
    repetidas: dict = {}         # as etiquetas não mudam depois de feitas (ezdxf): a mesma para o mesmo texto e código
    grupos, grupo, i = [], None, 0
    while i < fim:
        c, v = codigos[i], valores[i]
        i += 1
        if c in POINT_CODES:
            if i >= fim or codigos[i] != c + 10:
                raise ValueError("coordenada sem o y")
            if i + 1 < fim and codigos[i + 1] == c + 20:
                grupo.append(DXFVertex(c, (float(v), float(valores[i]), float(valores[i + 1]))))
                i += 2
            else:
                grupo.append(DXFVertex(c, (float(v), float(valores[i]))))
                i += 1
            continue
        if c == 0:
            v = v.strip()
            grupo = Tags([DXFTag(0, v)])
            grupos.append(grupo)
            if v == "EOF":
                return grupos
            continue
        chave = (c, v)
        marca = repetidas.get(chave)
        if marca is None:
            if c in BINARY_DATA:
                marca = DXFBinaryTag.from_string(c, v)
            else:
                marca = DXFTag(c, tipo(c, str)(v))
            repetidas[chave] = marca
        grupo.append(marca)
    raise ValueError("DXF sem o EOF")


def _secoes(texto: str) -> dict:
    """As seções como o `load_dxf_structure` do ezdxf: {nome: [entidades]}, a primeira com o nome da seção."""
    from collections import OrderedDict
    secoes, secao = OrderedDict(), None
    for grupo in _grupos(texto):
        nome = grupo[0].value
        if nome == "SECTION":
            if secao is not None or len(grupo) < 2 or grupo[1].code != 2:
                raise ValueError("seção sem fim ou sem nome")
            secao = [grupo]
        elif nome == "ENDSEC":
            if secao is None:
                raise ValueError("fim de seção solto")
            secoes[secao[0][1].value] = secao
            secao = None
        elif nome == "EOF":
            if secao is not None:
                raise ValueError("seção sem fim")
        elif secao is None:
            raise ValueError("entidade fora de seção")
        else:
            secao.append(grupo)
    return secoes


def ler(texto: str):
    """O documento ezdxf do texto, igual ao de `ezdxf.read`."""
    import ezdxf
    from ezdxf.document import Drawing
    try:
        secoes = _secoes(texto)
    except ValueError:
        return ezdxf.read(io.StringIO(texto))
    secoes.pop("THUMBNAILIMAGE", None)
    doc = Drawing()
    doc.is_loading = True
    doc._load_section_dict(secoes)
    return doc
