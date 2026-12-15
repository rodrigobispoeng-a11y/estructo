"""D-2310 (14/12/2026, obra-padrão, TQS V26): com pilar que nasce em viga, o FOR0001.RSX do TQS tem os casos verticais
do modelo com as transições enrijecidas (MULETR, casos 0–3) e os do VTN (8–11), sem os do pórtico elástico; a VGESFS
da V5 da Cobertura (que «pendura» o P16, nascido na V5 da Transição) dá Mk− no P7 −39,67 kN·m, o do VTN (−39,46),
e não o do elástico (−43,7). As vigas pelo pórtico tomam então só o enrijecido e o VTN (critério
`vigas_portico_elastico_com_transicao`, 0 como o TQS; 1 volta à envoltória com o elástico da S.13b2, D-996). A
combinação que o enrijecido não monta (2ª ordem, D-996) continua pelo elástico.

Oráculo por propriedade: o caso do pilar que nasce na VA (`test_pilar_nascendo_carga._caso`)."""
from estructo.modelo import Criterio
from estructo.vigas import processamento as pv
from test_pilar_nascendo_carga import _caso

EIXO = ((0.0, 0.0), (6.0, 0.0))
SUFIXOS = ("(transição enrijecida)", "(VTN)")


def _port(proj, ed):
    from estructo.aplicacoes import pilares_do_modelo as pm
    return pm.portico_resolvido(proj, ed, "teste")


def test_sem_o_elastico_nas_combinacoes_do_enrijecido():
    proj, ed, piso, _cob, _p3, va, _vb = _caso()
    e = pv.esforco_do_portico(ed, piso.id, va.id, _port(proj, ed), eixo=EIXO)
    enr = {d.nome.removesuffix(" (transição enrijecida)") for d in e.diagramas if d.nome.endswith(SUFIXOS[0])}
    elasticos = [d.nome for d in e.diagramas if not d.nome.endswith(SUFIXOS)]
    assert enr and not set(elasticos) & enr
    com = pv.esforco_do_portico(ed, piso.id, va.id, _port(proj, ed), eixo=EIXO, elastico=True)
    assert enr <= {d.nome for d in com.diagramas if not d.nome.endswith(SUFIXOS)}


def test_criterio_do_edificio():
    proj, ed, *_ = _caso()
    assert pv._elastico_com_transicao(proj, ed) is False
    proj.criterios.append(Criterio("vigas_portico_elastico_com_transicao", 1.0, "edifício", ed.id))
    assert pv._elastico_com_transicao(proj, ed) is True
