"""BOT.4 (D-1428, OBRA-7): patamar de escada em U sem apoio próprio no nível auxiliar.

Caso à mão (planta Tipo na cota 3,00 sobre a Fundação na 0,00; pilares 20 × 20 em (0; 0) e (0; 3)):
- níveis auxiliares: 1 «Patamar» (desnível 1,40, cota 1,60) e 2 «Pé» (desnível 2,80, cota 0,20);
- V4 (x = 0, de y = 0 a 3) no nível da planta e VE2 (x = 0, de y = 0 a 3) no nível 2;
- E1: de x = 0 (pé, desnível 2,80, sobre a VE2) a x = 4 (topo, desnível 1,40) em y = 0,60, largura 1,20;
- E2: de x = 4 (pé, desnível 1,40) a x = 0 (topo, no nível da planta, sobre a V4) em y = 1,90, largura 1,20;
- patamar L1 no nível 1: x de 4,00 a 5,20, y de 0,00 a 2,50, 10 cm, revestimento 1,0 kN/m²; nenhuma viga, pilar ou
  outra laje encosta nele (como o «PATAMAR» do TQS com todos os bordos LIV, OBRA-7 L502 no 07-TIPO-01).

Lances (iguais ao do test_escada_k9b2): 1,40 / 0,175 = 8 espelhos, 7 pisos de 4/7 = 4,00 m; tg α = 0,30625;
1/cos α = 1,045843708; espessura média 0,1045843708 + 0,0875 = 0,1920843708 m; projeção 4,00 × 1,20 = 4,80 m²;
PP = 25 × 0,92200498 = 23,05012450 kN por lance.
Patamar: PP = 25 × 0,10 × 1,20 × 2,50 = 7,50 kN; revestimento 1,0 × 3,00 = 3,00 kN.

Viga quebrada E1–L1–E2 apoiada nas pontas de fora (escada armada longitudinalmente com patamar intermediário sem
apoio; Guerrin, «Tratado de concreto armado», escadas): com os dois lances iguais, cada ponta de fora recebe o lance
inteiro e metade do patamar:
- VE2 (nível 2) e V4 (nível 0): PP 23,05012450 + 3,75 = 26,80012450 kN; permanente 1,50 kN em cada;
- a grelha do nível 1 deixa de existir (só tinha o patamar) e nada chega a ela.
"""
from types import SimpleNamespace

import pytest

from estructo.analitico import cargas as cg
from estructo.analitico import escadas as ae
from estructo.analitico import grelha
from estructo.modelo import Edificio, NivelAuxiliar, Pavimento, Projeto
from estructo.modelo import elementos as el

PP_LANCE = 23.05012450
PP_PATAMAR = 7.50
REV_PATAMAR = 3.00


def _caso(pilar_no_patamar: bool = False):
    ed = Edificio("U", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                  Pavimento("Tipo", 3.0, 3.0, "Tipo")])
    proj = Projeto(edificios=[ed])
    fund, tipo = ed.pavimentos
    posicoes = {"P1": (0.0, 0.0), "P3": (0.0, 3.0)}
    if pilar_no_patamar:
        posicoes["P5"] = (5.2, 2.5)
    for nome, (x, y) in posicoes.items():
        p = el.Pilar(nome, id=nome, x=x, y=y, nasce_pavimento_id=fund.id, morre_pavimento_id=fund.id)
        el.converter_pilar_antigo(ed, p)
        el.sincronizar_lances(ed, p)
        for lc in p.lances:
            lc.b, lc.h = 0.20, 0.20
        ed.pilares.append(p)
    tipo.niveis_auxiliares = [NivelAuxiliar(1, 1.40, "Patamar"), NivelAuxiliar(2, 2.80, "Pé")]
    tipo.vigas += [el.Viga("V4", id="V4", b=0.20, h=0.50, pontos=[(0.0, 0.0), (0.0, 3.0)]),
                   el.Viga("VE2", id="VE2", b=0.20, h=0.50, pontos=[(0.0, 0.0), (0.0, 3.0)], nivel_auxiliar=2)]
    tipo.lajes.append(el.Laje("L1", id="L1", contorno=[(4.0, 0.0), (5.2, 0.0), (5.2, 2.5), (4.0, 2.5)],
                              espessura=0.10, nivel_auxiliar=1,
                              cargas=[el.CargaAplicada("Permanente", 1.0, "revestimento")]))
    tipo.escadas += [
        el.Escada("E1", id="E1", pontos=[(0.0, 0.6), (4.0, 0.6)], largura=1.20, espessura=0.10, espelho=0.175,
                  piso=4 / 7, desnivel_inicio=2.80, desnivel_fim=1.40),
        el.Escada("E2", id="E2", pontos=[(4.0, 1.9), (0.0, 1.9)], largura=1.20, espessura=0.10, espelho=0.175,
                  piso=4 / 7, desnivel_inicio=1.40, desnivel_fim=0.0)]
    return proj, ed, tipo


