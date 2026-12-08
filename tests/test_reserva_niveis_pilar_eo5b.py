"""EO.5b (07/12/2026, D-1353): o pilar que entra pela reserva do DXF do TQS (T.5/T.8) não leva o nome antigo do nível.

Caso real (OBRA-3 do Ronaldo, material privado): o DXF R00 da prancha de pilares escreve na camada INDICACAO
«TOPO_FUN», « 1o Andar», «Cobertura» (o título que os pavimentos tinham quando o TQS-Pilar rodou); a entrega R01 e o
detalhe nativo do Estructo escrevem «SUPERIOR», «COBERTURA». Aqui o mesmo arranjo montado à mão (sem dado da obra):

Oráculo, à mão: P1 nasce na Fundação e morre na Cobertura; o Hall não tem viga nem laje no pilar (lance contínuo
Superior → Cobertura, EO.5a, D-1360). O TQS desenha 3 linhas de nível: Fundação, Superior, Cobertura. De baixo para
cima, os três textos vão a «Fundação», «Superior», «Cobertura». Com viga no Hall o TQS desenha 4 linhas e os 4 textos
vão aos 4 pavimentos. O título (camada TITULOS) e os textos de outras camadas não mudam.
"""
from __future__ import annotations

from estructo.desenho import documento as dd
from estructo.modelo import Edificio, Pavimento
from estructo.modelo import elementos as el
from estructo.tqs import reserva_dxf as rd


def _edificio(viga_no_hall=False):
    fund = Pavimento("00-Fundação", 0.0, 0.0)
    sup = Pavimento("02-SUPERIOR", 3.00, 3.00)
    hall = Pavimento("03-HALL", 5.25, 2.25)
    cob = Pavimento("03-COBERTURA", 6.25, 1.00)
    e = Edificio(pavimentos=[fund, sup, hall, cob])
    for pv in (sup, cob):
        pv.vigas.append(el.Viga("V1", b=0.19, h=0.50, pontos=[(0.0, 0.0), (4.0, 0.0)]))
    if viga_no_hall:
        hall.vigas.append(el.Viga("V202", b=0.14, h=0.35, pontos=[(0.0, 0.0), (0.0, 2.0)]))
    p = el.Pilar("P1", x=0.0, y=0.0, nasce_pavimento_id=fund.id, morre_pavimento_id=cob.id)
    el.sincronizar_lances(e, p)
    for lc in p.lances:
        lc.b, lc.h = 0.19, 0.30
    e.pilares.append(p)
    return e, p


def _texto(nivel, texto, y, x=1.0):
    return dd.ObjetoDesenho(nivel, anotacao=el.DesenhoPlanta(tipo="Texto", texto=texto, pontos=[(x, y)],
                                                              altura_texto=3.0))


def _reserva(textos):
    objs = [_texto(216, t, y) for t, y in textos]
    objs += [_texto(222, "P1 Lances 1 - 4", 9.0), _texto(1, "4 N1 ø 16", 2.0)]
    return dd.DocumentoDesenho(tipo="armaduras", nome="P1", escala=50, objetos=objs)


def _textos(doc, nivel):
    return [o.anotacao.texto for o in sorted((o for o in doc.objetos if o.nivel == nivel),
                                             key=lambda o: o.anotacao.pontos[0][1])]


def test_nomes_do_tqs_trocados_pelos_niveis_do_modelo():
    e, p = _edificio()
    # dois textos na linha de baixo (o TQS repete o nível junto do arranque) contam como uma linha
    doc = _reserva([("TOPO_FUN", 0.0), ("TOPO_FUN", 0.02), (" 1o Andar", 3.4), ("Cobertura", 6.9)])
    assert rd.renomear_niveis_do_pilar(doc, e, p) == []
    assert _textos(doc, 216) == ["Fundação", "Fundação", "SUPERIOR", "COBERTURA"]
    assert _textos(doc, 222) == ["P1 Lances 1 - 4"] and _textos(doc, 1) == ["4 N1 ø 16"]


def test_viga_no_hall_quatro_niveis():
    e, p = _edificio(viga_no_hall=True)
    doc = _reserva([("TOPO_FUN", 0.0), (" 1o Andar", 3.4), ("03-HALL", 5.0), ("Cobertura", 6.9)])
    assert rd.renomear_niveis_do_pilar(doc, e, p) == []
    assert _textos(doc, 216) == ["Fundação", "SUPERIOR", "HALL", "COBERTURA"]


