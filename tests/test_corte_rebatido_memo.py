"""Item 2 do 3º ranking de desempenho (13/12/2026): as seções dos cortes rebatidos ficam guardadas pelo valor do que a
conta lê. Oráculo independente: a mesma conta refeita do zero (memórias vazias), depois de cada mudança do modelo; o
resultado guardado tem de ser igual, campo a campo, ao refeito."""
from dataclasses import replace

from estructo import corte_rebatido as cr
from estructo.modelo import NivelAuxiliar
from estructo.modelo import elementos as el
from tools.exemplo_3d import edificio_exemplo

CORTES = (((2.0, -1.0), (2.0, 3.0), "local"), ((-1.0, 1.0), (9.0, 1.0), "local"), ((2.0, -1.0), (2.0, 3.0), "completo"))


def _refeito(ed, pav_id, a, b, tipo):
    guardados = cr._MEMO_PRISMAS, cr._MEMO_SECOES
    cr._MEMO_PRISMAS = cr._MEMO_SECOES = None
    try:
        return cr.secoes_do_pavimento(ed, pav_id, a, b, tipo)
    finally:
        cr._MEMO_PRISMAS, cr._MEMO_SECOES = guardados


def _confere(ed, pav):
    prismas = cr.prismas_do_pavimento(ed, pav.id)       # IU.F156: uma vez para todos os cortes, como a planta faz
    for a, b, tipo in CORTES:
        refeito = _refeito(ed, pav.id, a, b, tipo)
        assert cr.secoes_do_pavimento(ed, pav.id, a, b, tipo) == refeito
        assert cr.secoes_do_pavimento(ed, pav.id, a, b, tipo, prismas=prismas) == refeito


def test_cortes_guardados_iguais_aos_refeitos_depois_de_cada_mudanca():
    ed = edificio_exemplo()
    tipo = next(p for p in ed.pavimentos if p.nome == "Tipo")
    _confere(ed, tipo)
    v1 = next(v for v in tipo.vigas if v.nome == "V1")
    laje = tipo.lajes[0]
    # mudanças como os comandos fazem (campo novo, lista nova): viga movida, mais alta, laje mais grossa e rebaixada
    v1.pontos = [(x, y + 0.05) for x, y in v1.pontos]
    _confere(ed, tipo)
    v1.h = v1.h + 0.10
    _confere(ed, tipo)
    laje.espessura = laje.espessura + 0.03
    _confere(ed, tipo)
    laje.rebaixo = 0.05
    _confere(ed, tipo)
    # abertura na laje (vira furo do prisma)
    xs, ys = [p[0] for p in laje.contorno], [p[1] for p in laje.contorno]
    cx, cy = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
    tipo.aberturas = [*tipo.aberturas, el.Abertura(laje_id=laje.id, contorno=[
        (cx - 0.3, cy - 0.3), (cx + 0.3, cy - 0.3), (cx + 0.3, cy + 0.3), (cx - 0.3, cy + 0.3)])]
    _confere(ed, tipo)
    # nível auxiliar: a viga passa para ele, depois o desnível do nível muda
    tipo.niveis_auxiliares = [NivelAuxiliar(numero=1, desnivel=0.40)]
    v1.nivel_auxiliar = 1
    _confere(ed, tipo)
    tipo.niveis_auxiliares = [replace(tipo.niveis_auxiliares[0], desnivel=0.60)]
    _confere(ed, tipo)
    # cota e pé-direito das plantas (ocorrências e cotas)
    tipo.cota = tipo.cota + 0.20
    _confere(ed, tipo)
    tipo.repeticoes = 3
    _confere(ed, tipo)
    # viga apagada e devolvida (desfazer)
    vigas = list(tipo.vigas)
    tipo.vigas = [v for v in vigas if v is not v1]
    _confere(ed, tipo)
    tipo.vigas = vigas
    _confere(ed, tipo)


def test_pilar_movido_nao_refaz_o_corte():
    ed = edificio_exemplo()
    tipo = next(p for p in ed.pavimentos if p.nome == "Tipo")
    a, b, t = CORTES[0]
    antes = cr.secoes_do_pavimento(ed, tipo.id, a, b, t)
    pilar = ed.pilares[0]
    pilar.x = pilar.x + 0.05
    depois = cr.secoes_do_pavimento(ed, tipo.id, a, b, t)
    assert depois == antes == _refeito(ed, tipo.id, a, b, t)
    # o mesmo objeto de cada seção: veio da memória, sem refazer a conta
    assert all(x is y for x, y in zip(depois, antes))
    # a lista devolvida é nova: quem a recebe pode mexer nela sem estragar a memória
    depois.clear()
    assert cr.secoes_do_pavimento(ed, tipo.id, a, b, t) == antes
