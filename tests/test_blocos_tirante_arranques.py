"""Q.9c4: ancoragem do tirante entre as bases dos arranques (NBR 6118:2023, 9.3.1, 9.4.2.4 e 9.4.2.5).
Oráculo: conta à mão no teste."""
import pytest

from estructo.fundacoes.blocos import bielas as bt
from estructo.fundacoes.blocos import nos as vn
from estructo.fundacoes.blocos.contrato import Bloco, Carregamento, Esforcos, Estaca, PilarNoBloco, retangulo


def _bloco():
    """2,4 × 2,4 × 0,9, quatro estacas ø0,4 em (±0,75; ±0,75), pilar 0,6 × 0,6 no centro, C25, c = 5 cm."""
    est = tuple(Estaca(f"E{i}", x, y, 0.40) for i, (x, y) in
                enumerate([(-0.75, -0.75), (0.75, -0.75), (0.75, 0.75), (-0.75, 0.75)], 1))
    return Bloco("B", ((-1.2, -1.2), (1.2, -1.2), (1.2, 1.2), (-1.2, 1.2)), 0.9, est,
                 (PilarNoBloco("P1", 0.0, 0.0, retangulo(0.6, 0.6)),))


def test_ancoragem_do_tirante_entre_arranques_a_mao():
    """N = 500 kN e My = 300 kN·m: a parte tracionada do pilar desce por arranques até a cota do tirante (z = 0,1) e as
    bases A.P1.5 (x = −0,2444) e A.P1.6 (x = −0,1333), ambas em y = 0,15, ficam ligadas por um tirante em x.
    Disponível: do nó até a face no sentido oposto ao outro nó, menos o cobrimento:
    - em A.P1.5, para −x: 1,2 − 0,2444 − 0,05 = 0,9056 m;
    - em A.P1.6, para +x: 1,2 − 0,1333 − 0,05 = 1,0167 m.
    Necessário (φ 20, boa aderência no fundo, 9.3.1 b; α = 1): fctd = 0,7·0,3·25^(2/3)/1,4 = 1,2825 MPa,
    fbd = 2,25·1,2825 = 2,8856 MPa, ℓb = 20/4·434,78/2,8856 = 753,4 mm → atende nos dois nós."""
    b = _bloco()
    res = bt.calcular(b, Carregamento("C", {"P1": Esforcos(N=500, My=300)}, com_peso_proprio=False),
                      solucao="elástica", beta=1.0, d_linha=0.1, tg_min=0.5)
    v = vn.verificar(res, b)
    m = res.modelo
    ids = {n.id: n for n in m.nos}
    x5, x6 = ids["A.P1.5"].xyz[0], ids["A.P1.6"].xyz[0]
    assert (x5, x6) == pytest.approx((-0.24444, -0.13333), abs=1e-4)
    anc = {(c.barra, c.no): c for c in v.ancoragens if c.barra == "tirante A.P1.5–A.P1.6"}
    assert anc[("tirante A.P1.5–A.P1.6", "A.P1.5")].lb_disp == pytest.approx(1.2 + x5 - 0.05)
    assert anc[("tirante A.P1.5–A.P1.6", "A.P1.6")].lb_disp == pytest.approx(1.2 - x6 - 0.05)
    assert all(c.lb_nec == pytest.approx(0.7534, abs=2e-4) and c.atende for c in anc.values())
    # todas as barras entre bases de arranques tracionadas entram (nenhuma «não verificada»)
    entre = {r for r in res.barras if r.barra.tipo == "tirante" and r.forca > 1e-6
             and m.nos[r.barra.i].tipo == m.nos[r.barra.j].tipo == "arranque"}
    verificadas = {c.barra for c in v.ancoragens if c.barra.startswith("tirante A.") and c.no.startswith("A.")}
    assert len(verificadas) == len(entre) == 6
    assert not any("não verificada" in a for a in v.avisos)


def test_bloco_raso_nao_atende():
    """Mesmo caso num bloco de 1,4 × 1,4 (estacas em ±0,45, h = 0,6): em A.P1.5 o disponível cai para
    0,7 + x − 0,05 < 0,7534 m e o aviso da 9.4.2.5 aparece."""
    est = tuple(Estaca(f"E{i}", x, y, 0.40) for i, (x, y) in
                enumerate([(-0.45, -0.45), (0.45, -0.45), (0.45, 0.45), (-0.45, 0.45)], 1))
    b = Bloco("B", ((-0.7, -0.7), (0.7, -0.7), (0.7, 0.7), (-0.7, 0.7)), 0.6, est,
              (PilarNoBloco("P1", 0.0, 0.0, retangulo(0.6, 0.6)),))
    res = bt.calcular(b, Carregamento("C", {"P1": Esforcos(N=500, My=200)}, com_peso_proprio=False),
                      solucao="elástica", beta=1.0, d_linha=0.1, tg_min=0.5)
    v = vn.verificar(res, b)
    entre = [c for c in v.ancoragens if c.barra.startswith("tirante A.") and c.no.startswith("A.")]
    assert entre and any(not c.atende for c in entre)
    assert any(c.no.startswith("A.") and "9.4.2.5" in a for c in entre for a in v.avisos if c.barra in a)
