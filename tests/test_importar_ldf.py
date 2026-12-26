"""K.7b: edifício do Estructo a partir dos LDF (D-98). LDF inventados; oráculos à mão no próprio teste."""
import math

import pytest

from estructo.modelo import Obra, Projeto, validar
from estructo.modelo import elementos as el
from estructo.tqs.importar_ldf import PlantaTQS, edificio_de_ldf
from estructo.tqs.ldf import ler_ldf

FATOR = 9.80665

BASE = """GEOMETRIA
 1 0.0, 0.0
 2 500.0, 0.0
 3 500.0, 400.0
 4 0.0, 400.0
  VB1 EIXO 1PA 2PB
  PA 1 NAS AP9001
  P9001 'B1' 1 FUNDACAO RPA
  PB 2 NAS
FIM
DIMENSOES
  VB1 S1 15.0/40.0 TOR 100.00
  PA R 30.000/20.000 BASE 15.000000,10.000000 HFUN 60.000
  P9001 R 80.000/80.000 BASE 40.0,40.0
  PB R 20.000/20.000 BASE 0.000000,0.000000
FIM
"""

TOPO = """GEOMETRIA
 1 0.0, 0.0
 2 500.0, 0.0
 3 500.0, 400.0
 4 0.0, 400.0
 5 250.0, 0.0
 6 250.0, 400.0
 7 250.0, 400.3
 8 0.0, 200.0
  VT1 EIXO 1PA 5RVT3 2PB
  VT2 EIXO 4N 6RVT3 3N
  VT3 EIXO 5AVT1 6AVT2 7N
  VT4 EIXO 1PA 8N
  PA 1 MOR
  PB 2 MOR
  LT1 GRE AREA 1.0 1 PA 5 6 4 ANG 0.000
  LT2 GRE AREA 1.0 5 2 PB 3 6 ANG 0.000
  LT3 GRE LANCE 28.0 18.75 8 AREA 1.0 1 5 8 ANG 0.000
  LT4 GRE AREA 1.0 1 5 8 ANG 0.000
CAPITEL  400.0,300.0; 500.0,300.0; 500.0,400.0; 400.0,300.0;  NVD 207
VNERV 375.0, 200.0 ANG 0.0 ESX 60.0 ESY 60.0 NVD 208
VNERV 100.0, 200.0 ANG 0.0 ESX 60.0 ESY 60.0 NVD 208
FIM
DIMENSOES
  VT1 S1 15.0/50.0 S2 12.0/30.0 TOR 100.00
  VT2 S1 15.0/45.0 S2 15.0/45.0 TOR 100.00
  VT3 S1 15.0/45.0 S2 15.0/45.0 TOR 100.00
  VT4 S1 15.0/45.0 TOR 100.00 PAX 1
  PA R 40.000/20.000 BASE 20.000000,10.000000
  PB R 20.000/20.000 BASE 0.000000,0.000000
  LT1 11.000 DFS 2.000
  LT2 NERV CAPA 5.00 HN 20.00 ENCH 0.000 LNX 6.00 DNX 60.00 LSX 10.00 -
         LNY 6.00 DNY 60.00 LSY 10.00
  LT3 13.000
  LT4 13.000 PAX 1
FIM
CARGAS CASO 1
   VT2     DIP 4 6   0.60
   LT1     ADI    0.40
   LT2     ADI    0.30
FIM
CARGAS CASO 3
   VT1     DIS    0.20
   VT2     DIP 4 6   0.50
   LT1     ADI    0.10
   LT2     ADI    0.10
   LT2     DIP 5 6   0.70
FIM
CARGAS CASO 4
   LT1     ADI    0.30
   LT2     ADI    0.15
FIM
"""


@pytest.fixture(scope="module")
def importado():
    plantas = [PlantaTQS("Topo", "Cobertura", 3.0, 2.0, ler_ldf(TOPO, FATOR)),
               PlantaTQS("Base", "Fundação", 0.0, 3.0, ler_ldf(BASE, FATOR))]
    return edificio_de_ldf("Teste", plantas, 25.0)


def _pav(e, nome):
    return next(p for p in e.pavimentos if p.nome == nome)


def test_pavimentos_em_ordem_de_cota(importado):
    e, _ = importado
    # pé-direito até a planta de baixo (26/11/2026): a Base, a mais baixa, zero; o Topo, 3,00 acima dela
    assert [(p.nome, p.cota, p.pe_direito, p.tipo) for p in e.pavimentos] == [
        ("Base", 0.0, 0.0, "Fundação"), ("Topo", 3.0, 3.0, "Cobertura")]
    assert e.fck == e.fck_pilares == 25.0


def test_pilar_lance_com_a_secao_da_planta_de_cima(importado):
    """PA: nasce na Base (NAS sobre o bloco), morre ao chegar no Topo (MOR). O único lance é o que chega ao Topo, com
    a seção do Topo (40 × 20): no TQS e no Estructo (D-590) a seção da planta é a do lance que chega a ela.
    Centro: canto = nó − BASE da Base = (0 − 0,15; 0 − 0,10); centro = canto + (0,30/2; 0,20/2) = (0; 0)."""
    e, _ = importado
    pa = next(p for p in e.pilares if p.nome == "PA")
    assert (pa.x, pa.y) == pytest.approx((0.0, 0.0))
    assert pa.nasce_pavimento_id == _pav(e, "Base").id and pa.morre_pavimento_id == _pav(e, "Topo").id
    assert [(lc.b, lc.h) for lc in pa.lances] == [pytest.approx((0.40, 0.20))]
    # D-276 (14/11/2026): sem o bloco do TQS no modelo, o pilar fica «Vinculado no solo»; a HFUN fica na altura_fundacao
    assert pa.nasce_em == "Vinculado no solo" and pa.altura_fundacao == pytest.approx(0.60)
    assert [p.nome for p in e.pilares] == ["PA", "PB"]          # o bloco P9001 fica fora
    pb = next(p for p in e.pilares if p.nome == "PB")
    assert pb.nasce_em == "Vinculado no solo"
    assert (pb.x, pb.y) == pytest.approx((5.10, 0.10))           # canto no nó (BASE 0,0) + metade de 20 × 20


def test_sem_aviso_quando_o_pilar_fica_no_mesmo_eixo(importado):
    """PA na Base: canto (−0,15; −0,10), 0,30 × 0,20 → centro (0; 0). No Topo: canto = (0 − 0,20; 0 − 0,10), seção
    0,40 × 0,20 → centro (0; 0) também: sem aviso de posição."""
    _, avisos = importado
    assert not any("fora do eixo" in a for a in avisos)


def test_viga_com_secao_variavel_fica_inteira(importado):
    """T.1b (D-523): VT1 com S1 15/50 (1 → 5, 2,50 m) e S2 12/30 (5 → 2, 2,50 m) é uma viga só, como o «Alterar
    trecho» do TQS (D-411): empate de comprimento, fica a primeira (15/50) como seção da viga e o trecho 1 com 12/30."""
    e, avisos = importado
    topo = _pav(e, "Topo")
    (vt1,) = [v for v in topo.vigas if v.nome.startswith("VT1")]
    assert (vt1.nome, vt1.b, vt1.h, vt1.pontos) == ("VT1", 0.15, 0.50, [(0.0, 0.0), (2.5, 0.0), (5.0, 0.0)])
    assert vt1.secoes_trecho == [{"trecho": 1, "b": 0.12, "h": 0.30}]
    assert not any("VT1: seção variável" in a for a in avisos)
    # DIS (caso 3): 0,20 tf/m × 9,80665 = 1,96133 kN/m na viga inteira, como permanente
    assert [(c.natureza, c.valor) for c in vt1.cargas] == [("Permanente", pytest.approx(0.20 * FATOR))]


