"""J.1c: corte rebatido na planta. Oráculos à mão em cada teste."""
import math

import pytest

from estructo.modelo import elementos as el  # noqa: E402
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


def test_laje_so_junto_da_viga_com_interrupcao():
    # viga 15/50 no eixo y = 5 (y 4,925 a 5,075), laje de 12 cm de y 0 a 10, corte x = 2 de y 0 a 10 (u = y):
    # viga u 4,925–5,075; laje recortada a 0,50 das faces → u 4,425–5,575, pontas de fora interrompidas.
    # A viga secciona a laje pela face (pedido de 09/11/2026 20h53): a laje sai da largura da viga e fica em dois
    # pedaços, 4,425–4,925 e 5,075–5,575, sem interrupção nas pontas junto das faces.
    viga = Prisma("v:1", "v", "Viga", "p", 1, ((0.0, 4.925), (10.0, 4.925), (10.0, 5.075), (0.0, 5.075)), (), 2.5, 3.0)
    laje = Prisma("l:1", "l", "Laje", "p", 1, ((0.0, 0.0), (10.0, 0.0), (10.0, 10.0), (0.0, 10.0)), (), 2.88, 3.0)
    secoes = cr.secoes_rebatidas([viga, laje], (2.0, 0.0), (2.0, 10.0), 3.0)
    l1, l2 = sorted((s for s in secoes if s.tipo == "Laje"), key=lambda s: s.u0)
    assert (l1.u0, l1.u1, l2.u0, l2.u1) == pytest.approx((4.425, 4.925, 5.075, 5.575))
    assert l1.interrompida_inicio and not l1.interrompida_fim
    assert not l2.interrompida_inicio and l2.interrompida_fim
    (sv,) = [s for s in secoes if s.tipo == "Viga"]
    assert (sv.u0, sv.u1) == pytest.approx((4.925, 5.075)) and not (sv.interrompida_inicio or sv.interrompida_fim)
    # com 0,40: 4,525–4,925 e 5,075–5,475
    lajes = sorted((s for s in cr.secoes_rebatidas([viga, laje], (2.0, 0.0), (2.0, 10.0), 3.0, 0.40)
                    if s.tipo == "Laje"), key=lambda s: s.u0)
    assert [(s.u0, s.u1) for s in lajes] == [pytest.approx((4.525, 4.925)), pytest.approx((5.075, 5.475))]
    # laje que termina antes do trecho (borda em y = 5,3): 4,425–4,925 e 5,075–5,3, fim na borda sem interrupção
    curta = Prisma("l:2", "l", "Laje", "p", 1, ((0.0, 0.0), (10.0, 0.0), (10.0, 5.3), (0.0, 5.3)), (), 2.88, 3.0)
    lajes = sorted((s for s in cr.secoes_rebatidas([viga, curta], (2.0, 0.0), (2.0, 10.0), 3.0) if s.tipo == "Laje"),
                   key=lambda s: s.u0)
    assert (lajes[1].u0, lajes[1].u1) == pytest.approx((5.075, 5.3)) and not lajes[1].interrompida_fim
    # duas vigas a 0,8 m (v2 de 5,725 a 5,875): trecho único de 4,425 a 6,375 menos as duas vigas →
    # 4,425–4,925, 5,075–5,725 e 5,875–6,375
    v2 = Prisma("v:2", "v2", "Viga", "p", 1, ((0.0, 5.725), (10.0, 5.725), (10.0, 5.875), (0.0, 5.875)), (), 2.5, 3.0)
    lajes = sorted((s for s in cr.secoes_rebatidas([viga, v2, laje], (2.0, 0.0), (2.0, 10.0), 3.0)
                    if s.tipo == "Laje"), key=lambda s: s.u0)
    assert [(s.u0, s.u1) for s in lajes] == [pytest.approx(x) for x in ((4.425, 4.925), (5.075, 5.725),
                                                                         (5.875, 6.375))]
    # viga com cotas fora das da laje (z 1,0 a 2,0) não recorta a laje
    baixa = Prisma("v:3", "v3", "Viga", "p", 1, ((0.0, 4.925), (10.0, 4.925), (10.0, 5.075), (0.0, 5.075)), (), 1.0, 2.0)
    lajes = [s for s in cr.secoes_rebatidas([baixa, laje], (2.0, 0.0), (2.0, 10.0), 3.0) if s.tipo == "Laje"]
    assert len(lajes) == 1 and (lajes[0].u0, lajes[0].u1) == pytest.approx((4.425, 5.575))
    # sem viga no corte: a laje inteira, sem interrupção (hipótese D-33)
    (sl,) = cr.secoes_rebatidas([laje], (2.0, 0.0), (2.0, 10.0), 3.0)
    assert (sl.u0, sl.u1) == pytest.approx((0.0, 10.0)) and not sl.interrompida_fim


