"""AS.2p: o peso dos degraus e das outras chapas soldadas na peça de vários perfis do IFC vira carga permanente nas barras dela (D-4470). Os arquivos são
sintéticos; os pesos, os centros e as partes de cada longarina são contas de alavanca feitas aqui, a partir de onde as chapas foram postas."""
from __future__ import annotations

import copy
import math
from dataclasses import replace

import pytest
from test_barras_do_ifc_as2i import U150, U200, X, Y, _ler, _peca, _pilares, _resolver, _revisar, _u
from test_ifc_advance_as2e import _Advance, _gravar
from test_ifc_pecas_soldadas_as2m import CANTO, DEGRAUS, LARGURA, NIVEL, SOBE, _chapa, _soldar, escada, trelica

from estructo.bim import peso_das_chapas as pc
from estructo.modelo import Obra, Projeto
from estructo.modelo import cargas_3d as c3
from estructo.modelo import comandos as cm

KN_MM3 = 77.0e-9                                                        # o peso do aço da NBR 8800, o mesmo do peso próprio das barras
DEGRAU = 280.0 * LARGURA * 6.0 * KN_MM3
CHAPAS = "chapas soldadas"


def _do_arquivo(b) -> list:
    return [c for c in b.cargas_3d if c.origem == c3.DO_IFC]


def _peso_e_centro(b) -> tuple[float, tuple]:
    """(kN, o centro da carga no edifício), somados carga a carga."""
    n, soma, onde = b.comprimento, 0.0, [0.0, 0.0, 0.0]
    for c in _do_arquivo(b):
        assert c.direcao == c3.VERTICAL and c.natureza == "Permanente" and not c3.defeito(c) and not c3.fora_da_peca(c, n)
        w = c3.total(c, n, ())
        s = c.inicio if c.tipo == c3.CONCENTRADA else (c.inicio + (n if c.fim is None else c.fim)) / 2
        soma += w
        onde = [o + w * (p + (q - p) * s / n) for o, p, q in zip(onde, b.inicio, b.fim)]
    return soma, tuple(o / soma for o in onde) if soma else ()


def _inclinada(e, y):
    return max((b for b in e.barras_metalicas if abs(b.inicio[1] - y) < 0.01), key=lambda b: b.comprimento)


# --- a repartição ----------------------------------------------------------------------------------------------------------------
def test_cada_longarina_recebe_metade_dos_degraus_no_meio_deles(tmp_path):
    a = _Advance()
    escada(a)
    e, avisos = _ler(a, tmp_path)
    for y in (0.0, LARGURA / 1000):
        b = _inclinada(e, y)
        carga, = _do_arquivo(b)                                          # sete degraus iguais e no mesmo passo: uma faixa só
        assert carga.tipo == c3.FAIXA
        kn, centro = _peso_e_centro(b)
        assert kn == pytest.approx(DEGRAUS * DEGRAU / 2, rel=1e-3)
        assert centro[0] == pytest.approx((CANTO - 1800.0 + 250 * 3) / 1000, abs=2e-3)          # o degrau do meio
        em_planta = 2.0 / b.comprimento                                  # a longarina anda 2 m em planta
        assert (carga.fim - carga.inicio) * em_planta == pytest.approx(DEGRAUS * 0.250, abs=2e-3)
    assert not any(_do_arquivo(b) for b in e.barras_metalicas if b.comprimento < 1.0)
    kg = DEGRAUS * DEGRAU / KN_MM3 * 7850e-9
    aviso, = (x for x in avisos if CHAPAS in x)
    assert f"ES1 ({kg:.0f} kg)" in aviso and "carga permanente" in aviso and "sobrecarga" in aviso


def test_o_peso_dos_degraus_chega_aos_apoios(tmp_path):
    a = _Advance()
    escada(a)
    e, _avisos = _ler(a, tmp_path)
    _s, r = _resolver(e, "Permanente")
    assert sum(q[2] for q in r.reacoes.values()) == pytest.approx(DEGRAUS * DEGRAU, rel=2e-3)