def test_carga_parcial_e_apoio_declarado(importado):
    e, avisos = importado
    topo = _pav(e, "Topo")
    vt2 = next(v for v in topo.vigas if v.nome == "VT2")
    # DIP 4→6 cobre só o primeiro trecho de uma viga sem divisão. Desde o T.1 (D-521) entra como carga com trecho
    # (D-467): nó 4 em (0; 4), nó 6 em (2,5; 4), eixo da VT2 de (0; 4) a (5; 4) → trecho de 0 a 2,5 m;
    # 0,50 tf/m × 9,80665 = 4,903325 kN/m, permanente (caso 3)
    assert [(c.natureza, c.valor, c.trecho) for c in vt2.cargas] == [
        ("Permanente", pytest.approx(0.50 * FATOR), pytest.approx((0.0, 2.5)))]
    vt3 = next(v for v in topo.vigas if v.nome == "VT3")
    ids = {v.nome: v.id for v in topo.vigas}
    assert vt3.apoios == [ids["VT1"], ids["VT2"]]               # 5AVT1 (no pedaço VT1) e 6AVT2
    # o trecho 6→7 (3 mm) foi descartado
    assert vt3.pontos == [(2.5, 0.0), (2.5, 4.0)] and any("VT3: 1 trecho(s) com menos de 1 cm" in a for a in avisos)


def test_lajes_cargas_e_descartes(importado):
    e, avisos = importado
    topo = _pav(e, "Topo")
    # escada (LT3) fora; patamar PAX 1 (LT4) no nível auxiliar 1 desde o K.9a3 (D-112)
    assert [(la.nome, la.nivel_auxiliar) for la in topo.lajes] == [("LT1", 0), ("LT2", 0), ("LT4", 1)]
    lt1, lt2, _lt4 = topo.lajes
    assert (lt1.tipo, lt1.espessura, lt1.rebaixo) == ("Maciça", pytest.approx(0.11), pytest.approx(0.02))
    assert lt1.contorno == [(0.0, 0.0), (2.5, 0.0), (2.5, 4.0), (0.0, 4.0)]
    assert [(c.natureza, c.valor) for c in lt1.cargas] == [("Permanente", pytest.approx(0.10 * FATOR)),
                                                           ("Variável", pytest.approx(0.30 * FATOR))]
    assert (lt2.tipo, lt2.espessura) == ("Nervurada", pytest.approx(0.25))
    # K.3d8a: LNX 6, DNX 60, LSX 10 → intereixo 60 + (6 + 10)/2 = 68 cm; vazio embaixo 68 − 6 = 62, em cima 68 − 10 = 58;
    # capa 5, HN 20. O vazio em (3,75; 2,00) fica na LT2; o de (1,00; 2,00) cai na LT1, maciça: aviso
    n = lt2.nervura
    assert (n.capa, n.forma.altura, n.forma.tipo) == (pytest.approx(0.05), pytest.approx(0.20), "bidirecional")
    assert (n.forma.intereixo_x, n.forma.vazio_inferior_x, n.forma.vazio_superior_x) == pytest.approx((0.68, 0.62, 0.58))
    assert (n.forma.intereixo_y, n.forma.vazio_inferior_y, n.forma.vazio_superior_y) == pytest.approx((0.68, 0.62, 0.58))
    (v,) = n.vazios                                   # ESX 60 = vazio médio da fôrma (62 + 58)/2: inteiro
    assert v.centro == pytest.approx((3.75, 2.0)) and (v.medida_x, v.medida_y) == (0.0, 0.0)
    assert n.peso_enchimento == 0.0
    # CAPITEL em cm, fechado no LDF (último ponto = primeiro): vai para a LT2 sem o ponto repetido, em m
    assert n.capiteis == [[pytest.approx((4.0, 3.0)), pytest.approx((5.0, 3.0)), pytest.approx((5.0, 4.0))]]
    assert lt1.nervura is None
    assert any("vazio de nervura" in a and "(1, 2)" in a for a in avisos)
    assert any("LT3: escada" in a for a in avisos) and not any("LT4" in a for a in avisos)
    assert not any("VT4" in a for a in avisos)                    # importada no nível 1 (K.9a3)
    # DIP na laje (parede sobre a laje, K.4d): carga linear pelos nós 5 (2,50; 0) e 6 (2,50; 4,00), 0,70 tf/m do caso 3
    assert [(c.pontos, c.natureza) for c in lt2.cargas_lineares] == [([(2.5, 0.0), (2.5, 4.0)], "Permanente")]
    assert lt2.cargas_lineares[0].valor == pytest.approx(0.70 * FATOR)
    assert not any("LT2: carga linear na laje" in a for a in avisos)


def test_confere_caso_total(importado):
    """Caso 1 = caso 3 + caso 4: LT1 0,40 = 0,10 + 0,30 confere. Não conferem: LT2 ADI 0,30 ≠ 0,10 + 0,15; VT2 DIP
    0,60 ≠ 0,50; VT1 DIS e LT2 DIP, que estão no caso 3 e faltam no caso 1."""
    _, avisos = importado
    total = sorted(a.split(":")[0] + a[a.index("("):a.index(")") + 1] for a in avisos if "caso 1" in a)
    assert total == ["Topo LT2(ADI)", "Topo LT2(DIP)", "Topo VT1(DIS)", "Topo VT2(DIP)"]


def test_edificio_valido(importado):
    e, _ = importado
    erros = [p for p in validar(Projeto(obra=Obra("Teste"), edificios=[e])) if p.severidade == "erro"]
    assert erros == []
    # VT4 (PAX 1) entra no nível auxiliar (K.9a3); T.1b: a VT1 de seção variável é uma viga só
    assert sum(len(p.vigas) for p in e.pavimentos) == 1 + 4


def test_pax_vira_nivel_auxiliar(importado):
    """K.9a3 (D-112): sem o desnível dado, a altura do lance de escada da planta, LT3 com `LANCE 28.0 18.75 8`
    (piso 28 cm, espelho 18,75 cm, 8 espelhos): 8 × 0,1875 = 1,50 m, com aviso."""
    e, avisos = importado
    topo = _pav(e, "Topo")
    assert [(n.numero, n.desnivel) for n in topo.niveis_auxiliares] == [(1, pytest.approx(1.50))]
    assert {v.nome: v.nivel_auxiliar for v in topo.vigas}["VT4"] == 1
    assert any("Topo: desnível do nível auxiliar 1 (PAX 1) pelos degraus dos lances LT3: 8 × 18.75 cm = 1.500 m" in a
               for a in avisos)


def test_pax_sem_lance_usa_meia_altura():
    """Sem lance de escada na planta: a meia altura da planta de baixo (Base, altura 3,00 → 1,50), com aviso."""
    sem_lance = "\n".join(x for x in TOPO.splitlines() if not x.strip().startswith("LT3"))
    plantas = [PlantaTQS("Topo", "Cobertura", 3.0, 2.0, ler_ldf(sem_lance, FATOR)),
               PlantaTQS("Base", "Fundação", 0.0, 3.0, ler_ldf(BASE, FATOR))]
    e, avisos = edificio_de_ldf("Teste", plantas, 25.0)
    assert [(n.numero, n.desnivel) for n in _pav(e, "Topo").niveis_auxiliares] == [(1, pytest.approx(1.50))]
    assert any("Topo: desnível do nível auxiliar 1 (PAX 1) não informado; adotada a meia altura" in a for a in avisos)


def test_degraus_do_lance():
    from estructo.tqs.ldf import ler_ldf as ler
    lt3 = next(lj for lj in ler(TOPO, FATOR).lajes if lj.nome == "LT3")
    assert lt3.degraus == (pytest.approx(0.28), pytest.approx(0.1875), 8)
    assert next(lj for lj in ler(TOPO, FATOR).lajes if lj.nome == "LT1").degraus is None


def test_pax_com_desnivel_informado():
    plantas = [PlantaTQS("Topo", "Cobertura", 3.0, 2.0, ler_ldf(TOPO, FATOR), niveis_auxiliares={1: 1.25}),
               PlantaTQS("Base", "Fundação", 0.0, 3.0, ler_ldf(BASE, FATOR))]
    e, avisos = edificio_de_ldf("Teste", plantas, 25.0)
    assert [(n.numero, n.desnivel) for n in _pav(e, "Topo").niveis_auxiliares] == [(1, 1.25)]
    assert not any("não informado" in a for a in avisos)


def _ldf(pilares: str, dims: str, vigas: str = "", vdims: str = "", cargas: str = "") -> str:
    return (" 1 0.0, 0.0\n 2 400.0, 0.0\n 3 200.0, 0.0\n 4 400.3, 0.0\n 5 -0.4, 0.0\n"
            .join(["GEOMETRIA\n", vigas + pilares + "FIM\nDIMENSOES\n" + vdims + dims + "FIM\n" + cargas]))