def test_corte_completo_em_elevacao_e_corte_do_edificio():
    from estructo.modelo import CortePlanta, Obra, Projeto, validar
    from estructo.modelo import arquivo_provisorio as ap
    from estructo.modelo.revisoes import calcular_hash
    from estructo.processamento import assinaturas
    import json
    # fora da planta: corte a = (0;0) → b = (10;0) (d = (1;0), n = (0;1)), planta de y −5 a 5 → estende 5 m para −n;
    # margem 1; seção u 1–2, z 2,5–3,0 com cota 3,0 (topo 0 acima do nível) → D = 5 + 1 + 0 = 6. Rebatida:
    # (1;−0,5) (2;−0,5) (2;0) (1;0); transladada por −6·n = (0;−6): (1;−6,5) (2;−6,5) (2;−6) (1;−6) — x igual ao da planta
    (s,) = cr.secoes_rebatidas([Prisma("v:1", "v", "Viga", "p", 1, ((1.0, -1.0), (2.0, -1.0), (2.0, 1.0), (1.0, 1.0)), (),
                                       2.5, 3.0)], (0.0, 0.0), (10.0, 0.0), 3.0)
    cantos = ((-1.0, -5.0), (12.0, -5.0), (12.0, 5.0), (-1.0, 5.0))
    (e,), dist = cr.fora_da_planta([s], (0.0, 0.0), (10.0, 0.0), 3.0, cantos, 1.0)
    assert dist == pytest.approx(6.0)
    assert [c for p in e.contorno for c in p] == pytest.approx([1, -6.5, 2, -6.5, 2, -6, 1, -6])
    # corte inclinado a 45°: a seção continua paralela à linha (o deslocamento é só na direção de n)
    (s,) = cr.secoes_rebatidas([Prisma("v:1", "v", "Viga", "p", 1, ((1.0, 0.0), (2.0, 0.0), (2.0, 5.0), (1.0, 5.0)), (),
                                       2.5, 3.0)], (0.0, 0.0), (4.0, 4.0), 3.0)
    (e,), dist = cr.fora_da_planta([s], (0.0, 0.0), (4.0, 4.0), 3.0, cantos, 1.0)
    desloc = [(q[0] - p[0], q[1] - p[1]) for p, q in zip(s.contorno, e.contorno)]
    k = dist / 2 ** 0.5                                     # −n = (1; −1)/√2
    assert all(dd == pytest.approx((k, -k)) for dd in desloc)
    # completo: a laje inteira ao longo do corte (sem recorte) → mais comprimento de laje que no local
    ed = edificio_exemplo()
    tipo = next(p for p in ed.pavimentos if p.nome == "Tipo")
    soma = lambda t: sum(x.u1 - x.u0 for x in cr.secoes_do_pavimento(ed, tipo.id, (2.0, -1.0), (2.0, 11.0), t)  # noqa: E731
                         if x.tipo == "Laje")
    assert soma("completo") > soma("local") > 0
    # corte do edifício: grava, valida (tipo e letra única diante dos da planta) e fica fora das assinaturas
    projeto = Projeto(obra=Obra("X", autores=["A"]), edificios=[ed])
    hash0, ass0 = calcular_hash(projeto, ed), assinaturas(ed)
    ed.cortes.append(CortePlanta("C", (5.0, -2.0), (5.0, 12.0), "edificio"))
    assert calcular_hash(projeto, ed) == hash0 and assinaturas(ed) == ass0
    lido = ap.de_dicionario(json.loads(json.dumps(ap.para_dicionario(projeto))))
    assert [(c.titulo, c.tipo, c.a) for c in lido.edificios[0].cortes] == [("C", "edificio", (5.0, -2.0))]
    assert not [p for p in validar(lido) if "cortes" in p.caminho]
    tipo_lido = next(p for p in lido.edificios[0].pavimentos if p.nome == "Tipo")
    tipo_lido.cortes.append(CortePlanta("C", (0.0, 0.0), (1.0, 0.0), "edificio"))   # letra do edifício e tipo errado
    erros = [p.mensagem for p in validar(lido) if "cortes" in p.caminho]
    assert any("repetido" in m for m in erros) and any("tipo desconhecido" in m for m in erros)