def _duas_travessas(a, chapas, marca="Q1") -> None:
    """Dois U de 150 entre pilares, em nível, a 1,2 m um do outro, com as chapas soldadas: [(lados, origem)]."""
    _pilares(a, *((x, y) for x in (0.0, 6000.0) for y in (0.0, 1200.0)))
    ps = [_peca(a, U150, _u(), (110.0, y, 3000.0), (5890.0, y, 3000.0), Y) for y in (0.0, 1200.0)]
    _soldar(a, marca, [*ps, *(_chapa(a, lados, origem) for lados, origem in chapas)])


def test_a_chapa_em_balanco_se_reparte_pela_alavanca(tmp_path):
    """De y = −600 a 1.200 mm, com o centro a 300 mm do primeiro perfil: 3/4 do peso nele e 1/4 no outro."""
    a = _Advance()
    lados = (500.0, 1800.0, 12.0)
    _duas_travessas(a, [(lados, (2000.0, 300.0, 3070.0))])
    e, _avisos = _ler(a, tmp_path)
    peso = math.prod(lados) * KN_MM3
    for y, parte in ((0.0, 0.75), (1.2, 0.25)):
        b = _inclinada(e, y)
        kn, centro = _peso_e_centro(b)
        assert [c.tipo for c in _do_arquivo(b)] == [c3.CONCENTRADA]
        assert kn == pytest.approx(parte * peso, rel=2e-3) and centro[0] == pytest.approx(2.0, abs=2e-3)


def test_a_chapa_presa_so_noutra_chapa_vai_aos_apoios_dela(tmp_path):
    """O espelho em pé no meio do degrau não encosta nos perfis: o peso dele desce pelo degrau, metade para cada um."""
    a = _Advance()
    piso, espelho = (500.0, 1200.0, 12.0), (10.0, 800.0, 200.0)
    _duas_travessas(a, [(piso, (2000.0, 600.0, 3070.0)), (espelho, (2100.0, 600.0, 3082.0))])
    e, _avisos = _ler(a, tmp_path)
    p, q = (math.prod(x) * KN_MM3 for x in (piso, espelho))
    for y in (0.0, 1.2):
        kn, centro = _peso_e_centro(_inclinada(e, y))
        assert kn == pytest.approx((p + q) / 2, rel=2e-3) and centro[0] == pytest.approx((2.0 * p + 2.1 * q) / (p + q), abs=2e-3)


def test_a_peca_so_com_chapas_de_ligacao_nao_ganha_carga(tmp_path):
    a = _Advance()
    trelica(a)
    e, avisos = _ler(a, tmp_path)
    assert not any(b.cargas_3d for b in e.barras_metalicas) and not any(CHAPAS in x for x in avisos)


def test_o_concreto_da_bandeja_pesa_como_concreto(tmp_path):
    """25 kN/m³ da NBR 6120, com o peso do aço tirado da massa: 2.500 kg/m³ × 77/7.850."""
    from ifc_metalico_sintetico import _ret
    a = _Advance()
    _pilares(a, *((x, y) for x in (0.0, 6000.0) for y in (0.0, 1200.0)))
    ps = [_peca(a, U150, _u(), (110.0, y, 3000.0), (5890.0, y, 3000.0), Y) for y in (0.0, 1200.0)]
    lados = (500.0, 1200.0, 50.0)
    ps.append(a.produto("IfcPlate", "SLAB", [a.extrudar(a.secao(None, _ret(*lados[:2])), lados[2])], (2000.0, 600.0, 3075.0), (0.0, 0.0, 1.0), X, material="C25"))
    _soldar(a, "Q1", ps)
    e, _avisos = _ler(a, tmp_path)
    assert sum(_peso_e_centro(b)[0] for b in e.barras_metalicas) == pytest.approx(math.prod(lados) * 2500e-9 * 77.0 / 7850, rel=2e-3)