def _plantas(*textos, repeticoes=None):
    repeticoes = repeticoes or [1] * len(textos)
    cota, saida = 0.0, []
    for k, (t, n) in enumerate(zip(textos, repeticoes)):
        saida.append(PlantaTQS(f"N{k}", "Outro", cota, 3.0, ler_ldf(t, FATOR), n))
        cota += 3.0 * n
    return saida


def test_pilar_girado_e_seção_por_lance():
    """PG nasce em N0 (ANG 0, 20 × 40) e chega a N1 e N2 com ANG 90 e 20 × 50, depois 20 × 60.
    Posição e ângulo vêm do primeiro lance (seção de N1): BASE (0,10; 0,25) no meio da seção girada 90° → centro no
    nó (2; 0). Lances (D-590, na planta a que chegam): N1 → 20 × 50, N2 → 20 × 60."""
    n0 = _ldf("  PG 3 NAS\n", "  PG R 20.0/40.0 BASE 10.0,20.0\n")
    n1 = _ldf("  PG 3 CON\n", "  PG R 20.0/50.0 ANG 90.0 BASE 10.0,25.0\n")
    n2 = _ldf("  PG 3 MOR\n", "  PG R 20.0/60.0 ANG 90.0 BASE 10.0,30.0\n")
    e, avisos = edificio_de_ldf("T", _plantas(n0, n1, n2), 25.0)
    (pg,) = e.pilares
    assert (pg.x, pg.y) == pytest.approx((2.0, 0.0)) and pg.angulo == pytest.approx(math.pi / 2)
    assert [(lc.b, lc.h) for lc in pg.lances] == [pytest.approx((0.20, 0.50)), pytest.approx((0.20, 0.60))]
    assert [lc.pavimento_id for lc in pg.lances] == [p.id for p in e.pavimentos[1:3]]
    assert not any("ângulo" in a or "fora do eixo" in a for a in avisos)


def test_avisos_de_angulo_posicao_e_planta_faltando():
    n0 = _ldf("  PG 3 NAS\n", "  PG R 20.0/40.0 BASE 10.0,20.0\n")
    n1 = _ldf("  PG 3 CON\n", "  PG R 20.0/40.0 BASE 10.0,20.0\n")
    n3 = _ldf("  PG 2 MOR\n", "  PG R 20.0/40.0 ANG 90.0 BASE 10.0,20.0\n")
    vazia = _ldf("", "")
    e, avisos = edificio_de_ldf("T", _plantas(n0, n1, vazia, n3), 25.0)
    (pg,) = e.pilares
    # o lance N2 → N3 vem de N3; o N1 → N2 vem de N1, a planta mais próxima abaixo de N2, onde o pilar falta
    assert len(pg.lances) == 3
    assert any("falta em planta intermediária" in a for a in avisos)
    # VI.10d3c (D-1265): 20 × 40 girado 90° em N3 é o retângulo 40 × 20 sem giro; o lance troca b e h e não há aviso
    assert not any("ângulo em N3" in a for a in avisos)
    assert (pg.lances[-1].b, pg.lances[-1].h) == pytest.approx((0.40, 0.20))
    assert any("fora do eixo" in a and "N3" in a for a in avisos)    # nó 2 em x = 4,00 contra x = 2,00


def test_planta_repetida_usa_a_secao_dela_em_todas_as_repeticoes():
    """D-590: N1 repete 2 vezes; os dois lances que chegam às repetições de N1 ficam com a seção de N1 (40) e o que
    chega a N2, com a de N2 (60). Uma seção por planta, como no TQS: não há mais o que avisar."""
    n0 = _ldf("  PG 3 NAS\n", "  PG R 20.0/40.0 BASE 10.0,20.0\n")
    n1 = _ldf("  PG 3 CON\n", "  PG R 20.0/40.0 BASE 10.0,20.0\n")
    n2 = _ldf("  PG 3 MOR\n", "  PG R 20.0/60.0 BASE 10.0,30.0\n")
    e, avisos = edificio_de_ldf("T", _plantas(n0, n1, n2, repeticoes=[1, 2, 1]), 25.0)
    assert [lc.h for lc in e.pilares[0].lances] == pytest.approx([0.40, 0.60])
    assert not any("(repetida) diferente" in a for a in avisos)


def test_pilar_poligonal_na_posicao_exata():
    """Polígono em L de 6 vértices (cm) com o nó no canto: os vértices voltam exatos em coordenadas da planta."""
    poli = "  PL G 0.0,0.0; 40.0,0.0; 40.0,20.0; 20.0,20.0; 20.0,40.0; 0.0,40.0; BASE 0.0,0.0\n"
    e, _ = edificio_de_ldf("T", _plantas(_ldf("  PL 1 NAS\n", poli), _ldf("  PL 1 MOR\n", poli)), 25.0)
    (pl,) = e.pilares
    assert pl.forma == "Poligonal"
    absolutos = [(pl.x + u, pl.y + v) for u, v in pl.lances[0].poligono]
    esperado = [(0.0, 0.0), (0.4, 0.0), (0.4, 0.2), (0.2, 0.2), (0.2, 0.4), (0.0, 0.4)]
    assert [c for p in absolutos for c in p] == pytest.approx([c for p in esperado for c in p])


def test_pilar_poligonal_com_lance_retangular_fica_todo_em_poligono():
    """T.10 (OBRA-1 P18, achado da VI.10: o lance retangular de um pilar poligonal saía sem polígono, K2-SECAO). PL em
    L nas plantas N0 e N1 e retangular 20 × 40 (BASE 0,0, ângulo 0, nó 1 em (0, 0)) na N2. Oráculo à mão: o pilar fica
    poligonal; o lance que chega a N1 tem o L e o que chega a N2 o retângulo (0, 0) (0,2, 0) (0,2, 0,4) (0, 0,4), em
    coordenadas da planta."""
    poli = "  PL G 0.0,0.0; 40.0,0.0; 40.0,20.0; 20.0,20.0; 20.0,40.0; 0.0,40.0; BASE 0.0,0.0\n"
    ret = "  PL R 20.0/40.0 BASE 0.0,0.0\n"
    e, avisos = edificio_de_ldf("T", _plantas(_ldf("  PL 1 NAS\n", poli), _ldf("  PL 1 CON\n", poli),
                                              _ldf("  PL 1 MOR\n", ret)), 25.0)
    (pl,) = e.pilares
    assert pl.forma == "Poligonal" and all(lc.poligono for lc in pl.lances)
    absolutos = [(pl.x + u, pl.y + v) for u, v in pl.lances[-1].poligono]
    esperado = [(0.0, 0.0), (0.2, 0.0), (0.2, 0.4), (0.0, 0.4)]
    assert [c for p in absolutos for c in p] == pytest.approx([c for p in esperado for c in p])
    assert len(pl.lances[0].poligono) == 6
    assert any("PL: formas diferentes entre os lances" in a for a in avisos)


def test_dip_que_cobre_um_pedaco_e_primeiro_trecho_curto():
    """VX: 5 → 1 (4 mm, descartado) → 3 → 2, seções 15/40 (trecho curto), 15/40, 12/30: viga VX 1 → 3 → 2 com o
    trecho 1 (3 → 2) em 12/30. DIP 1 → 3 cobre só o trecho 0: carga em trecho de 0 a 2,00 m (D-467)."""
    t = _ldf("", "", "  VX EIXO 5N 1N 3N 2N\n", "  VX S1 15.0/40.0 S2 15.0/40.0 S3 12.0/30.0\n",
             "CARGAS CASO 3\n  VX DIP 1 3 0.50\nFIM\n")
    e, avisos = edificio_de_ldf("T", _plantas(t), 25.0)
    (vx,) = e.pavimentos[0].vigas
    assert (vx.nome, vx.pontos, vx.b, vx.h) == ("VX", [(0.0, 0.0), (2.0, 0.0), (4.0, 0.0)], 0.15, 0.40)
    assert vx.secoes_trecho == [{"trecho": 1, "b": 0.12, "h": 0.30}]
    assert [(c.valor, c.trecho) for c in vx.cargas] == [(pytest.approx(0.50 * FATOR), (0.0, 2.0))]
    assert any("VX: 1 trecho(s) com menos de 1 cm" in a for a in avisos)