def _predio_da_vista():
    """Oráculo manual (J.1p): Térreo (cota 0, 3 m), Tipo (3 m, 3 m) e Cobertura (6 m). P1 em (2; 2) e P2 em (8; 2),
    20 × 40 (b ao longo de x), com lances do Térreo à Cobertura (o último vai até 9 m); P3 em (5; 8), fora da vista. No Tipo, V1 de (2; 2) a
    (8; 2), 20 × 50, topo no nível 3,00 e fundo em 2,50."""
    from estructo.modelo import Edificio, Pavimento, Pilar, Viga
    from estructo.modelo.elementos import sincronizar_lances
    terreo, tipo, cob = Pavimento("Térreo", 0.0, 3.0, "Térreo"), Pavimento("Tipo", 3.0, 3.0, "Tipo"), \
        Pavimento("Cobertura", 6.0, 3.0, "Cobertura")
    e = Edificio("Vista", pavimentos=[terreo, tipo, cob])
    for nome, x, y in (("P1", 2.0, 2.0), ("P2", 8.0, 2.0), ("P3", 5.0, 8.0)):
        p = Pilar(nome, x=x, y=y, nasce_pavimento_id=terreo.id, morre_pavimento_id=cob.id)
        el.converter_pilar_antigo(e, p)   # D-590: montado na convenção antiga
        sincronizar_lances(e, p)
        for lc in p.lances:
            lc.b, lc.h = 0.20, 0.40
        e.pilares.append(p)
    tipo.vigas.append(Viga("V1", b=0.20, h=0.50, pontos=[(2.0, 2.0), (8.0, 2.0)]))
    return e, tipo


def test_vista_alem_do_plano_com_pilares_segmentados():
    """Plano a = (0; 1) → b = (10; 1), profundidade 2 m para a esquerda (+y): a faixa vai de y = 1 a y = 3.
    - V1 (y de 1,9 a 2,1, x de 2 a 8): u = x − 0, entre 2 e 8 (o eixo vai de ponta a ponta), z de 2,50 a 3,00.
    - P1: x de 1,9 a 2,1 → u de 1,9 a 2,1. Janela do pilar: fundo = 2,50 − 0,60 = 1,90, topo = 3,00 + 0,60 = 3,60;
      os lances do Térreo (0 a 3) e do Tipo (3 a 6) têm a mesma seção e viram um trecho de 1,90 a 3,60, interrompido
      embaixo (continua até 0) e em cima (continua até 6). P2: o mesmo em u de 7,9 a 8,1. P3 (y = 8) fica fora."""
    e, tipo = _predio_da_vista()
    vista = cr.vista_alem_do_plano(e, tipo.id, (0.0, 1.0), (10.0, 1.0), 2.0)
    por_nome = {}
    nomes = {p.id: p.nome for p in e.pilares} | {v.id: v.nome for v in tipo.vigas}
    for x in vista:
        por_nome.setdefault(nomes[x.elemento_id], []).append(x)
    assert set(por_nome) == {"V1", "P1", "P2"}
    (v1,) = por_nome["V1"]
    assert (v1.u0, v1.u1, v1.z0, v1.z1) == pytest.approx((2.0, 8.0, 2.5, 3.0), abs=1e-6)
    for nome, u in (("P1", 2.0), ("P2", 8.0)):
        (p,) = por_nome[nome]
        assert (p.u0, p.u1, p.z0, p.z1) == pytest.approx((u - 0.1, u + 0.1, 1.9, 3.6), abs=1e-6)
        assert p.quebra_baixo and p.quebra_cima
    # profundidade menor que a distância ao pilar (y = 1 a 1,5): nada aparece
    assert cr.vista_alem_do_plano(e, tipo.id, (0.0, 1.0), (10.0, 1.0), 0.5) == []


def test_pilar_que_morre_no_nivel_sem_interrupcao_em_cima():
    """P1 com o último lance no Tipo (morre no Tipo: chega à planta da Cobertura, cota 6, e acaba). Na Cobertura, o
    trecho vai de 6 − 0,6 = 5,40 (sem viga, o fundo é o próprio nível) até 6,00, interrompido só embaixo."""
    from estructo.modelo.elementos import sincronizar_lances
    e, tipo = _predio_da_vista()
    cob = e.pavimentos[2]
    p1 = e.pilares[0]
    p1.morre_pavimento_id = cob.id                  # D-590: o morre é a planta a que o último lance chega
    sincronizar_lances(e, p1)
    for lc in p1.lances:
        lc.b, lc.h = 0.20, 0.40
    vista = [x for x in cr.vista_alem_do_plano(e, cob.id, (0.0, 1.0), (10.0, 1.0), 2.0)
             if x.elemento_id == e.pilares[0].id]
    (p,) = vista
    assert (p.z0, p.z1) == pytest.approx((5.4, 6.0)) and p.quebra_baixo and not p.quebra_cima


