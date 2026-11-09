"""J.1c: corte rebatido na planta. Oráculos à mão em cada teste."""
import pytest

from estructo import corte_rebatido as cr
from estructo.geometria.solidos import Prisma
from tools.exemplo_3d import edificio_exemplo


def test_trechos_do_alinhamento_dentro_do_poligono():
    # quadrado [0,4]×[0,3], linha (−1;1)→(5;1): dentro de x = 0 a 4 → u de 1 a 5
    quadrado = ((0.0, 0.0), (4.0, 0.0), (4.0, 3.0), (0.0, 3.0))
    assert cr.intervalos_dentro((-1.0, 1.0), (5.0, 1.0), quadrado) == [pytest.approx((1.0, 5.0))]
    # com furo [1,2]×[0,5;1,5]: x de 0 a 1 e de 2 a 4 → u (1; 2) e (3; 5)
    furo = ((1.0, 0.5), (2.0, 0.5), (2.0, 1.5), (1.0, 1.5))
    r = cr.intervalos_dentro((-1.0, 1.0), (5.0, 1.0), quadrado, (furo,))
    assert [tuple(x) for x in r] == [pytest.approx((1.0, 2.0)), pytest.approx((3.0, 5.0))]
    # linha de fora: nada; linha sobre um lado (y = 0) não corta área
    assert cr.intervalos_dentro((-1.0, 5.0), (5.0, 5.0), quadrado) == []
    assert cr.intervalos_dentro((-1.0, 0.0), (5.0, 0.0), quadrado) == []
    # polígono em L (não convexo): (0,0)-(4,0)-(4,1)-(1,1)-(1,3)-(0,3); linha x = 0,5 de y −1 a 4: y de 0 a 3 →
    # u (1; 4); linha y = 2 de x −1 a 5: só x de 0 a 1 → u (1; 2)
    em_l = ((0.0, 0.0), (4.0, 0.0), (4.0, 1.0), (1.0, 1.0), (1.0, 3.0), (0.0, 3.0))
    assert cr.intervalos_dentro((0.5, -1.0), (0.5, 4.0), em_l) == [pytest.approx((1.0, 4.0))]
    assert cr.intervalos_dentro((-1.0, 2.0), (5.0, 2.0), em_l) == [pytest.approx((1.0, 2.0))]


def test_rebater_em_verdadeira_grandeza():
    # a = (0;0), b = (10;0): d = (1;0), n = (0;1). u = 2, 0,5 m acima do nível → (2; 0,5); 0,6 abaixo → (2; −0,6)
    assert cr.rebater((0.0, 0.0), (10.0, 0.0), 2.0, 3.5, 3.0) == pytest.approx((2.0, 0.5))
    assert cr.rebater((0.0, 0.0), (10.0, 0.0), 2.0, 2.4, 3.0) == pytest.approx((2.0, -0.6))
    # vertical para cima: d = (0;1), n = (−1;0); u = 1, 0,5 abaixo → (0;0) + (0;1) + (0,5;0) = (0,5; 1)
    assert cr.rebater((0.0, 0.0), (0.0, 5.0), 1.0, 2.5, 3.0) == pytest.approx((0.5, 1.0))


def test_secao_da_viga_rebatida():
    # viga 15/50 no eixo y = 0, de x 0 a 10, topo 3,00 (fundo 2,50); corte x = 5 de y −1 a 1 (d = (0;1), n = (−1;0)):
    # u de 0,925 a 1,075; cantos: (u0, z0) = (5; −1) + 0,925·(0;1) + (−0,5)·(−1;0) = (5,5; −0,075) e assim por diante
    viga = Prisma("v:1", "v", "Viga", "p", 1, ((0.0, -0.075), (10.0, -0.075), (10.0, 0.075), (0.0, 0.075)), (), 2.5, 3.0)
    pilar = Prisma("p:1", "p", "Pilar", "p", 1, ((4.9, -0.1), (5.1, -0.1), (5.1, 0.1), (4.9, 0.1)), (), 0.0, 3.0)
    (s,) = cr.secoes_rebatidas([viga, pilar], (5.0, -1.0), (5.0, 1.0), 3.0)      # pilar não entra
    assert (s.u0, s.u1, s.z0, s.z1) == pytest.approx((0.925, 1.075, 2.5, 3.0))
    assert [c for p in s.contorno for c in p] == pytest.approx([5.5, -0.075, 5.5, 0.075, 5.0, 0.075, 5.0, -0.075])


def test_corte_no_pavimento_do_exemplo():
    # Tipo na cota 3,00: V1 15/50 no eixo y = 0 (topo 3,00); laje de 12 cm entre as vigas. Corte x = 2 de y = −1 a
    # y = 3: a V1 dá u de 0,925 a 1,075 (y −0,075 a 0,075) e z de 2,50 a 3,00; a laje, z de 2,88 a 3,00
    ed = edificio_exemplo()
    tipo = next(p for p in ed.pavimentos if p.nome == "Tipo")
    secoes = cr.secoes_do_pavimento(ed, tipo.id, (2.0, -1.0), (2.0, 3.0))
    v1 = next(v for v in tipo.vigas if v.nome == "V1")
    s_v1 = [s for s in secoes if s.elemento_id == v1.id]
    assert len(s_v1) == 1 and (s_v1[0].u0, s_v1[0].u1) == pytest.approx((0.925, 1.075))
    assert (s_v1[0].z0, s_v1[0].z1) == pytest.approx((2.5, 3.0))
    lajes = [s for s in secoes if s.tipo == "Laje"]
    assert lajes and all((s.z1 - s.z0) == pytest.approx(0.12) and s.z1 == pytest.approx(3.0) for s in lajes)
    assert cr.secoes_do_pavimento(ed, tipo.id, (2.0, -1.0), (2.0, -1.0)) == []


def test_corte_grava_valida_e_fica_fora_das_assinaturas():
    import json
    from estructo.modelo import CortePlanta, Obra, Projeto, validar
    from estructo.modelo import arquivo_provisorio as ap
    from estructo.modelo.revisoes import calcular_hash
    from estructo.processamento import assinaturas
    ed = edificio_exemplo()
    tipo = next(p for p in ed.pavimentos if p.nome == "Tipo")
    projeto = Projeto(obra=Obra("X", autores=["A"]), edificios=[ed])
    hash0, ass0 = calcular_hash(projeto, ed), assinaturas(ed)
    tipo.cortes.append(CortePlanta("A", (2.0, -1.0), (2.0, 3.0)))
    assert calcular_hash(projeto, ed) == hash0 and assinaturas(ed) == ass0     # desenho, não modelo (D-16)
    lido = ap.de_dicionario(json.loads(json.dumps(ap.para_dicionario(projeto))))
    corte = next(p for p in lido.edificios[0].pavimentos if p.nome == "Tipo").cortes[0]
    assert (corte.titulo, corte.a, corte.b) == ("A", (2.0, -1.0), (2.0, 3.0))
    assert not [p for p in validar(lido) if ".cortes" in p.caminho]
    tipo_lido = next(p for p in lido.edificios[0].pavimentos if p.nome == "Tipo")
    tipo_lido.cortes.append(CortePlanta("A", (0.0, 0.0), (0.0, 0.0)))          # título repetido e pontas iguais
    erros = [p.mensagem for p in validar(lido) if ".cortes" in p.caminho]
    assert any("repetido" in m for m in erros) and any("mesmo ponto" in m for m in erros)