def test_no_repetido_no_eixo_sem_secao():
    """T.1b: como a V312 da OBRA-5 («3RP301 3RV303»): «1N 3N 3N 2N», nó 3 repetido = trecho nulo sem seção no
    LDF; 2 seções para 2 trechos úteis de 2,00 m: 1 → 3 em 19/50 e 3 → 2 em 19/30; empate, fica a primeira."""
    t = _ldf("", "", "  VY EIXO 1N 3N 3N 2N\n", "  VY S1 19.0/50.0 S2 19.0/30.0\n")
    e, avisos = edificio_de_ldf("T", _plantas(t), 25.0)
    (vy,) = e.pavimentos[0].vigas
    assert (vy.b, vy.h, vy.pontos) == (0.19, 0.50, [(0.0, 0.0), (2.0, 0.0), (4.0, 0.0)])
    assert vy.secoes_trecho == [{"trecho": 1, "b": 0.19, "h": 0.30}]
    assert not any("seções para" in a for a in avisos)


def test_avisos_de_cota_apoio_descartado_e_bloco():
    """Base 0 + 3 × 1 ≠ 4 (cota do Topo); VA apoia na VP, que é PAX 1 (outro nível desde o K.9a3); seção sobre o bloco 30 × 30
    diferente da do primeiro lance 20 × 20; NAS sem apoio na planta de cima (PN)."""
    base = _ldf("  PB 1 NAS AP9\n  P9 'B' 1 FUNDACAO\n", "  PB R 30.0/30.0 BASE 15.0,15.0 HFUN 50.0\n"
                "  P9 R 80.0/80.0 BASE 40.0,40.0\n")
    topo = _ldf("  PB 1 CON\n  PN 2 NAS\n", "  PB R 20.0/20.0 BASE 10.0,10.0\n  PN R 20.0/20.0 BASE 10.0,10.0\n",
                "  VP EIXO 1N 3N\n  VA EIXO 3AVP 2N\n", "  VP S1 15.0/40.0 PAX 1\n  VA S1 15.0/40.0\n")
    alto = _ldf("  PB 1 MOR\n  PN 2 MOR\n", "  PB R 20.0/20.0 BASE 10.0,10.0\n  PN R 20.0/20.0 BASE 10.0,10.0\n")
    plantas = [PlantaTQS("Base", "Outro", 0.0, 3.0, ler_ldf(base, FATOR)),
               PlantaTQS("Topo", "Outro", 4.0, 3.0, ler_ldf(topo, FATOR)),
               PlantaTQS("Alto", "Outro", 7.0, 3.0, ler_ldf(alto, FATOR))]
    e, avisos = edificio_de_ldf("T", plantas, 25.0)
    assert any("Base: cota + altura" in a for a in avisos)
    assert any("VA: apoio na VP, que está em outro nível" in a for a in avisos)
    assert any("PB: seção sobre o bloco" in a for a in avisos)
    # T.1b (D-523): PN nasce em Topo no nó 2, ponta da VA: apoio achado como no TQS, a viga (transição), sem aviso
    assert next(p for p in e.pilares if p.nome == "PN").nasce_em == "Viga"
    assert not any("PN: nasce em Topo sem apoio" in a for a in avisos)


def test_apoio_de_nascimento_como_o_tqs():
    """T.1b (D-523), como P201 a P206 da OBRA-5: NAS sem apoio fora da planta mais baixa. PS nasce em N1 sobre o
    PB (mesmo nó, seção do PB em N0 contém o centro) → «Pilar, sapata...»; PL nasce em N1 no meio da laje LQ (nós 1,
    2, 4' e 5') → «Laje»; PZ nasce no nó 3 de N1 sem nada embaixo → «Vinculado no solo», com aviso."""
    n0 = _ldf("  PB 1 NAS\n", "  PB R 30.0/30.0 BASE 15.0,15.0\n")
    n1 = (" 1 0.0, 0.0\n 2 400.0, 0.0\n 3 900.0, 900.0\n 6 400.0, 400.0\n 7 0.0, 400.0\n 8 200.0, 200.0\n"
          .join(["GEOMETRIA\n", "  PB 1 CON\n  PS 1 NAS\n  PL 8 NAS\n  PZ 3 NAS\n"
                 "  LQ GRE AREA 1.0 1 2 6 7 ANG 0.000\nFIM\nDIMENSOES\n"
                 "  PB R 30.0/30.0 BASE 15.0,15.0\n  PS R 20.0/20.0 BASE 10.0,10.0\n"
                 "  PL R 20.0/20.0 BASE 10.0,10.0\n  PZ R 20.0/20.0 BASE 10.0,10.0\n  LQ 10.000\nFIM\n"]))
    n2 = (" 1 0.0, 0.0\n 3 900.0, 900.0\n 8 200.0, 200.0\n"
          .join(["GEOMETRIA\n", "  PB 1 MOR\n  PS 1 MOR\n  PL 8 MOR\n  PZ 3 MOR\nFIM\nDIMENSOES\n"
                 "  PB R 30.0/30.0 BASE 15.0,15.0\n  PS R 20.0/20.0 BASE 10.0,10.0\n"
                 "  PL R 20.0/20.0 BASE 10.0,10.0\n  PZ R 20.0/20.0 BASE 10.0,10.0\nFIM\n"]))
    e, avisos = edificio_de_ldf("T", _plantas(n0, n1, n2), 25.0)
    nasce = {p.nome: p.nasce_em for p in e.pilares}
    assert (nasce["PS"], nasce["PL"], nasce["PZ"]) == ("Pilar, sapata, bloco, tubulão ou cortina", "Laje",
                                                       "Vinculado no solo")
    assert any("PZ: nasce em N1 sem apoio embaixo" in a for a in avisos)
    assert not any("PS: nasce" in a or "PL: nasce" in a for a in avisos)


def test_viga_ficticia_com_desnivel_por_no():
    """T.1b (D-523), como a V904 da OBRA-5: «FIC 2 7», nós com pilar fictício «PF 0 0 19 19 0» e «DFS 340»
    em todos: lida no LDF com os PF e os DFS dos nós."""
    t = ("GEOMETRIA\n 1 0.0, 0.0\n 2 200.0, 0.0\n 3 400.0, 0.0\n"
         "  VF EIXO FIC 2 7    1 PF 0 0 19.00 19.00 0 DFS 340.00    2 N -\n"
         "         DFS 340.00    3 PF 0 0 19.00 19.00 0 DFS 340.00\nFIM\n"
         "DIMENSOES\n  VF S1 19.0/30.0 S2 19.0/30.0\nFIM\n")
    planta = ler_ldf(t, FATOR)
    (vf,) = planta.vigas
    assert vf.ficticia and [(a.no, a.tipo, a.dfs) for a in vf.nos] == [(1, "PF", 3.4), (2, "N", 3.4), (3, "PF", 3.4)]
    assert vf.nos[0].ficticio == (0.0, 0.0, 19.0, 19.0, 0.0)
    # PB.6 (D-1174, docs.tqs.com.br id 3800): a FIC com PF é gerada pelo TQS para o apoio do inclinado no pavimento
    # de baixo; não é importada como viga (antes entrava solta, 19/30 a 3,40 m abaixo da planta, sem apoio)
    e, avisos = edificio_de_ldf("T", _plantas(t), 25.0)
    assert not e.pavimentos[0].vigas
    assert any("VF: viga fictícia (FIC) gerada pelo TQS" in a for a in avisos)


def test_caso_total_inclui_o_peso_proprio_explicito():
    """Caso 1 = 2 + 3 + 4: LQ 0,52 = 0,22 (caso 2) + 0,30 (caso 3): sem aviso."""
    t = _ldf("", "", "", "", "CARGAS CASO 1\n  LQ ADI 0.52\nFIM\nCARGAS CASO 2\n  LQ ADI 0.22\nFIM\n"
             "CARGAS CASO 3\n  LQ ADI 0.30\nFIM\n")
    _, avisos = edificio_de_ldf("T", _plantas(t), 25.0)
    assert not any("caso 1" in a for a in avisos)


ESCADA = """GEOMETRIA
 1 0.0, 0.0
 2 175.0, 0.0
 3 175.0, 100.0
 4 0.0, 100.0
  LE 'E1' GRE LANCE 25.00 17.50 8 AREA 17500.0 -
     INC 175.00 100.00 0.00 140.00 2 1 180.00    1 LIV DFS 140.00    2 -
     LIV DFS 0.00    3 LIV DFS 0.00    4 LIV DFS 140.00 ANG 0.000
FIM
DIMENSOES
  LE 12.000
FIM
CARGAS CASO 3
   LE ADI 0.10
FIM
"""