def test_niveis_das_lajes_cortadas():
    s = [cr.SecaoRebatida("L1", "Laje", 0, 1, 2.9, 3.0, ()), cr.SecaoRebatida("L2", "Laje", 1, 2, 2.75, 2.85, ()),
         cr.SecaoRebatida("V1", "Viga", 0, 1, 2.5, 3.0, ()), cr.SecaoRebatida("L3", "Laje", 2, 3, 2.9, 3.0004, ())]
    assert cr.niveis_das_lajes(s) == [3.0, 2.85]


def test_corte_de_pe_no_sentido_de_leitura():
    """Pedido de 09/11/2026 (20h22): o corte fica de pé no sentido de leitura da planta, qualquer que seja a ordem dos
    cliques. Oráculo manual:
    - a = (0;0) → b = (10;0): d = (1;0), n = (0;1), o de cima (+y) é n → sinal +1; ao contrário, n = (0;−1) → −1.
    - a = (0;0) → b = (0;5): d = (0;1), n = (−1;0), lê-se de baixo para cima e o de cima é −x = n → +1; ao contrário −1.
    - b → a horizontal, u = 2, z = 3,5 com cota 3: (10;0) + 2·(−1;0) + (0,5·(−1))·(0;−1) = (8; 0,5): acima, de pé.
    - Fora da planta, b → a, planta de y −5 a 5, margem 1, seção z 2,5–3,0: virada, o que volta para a planta é a base
      (0,5 m) → D = 5 + 1 + 0,5 = 6,5; a seção vai de y = 6,0 (base) a 6,5 (topo), acima da planta e de pé."""
    assert cr.sinal_de_leitura((0.0, 0.0), (10.0, 0.0)) == 1.0
    assert cr.sinal_de_leitura((10.0, 0.0), (0.0, 0.0)) == -1.0
    assert cr.sinal_de_leitura((0.0, 0.0), (0.0, 5.0)) == 1.0
    assert cr.sinal_de_leitura((0.0, 5.0), (0.0, 0.0)) == -1.0
    assert cr.rebater((10.0, 0.0), (0.0, 0.0), 2.0, 3.5, 3.0, -1.0) == pytest.approx((8.0, 0.5))
    viga = Prisma("v:1", "v", "Viga", "p", 1, ((1.0, -1.0), (2.0, -1.0), (2.0, 1.0), (1.0, 1.0)), (), 2.5, 3.0)
    (s,) = cr.secoes_rebatidas([viga], (10.0, 0.0), (0.0, 0.0), 3.0, sinal=-1.0)
    cantos = ((-1.0, -5.0), (12.0, -5.0), (12.0, 5.0), (-1.0, 5.0))
    (e,), dist = cr.fora_da_planta([s], (10.0, 0.0), (0.0, 0.0), 3.0, cantos, 1.0, sinal=-1.0)
    assert dist == pytest.approx(6.5)
    ys = [q[1] for q in e.contorno]
    xs = [q[0] for q in e.contorno]
    assert (min(ys), max(ys)) == pytest.approx((6.0, 6.5)) and (min(xs), max(xs)) == pytest.approx((1.0, 2.0))
    from estructo.geometria import poligonos as pg
    assert pg.area_assinada(e.contorno) > 0                  # continua anti-horário depois de virar


def test_laje_com_furo_atravessando_a_vista():
    """Revisão: laje de (0;0) a (10;4) com furo de x 4 a 6, y 0,5 a 3,5; faixa da vista de y 1 a 3 (plano y = 1,
    profundidade 2): o furo atravessa a faixa e separa a laje em u 0–4 e 6–10."""
    d, _n, faixa = cr._faixa_da_vista((0.0, 1.0), (10.0, 1.0), 2.0)
    contorno = ((0.0, 0.0), (10.0, 0.0), (10.0, 4.0), (0.0, 4.0))
    furo = ((4.0, 0.5), (6.0, 0.5), (6.0, 3.5), (4.0, 3.5))
    assert cr._trechos_u(contorno, faixa, (0.0, 1.0), d, 10.0, (furo,)) == [pytest.approx((0.0, 4.0)),
                                                                              pytest.approx((6.0, 10.0))]
    assert cr._trechos_u(contorno, faixa, (0.0, 1.0), d, 10.0) == [pytest.approx((0.0, 10.0))]


