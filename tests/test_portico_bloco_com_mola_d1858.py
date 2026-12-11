"""VI.10b3h3 (D-1858, OBRA-8 00-TOPO-FUND): bloco de dois ou mais pilares com a mola vertical do TQS («ELA TZ k»).

Oráculo 1, o FOR0001.POR do TQS (OBRA-8, rodada de 11/11/2026; números só na pasta privada): o bloco «0013» (P8005,
R 390/240, «ELA TZ 331626.000», com o P5 e o P6) é o nó 5 no centro do contorno, na cota da base dos pilares, com
RESTRICOES «EEERRR» e UZ = 331600 (o k do LDF arredondado); as barras 99 (P5) e 100 (P6) saem dele com o offset rígido
até o eixo de cada pilar (P6: 1,13 m em x). Não há outro nó do bloco com vínculo. O mesmo nos blocos 0014 (P8 e P9),
0016 (P15 e P16) e B4 (P4 e P403).

Caso: o B1 do teste T.1c (R 135/60, 2 estacas) com «ELA TZ 221084.000» (tf/m), centrado em x = 20 cm, com o PA em
x = 0 e o PB em x = 40 cm (20/20, de 0 a 3 m). Esperado: um vínculo só, no centro do bloco (0,20; 0), com UZ em mola
k = 221084 × 9,80665 kN/m; as barras dos pilares com o offset (∓0,20; 0; 0) no nó do bloco.

Oráculo 2, à mão (estática e mola): no topo do PA, 300 kN para baixo e 10 kN em +X; no topo do PB, 100 kN para baixo.
Com os giros X e Y do nó do bloco presos (critério padrão) e os trechos rígidos até os pilares, o bloco só translada:
- recalque do bloco = (300 + 100)/k (mola em série com nada: os pilares são o caminho da carga até o nó);
- ação do PA na fundação: N = 300, Vx = 10, My = 10 × 3,0 = 30 kN·m (o mesmo sinal do teste S.4a, «comprime o lado
  +x»); ação do PB: N = 100 e o resto nulo (o PB só translada com o bloco);
- fechamento pela reação do nó do bloco (equilíbrio do conjunto, momentos no centro c = (0,20; 0; 0), M = r × F):
  RZ = 400, RX = −10 e RY = −Σ(r × F)_y = −[(3 · 10 − (−0,20)(−300)) + (0 − 0,20 · (−100))] = −(−30 + 20) = 10."""
from dataclasses import replace

import pytest

from estructo.analitico import combinacoes as cm
from estructo.analitico import contrato as ct
from estructo.analitico import portico
from estructo.fundacoes.blocos import cargas as cb
from estructo.modelo import Obra, Projeto
from estructo.tqs.importar_ldf import PlantaTQS, edificio_de_ldf
from estructo.tqs.ldf import ler_ldf
from estructo.unidades import KN_POR_TF

DADOS_B1 = "FUNDACAO 1 0 0.0 0.0 0 135.00 60.00 50.00 2 0 25.00 5.00 75.00 0.00 30.00 800.00 0.000 1.950 0.405"
K_TF = 221084.0
C1 = cm.CombinacaoAnalise("C1", cb.ELU, (("Lateral", 1.0),))


def _edificio(ela: str = f"ELA TZ {K_TF:.3f}", dois: bool = True, dfs: str = ""):
    pb_geo = "  PB 2 NAS AP9001\n" if dois else ""
    pb_dim = "  PB R 20.000/20.000 BASE 10.000000,10.000000 HFUN 45.000\n" if dois else ""
    base = ("GEOMETRIA\n 1 0.0, 0.0\n 2 40.0, 0.0\n 3 20.0, 0.0\n  PA 1 NAS AP9001\n" + pb_geo +
            "  P9001 'B1' 3 FUNDACAO RPA\nFIM\nDIMENSOES\n"
            "  PA R 20.000/20.000 BASE 10.000000,10.000000 HFUN 45.000\n" + pb_dim +
            f"  P9001 R 135.000/60.000 BASE 67.500000,30.000000 {dfs}EMCONTSOL {ela} {DADOS_B1}\nFIM\n")
    topo = ("GEOMETRIA\n 1 0.0, 0.0\n 2 40.0, 0.0\n  PA 1 MOR\n" + ("  PB 2 MOR\n" if dois else "") +
            "FIM\nDIMENSOES\n  PA R 20.000/20.000 BASE 10.000000,10.000000\n" + pb_dim.replace(" HFUN 45.000", "") +
            "FIM\n")
    plantas = [PlantaTQS("Fundacao", "Fundação", 0.0, 3.0, ler_ldf(base, 9.80665)),
               PlantaTQS("Tipo", "Tipo", 3.0, 3.0, ler_ldf(topo, 9.80665))]
    e, avisos = edificio_de_ldf("T", plantas, 25.0)
    return e, avisos


def test_importacao_poe_a_mola_no_bloco_e_nao_nos_pilares():
    e, avisos = _edificio()
    pil = {p.nome: p for p in e.pilares}
    bloco = next(b for p in e.pavimentos for b in p.blocos)
    assert bloco.mola_vertical == pytest.approx(K_TF * KN_POR_TF)
    assert pil["PA"].mola_base_vertical is None and pil["PB"].mola_base_vertical is None
    assert any("D-1858" in a and "2 pilares" in a for a in avisos)
    assert not any("não montado" in a for a in avisos)


def test_bloco_de_um_pilar_continua_com_a_mola_no_pilar():
    e, _avisos = _edificio(dois=False)
    bloco = next(b for p in e.pavimentos for b in p.blocos)
    assert bloco.mola_vertical is None
    assert e.pilares[0].mola_base_vertical == pytest.approx(K_TF * KN_POR_TF)