def test_o_piso_do_patamar_e_uma_faixa_do_tamanho_dele(tmp_path):
    """A chapa de 1.000 mm ao longo dos perfis não é carga num ponto: metade do peso em cada um, em 1 m."""
    a = _Advance()
    lados = (1000.0, 1200.0, 25.0)
    _duas_travessas(a, [(lados, (2000.0, 600.0, 3070.0))])
    e, _avisos = _ler(a, tmp_path)
    for y in (0.0, 1.2):
        b = _inclinada(e, y)
        c, = _do_arquivo(b)
        assert c.tipo == c3.FAIXA and c.fim - c.inicio == pytest.approx(1.0, abs=2e-3) and c.valor == pytest.approx(math.prod(lados) * KN_MM3 / 2, rel=2e-3)
        assert _peso_e_centro(b)[1][0] == pytest.approx(2.0, abs=2e-3) and all(type(v) is float for v in (c.valor, c.inicio, c.fim))


# --- das chapas às cargas da barra -----------------------------------------------------------------------------------------------------
def test_degraus_e_espelhos_no_mesmo_passo_viram_uma_faixa():
    """Cinco degraus de 0,2 kN e cinco espelhos de 0,1 kN, a cada 250 mm, os espelhos 100 mm adiante."""
    cargas = [(1.0 + 0.25 * k, 0.2) for k in range(5)] + [(1.1 + 0.25 * k, 0.1) for k in range(5)]
    c, = pc.em_faixas(cargas, 4.0)
    centro = (0.2 * 1.5 + 0.1 * 1.6) / 0.3
    assert c.tipo == c3.FAIXA and c.valor == pytest.approx(1.5 / 1.25, abs=1e-3)
    assert (c.inicio, c.fim) == pytest.approx((centro - 0.625, centro + 0.625), abs=1e-3)


def test_a_faixa_nao_passa_da_ponta_da_barra():
    """O primeiro degrau a 50 mm da ponta: a faixa encurta dos dois lados e o centro e o peso ficam."""
    c, = pc.em_faixas([(0.05 + 0.25 * k, 0.2) for k in range(5)], 2.0)
    assert c.inicio == pytest.approx(0.0, abs=1e-9) and c.fim == pytest.approx(1.1, abs=1e-3) and c.valor * c.fim == pytest.approx(1.0, abs=1e-3)


def test_a_chapa_pequena_soma_nas_outras_e_a_grande_fica_no_lugar():
    degraus = [(1.0 + 0.25 * k, 0.2) for k in range(5)]
    faixa, piso = pc.em_faixas([*degraus, (3.0, 0.8), (0.1, 0.018)], 4.0)
    assert (piso.tipo, piso.inicio) == (c3.CONCENTRADA, 3.0) and piso.valor == pytest.approx(0.8 * 1.01, abs=1e-3)
    assert faixa.valor * (faixa.fim - faixa.inicio) == pytest.approx(1.01, abs=1e-3)


# --- a revisão do arquivo ---------------------------------------------------------------------------------------------------------------
def _escada_de(t, degraus=DEGRAUS):
    """A mesma escada, com os degraus de `t` mm."""
    a = _Advance()
    _pilares(a, *((x, y) for x in (CANTO - 2000.0, CANTO + 400.0) for y in (-2000.0, 3000.0)))
    a.viga(4760.0, (CANTO + 400.0, -1880.0, NIVEL - 155.0), z=Y, x=X, furos=False)
    a.viga(4760.0, (CANTO - 2000.0, -1880.0, NIVEL - 155.0 - SOBE - 305.0), z=Y, x=X, furos=False)
    alto, ps = NIVEL - 155.0, []
    for y in (0.0, LARGURA):
        ps += [_peca(a, U200, _u(200.0, 100.0, 6.35), (CANTO - 2000.0, y, alto - SOBE), (CANTO, y, alto), Y),
               _peca(a, U200, _u(200.0, 100.0, 6.35), (CANTO, y, alto), (CANTO + 300.0, y, alto), Y)]
    ps += [_chapa(a, (280.0, LARGURA, t), (CANTO - 1800.0 + 250 * k, LARGURA / 2, alto - 1350.0 + 187.5 * k)) for k in range(degraus)]
    _soldar(a, "ES1", ps)
    return a


