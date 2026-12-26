"""PRE.5b (24/12/2026, D-2832): a viga pré-moldada sobre o consolo lançado e a correção «Criar consolo».

Oráculo à mão, no vão da PRE.5a com os pilares passando pela planta: pilares 40 × 40 em x = 0 e 8 m, viga 20 × 60 no nível da
planta, folga de 2 cm e aparelho de 1 cm. O topo do consolo deve ficar em 60 + 1 = 61 cm abaixo do nível, nas faces x = 0,20 e
x = 7,80 m, com o eixo na linha da viga.
"""
import pytest

from estructo.modelo import Pavimento, validar
from estructo.modelo import apoios_pre_moldados as ap
from estructo.modelo import comandos as cmd
from estructo.modelo import consolos as cs
from estructo.modelo import elementos as el
from estructo.modelo import pecas_pre_moldadas as pc
from estructo.modelo.comandos import Historico
from tests.test_apoio_viga_pre5a import nomes, vao
from tests.test_peca_pre_moldada_pre4 import portico


def continuar(e):
    e.pavimentos.append(Pavimento("Ático", 8.0, 4.0, "Ático"))
    for q in e.pilares:
        q.morre_pavimento_id = e.pavimentos[-1].id
        el.sincronizar_lances(e, q)
    return e


def com_consolos(rebaixo=0.61, **k):
    p, e, v = vao(**k)
    continuar(e)
    f = cs.FamiliaConsolo("CS1", b=0.40, comprimento=0.40, h_ponta=0.20, h_misula=0.20)
    e.familias_consolo.append(f)
    e.pavimentos[1].consolos += [cs.Consolo("C1", familia_id=f.id, hospedeiro_id=e.pilares[0].id, rebaixo=rebaixo, direcao=0.0),
                                 cs.Consolo("C2", familia_id=f.id, hospedeiro_id=e.pilares[1].id, rebaixo=rebaixo, direcao=3.141592653589793)]
    return p, e, v


def corrigir(p, e, nome, todos=True):
    c = ap.Conferencia(e)
    x = next(x for a in c.pendencias for x in c.correcoes(a) if x.nome == nome)
    h = Historico(p)
    h.executar(c.corrigir(x, em_todos=todos))
    return h


def test_viga_na_cota_do_consolo():
    _p, e, _v = com_consolos()
    a, b = ap.assentos(e)
    assert (a.topo, a.consolo, a.saliencia, b.consolo) == (0.61, "C1", 0.40, "C2")
    assert a.certo and b.certo and not ap.avisos(e)


def test_consolo_do_outro_lado_nao_serve():
    _p, e, _v = com_consolos()
    e.pavimentos[1].consolos[0].direcao = 3.141592653589793
    assert [a.apoio for a in ap.pendencias(e)] == ["P1"]


def test_consolo_fora_da_cota_e_o_que_acerta():
    """Topo em 55 cm: 6 cm acima do certo. O consolo desce para 61 cm, a viga sobe 6 cm ou ganha dente de 55 − 1 = 54 cm."""
    p, e, _v = com_consolos(0.55)
    a, _b = ap.pendencias(e)
    assert a.desvio == pytest.approx(-0.06)
    texto = ap.mensagens([a])[0][1]
    assert "no consolo C1 do P1" in texto and "6,0 cm abaixo" in texto and "preveja" not in texto
    n = nomes(e)
    assert set(n) == {ap.NIVEL, ap.MOVER, ap.DENTE}
    assert n[ap.NIVEL] == {"rebaixo": pytest.approx(0.61)} and n[ap.MOVER] == {"dfs": pytest.approx(-0.06)}
    assert n[ap.DENTE]["dente_inicio_c"] == pytest.approx(0.40) and n[ap.DENTE]["dente_inicio_h"] == pytest.approx(0.54)
    corrigir(p, e, ap.NIVEL)
    assert [c.rebaixo for c in e.pavimentos[1].consolos] == [pytest.approx(0.61)] * 2 and not ap.pendencias(e)


