"""D-1520 (VI.5, OBRA-9, 10/12/2026): o topo do pilar no pórtico espacial.

O pórtico do Estructo subia o pilar até o topo da viga mais alta que chega nele (T.10h, `Pilar.desnivel_topo`); o TQS
não faz isso. Oráculo: o pórtico do TQS V22 do OBRA-9 (ESPACIAL/FOR0001.POR, lido nó a nó, PORFOR.LST para a barra
de cada pilar):
- P206 morre na Cobertura (planta 7,30) com as vigas DFS −70 chegando nele e sem «DFT» no LDF: a barra 921 vai do nó
  653 (z 4,08) ao 855 (z 7,30, a planta), e as vigas da planta (barras 961 e 1215) ligam no nó 855, a 7,30.
- P102 morre na Superior (planta 4,08) com «DFT 25.000» no LDF: a barra 330 vai do nó 138 (0,45) ao 304 (3,83 =
  4,08 − 0,25), e as vigas V205 (DFS −10) e V210 (DFS 15), com os nós na planta (4,08), ligam no 304 (barras 376, 377).
- P101 morre na Superior com a V210 (DFS 15) e sem «DFT»: a barra 329 termina em 4,08, a planta.
Ou seja: só o rebaixo próprio do pilar (DFT) desce o topo no pórtico; o DFS das vigas não mexe no topo, e os nós das
vigas ficam na planta (D-1521: a viga que chega ao pilar com topo na planta vai ao pórtico sem o DFS, com os nós no
meio da alma como uma viga da planta, z = 3,00 − 0,40/2 = 2,80; a ligação ao nó do pilar fica com o braço h/2).

O caso de teste é o LDF da T.10h (`TOPO_DESNIVEL`): PA com as vigas rebaixadas (desnível automático 0,30) e PB com a
VD3 levantada (−0,20); planta a 3,00."""
import pytest
from test_importar_ldf import BASE, FATOR, TOPO_DESNIVEL

from estructo.analitico import portico
from estructo.modelo import Criterio, Projeto
from estructo.tqs.importar_ldf import PlantaTQS, edificio_de_ldf
from estructo.tqs.ldf import ler_ldf

COTA_TOPO = 3.0


def _edificio():
    plantas = [PlantaTQS("Topo", "Cobertura", COTA_TOPO, 2.0, ler_ldf(TOPO_DESNIVEL, FATOR)),
               PlantaTQS("Base", "Fundação", 0.0, 3.0, ler_ldf(BASE, FATOR))]
    e, _avisos = edificio_de_ldf("Teste", plantas, 25.0)
    return e


def _topos(e, com_dfs=False):
    """{nome do pilar: cota do nó mais alto das barras do pilar} no pórtico gerado. `com_dfs`: critério
    `portico_vigas_com_dfs` = 1 (regra anterior à D-1555, a barra da viga desce o DFS)."""
    # D-1662: o braço rígido vertical da ligação (h/2) só existe com o eixo da viga no centroide
    proj = Projeto(edificios=[e], criterios=[Criterio("portico_viga_no_plano_do_piso", 0.0, "edifício", e.id)])
    if com_dfs:
        proj.criterios.append(Criterio("portico_vigas_com_dfs", 1.0, "edifício", e.id))
    snap = portico.gerar(proj, e)
    assert not snap.erros
    nomes = {p.id: p.nome for p in e.pilares}
    z = {n.id: n.z for n in snap.nos}
    topo: dict[str, float] = {}
    for b in snap.barras:
        o = b.origem[0] if b.origem else None
        if o is None or o.motivo != "lance_pilar" or o.elemento_id not in nomes:
            continue
        nome = nomes[o.elemento_id]
        topo[nome] = max(topo.get(nome, -1e9), z[b.no_i], z[b.no_j])
    return topo, snap


def test_topo_que_so_acompanha_as_vigas_fica_na_planta():
    """P206 e P101 do TQS: com o desnível só das vigas (0,30 e −0,20 da T.10h), o pilar termina na planta (3,00)."""
    e = _edificio()
    assert {p.nome: round(p.desnivel_topo, 2) for p in e.pilares} == {"PA": 0.30, "PB": -0.20}
    topo, snap = _topos(e)
    assert topo == {"PA": pytest.approx(COTA_TOPO), "PB": pytest.approx(COTA_TOPO)}
    avisos = [d for d in snap.diagnosticos if d.codigo == "K2-TOPO-PLANTA"]
    assert len(avisos) == 2


def test_rebaixo_proprio_desce_o_topo():
    """P102 do TQS («DFT 25»): o rebaixo próprio, diferente do topo pelas vigas, desce o nó do topo (3,00 − 0,25)."""
    e = _edificio()
    pa = next(p for p in e.pilares if p.nome == "PA")
    pa.desnivel_topo = 0.25            # o automático seria 0,30 (VD2 DFS 30)
    topo, _snap = _topos(e)
    assert topo["PA"] == pytest.approx(COTA_TOPO - 0.25)
    assert topo["PB"] == pytest.approx(COTA_TOPO)


def test_vigas_ligam_no_no_do_topo():
    """As vigas da planta continuam apoiadas no pilar (nó do topo na planta): nenhuma viga sem apoio no pilar."""
    e = _edificio()
    _topo, snap = _topos(e)
    assert not any(d.codigo.startswith("K2-APOIO") for d in snap.diagnosticos if d.gravidade == "erro")


def test_vigas_que_chegam_ao_topo_na_planta_vao_sem_o_dfs():
    """D-1521: VD1 (DFS 50), VD2 (DFS 30) e VD3 (DFS −20), 15/40, chegam ao PA e ao PB, que ficam com o topo na planta:
    nós das vigas a 3,00 − 0,20 = 2,80 (antes 2,30, 2,50 e 3,00) e o braço rígido da ligação ao pilar só vertical de
    h/2 = 0,20 (antes até DFS + h/2 = 0,70)."""
    e = _edificio()
    _topo, snap = _topos(e)
    vigas = {v.id: v.nome for pav in e.pavimentos for v in pav.vigas}
    nos_viga = [n for n in snap.nos if n.origem and n.origem[0].elemento_id in vigas]
    assert nos_viga
    assert all(n.z == pytest.approx(COTA_TOPO - 0.20) for n in nos_viga)
    ligacoes = [o for o in snap.offsets if o.motivo == "ligacao_viga_pilar"]
    assert ligacoes
    assert all(abs(o.vetor[2]) == pytest.approx(0.20, abs=1e-9) for o in ligacoes)


def test_vigas_com_dfs_sem_pilar_na_planta_continuam_com_o_dfs():
    """Contraprova da D-1521 com o critério `portico_vigas_com_dfs` = 1 (desde a D-1555 o padrão é a viga na planta,
    como o TQS): com o rebaixo próprio (PA 0,25 e PB 0,10, diferentes do topo pelas vigas) nenhum pilar fica com o
    topo na planta e as vigas seguem com o DFS (VD2 a 3,00 − 0,30 − 0,20 = 2,50)."""
    e = _edificio()
    for p in e.pilares:
        p.desnivel_topo = 0.25 if p.nome == "PA" else 0.10
    _topo, snap = _topos(e, com_dfs=True)
    vd2 = next(v.id for pav in e.pavimentos for v in pav.vigas if v.nome == "VD2")
    zs = [n.z for n in snap.nos if n.origem and n.origem[0].elemento_id == vd2]
    assert zs and all(z == pytest.approx(COTA_TOPO - 0.50) for z in zs)
