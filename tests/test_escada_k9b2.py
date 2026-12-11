"""K.9b2 (D-114): a escada como carga nos apoios (metade de cada caso em cada ponta), na grelha da cota da ponta.

Caso à mão sobre o do K.9a2: Fundação (0, h 3,00) e Tipo (3,00); pilares 20 × 20 em (0; 0), (4; 0), (0; 3), (4; 3);
no Tipo V1 (y = 0) e V2 (y = 3) no nível da planta, VE1 (x = 0) no nível auxiliar 1 (desnível 1,40) e, aqui, V3
(x = 4, de P2 a P4) no nível da planta. Escada E1 de x = 0 a x = 4 em y = 1,50, largura 1,20, laje 10 cm, espelho
17,5 cm, piso 4/7 m; pé no desnível 1,40 (na VE1) e topo no nível da planta (na V3). Revestimento 1,0 kN/m².

- Espelhos: 1,40 / 0,175 = 8; pisos 7 × 4/7 = 4,00 m (igual à linha de subida).
- tg α = 0,175 / (4/7) = 0,30625; tg² α = 0,0937890625; 1/cos α = √1,0937890625 = 1,045843708.
- Espessura média h/cos α + e/2 = 0,1045843708 + 0,0875 = 0,1920843708 m; área em projeção 4,00 × 1,20 = 4,80 m²;
  volume 0,9220049800 m³; PP 25 × 0,92200498 = 23,05012450 kN; metade em cada ponta: 11,52506225 kN.
- Revestimento: 1,0 × 4,80 = 4,80 kN; 2,40 kN em cada ponta.
- Pé (x = 0, y de 0,90 a 2,10) fica sobre a VE1 (meia largura 0,10): tudo nas barras da VE1, na grelha do nível 1.
  Topo (x = 4) sobre a V3: tudo nas barras da V3, na grelha do nível 0.
"""
import pytest

from estructo.analitico import cargas as cg
from estructo.analitico import escadas as ae
from estructo.analitico import grelha, portico
from estructo.modelo import elementos as el

from test_nivel_auxiliar_k9a2 import _caso as caso_k9a2

pytestmark = pytest.mark.usefixtures("escada_em_projecao")   # D-1676: oráculos na projeção horizontal

METADE_PP = 11.52506225
METADE_REV = 2.40


def _caso():
    proj, ed, tipo = caso_k9a2()
    tipo.vigas.append(el.Viga("V3", id="V3", b=0.20, h=0.50, pontos=[(4.0, 0.0), (4.0, 3.0)]))
    e1 = el.Escada("E1", id="E1", pontos=[(0.0, 1.5), (4.0, 1.5)], largura=1.20, espessura=0.10, espelho=0.175,
                   piso=4 / 7, desnivel_inicio=1.40, desnivel_fim=0.0,
                   cargas=[el.CargaAplicada("Permanente", 1.0, "revestimento")])
    tipo.escadas.append(e1)
    return proj, ed, tipo, e1


def _da_escada(snap):
    """(caso → kN, elementos das barras carregadas) das cargas de origem E1."""
    geo = {b.id: b for b in snap.barras}
    nos = {n.id: n for n in snap.nos}
    soma, alvos = {}, set()
    for c in snap.cargas:
        if c.origem[0].elemento_id != "E1":
            continue
        b = geo[c.barra_id]
        a, z = nos[b.no_i], nos[b.no_j]
        comp = ((a.x - z.x) ** 2 + (a.y - z.y) ** 2 + (a.z - z.z) ** 2) ** 0.5
        comp = comp if c.trecho is None else c.trecho[1] - c.trecho[0]     # S.3e: carga parcial só no trecho
        soma[c.caso] = soma.get(c.caso, 0.0) - c.q[2] * comp
        alvos.add(b.origem[0].elemento_id)
    return soma, alvos


def test_pontas_e_grelhas():
    _proj, ed, tipo, _e1 = _caso()
    pe, topo = ae.pontas(ed)
    assert (pe.ponta, pe.z, pe.grelha) == ("pé", pytest.approx(1.60), (tipo.id, 1, 1))
    assert (topo.ponta, topo.z, topo.grelha) == ("topo", pytest.approx(3.00), (tipo.id, 1, 0))
    assert sorted(round(c, 9) for q in pe.pontos for c in q) == [0.0, 0.0, 0.9, 2.1]