def test_lance_vira_escada():
    """K.9b2 (D-115): cantos 1 e 4 com DFS 140 (pé, 1,40 abaixo da planta), 2 e 3 com DFS 0 (topo, na planta). Linha de
    subida do meio do pé (0; 0,50) ao meio do topo (1,75; 0,50), largura 1,00, espelho 0,175, piso 0,25 (7 × 0,25 =
    1,75 e 8 × 0,175 = 1,40, fecham), laje 12 cm; ADI 0,10 tf/m² do caso 3 = 0,980665 kN/m² permanente."""
    plantas = [PlantaTQS("Tipo", "Tipo", 3.0, 3.0, ler_ldf(ESCADA, FATOR))]
    e, avisos = edificio_de_ldf("Teste", plantas, 25.0)
    (esc,) = e.pavimentos[0].escadas
    assert esc.nome == "E1"  # T.1: título da laje do lance, como na fôrma do TQS
    assert [c for q in esc.pontos for c in q] == pytest.approx([0.0, 0.5, 1.75, 0.5])
    assert (esc.largura, esc.espelho, esc.piso, esc.espessura) == pytest.approx((1.0, 0.175, 0.25, 0.12))
    assert (esc.desnivel_inicio, esc.desnivel_fim) == pytest.approx((1.40, 0.0))
    assert [(c.natureza, round(c.valor, 6)) for c in esc.cargas] == [("Permanente", 0.980665)]
    assert not any("LE: escada" in a for a in avisos)
    # só o aviso de conforto (Blondel, decisão de 12/11/2026): 2 × 17,5 + 25 = 60 cm, abaixo de 63
    assert [p.mensagem for p in validar(Projeto(obra=Obra("Teste"), edificios=[e])) if "escadas" in p.caminho] == [
        "E1: conforto (Blondel) 2e + p = 60.0 cm, fora de 63 a 65 cm."]


def test_lance_em_trapezio_tem_a_largura_media():
    """D-3872: pé de 1,00 m e topo de 0,92 m: a área do contorno, a que o TQS pesa (GREFOR.LST), é (1,00 + 0,92) / 2 × 1,75. Os meios são (0; 0,50) e
    (1,75; 0,54), e a linha vai na perpendicular aos dois lados, em y = 0,52."""
    trapezio = ESCADA.replace(" 2 175.0, 0.0", " 2 175.0, 8.0")
    e, _ = edificio_de_ldf("Teste", [PlantaTQS("Tipo", "Tipo", 3.0, 3.0, ler_ldf(trapezio, FATOR))], 25.0)
    (esc,) = e.pavimentos[0].escadas
    assert esc.largura == pytest.approx(0.96)
    assert [c for q in esc.pontos for c in q] == pytest.approx([0.0, 0.52, 1.75, 0.52])
    aberto = ESCADA.replace(" 2 175.0, 0.0", " 2 175.0, 20.0")                         # 10 cm em 1,00 m: o lance é mesmo torto
    e, _ = edificio_de_ldf("Teste", [PlantaTQS("Tipo", "Tipo", 3.0, 3.0, ler_ldf(aberto, FATOR))], 25.0)
    assert [c for q in e.pavimentos[0].escadas[0].pontos for c in q] == pytest.approx([0.0, 0.5, 1.75, 0.6])


@pytest.mark.parametrize("segunda, ficam", (
    ("0.18", [0.10]),           # 25 × 0,0875 × cos α (0,8192) = 1,792 kN/m² = 0,1827 tf/m²: os degraus na inclinação
    ("0.22", [0.10]),           # 25 × 0,0875 = 2,188 kN/m² = 0,2231 tf/m²: os degraus na projeção
    ("0.15", [0.10, 0.15]),     # outra carga: fica
    ("0.27", [0.10, 0.27]),
))
def test_parcela_dos_degraus_nao_entra_em_dobro(segunda, ficam):
    """D-3872: o TQS não pesa os degraus do lance; o usuário os lança numa parcela à parte, e o Estructo já os conta no volume."""
    texto = ESCADA.replace("   LE ADI 0.10\n", f"   LE ADI 0.10\n   LE ADI {segunda}\n")
    e, avisos = edificio_de_ldf("Teste", [PlantaTQS("Tipo", "Tipo", 3.0, 3.0, ler_ldf(texto, FATOR))], 25.0)
    (esc,) = e.pavimentos[0].escadas
    assert [c.valor / FATOR for c in esc.cargas] == pytest.approx(ficam, abs=1e-6)
    assert any("peso dos degraus" in a for a in avisos) == (len(ficam) == 1)


def test_parcela_unica_do_tamanho_dos_degraus_fica():
    """Sem outra parcela não dá para saber se é o revestimento: fica, a favor da segurança."""
    e, _ = edificio_de_ldf("Teste", [PlantaTQS("Tipo", "Tipo", 3.0, 3.0, ler_ldf(ESCADA.replace("ADI 0.10", "ADI 0.20"), FATOR))], 25.0)
    assert [c.valor / FATOR for c in e.pavimentos[0].escadas[0].cargas] == pytest.approx([0.20], abs=1e-6)


def test_espelho_real_pelo_desnivel():
    """T.1b (D-523): LANCE com 7 espelhos nominais de 17,5 cm e desnível 140 cm (DFS): o TQS recalcula o espelho real,
    140 / 7 = 20,0 cm (caso da E1 da OBRA-5: 19 espelhos em 340 cm = 17,89 cm), com aviso."""
    sete = ESCADA.replace("LANCE 25.00 17.50 8", "LANCE 25.00 17.50 7")
    plantas = [PlantaTQS("Tipo", "Tipo", 3.0, 3.0, ler_ldf(sete, FATOR))]
    e, avisos = edificio_de_ldf("Teste", plantas, 25.0)
    (esc,) = e.pavimentos[0].escadas
    assert esc.espelho == pytest.approx(0.20)
    assert any("E1: espelho 20.00 cm pelo desnível (nominal do lance 17.50 cm)" in a for a in avisos)


def test_lance_sem_dfs_fica_fora():
    sem = ESCADA.replace(" DFS 140.00", "").replace(" DFS 0.00", "")
    plantas = [PlantaTQS("Tipo", "Tipo", 3.0, 3.0, ler_ldf(sem, FATOR))]
    e, avisos = edificio_de_ldf("Teste", plantas, 25.0)
    assert not e.pavimentos[0].escadas
    assert any("LE: escada (LANCE/INC) não importada: contorno sem quatro vértices com DFS" in a for a in avisos)


def test_rampa_inc_sem_lance_vira_laje_da_grelha():
    """VI.10d9b (D-1673): laje «INC» sem «LANCE» é rampa (OBRA-4 L8005 'R5', PAX -1, DFS 262 → 0). O TQS a põe na grelha
    como laje plana em projeção (GREFOR.LST da OBRA-4: área 81,76 m² entre faces, PP 40,88 tf = 81,76 × 0,20 × 2,5, sem
    1/cos α). Aqui: a laje entra no nível da planta (não no PAX -1), contorno em planta 1,75 × 1,00, espessura 12 cm, com
    a carga ADI e um aviso; nenhuma escada."""
    rampa = ESCADA.replace("LE 'E1' GRE LANCE 25.00 17.50 8 AREA", "LE 'R1' GRE AREA").replace(
        "LE 12.000", "LE 12.000 PAX -1 LARM 1 1").replace("LIV ", "")       # na OBRA-4 os lados apoiam nas vigas inclinadas
    plantas = [PlantaTQS("Tipo", "Tipo", 3.0, 3.0, ler_ldf(rampa, FATOR))]
    e, avisos = edificio_de_ldf("Teste", plantas, 25.0)
    pav = e.pavimentos[0]
    assert not pav.escadas
    (laje,) = pav.lajes
    assert laje.nome == "LE" and laje.espessura == pytest.approx(0.12)
    assert laje.nivel_auxiliar == 0 and laje.rebaixo == pytest.approx(0.0)
    assert [c for q in sorted(laje.contorno) for c in q] == pytest.approx([0.0, 0.0, 0.0, 1.0, 1.75, 0.0, 1.75, 1.0])
    assert [(c.natureza, round(c.valor, 6)) for c in laje.cargas] == [("Permanente", 0.980665)]
    assert any("LE: rampa (INC sem LANCE) importada como laje plana na grelha" in a for a in avisos)
    assert not any("LE: escada" in a or "PAX -1" in a for a in avisos)


