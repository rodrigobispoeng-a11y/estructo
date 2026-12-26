"""PRE.13j (D-3702): consolos opostos com o tirante e a costura passantes, como no detalhe da referência.

Oráculo: a prancha de consolos de uma obra processada na referência, com consolos de 20 × 34 cm e 25 cm de comprimento nas duas faces, cobrimento de
2,5 cm e laço ø10. Pilar de 20, 30 e 40 cm: tirante reto C = 65, 75 e 85; laço de 65, 75 e 85 por 15, C = 198, 218 e 238. Nos três, duas barras
soldadas C = 15, quatro estribos ø6,3 C = 100 (13 × 29) e quatro construtivas ø6,3 C = 66 (37 + 29)."""
from dataclasses import replace

import pytest

from estructo.aplicacoes import consolo_desenho as cd
from estructo.aplicacoes import consolos_do_modelo as cm
from estructo.colisao import colocacao as co
from estructo.colisao import propostas as pr
from estructo.concreto import consolo as cc
from tests.test_consolo_global_p12e1c2 import pre_moldado_continuo
from tests.test_consolo_no_pilar_3d_pre13f import _peca

DOIS_VAOS = ((0, 0), (1, 180), (1, 0), (2, 180))


@pytest.mark.parametrize("pilar, reto, laco", ((0.20, 65, 198), (0.30, 75, 218), (0.40, 85, 238)))
def test_comprimentos_como_na_prancha_da_referencia(pilar, reto, laco):
    r = cc.calcular(cc.DadosConsolo("C1", 0.20, 0.25, 0.34, 0.0, 0.14, pilar, 0.025, 40.0, fg=100.0, fq=0.0, hq=0.0, almofada=None, oposto=True))
    pos = {i.peca: i for i in cd.itens(r)}
    assert (pos["tirante"].n, pos["tirante"].comprimento, pos["tirante"].medidas) == (r.n, reto, (reto,))
    assert (pos["solda"].n, pos["solda"].comprimento) == (2, 15)
    assert (pos["costura"].n, pos["costura"].comprimento, pos["costura"].medidas) == (r.camadas_cost, laco, (reto, 15))
    assert (pos["estribo"].n, pos["estribo"].comprimento, pos["estribo"].medidas) == (4, 100, (13, 29))
    assert (pos["construtiva"].n, pos["construtiva"].comprimento, pos["construtiva"].medidas) == (4, 66, (37, 29))


def test_o_calculo_e_o_mesmo_do_consolo_sozinho():
    base = dict(nome="C1", b=0.4, a=0.21, cobrimento=0.025, fck=40.0, fg=200.0, fq=0.0, hq=0.0, almofada=None)
    um, dois = (cc.calcular(cc.DadosConsolo(**base, oposto=o)) for o in (False, True))
    assert (um.n, um.phi, um.as_tir, um.d, um.y_costura) == (dois.n, dois.phi, dois.as_tir, dois.d, dois.y_costura)


def test_os_dois_do_meio_saem_num_desenho_so():
    p, e = pre_moldado_continuo((0.0, 8.0, 16.0), 16.0, DOIS_VAOS)
    c1, c2, c3, c4 = cm.calcular(p, e, {})
    assert c2.par is c3 and c3.par is c2 and c1.par is None is c4.par
    docs, avisos = cm.documentos(p, e, {})
    assert not avisos and {d.nome: d.multiplicador for d in docs} == {"C1=C4": 2, "C2=C3": 1}


def test_os_dois_ficam_com_a_armadura_do_mais_carregado(monkeypatch):
    """Vãos de 8 e 4 m: os 280 kN do primeiro lado mandam nos dois consolos do pilar do meio."""
    cargas = iter((280.0, 280.0, 60.0, 60.0))
    monkeypatch.setattr(cm, "reacao_na_barra_rigida", lambda *_: next(cargas))
    p, e = pre_moldado_continuo((0.0, 8.0, 12.0), 12.0, DOIS_VAOS)
    _c1, c2, c3, c4 = cm.calcular(p, e, {})
    assert (c2.reacao, c3.reacao) == (280.0, 60.0)
    assert c2.dados.fg == c3.dados.fg == pytest.approx(200.0) and c2.resultado.as_tir == c3.resultado.as_tir > c4.resultado.as_tir


@pytest.mark.parametrize("muda", ("altura", "lado", "pino"))
def test_fora_da_linha_da_altura_ou_com_outro_pino_cada_um_segue_sozinho(muda):
    p, e = pre_moldado_continuo((0.0, 8.0, 16.0), 16.0, DOIS_VAOS)
    c = e.pavimentos[1].consolos[1]
    if muda == "altura":
        c.rebaixo += 0.02
    elif muda == "lado":
        c.afastamento = 0.02
    else:
        e.familias_consolo.append(replace(e.familias_consolo[0], id="outra", nome="CS2", pino=0.0))
        c.familia_id = "outra"
    itens = [x for x in cm.calcular(p, e, {}) if x.dados is not None]
    assert itens and not any(x.par or x.dados.oposto for x in itens)


def test_quatro_consolos_sem_aviso_de_espaco_entre_tirantes():
    """Com o tirante passante não há dobras juntas no miolo do pilar: some o aviso médio que o detalhe com uma barra para cada consolo dava."""
    c = co.do_documento(_peca(((0, 0.40, 200.0), (180, 0.40, 200.0), (90, 0.40, 200.0, 0.02), (270, 0.40, 200.0, 0.02))))
    itens = pr.SessaoColisao(list(c.barras), list(c.hospedeiros), tuple(c.contatos)).itens
    ocorrencias = [i[0] if isinstance(i, tuple) else i.ocorrencia for i in itens]
    assert not [o for o in ocorrencias if getattr(o, "severidade", "grave") != "leve"]


def test_descem_juntos_sob_os_vizinhos():
    """Quatro consolos com a reação maior num par: o outro par desce a mesma medida, para continuar passante."""
    p, e = pre_moldado_continuo((0.0, 8.0, 16.0), 16.0, DOIS_VAOS)
    _c1, c2, c3, _c4 = itens = cm.calcular(p, e, {})
    outro = [cm.ConsoloCalculado(x.pavimento_id, type(x.consolo)(f"D{k}", familia_id=x.consolo.familia_id, hospedeiro_id=x.consolo.hospedeiro_id,
                                                                 rebaixo=x.consolo.rebaixo, direcao=x.consolo.direcao + 1.5707963267948966),
                                 x.dados, x.resultado, 10.0) for k, x in enumerate((c2, c3))]
    outro[0].par, outro[1].par = outro[1], outro[0]
    cm._cruzar(e, [*itens, *outro])
    assert c2.dados.desce == c3.dados.desce == 0.0 and outro[0].dados.desce == outro[1].dados.desce > 0.0
