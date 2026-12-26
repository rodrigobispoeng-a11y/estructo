"""MET.20m: os chumbadores da placa de base contra a armadura da fundação (D-3553). Sem Qt.

As barras da sapata e do bloco vêm da colocação 3D (`colocacao.barras_sapata` e `barras_bloco`) e o choque, de `ocorrencias.interpenetracoes`: eixos mais
perto que a soma dos raios, com as nervuras da barra. Só avisa: nem a armadura nem o chumbador mudam aqui."""
from __future__ import annotations

import json
import math
from dataclasses import dataclass, replace
from functools import lru_cache

from estructo.colisao import barra3d as b3
from estructo.colisao import ocorrencias as oc
from estructo.fundacoes.placa_de_base import ARRUELA, Placa, de_dict

PAPEL = "chumbador"
CODIGO = "CHB-01"


@dataclass(frozen=True)
class Choque:
    marcas: tuple[int, ...] = ()                     # as posições N em que algum chumbador bate
    falta: float = 0.0                               # mm, o maior afastamento que falta
    sobra: float | None = None                       # mm de concreto embaixo do chumbador, quando é menos que o cobrimento
    fora: bool = False                               # a placa passa do concreto do nível dela (na viga alavanca)

    @property
    def nomes(self) -> str:
        n = [f"N{m}" for m in self.marcas]
        return " e ".join([", ".join(n[:-1]), n[-1]] if len(n) > 1 else n)

    @property
    def na_prancha(self) -> list[str]:
        """As linhas a mais na chamada da placa."""
        return ([f"ATENÇÃO: CHUMBADOR BATE EM {self.nomes.replace(' e ', ' E ')}"] if self.marcas else []) + \
            (["ATENÇÃO: CHUMBADOR LONGO DEMAIS"] if self.sobra is not None else []) + (["ATENÇÃO: PLACA PASSA DA VIGA"] if self.fora else [])

    def __bool__(self) -> bool:
        return bool(self.marcas) or self.sobra is not None or self.fora


def barras(placa: Placa, topo: float, nome: str = "CB") -> list[b3.Barra3D]:
    """O que fica dentro do concreto, com o topo dele em z = `topo` (m): a haste, o gancho em J virado para o meio do grupo e, na ponta com
    chapa, a chapa como varetas lado a lado e a porca."""
    from estructo.modelo.pecas_soldadas import COM_PLACA
    d, fundo = placa.diametro / 1000, topo - placa.embutimento / 1000
    mx, my = (sum(c[i] for c in placa.chumbadores) / len(placa.chumbadores) for i in (0, 1))
    saida = []

    def vareta(ident, pontos, phi, **k):
        saida.append(b3.Barra3D(ident, tuple(pontos), bitola=phi, envolvente=phi, papel=PAPEL, **k))
    for i, (x, y) in enumerate(placa.chumbadores, start=1):
        ident = f"{nome}{i}"
        if placa.raio > 0:
            vx, vy = mx - x, my - y
            n = math.hypot(vx, vy)
            vx, vy = (vx / n, vy / n) if n > 1e-6 else (1.0, 0.0)
            z, r = fundo + d / 2, placa.raio
            xv, yv = x + 2 * r * vx, y + 2 * r * vy
            # o raio é o do 3D, e não o mínimo do vergalhão: `barra3d` o toma como dado neste uso
            vareta(ident, [(x, y, topo), (x, y, z), (xv, yv, z), (xv, yv, z + r + 2 * d)], placa.diametro, uso="cordoalha", pino=2000 * r - placa.diametro)
            continue
        vareta(ident, [(x, y, topo), (x, y, fundo)], placa.diametro)
        if placa.tipo == COM_PLACA:
            lado, z = 2 * d, fundo + d + ARRUELA / 2
            n = math.ceil(2 * lado / ARRUELA)
            for k in range(n):
                v = y - lado + ARRUELA / 2 + k * (2 * lado - ARRUELA) / (n - 1)
                vareta(f"{ident}/{k}", [(x - lado, v, z), (x + lado, v, z)], 1000 * ARRUELA)
            vareta(f"{ident}/porca", [(x, y, fundo + d), (x, y, fundo + 0.1 * d)], 1.84 * placa.diametro)
    return saida


def conferir(armadura, placa: Placa, altura: float, cobrimento: float) -> Choque:
    """`armadura`: as barras da fundação, com z = 0 no fundo dela (m)."""
    daqui = barras(placa, altura)
    limites = {b.id: b for b in armadura}
    marcas, falta = set(), 0.0
    for o in oc.interpenetracoes([*armadura, *daqui], so_entre=[b.id for b in daqui]):
        marcas.add(next(limites[i].marca for i in o.ids if i in limites))
        falta = max(falta, 1000 * (o.limite - o.distancia))
    sobra = 1000 * altura - placa.embutimento
    return Choque(tuple(sorted(marcas)), falta, sobra if sobra < 1000 * cobrimento - 1e-6 else None)


def na_sapata(arm, placas) -> list[Choque]:
    if not placas:
        return []
    from estructo.colisao.colocacao import barras_sapata
    return [conferir(barras_sapata(arm)[0], p, arm.dados.h, arm.dados.cobrimento) for p in placas]