def _das_escadas(snap):
    """caso → kN das cargas de origem E1/E2 na grelha, e os elementos das barras carregadas."""
    geo = {b.id: b for b in snap.barras}
    nos = {n.id: n for n in snap.nos}
    soma, alvos = {}, set()
    for c in snap.cargas:
        if c.origem[0].elemento_id not in ("E1", "E2"):
            continue
        b = geo[c.barra_id]
        a, z = nos[b.no_i], nos[b.no_j]
        comp = ((a.x - z.x) ** 2 + (a.y - z.y) ** 2 + (a.z - z.z) ** 2) ** 0.5
        comp = comp if c.trecho is None else c.trecho[1] - c.trecho[0]
        soma[c.caso] = soma.get(c.caso, 0.0) - c.q[2] * comp
        alvos.add(b.origem[0].elemento_id)
    return soma, alvos


def test_patamar_solto_e_pontas():
    _proj, ed, tipo = _caso()
    assert ae.patamares_soltos(ed, tipo.id, 1) == {"L1": 1}
    tipo.escadas[1].espessura = 0.12             # espessuras diferentes não formam o conjunto da D-3006: vale a divisão da D-1428
    pontas = {(p.nome, p.ponta): p for p in ae.pontas(ed)}
    assert pontas[("E1", "topo")].fator == 0.0 and pontas[("E2", "pé")].fator == 0.0
    for chave in (("E1", "pé"), ("E2", "topo")):
        assert pontas[chave].fator == 1.0
        assert pontas[chave].patamares == (("L1", 0.5),)
    assert grelha.niveis_da_planta(ed, tipo.id) == [0, 2]


@pytest.mark.parametrize("juntos", [True, False])
def test_pontas_de_fora_levam_lance_e_metade_do_patamar(juntos, monkeypatch):
    """Com os lances iguais a análise do conjunto (D-3006) dá a mesma vertical da divisão da D-1428, que fica para quando os lances e o
    patamar não formam um conjunto."""
    from estructo.escadas_especiais import com_patamar as cp
    if not juntos:
        monkeypatch.setattr(cp, "conjuntos", lambda *a, **k: ([], []))
    proj, ed, tipo = _caso()
    for nivel, viga in ((2, "VE2"), (0, "V4")):
        g = cg.carregar_grelha(proj, ed, grelha.gerar(proj, ed, tipo.id, nivel=nivel), tipo.id)
        assert not [d for d in g.diagnosticos if d.gravidade == "erro"]
        soma, alvos = _das_escadas(g)
        assert soma == pytest.approx({"PP": PP_LANCE + PP_PATAMAR / 2, "Permanente": REV_PATAMAR / 2}, rel=1e-6)
        assert alvos == {viga}
        assert ("K9-ESCADA-ESPECIAL" if juntos else "K9-ESCADA-PATAMAR") in {d.codigo for d in g.diagnosticos}


def test_grelha_do_patamar_nao_para_e_avisa():
    proj, ed, tipo = _caso()
    g = grelha.gerar(proj, ed, tipo.id, nivel=1)
    assert "K3-SEM-APOIO" not in {d.codigo for d in g.erros}
    assert "K3-PATAMAR-NOS-LANCES" in {d.codigo for d in g.diagnosticos}
    assert not [b for b in g.barras if b.origem and b.origem[0].elemento_id == "L1"]


def test_patamar_com_pilar_fica_na_grelha():
    """Um pilar no canto do patamar (P5 em (5,2; 2,5), lance de 0 a 3 passando na cota 1,60) dá apoio: o patamar
    fica na grelha do nível 1 e as pontas voltam à metade (K.9b2)."""
    _proj, ed, tipo = _caso(pilar_no_patamar=True)
    assert ae.patamares_soltos(ed, tipo.id, 1) == {}
    assert {p.fator for p in ae.pontas(ed)} == {0.5}
    assert grelha.niveis_da_planta(ed, tipo.id) == [0, 1, 2]


def test_ida_ao_tqs_continua_com_a_metade():
    """Na ida ao TQS o patamar vai como laje (o TQS o apoia nos lances): as pontas ficam com a metade."""
    _proj, ed, _tipo = _caso()
    assert {p.fator for p in ae.pontas(ed, pelos_patamares=False)} == {0.5}


