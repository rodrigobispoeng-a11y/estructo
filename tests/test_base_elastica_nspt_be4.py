"""BE.4 (D-2092): mola da laje sobre base elástica = kv × área de influência do nó, com o kv digitado ou pelo NSPT da
sondagem (Eng. Rodrigo, 12/12/2026: no TQS o engenheiro digita o «BEL k» assim, a partir da sondagem).

Oráculos à mão:
- Teixeira (1996), apud Cintra, Aoki e Albiero (*Fundações diretas*, Oficina de Textos, 2011): σadm = 50 + 10·N kPa;
- Bowles (*Foundation Analysis and Design*, 5.ª ed., 1996, seção 9-6): ks = 40·FS·qa, FS = 3 → 120·qa (kN/m³);
- área de influência do nó interno de uma malha retangular = (metade do vão de cada lado) × (idem na outra direção),
  medida aqui pelas coordenadas dos nós vizinhos, sem passar pelas barras."""
import pytest

from estructo.analitico import grelha
from estructo.fundacoes import kv_nspt
from estructo.modelo.sondagens import Sondagem
from tests.test_grelha_base_elastica_be1 import _importar


def test_kv_por_nspt_teixeira_e_bowles():
    # N = 10: σadm = 50 + 100 = 150 kPa; kv = 120 · 150 = 18 000 kN/m³
    assert kv_nspt.tensao_admissivel_teixeira(10) == pytest.approx(150.0)
    assert kv_nspt.kv_por_nspt(10) == pytest.approx(18000.0)
    # N = 5: 100 kPa → 12 000 kN/m³; N = 20: 250 kPa → 30 000 kN/m³
    assert kv_nspt.kv_por_nspt(5) == pytest.approx(12000.0)
    assert kv_nspt.kv_por_nspt(20) == pytest.approx(30000.0)


def test_n_medio_na_faixa_abaixo_da_laje():
    leituras = [(1.0, 3), (2.0, 5), (3.0, 7), (4.0, None), (5.0, 20)]
    assert kv_nspt.n_medio(leituras, 0.4, 2.4) == (pytest.approx(4.0), 2)        # (3 + 5) / 2
    assert kv_nspt.n_medio(leituras, 3.5, 4.5) == (pytest.approx(20.0), 1)       # nada na faixa: a primeira abaixo
    assert kv_nspt.n_medio(leituras, 6.0, 8.0) == (None, 0)


def test_area_de_influencia_do_no():
    s = 0.35
    interno = [(1, 0, s), (-1, 0, s), (0, 1, s), (0, -1, s)]
    assert grelha.area_de_influencia(interno) == pytest.approx(s * s)
    borda = [(1, 0, s), (-1, 0, s), (0, 1, 0.20)]                                # a linha para a 0,20 do bordo
    assert grelha.area_de_influencia(borda) == pytest.approx(s * 0.10)
    assert grelha.area_de_influencia([]) == 0.0


def _molas(pav, snap):
    nos = {n.id: (n.x, n.y) for n in snap.nos}
    return {nos[v.no]: dict(v.molas)["UZ"] for v in snap.vinculos
            if v.origem and v.origem[0].motivo == grelha.MOTIVO_BASE_ELASTICA}, nos


def _no_do_meio(molas, nos):
    """Mola do nó mais perto do centro da laje e a área pelos vizinhos (coordenadas dos nós da grelha)."""
    (x0, y0) = min(molas, key=lambda q: (q[0] - 2.0) ** 2 + (q[1] - 0.7) ** 2)
    xs = sorted({round(x, 6) for x, y in nos.values() if abs(y - y0) < 1e-6})
    ys = sorted({round(y, 6) for x, y in nos.values() if abs(x - x0) < 1e-6})
    i, j = xs.index(round(x0, 6)), ys.index(round(y0, 6))
    area = (xs[i + 1] - xs[i - 1]) / 2.0 * (ys[j + 1] - ys[j - 1]) / 2.0
    return molas[(x0, y0)], area


def test_kv_digitado_vezes_area_de_influencia():
    proj, e = _importar()
    pav = e.pavimentos[0]
    (laje,) = pav.lajes
    laje.base_elastica_kv = 40000.0
    snap = grelha.carregada(proj, e, pav.id, 1, 0)
    assert not snap.erros, snap.erros
    molas, nos = _molas(pav, snap)
    k, area = _no_do_meio(molas, nos)
    assert k == pytest.approx(40000.0 * area)
    # o solo nunca recebe mais área que a da laje (4,00 × 1,40)
    assert sum(molas.values()) <= 40000.0 * 4.0 * 1.40 + 1e-6
    assert any(d.codigo == "K3-BASE-ELASTICA" and "kv 40000" in d.mensagem for d in snap.diagnosticos)


def test_kv_pelo_nspt_da_sondagem_mais_proxima():
    """Planta na cota 0, laje de 40 cm: face inferior a 0,40 m da boca (furo lançado na planta, cota da boca = 0).
    Faixa de 2,0 m (critério padrão): leituras a 1 e 2 m, N = (4 + 6)/2 = 5 → σadm 100 kPa → kv = 12 000 kN/m³.
    O furo mais longe (N = 30) não entra."""
    proj, e = _importar()
    pav = e.pavimentos[0]
    (laje,) = pav.lajes
    laje.base_elastica_nspt = True
    pav.sondagens.append(Sondagem(nome="SP-01", x=2.0, y=3.0, nspt=[(1.0, 4), (2.0, 6), (3.0, 40)]))
    pav.sondagens.append(Sondagem(nome="SP-02", x=40.0, y=30.0, nspt=[(1.0, 30), (2.0, 30)]))
    snap = grelha.carregada(proj, e, pav.id, 1, 0)
    assert not snap.erros, snap.erros
    molas, nos = _molas(pav, snap)
    k, area = _no_do_meio(molas, nos)
    assert k == pytest.approx(12000.0 * area)
    textos = [d.mensagem for d in snap.diagnosticos if d.codigo == "K3-BASE-ELASTICA-KV"]
    assert textos and "SP-01" in textos[0] and "12000" in textos[0]
    # N = 5 está na faixa de Teixeira: sem aviso de extrapolação
    assert not [d for d in snap.diagnosticos if d.codigo == "K3-BASE-ELASTICA-NSPT"]


def test_nspt_sem_sondagem_avisa_e_fica_com_o_bel():
    proj, e = _importar()
    pav = e.pavimentos[0]
    pav.lajes[0].base_elastica_nspt = True
    snap = grelha.carregada(proj, e, pav.id, 1, 0)
    assert any(d.codigo == "K3-BASE-ELASTICA-SEM-SONDAGEM" for d in snap.diagnosticos)
    molas, _nos = _molas(pav, snap)
    assert set(round(k, 6) for k in molas.values()) == {round(500.0 * 9.80665, 6)}