def _snap():
    e, _avisos = _edificio()
    proj = Projeto(obra=Obra("D1858"), edificios=[e])
    return e, portico.gerar(proj, e)


def test_portico_tem_um_no_so_do_bloco_com_a_mola_e_offsets_ate_os_pilares():
    e, s = _snap()
    pil = {p.nome: p for p in e.pilares}
    assert len(s.vinculos) == 1
    v = s.vinculos[0]
    n = s.no(v.no)
    assert (n.x, n.y, n.z) == pytest.approx((0.20, 0.0, 0.0), abs=1e-9)
    assert dict(v.molas)["UZ"] == pytest.approx(K_TF * KN_POR_TF)
    assert v.restricoes[2] is False and v.restricoes[3] and v.restricoes[4]      # «EEERRR»: giros X e Y presos
    assert {o.motivo for o in v.origem} == {"base_bloco", "base_pilar_bloco"}
    assert {o.elemento_id for o in v.origem if o.motivo == "base_pilar_bloco"} == {pil["PA"].id, pil["PB"].id}
    offs = {o.id: o for o in s.offsets}
    for nome, dx in (("PA", -0.20), ("PB", +0.20)):
        b = next(b for b in s.barras if b.origem[0].elemento_id == pil[nome].id)
        assert b.no_i == v.no and b.offset_j is None
        assert offs[b.offset_i].vetor == pytest.approx((dx, 0.0, 0.0), abs=1e-9)
        assert s.no(b.no_j).z == pytest.approx(3.0)


def test_recalque_do_bloco_e_acao_de_cada_pilar_a_mao():
    e, s = _snap()
    pil = {p.nome: p for p in e.pilares}
    barra = {nome: next(b for b in s.barras if b.origem[0].elemento_id == pil[nome].id) for nome in ("PA", "PB")}
    s = ct.com_hash(replace(s, casos=(ct.CasoAnalise("Lateral", "ELS", "teste"),), cargas=(), cargas_concentradas=(
        ct.CargaConcentrada("P1", "Lateral", barra["PA"].id, 3.0, (10.0, 0.0, -300.0), (0.0, 0.0, 0.0), ()),
        ct.CargaConcentrada("P2", "Lateral", barra["PB"].id, 3.0, (0.0, 0.0, -100.0), (0.0, 0.0, 0.0), ()))))
    r = cm.resolver_casos(s)
    k = K_TF * KN_POR_TF
    no = s.vinculos[0].no
    assert r["Lateral"].deslocamentos[no][2] == pytest.approx(-400.0 / k, rel=1e-6)
    acao = cm.acoes_na_fundacao(s, r, [C1])["C1"]
    a, b = acao[pil["PA"].id], acao[pil["PB"].id]
    assert (a.N, a.Vx, a.Vy, a.Mx, a.My, a.T) == pytest.approx((300.0, 10.0, 0.0, 0.0, 30.0, 0.0), abs=1e-6)
    assert (b.N, b.Vx, b.Vy, b.Mx, b.My, b.T) == pytest.approx((100.0, 0.0, 0.0, 0.0, 0.0, 0.0), abs=1e-6)
    # fechamento: a reação do nó do bloco é a soma das ações levadas ao centro (braços de ∓0,20 m em x)
    reac = r["Lateral"].reacoes[no]
    assert reac[2] == pytest.approx(400.0, rel=1e-9) and reac[0] == pytest.approx(-10.0, rel=1e-9)
    assert reac[4] == pytest.approx(10.0, abs=1e-6)


def test_sem_ela_cada_pilar_tem_o_seu_apoio():
    e, _avisos = _edificio(ela="")
    s = portico.gerar(Projeto(obra=Obra("D1858"), edificios=[e]), e)
    assert len(s.vinculos) == 2
    assert all(v.origem[0].motivo == "base_pilar" for v in s.vinculos)


def test_bloco_rebaixado_tem_o_no_no_topo_dele_e_os_pilares_descem_ate_la():
    """D-1859 (OBRA-8, FOR0001.POR: o bloco 0014, «DFS 130», é o nó 7 em −1,90, 1,30 m abaixo dos nós dos P8 e P9 na
    planta, em −0,60, e as barras 102 e 104 dos pilares vão de um ao outro com o offset no bloco). Aqui, DFS 30: o nó
    do bloco em z = −0,30 e cada pilar com a barra de −0,30 a 0 (offset no bloco) e a de 0 a 3."""
    e, _avisos = _edificio(dfs="DFS 30.000 ")
    s = portico.gerar(Projeto(obra=Obra("D1859"), edificios=[e]), e)
    pil = {p.nome: p for p in e.pilares}
    assert len(s.vinculos) == 1
    n = s.no(s.vinculos[0].no)
    assert (n.x, n.y, n.z) == pytest.approx((0.20, 0.0, -0.30), abs=1e-9)
    for nome, x in (("PA", 0.0), ("PB", 0.40)):
        bs = sorted((b for b in s.barras if b.origem[0].elemento_id == pil[nome].id), key=lambda b: s.no(b.no_i).z)
        assert [(round(s.no(b.no_i).z, 6), round(s.no(b.no_j).z, 6)) for b in bs] == [(-0.30, 0.0), (0.0, 3.0)]
        assert bs[0].no_i == s.vinculos[0].no and bs[0].offset_i is not None
        assert (s.no(bs[0].no_j).x, s.no(bs[0].no_j).y) == pytest.approx((x, 0.0), abs=1e-9)