def test_dente_mais_curto_que_o_consolo_encosta():
    """Dente de 30 cm + folga de 2 cm = 32 cm, contra 40 cm de consolo."""
    _p, e, v = com_consolos(0.40)
    v.dente_inicio_c = v.dente_fim_c = 0.30
    v.dente_inicio_h = v.dente_fim_h = 0.39
    a, _b = ap.pendencias(e)
    assert a.na_cota and a.encosta and "encosta no consolo C1" in ap.mensagens([a])[0][1]
    assert nomes(e)[ap.DENTE]["dente_inicio_c"] == pytest.approx(0.40)


def test_criar_consolo_nos_dois_pilares_numa_acao():
    p, e, _v = vao()
    continuar(e)
    assert set(nomes(e)) == {ap.CONSOLO}
    h = corrigir(p, e, ap.CONSOLO)
    a, b = e.pavimentos[1].consolos
    familia, = e.familias_consolo
    assert (familia.b, familia.comprimento, familia.h_ponta, familia.h_misula) == (0.40, 0.40, 0.20, 0.20)
    assert a.familia_id == b.familia_id == familia.id and a.nome != b.nome
    assert a.rebaixo == b.rebaixo == pytest.approx(0.61)
    assert cs.lugar(e, e.pavimentos[1], a).face == pytest.approx((0.20, 0.0))
    assert cs.lugar(e, e.pavimentos[1], b).face == pytest.approx((7.80, 0.0))
    assert not ap.pendencias(e) and not [x for x in validar(p) if "onsolo" in x.mensagem]
    h.desfazer()
    assert not e.pavimentos[1].consolos and not e.familias_consolo


def test_criar_num_apoio_so():
    p, e, _v = vao()
    continuar(e)
    corrigir(p, e, ap.CONSOLO, todos=False)
    assert len(e.pavimentos[1].consolos) == 1 and len(ap.pendencias(e)) == 1


def test_criar_usa_a_familia_do_edificio_que_cabe():
    """A de 60 cm não cabe na face de 40; a de 30 cabe."""
    p, e, _v = vao()
    continuar(e)
    e.familias_consolo += [cs.FamiliaConsolo("Larga", b=0.60), cs.FamiliaConsolo("Boa", b=0.30)]
    corrigir(p, e, ap.CONSOLO)
    assert {c.familia_id for c in e.pavimentos[1].consolos} == {e.familias_consolo[1].id} and len(e.familias_consolo) == 2


def test_apoio_intermediario_ganha_consolo_dos_dois_lados():
    p, e = portico()
    continuar(e)
    c = ap.Conferencia(e)
    meio = next(a for a in c.pendencias if not a.ponta)
    criar, = c.correcoes(meio)
    assert len(criar.criados) == 2
    Historico(p).executar(c.corrigir(criar))
    assert [round(cs.lugar(e, e.pavimentos[1], x).direcao[0]) for x in e.pavimentos[1].consolos] in ([-1, 1], [1, -1])
    assert all(a.ponta for a in ap.pendencias(e))


def test_duas_vigas_ortogonais_no_mesmo_pilar_nomes_unicos():
    p, e, v = vao()
    continuar(e)
    outra = el.Viga("V2", b=v.b, h=v.h, pontos=[(0.0, 0.0), (0.0, 6.0)])
    e.pavimentos[1].vigas.append(outra)
    corrigir(p, e, ap.CONSOLO)
    nomes_ = [c.nome for c in e.pavimentos[1].consolos]
    assert len(nomes_) == len(set(nomes_)) == 3
    assert not [x for x in validar(p) if "onsolo" in x.mensagem]


