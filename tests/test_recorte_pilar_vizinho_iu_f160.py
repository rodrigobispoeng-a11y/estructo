"""IU.F160 (22/12/2026, recorte do 3D por comando): a edição não recorta de novo o pilar vizinho que não mudou. O pilar
não é recortado por ninguém (`encontros.ganha`: prioridade 0; pilar com pilar não se recortam) e as emendas dele só
olham os próprios lances, então o recorte dele só muda com ele mesmo; antes a viga apagada perto de um pilar fazia
recortar o pilar inteiro, todos os lances do edifício.

Oráculos: (1) a cena carregada do zero no estado do edifício depois de cada edição (abrir de novo, como no IU.F36) e,
depois do desfazer, a cena do começo; (2) o pilar vizinho fica fora dos elementos recortados na edição de uma viga, e
entra quando é ele que se move."""
from estructo.cena3d import Cena3D
from estructo.modelo import comandos as cm
from estructo.modelo.elementos import Viga
from tests.test_cena3d_edicao_igual_abrir_iuf36 import _edificio


def _com_viga():
    e = _edificio()
    terreo, tipo = e.pavimentos[0], e.pavimentos[1]
    for pav in (terreo, tipo):          # V1 de P4 a P1 a P3, encostando nos três (todos os lances deles nascem no térreo)
        pav.vigas.append(Viga(f"V1{pav.nome}", b=0.20, h=0.50, pontos=[(0.8, 1.0), (1.5, 2.0), (3.0, 3.0)]))
    return e


def _recortados(cena, dif):
    cena.recorte_em_segundo_plano = True
    cena.aplicar(dif)
    somente = set(cena._recorte[1])
    cena.concluir_recorte(esperar=True)
    cena.recorte_em_segundo_plano = False
    return somente


def test_viga_apagada_nao_recorta_o_pilar_e_da_a_cena_de_abrir():
    e = _com_viga()
    cena = Cena3D()
    cena.carregar(e)
    inicio = dict(cena.exibidos)
    pilares = {p.id for p in e.pilares}
    viga = e.pavimentos[1].vigas[0]
    perto = {p.id for p in e.pilares if p.nome in ("P1", "P3", "P4")}

    dif = cm.apagar(e, [viga.id], propagar=True)
    cm.aplicar(e, dif)
    somente = _recortados(cena, dif)
    assert viga.id in somente and not (somente & pilares)       # a laje e a viga sim; os pilares que ela tocava, não
    de_novo = Cena3D()
    de_novo.carregar(e)
    assert cena.exibidos == de_novo.exibidos
    inv = dif.inversa()
    cm.aplicar(e, inv)
    _recortados(cena, inv)
    assert cena.exibidos == inicio

    # mover a viga também não recorta os pilares; mover o pilar recorta ele (e a viga e a laje)
    for ident, dx in ((viga.id, 0.03), (next(iter(perto)), 0.04)):
        dif = cm.mover(e, [ident], dx, 0.0)
        cm.aplicar(e, dif)
        somente = _recortados(cena, dif)
        assert (somente & pilares) == ({ident} & pilares)
        de_novo = Cena3D()
        de_novo.carregar(e)
        assert cena.exibidos == de_novo.exibidos
        inv = dif.inversa()
        cm.aplicar(e, inv)
        _recortados(cena, inv)
        assert cena.exibidos == inicio
