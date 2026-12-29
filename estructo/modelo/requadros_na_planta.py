"""AS.6k (D-4510): as vigas de aço da planta que se apoiam no requadro de uma abertura do piso metálico. Sem Qt."""
from __future__ import annotations

from estructo.modelo import pavimento_tipo as pt
from estructo.modelo.barras_metalicas import REQUADRO, requadro_que_recebe

MOTIVO_APOIO = "apoio_requadro_grelha"
K_TORCAO = 1.0e6                 # kN·m/rad: segura o giro da viga em torno da linha dos seus dois apoios nos requadros
PERTO_DA_PLANTA = 1.5            # m, na altura: até onde se procura o requadro


def requadros_da_planta(edificio, pav, ocorrencia: int | None = None) -> tuple:
    """As barras de requadro na altura da planta: na ocorrência, ou em qualquer uma."""
    if not any(b.funcao == REQUADRO for b in getattr(edificio, "barras_metalicas", None) or ()):
        return ()
    cotas = [i.cota for i in edificio.instancias_de(pav.id) if ocorrencia in (None, i.indice)]
    return tuple(b for b in edificio.barras_metalicas if b.funcao == REQUADRO and any(abs(b.inicio[2] - z) <= PERTO_DA_PLANTA for z in cotas))


def pontas_da_viga(edificio, pav, viga, requadros, ocorrencia: int) -> dict[int, tuple]:
    """{ponta (0, −1): (barra do requadro, abscissa nela, m em planta até o eixo dela)} das pontas da viga de aço que se apoiam num dos requadros, na
    ocorrência, pela altura real da viga."""
    from estructo.modelo import desnivel_do_nivel
    if not requadros or not viga.perfil or len(viga.pontos) < 2:
        return {}
    r = pt.ler(viga, pav.id, ocorrencia)
    nivel = next(i.cota for i in edificio.instancias_de(pav.id) if i.indice == ocorrencia) - desnivel_do_nivel(pav, r.nivel_auxiliar)
    saida = {}
    for fim, a, b, dfs in ((0, r.pontos[0], r.pontos[1], r.dfs), (-1, r.pontos[-1], r.pontos[-2], r.dfs if r.dfs_fim is None else r.dfs_fim)):
        topo = nivel - dfs
        if (achado := requadro_que_recebe(requadros, a, (b[0] - a[0], b[1] - a[1]), topo - r.h, topo)) is not None:
            saida[fim] = achado
    return saida


def pontas_nos_requadros(edificio, pav, ocorrencia: int) -> dict[str, tuple[int, ...]]:
    """{viga: pontas dela apoiadas em requadro} na ocorrência da planta."""
    requadros = requadros_da_planta(edificio, pav, ocorrencia)
    return {v.id: tuple(p) for v in pav.vigas if requadros and (p := pontas_da_viga(edificio, pav, v, requadros, ocorrencia))}