def test_viga_na_lateral_de_outra():
    """V2 20 × 40 chega na lateral da V1 20 × 60: topo do consolo em 41 cm e 19 cm de altura livre abaixo dele."""
    p, e, v = vao(0.61)
    outra = el.Viga("V2", b=0.20, h=0.40, pontos=[(4.0, 0.0), (4.0, 5.0)])
    e.pavimentos[1].vigas.append(outra)
    c = ap.Conferencia(e)
    a = next(a for a in c.pendencias if a.viga == "V2" and a.apoio == "V1")
    corrigir_, = c.correcoes(a)
    Historico(p).executar(c.corrigir(corrigir_))
    novo, = e.pavimentos[1].consolos
    assert novo.hospedeiro_id == v.id and novo.rebaixo == pytest.approx(0.41) and novo.posicao == pytest.approx(4.0)
    assert e.familias_consolo[0].altura == pytest.approx(0.19)
    assert cs.lugar(e, e.pavimentos[1], novo).direcao == pytest.approx((0.0, 1.0))
    assert not [x for x in ap.pendencias(e) if x.apoio == "V1"]


def test_viga_da_mesma_altura_nao_oferece_consolo():
    p, e, v = vao(0.61)
    outra = el.Viga("V2", b=0.20, h=0.60, pontos=[(4.0, 0.0), (4.0, 5.0)])
    e.pavimentos[1].vigas.append(outra)
    c = ap.Conferencia(e)
    assert c.correcoes(next(a for a in c.pendencias if a.apoio == "V1")) == []


def test_a_pendencia_volta_ao_apagar_o_consolo():
    p, e, _v = com_consolos()
    Historico(p).executar(cmd.apagar(e, [e.pavimentos[1].consolos[0].id]))
    assert [a.apoio for a in ap.pendencias(e)] == ["P1"]


def test_peso_do_pilar_com_o_consolo():
    """Consolo 40 × 40 × 20/40: 0,40 · 0,40 · (0,20 + 0,20 / 2) = 0,048 m³ → 1,2 kN a mais no pilar."""
    p, e, _v = com_consolos()
    com = next(x for x in pc.pecas(e) if x.nome == "P1")
    e.pavimentos[1].consolos.clear()
    sem = next(x for x in pc.pecas(e) if x.nome == "P1")
    assert com.volume - sem.volume == pytest.approx(0.048) and com.peso - sem.peso == pytest.approx(1.2)
    assert com.forma != sem.forma and not sem.consolos
    # do pé do pilar (60 cm embutidos) ao piso, 4,00 m, menos o rebaixo de 61 cm
    assert com.consolos[0][0] == pytest.approx(0.60 + 4.00 - 0.61)


def test_aviso_do_consolo_so_na_viga():
    """PRE.13: o do pilar está no desenho e no cálculo; o aviso fica para o consolo na lateral da viga, que a fôrma dela não mostra."""
    from dataclasses import replace
    _p, e, _v = com_consolos()
    assert "PRE-15" not in dict(pc.avisos(e))
    lista = pc.pecas(e)
    do_pilar = next(x.consolos for x in lista if x.consolos)
    na_viga = [replace(x, consolos=do_pilar) if x.elemento == pc.VIGA else x for x in lista]
    assert "V1" in dict(pc.avisos(e, lista=na_viga))["PRE-15"]


def test_consolo_novo_cabe_na_viga_de_apoio_em_todas_as_repeticoes():
    """V1 com fundo a 60 cm e, na 2ª repetição, a 70: vale o de 60, e o consolo tem 60 − 41 = 19 cm nas duas leituras."""
    from estructo.modelo import pavimento_tipo as pt
    p, e, v = vao(0.61, repeticoes=2)
    pav = e.pavimentos[1]
    pav.vigas.append(el.Viga("V2", b=0.20, h=0.40, pontos=[(4.0, 0.0), (4.0, 5.0)]))
    v.excecoes = {pt.chave(pav.id, e.instancias_de(pav.id)[1].indice): {"dfs": 0.10}}
    c = ap.Conferencia(e)
    dela = [a for a in c.pendencias if a.viga == "V2" and a.apoio == "V1"]
    alturas = {round(f.altura, 4) for a in dela for x in c.correcoes(a) if x.nome == ap.CONSOLO for _c, f in x.criados}
    assert len(dela) == 2 and alturas == {0.19}