def _atualizar(e, tmp_path, a):
    r = _revisar(e, _gravar(a, tmp_path, "r1.ifc"))
    h = cm.Historico(Projeto(obra=Obra("T"), edificios=[e]))
    h.executar(r.diferenca())
    return r, h


def test_o_degrau_que_engrossa_muda_a_carga_do_arquivo_e_nao_a_do_usuario(tmp_path):
    e, _avisos = _ler(_escada_de(6.0), tmp_path)
    ids = {b.id for b in e.barras_metalicas}
    dele = c3.CargaNaBarra(valor=1.5, natureza="Variável")
    for b in e.barras_metalicas:
        b.cargas_3d = [copy.copy(dele), *b.cargas_3d]
    antes = copy.deepcopy([b.cargas_3d for b in e.barras_metalicas])
    r, h = _atualizar(e, tmp_path, _escada_de(8.0))
    novo = h.projeto.edificios[0]
    assert {b.id for b in novo.barras_metalicas} == ids and all(dele in b.cargas_3d for b in novo.barras_metalicas)
    assert _peso_e_centro(_inclinada(novo, 0.0))[0] == pytest.approx(DEGRAUS * DEGRAU * 8 / 6 / 2, rel=1e-3)
    assert any(CHAPAS in x and "ES1 (148 kg)" in x for x in r.avisos)                                # 7 × 280 × 1200 × 8 mm³
    h.desfazer()
    assert [b.cargas_3d for b in h.projeto.edificios[0].barras_metalicas] == antes


def test_o_mesmo_arquivo_nao_muda_a_carga(tmp_path):
    e, _avisos = _ler(_escada_de(6.0), tmp_path)
    r = _revisar(e, str(tmp_path / "advance.ifc"))
    assert not r.muda and not any(CHAPAS in x for x in r.avisos)
    antes = copy.deepcopy([b.cargas_3d for b in e.barras_metalicas])
    h = cm.Historico(Projeto(obra=Obra("T"), edificios=[e]))
    h.executar(r.diferenca())
    assert [b.cargas_3d for b in h.projeto.edificios[0].barras_metalicas] == antes


def test_a_carga_mudada_pelo_usuario_ou_que_nao_estava_fica_e_sai_no_aviso(tmp_path):
    """O edifício lido antes desta carga existir, em que o usuário já pode ter lançado o peso, e o degrau de grade que ele corrigiu."""
    e, _avisos = _ler(_escada_de(6.0), tmp_path)
    for b in e.barras_metalicas:
        b.cargas_3d = [replace(c, valor=0.3, origem="") for c in b.cargas_3d if b is _inclinada(e, 0.0)]
    antes = copy.deepcopy([b.cargas_3d for b in e.barras_metalicas])
    r, h = _atualizar(e, tmp_path, _escada_de(8.0))
    assert [b.cargas_3d for b in h.projeto.edificios[0].barras_metalicas] == antes
    aviso, = (x for x in r.avisos if CHAPAS in x)
    assert "não foi lançado" in aviso and "ES1 (148 kg)" in aviso


def test_os_degraus_que_saem_do_arquivo_levam_a_carga(tmp_path):
    e, _avisos = _ler(_escada_de(6.0), tmp_path)
    _r, h = _atualizar(e, tmp_path, _escada_de(6.0, degraus=0))
    assert len(h.projeto.edificios[0].barras_metalicas) == 4 and not any(b.cargas_3d for b in h.projeto.edificios[0].barras_metalicas)


def test_a_janela_de_cargas_guarda_a_origem_da_que_nao_muda(qapp):
    from estructo.aplicacoes import cargas_em_3d as c3d
    from estructo.modelo import Edificio
    from estructo_ui.vista_trabalho.cargas import CartaoDaBarra
    c = c3.CargaNaBarra(c3.FAIXA, 0.3881, inicio=0.0923, fim=2.2462, origem=c3.DO_IFC)
    cartao = CartaoDaBarra(c3d.casos(Edificio("E")), c)
    assert cartao.carga() == c
    cartao.fim.definir_valor(2.0)
    assert cartao.carga().origem == ""
