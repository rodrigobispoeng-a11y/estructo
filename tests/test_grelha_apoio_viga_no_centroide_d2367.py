"""D-2367 (VI.11c, 20/12/2026): com a malha dentro do pilar (D-2125) e a D-2124 ligadas, a face da linha que atravessa
o pilar vai ao apoio da viga quando ele está NO centroide (viga pelo eixo do pilar): um apoio só, como o nó 376 do P3 no
FOR0003M.GRE do Piso 1 do modelo-padrão de geometria especial (TQS V25; laje lisa nervurada com a V1 de borda pelo eixo
do P3 40 × 40: as faces x = 11,80 e 12,20 da linha y = 0,182 vão por RIGID ao nó 376 em (12,00; 0,00), o único apoio).
Antes, um nó novo no mesmo ponto, com mola própria, dividia a reação do pilar em dois apoios coincidentes.

Caso montado à mão: o da D-2125 (nervurada 3,90 × 3,90, nervuras a cada 0,65, as quatro células do centro sem fôrma)
com o P5 0,20 × 0,60 em (1,95; 2,10) (faces x = 1,85 e 2,05, y = 1,80 a 2,40) e a V5 em y = 2,10, de borda a borda,
pelo eixo do P5. A nervura y = 1,95, paralela à V5 e 0,15 abaixo dela, atravessa o P5 de x = 1,85 a 2,05: esperado as
duas faces por elo rígido ao nó da V5 em (1,95; 2,10) e um só vínculo nesse ponto, o da viga (G7)."""
import pytest

from estructo.modelo import Criterio
from estructo.modelo import elementos as el
from tests.test_grelha_malha_dentro_do_pilar_d2125 import LADO, _caso, _elos_ao
from tests.test_grelha_pavimento import _gerar

pytestmark = pytest.mark.usefixtures("linha_na_face_antes_d2304")


def test_face_vai_ao_apoio_da_viga_no_centroide_um_apoio_so():
    proj, ed, cob, p5 = _caso(True)
    p5.y = 2.10
    cob.vigas.append(el.Viga("V5", b=0.15, h=0.50, pontos=[(0.0, 2.10), (LADO, 2.10)]))
    proj.criterios.append(Criterio("grelha_laje_cruza_viga_no_pilar", 1.0, "edifício", ed.id))
    s = _gerar(proj, ed, cob)
    assert s.erros == []
    nos = {n.id: n for n in s.nos}
    no_centro = [v for v in s.vinculos
                 if abs(nos[v.no].x - 1.95) < 1e-6 and abs(nos[v.no].y - 2.10) < 1e-6]
    assert len(no_centro) == 1
    assert any(o.motivo == "apoio_viga_grelha" for o in no_centro[0].origem)
    for face in ((1.85, 1.95), (2.05, 1.95)):
        elos = _elos_ao(s, face, (1.95, 2.10))
        assert elos and all(no_centro[0].no in (x.no_i, x.no_j) for x in elos), face