def test_ponta_livre_do_balanco_b_da_v26():
    """T.4g: o LDF do TQS V26 marca a ponta livre do balanço com «B» (EST-ENC-T: «V4 EIXO 10B 3AV1 … 11 B», com a
    continuação «-» na linha de baixo). Lida como «N» (sem apoio): VX com 3 nós, ponta livre, pilar PA e ponta livre."""
    texto = """GEOMETRIA
 1 0.0, 0.0
 2 150.0, 0.0
 3 640.0, 0.0
  VX EIXO 1B 2PA -
        3 B
  PA 2 MOR
FIM
DIMENSOES
  VX S1 19.0/30.0 S2 19.0/50.0 TOR 100.00
  PA R 19.000/30.000 BASE 9.500000,15.000000
FIM
"""
    (vx,) = ler_ldf(texto, FATOR).vigas
    assert [(a.tipo, a.ref) for a in vx.nos] == [("N", ""), ("P", "PA"), ("N", "")]


TOPO_DESNIVEL = """GEOMETRIA
 1 0.0, 0.0
 2 500.0, 0.0
 3 500.0, 400.0
 4 0.0, 400.0
  VD1 EIXO 1PA 2PB
  VD2 EIXO 1PA 4N
  VD3 EIXO 2PB 3N
  PA 1 MOR
  PB 2 MOR
FIM
DIMENSOES
  VD1 S1 15.0/40.0 DFS 50.0 TOR 100.00
  VD2 S1 15.0/40.0 DFS 30.0 TOR 100.00
  VD3 S1 15.0/40.0 DFS -20.0 TOR 100.00
  PA R 20.000/20.000 BASE 10.000000,10.000000
  PB R 20.000/20.000 BASE 10.000000,10.000000
FIM
"""


def test_topo_do_pilar_acompanha_o_desnivel_das_vigas():
    """T.10h (Eng. Rodrigo, 05/12/2026, OBRA-3): o pilar termina no topo mais alto das vigas que chegam nele.
    PA morre no Topo com VD1 (DFS 50) e VD2 (DFS 30), as duas rebaixadas: topo no da VD2, 0,30 abaixo da planta
    (`desnivel_topo` = 0,30). PB com VD1 (DFS 50) e VD3 (DFS −20, acima da planta): topo no da VD3, −0,20."""
    plantas = [PlantaTQS("Topo", "Cobertura", 3.0, 2.0, ler_ldf(TOPO_DESNIVEL, FATOR)),
               PlantaTQS("Base", "Fundação", 0.0, 3.0, ler_ldf(BASE, FATOR))]
    e, avisos = edificio_de_ldf("Teste", plantas, 25.0)
    topo = {p.nome: p.desnivel_topo for p in e.pilares}
    assert topo == {"PA": pytest.approx(0.30), "PB": pytest.approx(-0.20)}
    assert any("Topo PA: topo do pilar" in a and "-30 cm" in a for a in avisos)
    assert any("Topo PB: topo do pilar" in a and "+20 cm" in a for a in avisos)


def test_topo_do_pilar_sem_desnivel_fica_na_planta(importado):
    """Contraprova: no Topo do LDF de teste a VT1 (sem DFS) chega no PA e no PB → topo na planta."""
    e, avisos = importado
    assert [p.desnivel_topo for p in e.pilares] == [0.0, 0.0]
    assert not any("(T.10h)" in a for a in avisos)


def test_viga_faixa_do_tqs_marcada():
    """T.10 (D-1017): «FAI» no DIMENSOES (V901 100/30 «FAI FLE 0.50» da OBRA-3) marca a viga faixa; sem FAI, não."""
    texto = TOPO_DESNIVEL.replace("VD1 S1 15.0/40.0 DFS 50.0 TOR 100.00", "VD1 S1 100.0/30.0 FAI FLE 0.50")
    plantas = [PlantaTQS("Topo", "Cobertura", 3.0, 2.0, ler_ldf(texto, FATOR)),
               PlantaTQS("Base", "Fundação", 0.0, 3.0, ler_ldf(BASE, FATOR))]
    e, _avisos = edificio_de_ldf("Teste", plantas, 25.0)
    vigas = {v.nome: v for p in e.pavimentos for v in p.vigas}
    assert vigas["VD1"].viga_faixa and vigas["VD1"].b == pytest.approx(1.0)
    assert not vigas["VD2"].viga_faixa


def test_viga_faixa_recebe_a_carga_das_lajes_vizinhas():
    """T.10k (D-1017, escolha do Eng. Rodrigo 05/12/2026: «Aplicar, com aviso»): VT3 (x = 2,50 m, entre LT1 e LT2) como
    faixa 100/30. Oráculo à mão (ADI do LDF de teste, tf/m²): LT1 permanente 0,10 e variável 0,30; LT2 0,10 e 0,15.
    Meia largura de cada lado: cargas por área de valor/2 → permanente 0,05 + 0,05, variável 0,15 + 0,075; linear na
    faixa (× b = 1,00): permanente 0,10 tf/m, variável 0,225 tf/m."""
    texto = TOPO.replace("VT3 S1 15.0/45.0 S2 15.0/45.0 TOR 100.00", "VT3 S1 100.0/30.0 S2 100.0/30.0 FAI FLE 0.50")
    plantas = [PlantaTQS("Topo", "Cobertura", 3.0, 2.0, ler_ldf(texto, FATOR)),
               PlantaTQS("Base", "Fundação", 0.0, 3.0, ler_ldf(BASE, FATOR))]
    e, avisos = edificio_de_ldf("Teste", plantas, 25.0)
    vt3 = next(v for v in _pav(e, "Topo").vigas if v.nome == "VT3")
    faixa = [c for c in vt3.cargas if c.por_area]
    assert {(c.natureza, c.origem["faixa_da_laje"], round(c.valor / FATOR, 6)) for c in faixa} == {
        ("Permanente", "LT1", 0.05), ("Permanente", "LT2", 0.05), ("Variável", "LT1", 0.15),
        ("Variável", "LT2", 0.075)}
    perm = sum(el.carga_linear_da_viga(c, vt3) for c in faixa if c.natureza == "Permanente")
    assert perm / FATOR == pytest.approx(0.10)
    assert all(c.trecho is None for c in faixa)
    assert any("Topo VT3: viga faixa com a carga das lajes LT1, LT2" in a for a in avisos)


def test_buraco_do_ldf_vira_furo_na_laje():
    """T.10f (OBRA-2 02-COBERTURA: «BURACO 1822.66,1422.36; 1782.66,1422.36; …; NVD 206», furo de 40 × 40 com o X na
    camada BURACO da FOR0004 e as cotas «40»): vira abertura «Furo em laje» na laje que contém o centro dele; o furo
    fora das lajes fica de fora com aviso. Oráculo: o quadrado de 20 × 40 cm em x 100–120, y 50–90 → centro (1,10;
    0,70) m, dentro da LT1 (x 0–2,5); o de x 600 está fora do edifício."""
    texto = TOPO.replace("CAPITEL", "BURACO  120.0,90.0; 100.0,90.0; -\n   100.0,50.0; 120.0,50.0; -\n"
                         "   120.0,90.0;  NVD 206\nBURACO  620.0,90.0; 600.0,90.0; 600.0,50.0; 620.0,90.0;  NVD 206\n"
                         "CAPITEL", 1)
    e, avisos = edificio_de_ldf("T", [PlantaTQS("Topo", "Cobertura", 3.0, 2.0, ler_ldf(texto, FATOR))], 25.0)
    pav = _pav(e, "Topo")
    (f1,) = pav.aberturas
    lt1 = next(lj for lj in pav.lajes if lj.nome == "LT1")
    assert (f1.nome, f1.tipo, f1.laje_id) == ("F1", "Furo em laje", lt1.id)
    assert not f1.pelos_nos                                      # D-2934: por coordenadas, as bordas dividem a malha da nervurada
    assert sorted((round(x, 6), round(y, 6)) for x, y in f1.contorno) == [(1.0, 0.5), (1.0, 0.9), (1.2, 0.5),
                                                                          (1.2, 0.9)]
    assert any("fora das lajes" in a for a in avisos)