def test_lance_com_cinco_vertices_importa_pelas_pontas_das_sequencias():
    """OBRA-7 E2 (03-TOPO-FUND2): contorno 37, 44, 47, 46, 55 com DFS 274, 274, 137,6, 137,6, 274 (dente de 6,5 × 10 cm
    entre 55 e 37). Os vértices de cada nível vêm seguidos: pé = 55 e 44 (primeiro e último do nível baixo, na volta
    do contorno a partir do topo), topo = 47 e 46. Linha de subida do meio de 55–44 ao meio de 47–46:
    pé ((25,90 + 27,10)/2; (12,72196487 + 12,62196487)/2) = (26,50; 12,67196487), topo (26,50; 14,75196487);
    largura, a média (D-3872) de |55–44| = √(1,20² + 0,10²) = 1,204159458 m e |47–46| = 1,20 m; desnível 2,74 → 1,376."""
    from estructo.tqs import importar_ldf as il
    nos = {37: (25.835, 12.62196487), 44: (27.1, 12.62196487), 47: (27.1, 14.75196487),
           46: (25.9, 14.75196487), 55: (25.9, 12.72196487)}
    vs = [SimpleNamespace(no=n, dfs=d) for n, d in ((37, 2.74), (44, 2.74), (47, 1.376), (46, 1.376), (55, 2.74))]
    laje = SimpleNamespace(nome="L8002", titulo="E2", espessura=0.12, degraus=(0.29, 0.17, 8), vertices=vs)
    e = il._escada(laje, SimpleNamespace(nos=nos))
    assert not isinstance(e, str), e
    assert e.pontos[0] == pytest.approx((26.5, 12.67196487))
    assert e.pontos[1] == pytest.approx((26.5, 14.75196487))
    assert e.largura == pytest.approx((1.204159458 + 1.20) / 2, rel=1e-9)
    assert (e.desnivel_inicio, e.desnivel_fim) == pytest.approx((2.74, 1.376))
    # um nível em dois trechos não importa
    vs2 = [SimpleNamespace(no=n, dfs=d) for n, d in ((37, 2.74), (44, 1.376), (47, 2.74), (46, 1.376), (55, 2.74))]
    assert isinstance(il._escada(SimpleNamespace(**{**vars(laje), "vertices": vs2}), SimpleNamespace(nos=nos)), str)


def test_lance_com_vertice_de_nivel_intermediario_importa():
    """D-1672 (OBRA-4, L8004 'E4' do 03-TIPO_01): contorno 138, 128, 180 (DFS 342), 181 (DFS 248,47, no lado do lance),
    182, 183 (DFS 171), nós do LDF em cm. Antes: «os cantos não estão em dois níveis» e o lance saía com as cargas.
    Sem o 181, os vértices de cada nível vêm seguidos: pé = 138 e 180 (primeiro e último do nível baixo), topo = 182 e
    183. Linha de subida do meio de 138–180, ((29,78777778 + 31,00777778)/2; (50,94441452 + 51,03941452)/2) =
    (30,39777778; 50,99191452), ao meio de 182–183, (30,39777778; 53,43441452); largura, a média (D-3872) de
    |138–180| = √(1,22² + 0,095²) e |182–183| = 1,22; desnível 3,42 → 1,71."""
    import math
    from estructo.tqs import importar_ldf as il
    nos = {138: (29.78777778, 50.94441452), 128: (31.13277778, 50.94441452), 180: (31.00777778, 51.03941452),
           181: (31.00777778, 52.34941452), 182: (31.00777778, 53.43441452), 183: (29.78777778, 53.43441452)}
    vs = [SimpleNamespace(no=n, dfs=d) for n, d in ((138, 3.42), (128, 3.42), (180, 3.42), (181, 2.4847),
                                                    (182, 1.71), (183, 1.71))]
    laje = SimpleNamespace(nome="L8004", titulo="E4", espessura=0.20, degraus=(0.28, 0.17, 10), vertices=vs)
    e = il._escada(laje, SimpleNamespace(nos=nos))
    assert not isinstance(e, str), e
    assert e.pontos[0] == pytest.approx((30.39777778, 50.99191452))
    assert e.pontos[1] == pytest.approx((30.39777778, 53.43441452))
    assert e.largura == pytest.approx((math.hypot(1.22, 0.095) + 1.22) / 2, rel=1e-9)
    assert (e.desnivel_inicio, e.desnivel_fim) == pytest.approx((3.42, 1.71))


def test_a_consistencia_aceita_o_patamar_sustentado_pelos_lances():
    """VI.11k: o C-03 parava o processamento com o patamar que a análise aceita; sem os lances ele segue sem apoio."""
    from estructo.modelo import consistencia_planta as cp
    _proj, ed, tipo = _caso()
    assert not cp.lajes_sem_apoio(ed, tipo)
    assert not [m for m in cp._ocorrencias(ed) if m.codigo == "C-03"]
    # com um lance só o patamar fica pendurado na ponta dele, que gira na viga: segue sem apoio
    tipo.escadas.pop(0)
    assert cp.lajes_sem_apoio(ed, tipo) == ["L1"]
    tipo.escadas.clear()
    assert cp.lajes_sem_apoio(ed, tipo) == ["L1"]
    assert [m for m in cp._ocorrencias(ed) if m.codigo == "C-03"]         # a memória não guarda a resposta antiga