def test_sinal_de_leitura_como_os_titulos_das_vigas():
    """Pedido de 09/11/2026 20h53 (textos giram com o corte, legíveis como os títulos das vigas): a direção de
    leitura s·d tem ângulo em (−90°, 90°]. Oráculo: d = (3; −4)/5 tem −53,1° → s = +1; d = (−3; 4)/5 tem 126,9° →
    s = −1 (lê-se a −53,1°); vertical para baixo (−90°) → s = −1 (lê-se de baixo para cima)."""
    assert cr.sinal_de_leitura((0.0, 0.0), (3.0, -4.0)) == 1.0
    assert cr.sinal_de_leitura((0.0, 0.0), (-3.0, 4.0)) == -1.0
    assert cr.sinal_de_leitura((0.0, 0.0), (0.0, -2.0)) == -1.0
    assert cr.sinal_de_leitura((0.0, 0.0), (-1.0, 0.0)) == -1.0


def test_corte_girado_e_a_vista_verdadeira_como_no_3d():
    """D-41 (escolha do Eng. Rodrigo, 09/11/2026 21h09): com sinal −1 o corte desenhado fora da planta é girado 180°,
    não espelhado. Oráculo manual: a = (10; 0), b = (0; 0), d = (−1; 0), n = (0; −1) (olha para −y), sinal −1. O ponto
    u = 2 (x = 8 no mundo), z = 3,5, cota 3: u' = 10 − 2 = 8, h = −0,5 → (10 − 8; 0 + 0,5) = (2; 0,5). Quem olha para
    −y tem a direita em −x: o ponto de x = 8 fica à esquerda do de x = 2. No desenho de pé (leitura para +x), x = 8
    vai para 2 e x = 2 para 8: a mesma ordem. Confere-se também com a câmera do 3D (direita = n × Z = d), nos dois
    sentidos de desenho."""
    from estructo.cena3d import regiao_do_corte_da_planta
    from estructo.modelo import CortePlanta
    assert cr.rebater((10.0, 0.0), (0.0, 0.0), 2.0, 3.5, 3.0, -1.0, girar=True) == pytest.approx((2.0, 0.5))
    # sem girar (corte local sobre a planta), o ponto fica no lugar (reflexão): continua em x = 8
    assert cr.rebater((10.0, 0.0), (0.0, 0.0), 2.0, 3.5, 3.0, -1.0) == pytest.approx((8.0, 0.5))
    for a, b in (((10.0, 0.0), (0.0, 0.0)), ((0.0, 0.0), (10.0, 0.0)), ((0.0, 12.0), (0.0, -1.0))):
        s = cr.sinal_de_leitura(a, b)
        c = math.dist(a, b)
        d = ((b[0] - a[0]) / c, (b[1] - a[1]) / c)
        leitura = (s * d[0], s * d[1])                      # direita do desenho de pé
        v = regiao_do_corte_da_planta(CortePlanta("A", a, b, "completo", 1.0)).direcao
        direita_3d = (v[1], -v[0])                          # n × Z
        p1, p2 = cr.rebater(a, b, 2.0, 3.0, 3.0, s, girar=True), cr.rebater(a, b, 7.0, 3.0, 3.0, s, girar=True)
        no_desenho = (p2[0] - p1[0]) * leitura[0] + (p2[1] - p1[1]) * leitura[1]
        mundo = [(a[0] + d[0] * u, a[1] + d[1] * u) for u in (2.0, 7.0)]
        no_3d = (mundo[1][0] - mundo[0][0]) * direita_3d[0] + (mundo[1][1] - mundo[0][1]) * direita_3d[1]
        assert no_desenho == pytest.approx(5.0) and no_3d == pytest.approx(5.0)
    viga = Prisma("v:1", "v", "Viga", "p", 1, ((1.0, -1.0), (2.0, -1.0), (2.0, 1.0), (1.0, 1.0)), (), 2.5, 3.0)
    (sec,) = cr.secoes_rebatidas([viga], (10.0, 0.0), (0.0, 0.0), 3.0, sinal=-1.0, girar=True)
    from estructo.geometria import poligonos as pg
    xs = [q[0] for q in sec.contorno]
    # viga em x 1 a 2: u = 10 − x, de 8 a 9; girada, x' = 10 − (10 − u) = u → de 8 a 9; o giro mantém o anti-horário
    assert (min(xs), max(xs)) == pytest.approx((8.0, 9.0)) and pg.area_assinada(sec.contorno) > 0