def test_buraco_pelos_nos_da_geometria_vira_furo_na_laje():
    """D-2051 (OBRA-7, 08-TIPO-03: «Buracos ficticios - laje dentro de laje», «BURACO 5; 54; 55; 6; 5; NVD -1», o poço
    dentro do pilar em U): o buraco dado pelos números dos nós vira o mesmo furo que o dado por coordenadas. Oráculo
    (manual): nós 9 (0,50; 1,00), 10 (1,50; 1,00), 11 (1,50; 3,00) e 12 (0,50; 3,00) → retângulo de x 0,5–1,5 m e
    y 1–3 m, centro (1,00; 2,00), dentro da LT1 (x 0–2,5)."""
    texto = TOPO.replace(" 8 0.0, 200.0\n", " 8 0.0, 200.0\n 9 50.0, 100.0\n 10 150.0, 100.0\n 11 150.0, 300.0\n"
                         " 12 50.0, 300.0\n", 1)
    texto = texto.replace("CAPITEL", "  BURACO      9;    10;    11;    12;     9;  NVD -1\nCAPITEL", 1)
    planta = ler_ldf(texto, FATOR)
    assert not planta.avisos
    assert [tuple(round(v, 6) for v in q) for q in planta.buracos[0]] == [(0.5, 1.0), (1.5, 1.0), (1.5, 3.0),
                                                                           (0.5, 3.0)]
    e, _avisos = edificio_de_ldf("T", [PlantaTQS("Topo", "Cobertura", 3.0, 2.0, planta)], 25.0)
    pav = _pav(e, "Topo")
    (f1,) = pav.aberturas
    assert f1.laje_id == next(lj for lj in pav.lajes if lj.nome == "LT1").id
    assert f1.pelos_nos                                          # D-2934: o buraco fictício não divide a malha


def test_buraco_ficticio_recorta_a_laje_de_fora_e_nao_a_de_dentro():
    """D-2051: «laje dentro de laje» — o buraco com o contorno da laje de dentro recorta a de fora. Oráculo: buraco nos
    nós 1, 5, 8 (o triângulo da LT4, que também está dentro da LT1): o furo vai para a LT1, não para a LT4."""
    texto = TOPO.replace("CAPITEL", "  BURACO      1;     5;     8;     1;  NVD -1\nCAPITEL", 1)
    e, _avisos = edificio_de_ldf("T", [PlantaTQS("Topo", "Cobertura", 3.0, 2.0, ler_ldf(texto, FATOR))], 25.0)
    pav = _pav(e, "Topo")
    (f1,) = pav.aberturas
    assert f1.laje_id == next(lj for lj in pav.lajes if lj.nome == "LT1").id


def test_parede_girada_90_entre_lances_troca_b_e_h():
    """VI.10d3c (OBRA-4 P20, D-1265, texto inventado no mesmo formato): parede «R 25/100 ANG 90» nas plantas de baixo
    e «R 100/19» sem ângulo em cima. Nos dois casos os 100 cm estão ao longo de x (TQS: b em x, h em y, ANG gira).
    O Estructo guarda um ângulo por pilar (o do 1º lance, 90°): com b × h = 0,25 × 1,00 girado 90°, 1,00 fica em x.
    O lance de cima tem de ser 0,19 × 1,00 (b e h trocados) para os 100 cm continuarem em x; antes ficava 1,00 × 0,19 e
    a parede girava. Outro ângulo (45°): desde a D-2401 o pilar vai como poligonal, cada lance com o seu contorno."""
    n0 = _ldf("  PW 3 NAS\n", "  PW R 25.0/100.0 ANG 90.0 BASE 12.5,50.0\n")
    n1 = _ldf("  PW 3 CON\n", "  PW R 25.0/100.0 ANG 90.0 BASE 12.5,50.0\n")
    n2 = _ldf("  PW 3 MOR\n", "  PW R 100.0/19.0 BASE 50.0,9.5\n")
    e, avisos = edificio_de_ldf("T", _plantas(n0, n1, n2), 25.0)
    (pw,) = e.pilares
    assert pw.angulo == pytest.approx(math.pi / 2)
    assert [(lc.b, lc.h) for lc in pw.lances] == [pytest.approx((0.25, 1.00)), pytest.approx((0.19, 1.00))]
    assert not any("ângulo" in a for a in avisos)
    n2b = _ldf("  PW 3 MOR\n", "  PW R 100.0/19.0 ANG 45.0 BASE 50.0,9.5\n")
    e2, avisos = edificio_de_ldf("T", _plantas(n0, n1, n2b), 25.0)
    assert e2.pilares[0].forma == "Poligonal" and any("girada em N2" in a for a in avisos)


def test_secao_girada_so_nas_plantas_de_cima_vira_poligonal():
    """VI.11d2b (D-2401, texto inventado no formato do EST-OP-TRANS-5, P3): «R 30/50» a 0° em N0 e N1 e a 30° em N2.
    O Estructo tem um ângulo por pilar; antes ficava o do 1º lance (0°) com aviso e o lance de N2 saía sem giro.
    Agora o pilar é «Poligonal» e cada lance leva o contorno da planta dele. Oráculo à mão (cm, nó 3 em (200; 0),
    BASE no centro): o lance de N2 é o retângulo 30 × 50 girado 30° anti-horário, cantos (±15; ±25) girados:
    (−15; −25) → (−15·cos30 + 25·sen30; −15·sen30 − 25·cos30) = (−0,490; −29,151), e o reconhecimento da seção
    (D-2061) devolve retângulo 30 × 50 a 30°; o de N1 é 30 × 50 a 0°."""
    n0 = _ldf("  PR 3 NAS\n", "  PR R 30.0/50.0 BASE 15.0,25.0\n")
    n1 = _ldf("  PR 3 CON\n", "  PR R 30.0/50.0 BASE 15.0,25.0\n")
    n2 = _ldf("  PR 3 MOR\n", "  PR R 30.0/50.0 ANG 30.0 BASE 15.0,25.0\n")
    e, avisos = edificio_de_ldf("T", _plantas(n0, n1, n2), 25.0)
    (pr,) = e.pilares
    assert pr.forma == "Poligonal" and pr.angulo == 0.0 and (pr.x, pr.y) == pytest.approx((2.0, 0.0))
    assert any("girada em N2" in a and "D-2401" in a for a in avisos)
    assert not any("o Estructo tem um ângulo por pilar" in a for a in avisos)
    baixo, cima = pr.lances
    assert all(lc.poligono for lc in (baixo, cima))
    assert min(cima.poligono, key=lambda q: (q[1], q[0])) == pytest.approx((-0.0049038, -0.2915064), abs=1e-6)
    from estructo.pilares.poligono_equivalente import reconhecer
    r1, r2 = reconhecer(baixo.poligono), reconhecer(cima.poligono)
    assert r1.forma == r2.forma == "retangular"
    assert sorted((r2.b, r2.h)) == pytest.approx([0.30, 0.50])
    assert r1.angulo % 90.0 == pytest.approx(0.0, abs=1e-6) and r2.angulo % 90.0 == pytest.approx(30.0, abs=1e-6)


def test_secao_que_diminui_com_canto_fixo_vira_insercao_no_canto():
    """VI.10d3c (OBRA-4 P12, D-1266, texto inventado no mesmo formato): a seção diminui com o canto de x e y mínimos
    fixo. Cálculo à mão, em cm, com o nó 3 em (200; 0) nas três plantas (canto = nó − BASE, ângulo 0):
    - N0/N1: «R 180/30 BASE 90,15» → canto (110; −15), x de 110 a 290, y de −15 a 15, centro (200; 0);
    - N2: «R 150/25 BASE 90,15» → canto (110; −15), x de 110 a 260, y de −15 a 10, centro (185; −2,5).
    Antes o lance de cima ficava centrado em (200; 0) (x de 125 a 275) com o aviso «fora do eixo»; agora o pilar tem
    inserção no Canto 1 em (110; −15) e os dois lances saem no lugar do TQS. Seção que só se desloca (sem canto comum)
    continua no eixo do primeiro, com o aviso."""
    n0 = _ldf("  PK 3 NAS\n", "  PK R 180.0/30.0 BASE 90.0,15.0\n")
    n1 = _ldf("  PK 3 CON\n", "  PK R 180.0/30.0 BASE 90.0,15.0\n")
    n2 = _ldf("  PK 3 MOR\n", "  PK R 150.0/25.0 BASE 90.0,15.0\n")
    e, avisos = edificio_de_ldf("T", _plantas(n0, n1, n2), 25.0)
    (pk,) = e.pilares
    assert pk.insercao == "Canto 1" and (pk.x, pk.y) == pytest.approx((1.10, -0.15))
    assert [(lc.b, lc.h) for lc in pk.lances] == [pytest.approx((1.80, 0.30)), pytest.approx((1.50, 0.25))]
    assert not any("fora do eixo" in a for a in avisos)
    from estructo.geometria.solidos import contorno_do_pilar
    xs = [x for x, _ in contorno_do_pilar(pk, pk.lances[1])]
    ys = [y for _, y in contorno_do_pilar(pk, pk.lances[1])]
    assert (min(xs), max(xs), min(ys), max(ys)) == pytest.approx((1.10, 2.60, -0.15, 0.10))
    # sem canto comum (seção deslocada inteira): fica no eixo do primeiro, com o aviso
    n2b = _ldf("  PK 3 MOR\n", "  PK R 150.0/25.0 BASE 50.0,15.0\n")
    e, avisos = edificio_de_ldf("T", _plantas(n0, n1, n2b), 25.0)
    assert e.pilares[0].insercao == "Centro" and any("fora do eixo" in a for a in avisos)


