"""K.3d5j (D-1077, decisão do Eng. Rodrigo de 30/11/2026, «Copiar o TQS por critério»): a nervura cujo eixo coincide
com a borda de um furo leva, com o critério de validação `grelha_carga_capitel_tqs`, só a carga que o TQS V26 deixa
nas duas meias nervuras em que ele a parte.

Oráculo (conta à mão): carga de G de uma nervura do Piso 2 do edifício de teste = 0,20 tf/m² × 9,80665 × intereixo/2
(0,30 m, grelha bidirecional) = 0,588 kN/m; no .GRE do TQS (FOR0004M.GRE), as duas meias nervuras da linha y = 2,0
(seção 7) têm 0,059 kN/m cada, 0,118 kN/m no par. Linhas partidas: y = 2,0 e y = 2,6 (bordas do furo 2,0–2,6) e
x = 17,5 (borda do shaft 16,0–17,5); a nervura de y = 1,4 fica como está.
"""
import pytest

from estructo.analitico import grelha
from estructo.modelo import Criterio
from tools.edificio_teste_tqs import projeto_teste


pytestmark = pytest.mark.usefixtures("padroes_antes_da_d2240_modulo")   # D-2240: oráculos com os padrões de antes


def _g_por_barra(ligado: bool):
    proj = projeto_teste("nunca", parte2=True, horizontais=False)
    ed = proj.edificios[0]
    proj.criterios.append(Criterio("grelha_carga_capitel_tqs", 1.0 if ligado else 0.0, "edifício", ed.id))
    pav = next(p for p in ed.pavimentos if p.nome == "Piso 2")
    g = grelha.carregada(proj, ed, *next(x for x in grelha.grelhas_da_transferencia(ed) if x[0] == pav.id))
    nos, barras = {n.id: n for n in g.nos}, {b.id: b for b in g.barras}
    out = {}
    for c in g.cargas:
        if c.caso != "Permanente" or getattr(c, "barra_id", None) not in barras:
            continue
        b = barras[c.barra_id]
        a, e = nos[b.no_i], nos[b.no_j]
        chave = tuple(sorted(((round(a.x, 3), round(a.y, 3)), (round(e.x, 3), round(e.y, 3)))))
        out[chave] = out.get(chave, 0.0) - c.q[2]
    return out


@pytest.fixture(scope="module")
def cargas(padroes_antes_da_d2240_modulo):
    return _g_por_barra(False), _g_por_barra(True)


NERVURA = 0.20 * 9.80665 * 0.30           # 0,588 kN/m
PAR_TQS = 2 * 0.059                       # 0,118 kN/m


@pytest.mark.parametrize("barra", [((6.1, 2.0), (6.7, 2.0)), ((6.1, 2.6), (6.7, 2.6)), ((17.5, 1.4), (17.5, 2.0))])
def test_nervura_na_borda_do_furo_leva_a_carga_do_tqs(cargas, barra):
    fisico, tqs = cargas
    # a carga física da barra é a da nervura com a área corrigida da laje (D-59, até −1 %); o critério a multiplica
    # pela razão medida no .GRE
    assert fisico[barra] == pytest.approx(NERVURA, rel=1e-2)
    assert tqs[barra] == pytest.approx(fisico[barra] * PAR_TQS / 0.588, rel=1e-9)


def test_nervura_fora_da_borda_nao_muda(cargas):
    fisico, tqs = cargas
    barra = ((6.1, 1.4), (6.7, 1.4))
    assert tqs[barra] == pytest.approx(fisico[barra], rel=1e-9) == pytest.approx(NERVURA, rel=1e-2)
