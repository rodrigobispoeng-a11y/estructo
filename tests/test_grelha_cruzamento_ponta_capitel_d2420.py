"""D-2420 (21/12/2026, FOR0003M.GRE do TQS V25 do modelo de geometria VI.11c, Piso 1, capitéis de 1,80 do P6 e do P7;
dados só no material privado).

Na laje lisa nervurada, o pilar sem viga no meio da laje (K.3d5b) tira o nó dos cruzamentos a até 5 cm da face, fora
do pilar (D-1071). No capitel o TQS só tira o que cai na própria ponta plastificada de 1 cm:
- P6 (30 × 60, faces y = 5,70 e 6,30): a linha x = 5,9525 atravessa o pilar e cruza a y = 5,69525 a 0,5 cm da face,
  dentro da ponta: o .GRE não tem nó ali (só o da face, nó 360 em (5,9525; 5,70));
- P7 (30 × 60 girado 45°): a linha y = 6,0 entra no pilar em x = 11,788 (ponta 11,778 → 11,788) e cruza a x = 11,74275
  4,5 cm antes da face; a y = 5,69525 entra em x = 12,093 e cruza a x = 12,0475 4,5 cm antes. O .GRE tem os dois nós
  (628 em (11,7427; 6,0) e 627 em (12,0475; 5,6953)), com as barras das duas linhas chegando a eles.
Sem esses dois nós o bloco do P7 (dez barras RIGID ao centroide) girava em torno de y e não de x: momento da grelha no
P7, PP, (5,10; 6,59) kN·m × (6,95; 5,62) do TQS, e o do lance 1 caía todo no eixo forte (|M| eixo menor 0,22 × 2,84).
Critério `grelha_cruzamento_ponta_capitel` (1, como o TQS; 0 tira o nó até 5 cm, como antes).

Caso: o Piso 1 do modelo de geometria montado pelo Estructo (`tools/obra_padrao_geo_tqs.py`), sem o TQS.
"""
import pytest

from estructo import criterios as cr
from estructo.modelo import Criterio
from tests.test_grelha_pavimento import _gerar
from tools.obra_padrao_geo_tqs import projeto_geometria


def _grelha(valor):
    proj = projeto_geometria()
    ed = proj.edificios[0]
    pav = next(p for p in ed.pavimentos if p.nome == "Piso 1")
    if valor is not None:
        proj.criterios.append(Criterio("grelha_cruzamento_ponta_capitel", valor, "edifício", ed.id))
    s = _gerar(proj, ed, pav)
    assert s.erros == []
    return s


def _barras_no_ponto(s, x, y, tol=1e-3):
    """Direções ('x' ao longo de x, 'y' ao longo de y) das barras de laje que chegam ao ponto (x, y)."""
    ids = {n.id for n in s.nos if abs(n.x - x) <= tol and abs(n.y - y) <= tol}
    saida = set()
    for b in s.barras:
        if b.tipo == "grelha_laje" and {b.no_i, b.no_j} & ids:
            a, c = s.no(b.no_i), s.no(b.no_j)
            saida.add("x" if abs(a.y - c.y) < 1e-6 else "y")
    return saida


@pytest.fixture(scope="module")
def grelhas():
    return {v: _grelha(v) for v in (0.0, None)}


def test_criterio_no_catalogo_ligado_por_padrao():
    d = cr.POR_CHAVE["grelha_cruzamento_ponta_capitel"]
    assert d.padrao == 1.0 and (d.minimo, d.maximo) == (0.0, 1.0)


def test_no_capitel_o_cruzamento_alem_da_ponta_guarda_o_no(grelhas):
    s = grelhas[None]
    assert _barras_no_ponto(s, 11.74275, 6.0) == {"x", "y"}
    assert _barras_no_ponto(s, 12.0475, 5.69525) == {"x", "y"}


def test_cruzamento_dentro_da_ponta_segue_sem_no(grelhas):
    s = grelhas[None]
    assert _barras_no_ponto(s, 5.9525, 5.69525, tol=1e-4) == set()
    assert _barras_no_ponto(s, 5.9525, 6.30475, tol=1e-4) == set()


def test_com_o_criterio_desligado_os_nos_saem(grelhas):
    s = grelhas[0.0]
    assert _barras_no_ponto(s, 11.74275, 6.0) == set()
    assert _barras_no_ponto(s, 12.0475, 5.69525) == set()