def test_viga_protendida_do_tqs_marcada():
    """OBRA-3 R02 (09/12/2026, D-1338): «PROTENDIDA» no fim do DIMENSOES (V901 'VP101' «S1 120.0/30.0 … FAI FLE 0.50 VOL
    … PROTENDIDA») marca a viga protendida; com «FAI», a faixa protendida; sem a palavra, não."""
    texto = TOPO_DESNIVEL.replace("VD1 S1 15.0/40.0 DFS 50.0 TOR 100.00",
                                  "VD1 S1 120.0/30.0 FAI FLE 0.50 VOL 95542.87 2866286.15 PROTENDIDA")
    plantas = [PlantaTQS("Topo", "Cobertura", 3.0, 2.0, ler_ldf(texto, FATOR)),
               PlantaTQS("Base", "Fundação", 0.0, 3.0, ler_ldf(BASE, FATOR))]
    e, _avisos = edificio_de_ldf("Teste", plantas, 25.0)
    vigas = {v.nome: v for p in e.pavimentos for v in p.vigas}
    assert vigas["VD1"].protensao == "Viga faixa protendida"
    assert vigas["VD2"].protensao == "Não"
    texto = TOPO_DESNIVEL.replace("VD1 S1 15.0/40.0 DFS 50.0 TOR 100.00", "VD1 S1 26.0/50.0 VOL 1.0 2.0 PROTENDIDA")
    e, _avisos = edificio_de_ldf("Teste", [PlantaTQS("Topo", "Cobertura", 3.0, 2.0, ler_ldf(texto, FATOR)),
                                           PlantaTQS("Base", "Fundação", 0.0, 3.0, ler_ldf(BASE, FATOR))], 25.0)
    assert {v.nome: v.protensao for p in e.pavimentos for v in p.vigas}["VD1"] == "Viga protendida"


def test_dsc_1_vira_inercia_a_torcao_aproximada_d1553():
    """D-1553: «DSC 1» (inércia à torção laminar do TQS, com as faixas em «LAMINAS») → «Inércia à torção aproximada»;
    sem a palavra, o pilar fica «Não»."""
    lam = ("     LAMINAS 1 2\n          0.0,0.0; 19.0,0.0; 19.0,60.0; 0.0,60.0; 0.0,0.0;\n"
           "          0.0,60.0; 19.0,60.0; 19.0,120.0; 0.0,120.0; 0.0,60.0;\n")
    n0 = _ldf("  PG 3 NAS\n  PH 1 NAS\n", "  PG R 19.0/120.0 BASE 9.5,60.0 DSC 1\n" + lam
              + "  PH R 19.0/120.0 BASE 9.5,60.0\n")
    n1 = _ldf("  PG 3 MOR\n  PH 1 MOR\n", "  PG R 19.0/120.0 BASE 9.5,60.0 DSC 1\n" + lam
              + "  PH R 19.0/120.0 BASE 9.5,60.0\n")
    e, _avisos = edificio_de_ldf("T", _plantas(n0, n1), 25.0)
    por_nome = {p.nome: p for p in e.pilares}
    assert por_nome["PG"].pilar_parede == "Inércia à torção aproximada"
    assert por_nome["PH"].pilar_parede == "Não"
    (lc,) = por_nome["PG"].lances
    assert [len(r) for r in lc.faixas_torcao] == [4, 4]            # fechamento repetido fora
    assert lc.faixas_torcao[1][2] == pytest.approx((0.19, 1.20))     # relativas ao 1.º vértice
    assert por_nome["PH"].lances[0].faixas_torcao is None


def _lt2_com_blocos(dn: float, bloco: float, passo: float):
    """A LT2 do TOPO (4 m em y, de 2,5 a 5,0 m em x) com o NERV «LN 12,5; DN `dn`; LS 17,5» e 3 × 3 blocos lançados."""
    blocos = "".join(f"VNERV {280.0 + i * passo:.1f}, {80.0 + j * passo:.1f} ANG 0.0 ESX {bloco:.1f} ESY {bloco:.1f} NVD 208\n"
                     for i in range(3) for j in range(3))
    velho = "VNERV 375.0, 200.0 ANG 0.0 ESX 60.0 ESY 60.0 NVD 208\n"
    assert velho in TOPO
    texto = TOPO.replace(velho, blocos)
    for d in ("X", "Y"):
        texto = texto.replace(f"LN{d} 6.00 DN{d} 60.00 LS{d} 10.00", f"LN{d} 12.50 DN{d} {dn:.2f} LS{d} 17.50")
    plantas = [PlantaTQS("Topo", "Cobertura", 3.0, 2.0, ler_ldf(texto, FATOR)),
               PlantaTQS("Base", "Fundação", 0.0, 3.0, ler_ldf(BASE, FATOR))]
    e, _ = edificio_de_ldf("Teste", plantas, 25.0)
    return next(lj for lj in _pav(e, "Topo").lajes if lj.nome == "LT2").nervura


@pytest.mark.parametrize("bloco, passo, intereixo, inteiros", [
    (47.0, 62.0, 0.62, 9),       # OBRA-7: o bloco lançado (47) e o passo (62) fecham com a nervura de 15 = (12,5 + 17,5)/2
    (46.0, 61.0, 0.61, 9),       # NERV e blocos iguais: nada muda
    (47.0, 61.0, 0.61, 0),       # medida e passo que não fecham (47 + 15 ≠ 61): fica o NERV, os vazios com a medida deles
])
def test_intereixo_da_nervurada_pelos_blocos_lancados(bloco, passo, intereixo, inteiros):
    """D-2933. Oráculo: LDF e FOR0010MSE.GRE do TQS V22 da OBRA-7 (conferidos à mão): NERV com DNX = 46 (intereixo
    12,5/2 + 46 + 17,5/2 = 61 cm), VNERV de 47 × 47 a cada 62 cm, e a malha do .GRE com as linhas de nervura a cada 0,62 m,
    larguras de 0,15 (nervura) e 0,47 (maciço)."""
    n = _lt2_com_blocos(46.0, bloco, passo)
    f = n.forma
    assert (f.intereixo_x, f.intereixo_y) == pytest.approx((intereixo, intereixo))
    # nervura de 12,5 embaixo e 17,5 em cima nas duas leituras
    assert f.intereixo_x - f.vazio_inferior_x == pytest.approx(0.125)
    assert f.intereixo_x - f.vazio_superior_x == pytest.approx(0.175)
    assert len(n.vazios) == 9 and sum(1 for v in n.vazios if not v.medida_x and not v.medida_y) == inteiros


def test_marca_de_transicao_do_ldf():
    """D-2994: «TRANSIC» nas dimensões (V1, V5, V6 e V8 da TRANS-5) é a viga de transição «sim» do TQS, «Sempre» no Estructo; sem a
    marca, pela geometria."""
    base = "VD1 S1 15.0/40.0 DFS 50.0 TOR 100.00"
    assert base in TOPO_DESNIVEL
    for texto, esperado in ((TOPO_DESNIVEL, "Pela geometria"),
                            (TOPO_DESNIVEL.replace(base, "VD1 S1 15.0/40.0 TRANSIC VOL 21844.00 1310640.00"), "Sempre")):
        e, _avisos = edificio_de_ldf("T", _plantas(texto), 25.0)
        assert next(v for p in e.pavimentos for v in p.vigas if v.nome == "VD1").transicao == esperado
