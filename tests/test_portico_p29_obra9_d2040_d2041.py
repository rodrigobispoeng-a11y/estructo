"""D-2040 e D-2041 (VI.5, OBRA-9, 11/12/2026): o P29 da Superior contra o pórtico do TQS V22 em Modelo VI.

Oráculo: o pórtico do TQS V22 da OBRA-9 (ESPACIAL/FOR0001.POR e .RSX, caso 6 «- VTN», pasta privada).

D-2040 — a V216 (19/50, sem «TOR» na viga) tem no LDF «S1 19.0/60.0 DFS -10.00 INE 0.0 5.00 0.00 1 1»: inércia
própria só no trecho P29–P20, divisor à torção 5 (torção própria, «e» = 1). No .POR as 20 barras desse trecho têm a
seção 43 (19 × 60) com o 7.º campo = 5,0 (o divisor à torção; as outras vigas sem «TOR» têm 100, os pilares 100). O
pórtico do Estructo usava o divisor da viga inteira (100 dos critérios): a torção da V216 ao longo do trecho ficava em
torno de 0,4 kN·m contra 2 a 5 kN·m do TQS (barras 575–594) e 7,6 no P29. Com os divisores do trecho as 832 barras de
viga da obra que casam com o .POR têm o mesmo divisor à torção do TQS (antes, 113 diferentes: V216 e as vigas fundas
V304–V315 da Cobertura, «INE … 6.00 … 1 1»).

D-2041 — a V207 termina dentro do P29 (30 × 19, centro x = 19,476) no canto com a V216, no eixo dela (x = 19,531,
5,5 cm além do centro). No .POR a última barra da V207 (437) vai de 19,200 ao nó 402 em 19,476 — a projeção do
centro — e liga ao pilar pela P1 perpendicular (438) e o trecho rígido 439; a V216 sai do nó do pilar (300) com o
offset de 0,055 m (barra 574). O Estructo levava a ponta da V207 ao vértice desenhado (19,531), com o mesmo offset da
V216. Nas obras OBRA-9 e OBRA-10, das pontas que a regra move, 47 têm nó do TQS na projeção do centro.

Efeito medido (|M| dos pilares × caso VTN, mediana/média): OBRA-9 3,4/6,5 % → 3,9/5,8 % (P29 topo do lance de baixo
9,8 → 8,3 × TQS 8,7 kN·m); OBRA-10 3,2/6,4 → 3,2/6,1 %.

Casos (cálculo à mão):
1. Fundação 0, Piso 1 a 3 m; P1 (0; 0) 20 × 20, P2 (4; 0) 30 × 20; VA 19/70 de (0; 0) a (4,055; 0), ponta 5,5 cm além
   do centro do P2, dentro dele (faces x = 3,85 e 4,15). Trecho rígido nulo (a face fica a 0,15 do centro, menos que
   0,3·h = 0,21), como no TQS. Esperado: a ponta da VA no P2 em x = 4,000, braço (0; 0) (antes: 4,055). Contraprova: com `portico_apoio_ponta_no_centro` 0, volta a 4,055; a ponta que acaba antes do centro
   (3,95) fica no vértice (projeção fora do trecho, sem conferência no TQS). As duas contraprovas desligam a D-2030
   (`portico_trecho_rigido_face_retangular` 0): com ela a ponta dentro do retangular vai a face + 0,3·h, aqui além do
   centro, então ao centro (4,000), como a V102 no P1 do .POR da OBRA-2.
2. A mesma VA com dois trechos (pontos (0; 0), (2; 0), (4; 0)) e «INE» só no trecho 0 com divisor à torção 5: as barras
   do trecho 0 ficam com 1/5 na torção e as do trecho 1 com 1/100 (o dos critérios). «e» = 2 (torção dos critérios)
   não muda nada; o divisor à flexão «c» > 0 entra na flexão vertical. Com `portico_inercia_do_trecho` 0, tudo 1/100."""
import pytest

from estructo.analitico import portico
from estructo.modelo import Criterio, Edificio, Pavimento, Projeto
from estructo.modelo import elementos as el
from test_portico_viga_cobre_pilar_d1525 import _pilar, _topo_do_pilar


def _edificio(pontos, secoes_trecho=None):
    ed = Edificio("D-2040", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                      Pavimento("Piso 1", 3.0, 3.0, "Cobertura")])
    fund, piso = ed.pavimentos
    _pilar(ed, "P1", 0.0, 0.0, fund, fund)
    p2 = _pilar(ed, "P2", 4.0, 0.0, fund, fund)
    for lc in p2.lances:
        lc.b, lc.h = 0.30, 0.20
    va = el.Viga("VA", b=0.19, h=0.70, pontos=pontos)
    va.secoes_trecho = list(secoes_trecho or [])
    piso.vigas.append(va)
    return ed, p2


