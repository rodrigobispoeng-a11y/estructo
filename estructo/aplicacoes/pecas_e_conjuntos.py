"""O que a fábrica solda e o que ela manda solto (MET.25): conjuntos, peças individuais, parafusos e soldas, para a tela. Sem Qt.

As marcas, as quantidades e os pesos são os de `aco.fabricacao`, os mesmos da lista de material das pranchas.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from estructo.aco import conjuntos_soldados as cs
from estructo.aco import fabricacao as fb
from estructo.aco import pecas_exatas as px
from estructo.modelo import pecas_soldadas as ps
from estructo.modelo import perfis_metalicos as pf

CONJUNTOS, INDIVIDUAIS, PARAFUSOS = "Conjuntos de fábrica", "Peças individuais", "Parafusos e chumbadores"
GRUPOS = (CONJUNTOS, INDIVIDUAIS, PARAFUSOS)
TRELICA = "Treliça"


@dataclass(frozen=True)
class Item:
    marca: str
    peca: str                                        # pilar, viga, chapa…
    descricao: str
    classe: str = ""                                 # simples ou composta
    quantidade: int = 1
    peso: float = 0.0                                # kg de uma
    ids: tuple[str, ...] = ()                        # os elementos do modelo
    nomes: str = ""
    partes: tuple[Item, ...] = field(default=())     # do conjunto

    @property
    def total(self) -> float:
        return self.peso * self.quantidade


@dataclass
class Quadro:
    grupos: dict[str, list[Item]]
    peso: float
    avisos: list[str]


def _classe(perfil: str) -> str:
    return ps.CLASSE_COMPOSTA if ps.perfil_composto(perfil) else ps.SIMPLES


def _mm(v: float) -> str:
    from estructo.unidades import formatar_numero
    return formatar_numero(v, 1 if abs(v - round(v)) > 0.05 else 0)


def _chapa(c) -> str:
    from estructo.unidades import formatar_numero
    t = formatar_numero(c.t, 2) if getattr(c, "dobra", ()) else _mm(c.t)          # na dobrada (AS.9u4), sem arredondar
    return f"{_mm(c.largura)} × {_mm(c.altura)} × {t}"


def _das_chapas(f: fb.Fabricacao, chapas) -> list[Item]:
    contagem: dict[str, list] = {}
    for c in chapas:
        contagem.setdefault(f.chapas[c], [c, 0])[1] += 1
    return [Item(marca, ps.CHAPA, _chapa(c), ps.SIMPLES, n, c.peso) for marca, (c, n) in contagem.items()]


def _partes(f: fb.Fabricacao, x) -> list[Item]:
    """As peças que fazem uma peça da fábrica: o perfil na frente, depois as chapas iguais juntas."""
    if isinstance(x, fb.Trelica):
        por: dict[str, list] = {}
        for _k, b in x.barras:
            por.setdefault(b.perfil, []).append(b)
        return [*(Item("", ps.BARRA, n, _classe(n), len(bs), sum(b.comprimento for b in bs) / len(bs) * pf.perfil(n).massa) for n, bs in por.items()),
                *_das_chapas(f, (c.chapa for c in x.chapas))]
    if isinstance(x, px.Exata):
        return [*(Item("", "Perfil", f"{p.nome}, {_mm(p.comprimento)} mm", _classe(p.nome), 1, p.peso) for _q, p in x.geometria.perfis),
                *_das_chapas(f, (c for _q, c in x.geometria.chapas))]
    return [Item("", "Perfil", f"{x.perfil}, {_mm(x.comprimento)} mm", _classe(x.perfil), 1, x.peso_do_perfil),
            *_das_chapas(f, (p.chapa.forma for p in x.partes))]


def quadro(edificio, criterios=(), f: fb.Fabricacao | None = None) -> Quadro:
    """Tudo o que sai da fábrica. `f`: a fabricação, se quem chama já a tem."""
    f = f or fb.fabricacao(edificio, criterios)
    todas = ps.pecas(edificio)
    compostas = {i for c in ps.conjuntos(edificio) if c.composta for i in c.ids}
    grupos: dict[str, list[Item]] = {g: [] for g in GRUPOS}
    for m in f.marcas:
        partes = _partes(f, m.peca)
        do_modelo = f.conjuntos.get(m.marca, [])
        ids = tuple(dict.fromkeys(i for js in do_modelo for i in js)) or tuple(m.elementos)
        nomes = list(dict.fromkeys(x.nome for x in m.pecas))
        # o conjunto só de soldas «Peça composta» é uma peça só, composta
        uma_so = bool(do_modelo) and all(i in compostas for js in do_modelo for i in js) and not getattr(m.peca, "partes", ())
        varias = sum(p.quantidade for p in partes) > 1
        tipo = TRELICA if m.peca.elemento == fb.TRELICA else (m.peca.funcao if m.peca.elemento == fb.BARRA else m.peca.elemento) or "Barra"
        principal = partes[0]
        composta = uma_so or principal.classe == ps.CLASSE_COMPOSTA
        item = Item(m.marca, tipo, principal.descricao if m.peca.elemento != fb.TRELICA else m.peca.tipo, ps.CLASSE_COMPOSTA if composta else ps.SIMPLES,
                    m.quantidade, m.peca.peso, ids, ", ".join(nomes), tuple(partes) if varias else ())
        grupos[CONJUNTOS if varias and not uma_so else INDIVIDUAIS].append(item)
    por_forma: dict[object, list[str]] = {}
    for c in edificio.chapas_metalicas if f.avulsas else ():
        por_forma.setdefault(cs.chapa_exata(edificio, c), []).append(c.id)
    for c, n in f.avulsas.items():
        donos = [i for i in por_forma.get(c, []) if not _tem_conjunto(edificio, i)]
        grupos[INDIVIDUAIS].append(Item(f.chapas[c], ps.CHAPA, _chapa(c), ps.SIMPLES, n, c.peso, tuple(donos),
                                        ", ".join(todas[i][1].nome for i in donos)))
    for (d, comprimento, aco), n in sorted(f.parafusos.items(), key=lambda i: ("mm" in i[0][1], i[0])):
        if n > 0:
            grupos[PARAFUSOS].append(Item("", "Chumbador" if "mm" in comprimento else "Parafuso", f"ø{d} × {comprimento}, {aco}", "", n))
    return Quadro(grupos, f.peso, list(f.avisos))


def _tem_conjunto(edificio, ident: str) -> bool:
    return ps.conjunto_da(edificio, ident) is not None


@dataclass(frozen=True)
class LinhaDeSolda:
    id: str
    nome: str
    principal: str
    secundarias: str
    uniao: str
    descricao: str
    ids: tuple[str, ...]


def soldas(edificio) -> list[LinhaDeSolda]:
    todas = ps.pecas(edificio)

    def nome(i: str) -> str:
        return todas[i][1].nome if i in todas else "(apagada)"
    return [LinhaDeSolda(s.id, s.nome, nome(s.principal), ", ".join(map(nome, s.secundarias)), s.uniao, descrever(edificio, s), tuple(s.ids))
            for s in edificio.soldas_metalicas]


def descrever(edificio, s: ps.SoldaMetalica) -> str:
    """«Filete de 5 mm, todo o contorno, E70XX»."""
    if s.tipo != ps.FILETE:
        return f"{s.tipo}, {s.lados.lower()}, {s.eletrodo}"
    perna = s.perna or cs.perna_minima(edificio, s.principal, s.secundarias)
    return f"Filete de {_mm(perna)} mm{'' if s.perna else ' (mínima)'}, {s.lados.lower()}, {s.eletrodo}"