def test_metade_em_cada_ponta():
    proj, ed, tipo, _e1 = _caso()
    g1 = cg.carregar_grelha(proj, ed, grelha.gerar(proj, ed, tipo.id, nivel=1), tipo.id)
    g0 = cg.carregar_grelha(proj, ed, grelha.gerar(proj, ed, tipo.id), tipo.id)
    for g, viga in ((g1, "VE1"), (g0, "V3")):
        soma, alvos = _da_escada(g)
        assert soma == pytest.approx({"PP": METADE_PP, "Permanente": METADE_REV}, rel=1e-6)
        assert alvos == {viga}
        assert "K9-ESCADA-APOIO" in {d.codigo for d in g.diagnosticos}


def test_ponta_sem_grelha_e_aviso():
    """Pé no desnível 0,70 (cota 2,30): nenhuma planta nem nível ali. A metade do pé fica fora, com aviso na grelha da
    planta; o topo continua na V3."""
    proj, ed, tipo, e1 = _caso()
    e1.desnivel_inicio = 0.70
    e1.piso = 4 / 3                              # 0,70 / 0,175 = 4 espelhos, 3 pisos de 4/3
    g0 = cg.carregar_grelha(proj, ed, grelha.gerar(proj, ed, tipo.id), tipo.id)
    assert "K9-ESCADA-SEM-APOIO" in {d.codigo for d in g0.diagnosticos}
    g1 = cg.carregar_grelha(proj, ed, grelha.gerar(proj, ed, tipo.id, nivel=1), tipo.id)
    assert _da_escada(g1)[0] == {}


def test_sem_escada_nada_muda():
    proj, ed, tipo, _e1 = _caso()
    tipo.escadas = []
    g0 = cg.carregar_grelha(proj, ed, grelha.gerar(proj, ed, tipo.id), tipo.id)
    assert not {"K9-ESCADA-APOIO", "K9-ESCADA-SEM-APOIO"} & {d.codigo for d in g0.diagnosticos}
    assert _da_escada(g0)[0] == {}


def test_portico_avisa_que_a_escada_chega_pela_grelha():
    proj, ed, _tipo, _e1 = _caso()
    p = cg.carregar_portico(proj, ed, portico.gerar(proj, ed))
    assert "K4-LAJES-PORTICO" in {d.codigo for d in p.diagnosticos}
    assert _da_escada(p)[0] == {}


def test_repeticao_e_ponta_longe_de_apoio():
    """Tipo repetido 2 vezes (cotas 3,00 e 6,00), Cobertura 9,00. E1 de x = 0,50 a x = 4,00 em y = 1,50, pé no desnível
    3,00 (a planta de baixo) e topo no nível da planta; 3,00 / 0,1875 = 16 espelhos, 15 pisos de 3,5/15 = 3,50 m. O pé da
    ocorrência 1 cai na Fundação (cota 0) e o da ocorrência 2 na grelha do Tipo 1 (cota 3,00); os topos nas grelhas do
    Tipo 1 e do Tipo 2. Na grelha do Tipo 1 o topo (x = 4) fica sobre a V3, mas o pé da ocorrência 2 (x = 0,50) fica a
    0,50 m da V1 (meia largura 0,10) e fora de laje: aviso K9-ESCADA-LONGE só para o pé."""
    from test_nivel_auxiliar_k9a2 import _caso_dois_pavimentos
    proj, ed, tipo = _caso_dois_pavimentos()
    tipo.vigas = [el.Viga("V1", id="V1", b=0.20, h=0.50, pontos=[(0.0, 0.0), (0.0, 3.0)]),
                  el.Viga("V3", id="V3", b=0.20, h=0.50, pontos=[(4.0, 0.0), (4.0, 3.0)])]
    for pilar in ed.pilares:
        pilar.y = 0.0 if pilar.id == "P1" else 3.0
    tipo.escadas.append(el.Escada("E1", id="E1", pontos=[(0.5, 1.5), (4.0, 1.5)], largura=1.20, espessura=0.10,
                                  espelho=0.1875, piso=3.5 / 15, desnivel_inicio=3.0, desnivel_fim=0.0))
    pontas = {(p.ocorrencia, p.ponta): p.grelha for p in ae.pontas(ed)}
    fund = ed.pavimentos[0]
    assert pontas[(1, "pé")] == (fund.id, 1, 0) and pontas[(2, "pé")] == (tipo.id, 1, 0)
    assert pontas[(1, "topo")] == (tipo.id, 1, 0) and pontas[(2, "topo")] == (tipo.id, 2, 0)
    g = cg.carregar_grelha(proj, ed, grelha.gerar(proj, ed, tipo.id, 1), tipo.id, 1)
    codigos = {(d.codigo, d.mensagem.split(":")[1].strip().split(" ")[1]) for d in g.diagnosticos
               if d.codigo.startswith("K9")}
    assert ("K9-ESCADA-LONGE", "pé") in codigos and ("K9-ESCADA-LONGE", "topo") not in codigos