def no_bloco(bloco, pecas, placas, folgas_3d: bool = False) -> list[Choque]:
    if not placas:
        return []
    from estructo.colisao.colocacao import barras_bloco
    return [conferir(barras_bloco(bloco, list(pecas), folgas_3d)[0], p, bloco.altura, bloco.cobrimento) for p in placas]


def topo_da_viga_alavanca(d, d2=None):
    """O concreto no nível do topo da viga (m, x a partir da divisa): a viga e as sapatas que chegam à altura dela (na chanfrada, só a viga)."""
    from shapely.geometry import box
    topo = box(0.0, -d.bw / 2, d.xend, d.bw / 2)
    if not d.inclinada and d.h1 > d.hv - 1e-6:
        topo = topo.union(box(0.0, -d.A1 / 2, d.B1, d.A1 / 2))
    if d2 is not None and d2.h0 is None and d2.h > d.hv - 1e-6:
        topo = topo.union(box(d.x_p2 - d2.B / 2, -d2.L / 2, d.x_p2 + d2.B / 2, d2.L / 2))
    return topo


def na_viga_alavanca(d, d2=None) -> list[Choque]:
    """Os chumbadores do P1 e do P2, na ordem deles, contra as barras da viga e das duas sapatas (MET.20p, D-3556)."""
    placas = [q for p in (d.p1, d.p2) for q in d.do_pilar(p)[1]]
    if not placas:
        return []
    from shapely.geometry import Polygon

    from estructo.colisao.colocacao import barras_alavanca
    armadura, topo = barras_alavanca(d, d2)[0], topo_da_viga_alavanca(d, d2).buffer(1e-4)
    return [replace(conferir(armadura, p, d.hv, d.cobrimento), fora=not topo.contains(Polygon(p.contorno))) for p in placas]


# --- a Central ----------------------------------------------------------------------------------------------------------
def _placas_do_documento(app: dict) -> list[tuple[str, dict]]:
    dados = app.get("dados") or {}
    if app.get("tipo") == "bloco":
        return [(p["id"], q) for p in dados.get("pilares", ()) for q in p.get("placas") or ()]
    return [(n, q) for n, ps in (dados.get("placas") or {}).items() for q in ps] if app.get("tipo") in ("sapata", "alavanca") else []


@lru_cache(maxsize=256)
def _do_documento(aplicacao: str) -> tuple[Choque, ...]:
    """Guardado pelo conteúdo: a Central refaz as listas do modelo a cada mudança."""
    app = json.loads(aplicacao)
    if app["tipo"] == "sapata":
        from estructo.aplicacoes import sapata as sa
        arm = sa.detalhar(sa.de_dict(app["dados"]))
        return tuple(na_sapata(arm, [de_dict(q) for _n, q in _placas_do_documento(app)]))
    if app["tipo"] == "alavanca":
        from estructo.aplicacoes import alavanca as av
        from estructo.aplicacoes import sapata as sa
        return tuple(na_viga_alavanca(av.de_dict(app["dados"]), sa.de_dict(app["sapata2"]) if app.get("sapata2") else None))
    from estructo.colisao.colocacao import pecas_de_documento_antigo
    from estructo.fundacoes.blocos.contrato import bloco_de_dict
    b = bloco_de_dict(app["dados"])
    return tuple(no_bloco(b, pecas_de_documento_antigo(app["pecas"]), [q for p in b.pilares for q in p.placas_no_bloco()], bool(app.get("folgas_3d", False))))


def avisos_da_central(projeto, edificio) -> list:
    """Um aviso por detalhe de sapata ou bloco em que o chumbador bate na armadura ou passa do cobrimento embaixo."""
    from estructo import avisos as av
    from estructo.aplicacoes.conferencia_armadura import _elemento_do_detalhe
    saida = []
    for doc in getattr(edificio, "documentos", None) or ():
        app = doc.aplicacao if isinstance(doc.aplicacao, dict) else {}
        if not _placas_do_documento(app):
            continue
        guardar = {k: app.get(k) for k in ("tipo", "dados", "pecas", "folgas_3d", "sapata2")}
        try:
            choques = [c for c in _do_documento(json.dumps(guardar, sort_keys=True)) if c]
        except (ValueError, KeyError, TypeError) as erro:
            textos = [f"os chumbadores não foram conferidos com a armadura ({erro})"]
        else:
            textos = []
            if (com := [c for c in choques if c.marcas]):
                todos = Choque(tuple(sorted({m for c in com for m in c.marcas})))
                textos.append(f"os chumbadores batem na armadura {todos.nomes} (é preciso afastar até {max(1, math.ceil(max(c.falta for c in com)))} mm). Desloque as barras na montagem ou mude "
                              "a placa de base ou a armadura")
            if (longos := [c.sobra for c in choques if c.sobra is not None]):
                textos.append("o chumbador passa do fundo da fundação" if min(longos) <= 0 else
                              f"sobram {min(longos):.0f} mm de concreto embaixo do chumbador, menos que o cobrimento")
            if any(c.fora for c in choques):
                textos.append("a placa de base passa do topo da viga alavanca. Alargue a viga ou mude a placa")
        if textos:
            el, pav = _elemento_do_detalhe(edificio, doc)
            saida += [av.Aviso(CODIGO, av.AVISO, f"{doc.nome}: {t}.", el, av.DETALHES, pav) for t in textos]
    return saida
