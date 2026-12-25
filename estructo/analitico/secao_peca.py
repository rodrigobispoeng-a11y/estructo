"""A seção da viga pré-moldada no pórtico e na grelha (PRE.6d, D-2920 a D-2922). Sem Qt.

Como no TQS PREO: a barra tem o módulo do concreto da peça e, na viga solidarizada, a capa (ou, na peça retangular sem capa dada, a
mesa da laje ao lado) com a largura dividida por κ e pela razão dos módulos. A viga não solidarizada trabalha só com a peça."""
from __future__ import annotations

from functools import lru_cache

from estructo.analitico import contrato as ct
from estructo.geometria import secao_composta as sc
from estructo.geometria import secoes_pecas as sp
from estructo.modelo.ligacoes_pre_moldadas import solidarizada
from estructo.normas import materiais_6118 as m6118

FORMA = "Peça"
SEM_ABAS = ((0.0, 0.0), (0.0, 0.0))


def trabalha_como_peca(edificio, viga) -> bool:
    from estructo.modelo.pre_moldado import e_pre_moldado
    return e_pre_moldado(edificio) and not getattr(viga, "moldada_no_local", True)


def razao_dos_modulos(edificio, pav, viga, criterios=()) -> float:
    """n = Ecs do concreto do pavimento/(κ·Ecs da peça)."""
    from estructo.analitico.solver.snapshot import modulos
    from estructo.modelo.pre_moldado import _criterio, fck_final_da_peca
    kapa = float(_criterio("pre_moldados_kapa_capa", edificio, criterios))
    return modulos(edificio.fck_do_pavimento(pav))[0] / (kapa * modulos(fck_final_da_peca(edificio, viga, "Viga"))[0])


def _fct_da_capa(edificio, pav, viga) -> float:
    """fctm do concreto da capa sobre o da peça, no máximo 1: a tração da face de cima no momento de fissuração."""
    from estructo.modelo.pre_moldado import fck_final_da_peca
    fct = [m6118.resistencia_tracao_media(f, edificio.norma) for f in (edificio.fck_do_pavimento(pav), fck_final_da_peca(edificio, viga, "Viga"))]
    return min(1.0, fct[0] / fct[1])


def secao(edificio, pav, viga, b: float, h: float, abas=SEM_ABAS, criterios=(), so_alma: bool = False) -> tuple:
    """(seção, profundidade do centroide) da barra com a caixa b × h da `viga` lida na repetição, ou None quando ela é o retângulo
    b × h. `abas`: a mesa da laje de cada lado; `so_alma`: ela fica só nas medidas do dimensionamento (D-2326b)."""
    com = solidarizada(viga)
    contorno, forma, alma = _peca(viga, b, h)
    capa = sc.faixas_da_capa(viga, contorno) if com else []
    if not com or capa or forma != sp.RETANGULAR:
        abas, so_alma = SEM_ABAS, False                # a seção de catálogo só ganha mesa pela capa dada
    com_abas = any(x > 0.0 and hf > 0.0 for x, hf in abas)
    if forma == sp.RETANGULAR and not capa and not com_abas:
        return None
    n = razao_dos_modulos(edificio, pav, viga, criterios) if capa or com_abas else 1.0
    return _montar(contorno, forma, alma, tuple(capa), tuple(tuple(x) for x in abas), n, so_alma,
                   _fct_da_capa(edificio, pav, viga) if capa else 1.0)


def abas_da_laje(secao_do_portico) -> tuple:
    """As mesas da laje que o pórtico deu à peça retangular: ((largura, espessura) à esquerda, à direita) e se só para o
    dimensionamento."""
    if secao_do_portico is None or secao_do_portico.forma != FORMA:
        return SEM_ABAS, False
    d = dict(secao_do_portico.dimensoes)
    return ((d["b_esq"], d["hf_esq"]), (d["b_dir"], d["hf_dir"])), bool(d.get("so_alma"))


def e_o_retangulo(dims: dict) -> bool:
    """A peça é a caixa b × h, sem capa."""
    return max(abs(dims["bw"] - dims["b_fundo"]), abs(dims["bw"] - dims["b_topo"]), abs(dims["h"] - dims["h_peca"])) < 1e-6


def _peca(viga, b: float, h: float) -> tuple:
    from estructo.modelo.pecas_pre_moldadas import _contorno
    contorno, forma = _contorno(viga, b, h, False)
    return tuple(contorno), forma or sp.RETANGULAR, float(sp.da_viga(viga).alma)


@lru_cache(maxsize=512)
def _montar(contorno, forma, alma, capa, abas, n, so_alma, fct_topo) -> tuple:
    dim = sc.compor(contorno, forma, alma, capa, abas, n)
    rig = sc.compor(contorno, forma, alma, capa, SEM_ABAS, n) if so_alma else dim
    (be, he), (bd, hd) = dim.esquerda, dim.direita
    dims = (("bw", dim.bw), ("h", dim.h), ("b_esq", be), ("hf_esq", he), ("b_dir", bd), ("hf_dir", hd),
            ("b_fundo", dim.b_fundo), ("b_topo", dim.b_topo), ("w_inf", dim.w_inf), ("w_sup", dim.w_sup),
            ("perimetro", dim.perimetro), ("topo_local", float(dim.com_local)), ("h_peca", dim.h_peca), ("area_peca", dim.area_peca),
            ("mesa_fundo", dim.mesa_fundo), ("envolve_fundo", dim.envolve_fundo), ("envolve_topo", dim.envolve_topo),
            ("fct_topo", fct_topo), ("paredes", 2.0 if forma == sp.CALHA else 1.0))
    dims = tuple((k, ct.arred(v)) for k, v in (*dims, *((("so_alma", 1.0),) if so_alma else ())))
    ident = ct.id_curto("S", "peca", dims, *(ct.arred(x) for x in (rig.area, rig.iy, rig.iz, rig.j, rig.zc)))
    return ct.SecaoAnalitica(ident, FORMA, rig.area, rig.iy, rig.iz, 0.0, 0.0, rig.j, False, dims), rig.zc
