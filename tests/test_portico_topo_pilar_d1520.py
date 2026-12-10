"""D-1520 (VI.5, FERNANDO, 10/12/2026): o topo do pilar no pórtico espacial.

O pórtico do Estructo subia o pilar até o topo da viga mais alta que chega nele (T.10h, `Pilar.desnivel_topo`); o TQS
não faz isso. Oráculo: o pórtico do TQS V22 do FERNANDO (ESPACIAL/FOR0001.POR, lido nó a nó, PORFOR.LST para a barra
de cada pilar):
- P206 morre na Cobertura (planta 7,30) com as vigas DFS −70 chegando nele e sem «DFT» no LDF: a barra 921 vai do nó
  653 (z 4,08) ao 855 (z 7,30, a planta), e as vigas da planta (barras 961 e 1215) ligam no nó 855, a 7,30.
- P102 morre na Superior (planta 4,08) com «DFT 25.000» no LDF: a barra 330 vai do nó 138 (0,45) ao 304 (3,83 =
  4,08 − 0,25), e as vigas V205 (DFS −10) e V210 (DFS 15), com os nós na planta (4,08), ligam no 304 (barras 376, 377).
- P101 morre na Superior com a V210 (DFS 15) e sem «DFT»: a barra 329 termina em 4,08, a planta.
Ou seja: só o rebaixo próprio do pilar (DFT) desce o topo no pórtico; o DFS das vigas não mexe no topo.

O caso de teste é o LDF da T.10h (`TOPO_DESNIVEL`): PA com as vigas rebaixadas (desnível automático 0,30) e PB com a
VD3 levantada (−0,20); planta a 3,00."""
import pytest
from test_importar_ldf import BASE, FATOR, TOPO_DESNIVEL

from estructo.analitico import portico
from estructo.modelo import Projeto
from estructo.tqs.importar_ldf import PlantaTQS, edificio_de_ldf
from estructo.tqs.ldf import ler_ldf

COTA_TOPO = 3.0


def _edificio():
    plantas = [PlantaTQS("Topo", "Cobertura", COTA_TOPO, 2.0, ler_ldf(TOPO_DESNIVEL, FATOR)),
               PlantaTQS("Base", "Fundação", 0.0, 3.0, ler_ldf(BASE, FATOR))]
    e, _avisos = edificio_de_ldf("Teste", plantas, 25.0)
    return e


def _topos(e):
    """{nome do pilar: cota do nó mais alto das barras do pilar} no pórtico gerado."""
    snap = portico.gerar(Projeto(edificios=[e]), e)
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
