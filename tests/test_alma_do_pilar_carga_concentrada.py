"""A alma e a parede do pilar na solda da viga, com a carga concentrada do steel deck: todas as peças do nó com a força na mesma posição (D-4123)."""
import math

import pytest

from estructo.aplicacoes import ligacoes_do_portico as lp
from estructo.aplicacoes import misula_na_alma as na
from estructo.aplicacoes import pilares_do_modelo as pdm
from estructo.aplicacoes import soldas_do_modelo as sm
from estructo.geometria import ligacoes_metalicas as gl
from estructo.modelo import Edificio, Material, Pavimento, Projeto
from estructo.modelo import comandos as cm
from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo import elementos as el
from estructo.modelo import ligacoes_modelo as lgm
from estructo.modelo import pre_moldado as pm
from tests.test_macros_metalicas_met20d import _por


def _predio(perfil: str, angulo: float):
    """Dois pavimentos de 12 × 10 m, pilares em dois lances a cada 6 e 5 m, vigas soldadas nos de baixo, e lá o steel deck com 40 kN em qualquer lugar."""
    pavs = [Pavimento("Fundação", 0.0, 1.0, "Fundação"), Pavimento("Meio", 3.0, 3.0, "Tipo"), Pavimento("Alto", 6.0, 3.0, "Cobertura")]
    e = Edificio("Ed", "Residencial", tipo_estrutura=pm.METALICA, pavimentos=pavs)
    xs, ys = (0.0, 6.0, 12.0), (0.0, 5.0, 10.0)
    for y in ys:
        for x in xs:
            e.pilares.append(el.Pilar(nome=f"P{len(e.pilares) + 1}", x=x, y=y, angulo=angulo, nasce_pavimento_id=pavs[0].id, morre_pavimento_id=pavs[2].id,
                                      lances=[el.LancePilar(q.id, perfil=perfil) for q in pavs[1:]]))
    linhas = [((0.0, y), (12.0, y)) for y in ys] + [((x, y), (x, y + 5.0)) for y in ys[:2] for x in xs]
    for pav in pavs[1:]:
        for n, (a, b) in enumerate(linhas, 1):
            nela = [p.id for p in e.pilares if a[0] <= p.x <= b[0] and a[1] <= p.y <= b[1]]
            pav.vigas.append(el.Viga(nome=f"V{n}", pontos=[a, b], perfil="W 310 × 38,7", apoios=nela))
    projeto = Projeto(edificios=[e], materiais=[Material("C30", 30.0)])
    _por(e, cj.AREA, [(0.0, 0.0, 3.0), (12.0, 0.0, 3.0), (12.0, 10.0, 3.0), (0.0, 10.0, 3.0)], normal=(0.0, 0.0, 1.0), sentido=cj.HORIZONTAL_DA_VISTA, espessura="0,95 mm",
         viga_mista=False, carga_concentrada=40.0)
    do_meio, historico = next(p for p in e.pilares if (p.x, p.y) == (6.0, 5.0)), cm.Historico(projeto)
    for v in pavs[1].vigas:
        if do_meio.id in v.apoios:
            historico.executar(lgm.lancar(e, gl.candidatas(e, lgm.VIGA_SOLDADA, [do_meio.id, v.id], {"misula": lgm.SEM_MISULA, "enrijecer": False})))
    return projeto, e, do_meio, lp.Esforcos(projeto, e, pdm.portico_resolvido(projeto, e))


def _contas(v, e) -> dict:
    return {(s.id, i, c.titulo): c.aproveitamento for s in e.soldas_metalicas for i in s.secundarias for c in v.uma(s, i).conferencias}


@pytest.mark.parametrize("perfil, angulo", [("HP 250 × 62,0", math.pi / 2), ("TR 300 × 200 × 9,50", 0.0)])
def test_nao_depende_da_ordem_nem_dos_lances(perfil, angulo):
    """Os dois lances do pilar pedem posições em número diferente, e a conta sai; com as pontas das barras já lidas antes, ela é a mesma."""
    projeto, e, pilar, esforcos = _predio(perfil, angulo)
    assert len({len(esforcos.v._nomes_da(k)) for k in esforcos.v.da_peca(pilar.id)}) == 2  # noqa: SLF001
    novo, usado = (sm.Verificador(projeto, e, esforcos) for _ in range(2))
    for no in list(usado.de):
        if len(no) == 3 and no[2] != sm.MEIO:
            usado._da_ponta(no)  # noqa: SLF001
    antes = _contas(novo, e)
    assert any(titulo.startswith("Alma do pilar" if perfil.startswith("HP") else "Parede do pilar") for *_, titulo in antes)
    assert _contas(usado, e) == pytest.approx(antes)
    assert na.SEM_O_PILAR not in "; ".join(a for s in e.soldas_metalicas for i in s.secundarias for a in novo.uma(s, i).avisos)