def _gerar(ed, **crit):
    proj = Projeto(edificios=[ed])
    proj.criterios = [Criterio(k, float(v), "edifício", ed.id) for k, v in crit.items()]
    return portico.gerar(proj, ed)


def _pontas_no_p2(pontos, **crit):
    ed, p2 = _edificio(pontos)
    snap = _gerar(ed, **crit)
    topo = _topo_do_pilar(snap, p2)
    offs = {o.id: o for o in snap.offsets}
    saida = []
    for b in snap.barras:
        if not b.origem or b.origem[0].motivo != "trecho_viga":
            continue
        for no, off in ((b.no_i, b.offset_i), (b.no_j, b.offset_j)):
            if no == topo.id:
                v = offs[off].vetor if off else (0.0, 0.0, 0.0)
                saida.append((topo.x + v[0], topo.y + v[1]))
    return saida


def test_ponta_dentro_do_pilar_apoia_na_projecao_do_centro():
    pontas = _pontas_no_p2([(0.0, 0.0), (4.055, 0.0)])
    assert len(pontas) == 1
    assert pontas[0][0] == pytest.approx(4.0, abs=1e-9)
    assert pontas[0][1] == pytest.approx(0.0, abs=1e-9)


def test_criterio_desligado_volta_ao_vertice():
    pontas = _pontas_no_p2([(0.0, 0.0), (4.055, 0.0)], portico_apoio_ponta_no_centro=0,
                           portico_trecho_rigido_face_retangular=0)      # sem a D-2030 (face + 0,3·h → centro)
    assert pontas and pontas[0][0] == pytest.approx(4.055, abs=1e-9)


def test_ponta_antes_do_centro_fica_no_vertice():
    pontas = _pontas_no_p2([(0.0, 0.0), (3.95, 0.0)], portico_trecho_rigido_face_retangular=0)
    assert pontas and pontas[0][0] == pytest.approx(3.95, abs=1e-9)


def test_ponta_no_comeco_da_viga_tambem():
    pontas = _pontas_no_p2([(4.055, 0.0), (0.0, 0.0)])
    assert len(pontas) == 1 and pontas[0][0] == pytest.approx(4.0, abs=1e-9)


def _divisores(ine, **crit):
    """{trecho: (1/divisor à flexão vertical, 1/divisor à torção)} das barras da VA no ELS."""
    trecho = [{"trecho": 0, "b": 0.19, "h": 0.70, "inercia": ine}]
    ed, _p2 = _edificio([(0.0, 0.0), (2.0, 0.0), (4.0, 0.0)], trecho)
    snap = _gerar(ed, **crit)
    nos = {n.id: n for n in snap.nos}
    saida = {}
    for b in snap.barras:
        if not b.origem or b.origem[0].motivo != "trecho_viga":
            continue
        meio = (nos[b.no_i].x + nos[b.no_j].x) / 2
        _ax, fy, _fz, fj = dict(b.modificadores)["ELS"]
        saida.setdefault(0 if meio < 2.0 else 1, set()).add((round(fy, 9), round(fj, 9)))
    return saida


INE_TORCAO_5 = {"mesa": True, "mesa_max": 0.0, "mesa_fixa": 0.0, "torcao_propria": True, "divisor_torcao": 5.0,
                "divisor_flexao": 0.0, "cpt": False}


def test_trecho_com_inercia_propria_usa_o_divisor_dele_na_torcao():
    d = _divisores(INE_TORCAO_5)
    assert d[0] == {(1.0, 0.2)}
    assert d[1] == {(1.0, 0.01)}


def test_torcao_dos_criterios_e_flexao_do_trecho():
    d = _divisores(dict(INE_TORCAO_5, torcao_propria=False, divisor_flexao=2.0))
    assert d[0] == {(0.5, 0.01)}
    assert d[1] == {(1.0, 0.01)}


def test_criterio_desligado_usa_a_viga_inteira():
    d = _divisores(INE_TORCAO_5, portico_inercia_do_trecho=0)
    assert d[0] == {(1.0, 0.01)} and d[1] == {(1.0, 0.01)}


def test_inercia_do_trecho_pela_abscissa():
    v = el.Viga("VB", b=0.19, h=0.5, pontos=[(0.0, 0.0), (2.0, 0.0), (5.0, 0.0)])
    assert el.inercia_do_trecho(v, 1.0) is None
    v.secoes_trecho = [{"trecho": 1, "b": 0.19, "h": 0.6, "inercia": INE_TORCAO_5}]
    assert el.inercia_do_trecho(v, 1.0) is None
    assert el.inercia_do_trecho(v, 3.0)["divisor_torcao"] == 5.0
    assert el.inercia_do_trecho(v, 9.0)["divisor_torcao"] == 5.0   # além do fim: o último trecho