def test_contagem_diferente_casa_pontas_e_meio_pelo_nome():
    e, p = _edificio()
    # 5 linhas para 4 pavimentos: base e topo pelas pontas, «03-HALL» pelo nome, o desconhecido fica com aviso
    doc = _reserva([("TOPO_FUN", 0.0), (" 1o Andar", 3.4), ("03-HALL", 5.0), ("Mezanino", 5.6), ("Cobertura", 6.9)])
    assert rd.renomear_niveis_do_pilar(doc, e, p) == ["1o Andar", "Mezanino"]
    assert _textos(doc, 216) == ["Fundação", " 1o Andar", "HALL", "Mezanino", "COBERTURA"]


def test_grupo_de_iguais_sai_com_o_nome_do_elemento_e_sem_marca_de_quantidade():
    # OBRA-3 P102=P110: o TQS desenha uma vez com «2X»; o Estructo desenha cada pilar (a tabela leva a quantidade de um,
    # D-1016), então o título é o do pilar e o «2X» sai. O «2X» também não conta como linha de nível.
    e, p = _edificio()
    doc = _reserva([("TOPO_FUN", 0.0), (" 1o Andar", 3.4), ("Cobertura", 6.9)])
    doc.objetos[-2].anotacao.texto = "P102=P1 Lances 1 - 4"
    doc.objetos.append(_texto(216, "2X", 8.8))
    rd.so_o_elemento(doc, "P1")
    assert _textos(doc, 222) == ["P1 Lances 1 - 4"]
    assert "2X" not in _textos(doc, 216)
    doc.objetos.append(_texto(216, "2X", 8.8))      # mesmo sem o passo acima, «2X» não vira nível
    assert rd.renomear_niveis_do_pilar(doc, e, p) == []
    assert _textos(doc, 216) == ["Fundação", "SUPERIOR", "COBERTURA", "2X"]


def test_reserva_com_tabela_conta_como_desenho_com_aco_na_montagem():
    # OBRA-3 folha 008: a reserva não tem ferro inteligente; sem contar a tabela declarada, a montagem não guardava a
    # coluna da relação do aço e a relação, que virou dupla, cobria o P25
    from estructo.desenho import montagem as mt
    doc = _reserva([("TOPO_FUN", 0.0)])
    assert not mt._tem_aco(doc)
    doc.aplicacao = {"tipo": rd.aplicacao_da_reserva("pilar"), "elemento": "pilar", "iguais": 1,
                     "tabela": [["50A", 1, 16.0, 4, 325, 1300]]}
    assert mt._tem_aco(doc)


def test_observacoes_fora_das_pranchas_de_pilares_e_vigas_como_na_entrega():
    # entrega real da OBRA-3: OBSERVAÇÕES nas pranchas de fundações (003) e lajes (027), não nas de pilares (006–008)
    # nem nas de vigas (010–030); sem o quadro, a relação do aço desce até o topo do carimbo (revisões)
    from estructo.desenho import folha as fl
    from estructo.desenho import relacao_prancha as rp
    from estructo.modelo.emissao import Folha
    from estructo.modelo.pranchas import CriteriosPranchas
    c = CriteriosPranchas(modelo_carimbo="Escritório")
    assert not fl.com_observacoes("Armação de pilares", c) and not fl.com_observacoes("Armação de vigas", c)
    assert fl.com_observacoes("Armação de lajes", c) and fl.com_observacoes("Armação de fundações", c)
    assert not fl.com_observacoes("Formas", c)
    pil, laj = Folha("P", "Armação de pilares", "A1", ""), Folha("L", "Armação de lajes", "A1", "")
    p_pil, p_laj = fl.papel_da_folha(pil, c), fl.papel_da_folha(laj, c)
    assert p_pil.reservas["notas"][3] == p_pil.carimbo[3]
    assert p_laj.reservas["notas"][3] > p_laj.carimbo[3] + 50.0
    assert rp._piso(pil, p_pil, c) < rp._piso(laj, p_laj, c)
    c2 = CriteriosPranchas(modelo_carimbo="Escritório", observacoes_pilares=True)
    assert fl.com_observacoes("Armação de pilares", c2)
