"""D-2556 e D-2557 (VI.11e3h): malha da nervurada unidirecional junto de furo e de capitel × FOR0003M.GRE do TQS V26
(`python -m tools.obra_padrao_lajes_tqs --uni-furo`, Piso 1, processado do zero no TQS).

Oráculo: os trechos e as seções b × h (cm) lidos no .GRE com `tools/bench/linhas_secoes_grelha_tqs.py`, coordenadas em m a
três casas. Só as linhas das regiões maciças e as que elas mudam; as outras são as da D-2550.
"""
import pytest

from estructo.lajes.macicos_uni import malha
from estructo.modelo import Criterio
from tools.bench.linhas_secoes_grelha_tqs import _do_estructo, iguais, trechos
from tools.obra_padrao_lajes_tqs import projeto_lajes

GRE = {
    "L2, furo e nervuras em y": ((5, 10, 0, 5), {
        ("x", 0.237): [(5.0, 10.0, "32.5x30")], ("x", 1.9): [(6.335, 8.735, "60.0x30")],
        ("x", 3.1): [(6.335, 8.735, "60.0x30")], ("x", 4.763): [(5.0, 10.0, "32.5x30")],
        ("y", 6.935): [(0.0, 5.0, "12.0x30")], ("y", 7.098): [(1.9, 3.1, "20.5x30")],
        ("y", 7.535): [(0.0, 1.9, "12.0x30"), (3.1, 5.0, "12.0x30")], ("y", 7.938): [(1.9, 3.1, "27.5x30")],
        ("y", 8.135): [(0.0, 5.0, "12.0x30")]}, 14),
    "L5, furo e nervuras em x": ((5, 10, 5, 10), {
        ("x", 6.565): [(6.8, 8.2, "48.0x30")], ("x", 6.865): [(5.0, 10.0, "12.0x30")],
        ("x", 6.963): [(6.8, 8.2, "7.5x30")], ("x", 7.465): [(5.0, 6.8, "12.0x30"), (8.2, 10.0, "12.0x30")],
        ("x", 8.002): [(6.8, 8.2, "0.5x30")], ("x", 8.365): [(6.8, 8.2, "48.0x30")],
        ("y", 6.8): [(6.265, 8.665, "40.0x30")],
        ("y", 7.1): [(6.265, 6.963, "20.0x30"), (8.002, 8.665, "20.0x30")],
        ("y", 7.5): [(6.265, 6.963, "60.0x30"), (8.002, 8.665, "60.0x30")],
        ("y", 7.9): [(6.265, 6.963, "20.0x30"), (8.002, 8.665, "20.0x30")],
        ("y", 8.2): [(6.265, 8.665, "40.0x30")]}, 19),
    "L3, capitel e nervuras em x": ((10, 15, 0, 5), {
        ("x", 3.665): [(10.0, 15.0, "12.0x30")], ("x", 3.965): [(10.0, 11.0, "20.0x30")],
        ("x", 4.265): [(10.0, 11.0, "40.0x30"), (11.0, 15.0, "12.0x30")], ("x", 4.565): [(10.0, 11.0, "40.0x30")],
        ("x", 4.865): [(10.2, 11.0, "20.0x30"), (11.0, 14.875, "12.0x30")],
        ("y", 10.238): [(0.125, 3.725, "32.5x30"), (3.725, 5.0, "46.2x30")],
        ("y", 10.7): [(3.665, 4.205, "60.0x30"), (4.205, 5.0, "46.2x30")], ("y", 11.3): [(3.665, 5.0, "60.0x30")],
        ("y", 14.762): [(0.0, 5.0, "32.5x30")]}, 14),
    "L6, capitel e nervuras em y": ((10, 15, 5, 10), {
        ("x", 5.237): [(10.0, 11.275, "46.2x30"), (11.275, 14.875, "32.5x30")],
        ("x", 5.7): [(10.0, 10.795, "46.2x30"), (10.795, 11.335, "60.0x30")],
        ("x", 6.3): [(10.0, 11.335, "60.0x30")], ("x", 9.762): [(10.0, 15.0, "32.5x30")],
        ("y", 10.135): [(5.2, 6.0, "20.0x30"), (6.0, 9.875, "12.0x30")], ("y", 10.435): [(5.0, 6.0, "40.0x30")],
        ("y", 10.735): [(5.0, 6.0, "40.0x30"), (6.0, 10.0, "12.0x30")], ("y", 11.035): [(5.0, 6.0, "20.0x30")],
        ("y", 11.335): [(5.0, 10.0, "12.0x30")]}, 14)}


def _grelha(**criterios):
    from estructo.vigas import processamento as vp
    proj = projeto_lajes(uni_furo=True)
    ed = proj.edificios[0]
    proj.criterios += [Criterio(k, v, "edifício", ed.id) for k, v in criterios.items()]
    return vp.grelha_carregada(proj, ed, ed.pavimentos[1].id)


@pytest.fixture(scope="module")
def grelha():
    return _grelha()


@pytest.mark.parametrize("caso", GRE)
def test_trechos_e_secoes_do_gre(grelha, caso):
    caixa, do_tqs, quantas = GRE[caso]
    linhas = trechos(_do_estructo(grelha, caixa))
    assert grelha.erros == []
    assert len(linhas) == quantas                                      # nenhuma linha a mais nem a menos que o .GRE
    for (d, c), esperado in do_tqs.items():
        achado = [v for (dd, cc), v in linhas.items() if dd == d and abs(cc - c) < 0.0015]
        assert len(achado) == 1 and iguais(esperado, achado[0]), (d, c, achado)


def test_criterio_desligado_volta_as_linhas_da_capa():
    s = _grelha(grelha_nervurada_uni_macicos_tqs=0.0)
    assert not any(k == ("x", 1.9) for k in trechos(_do_estructo(s, (5, 10, 0, 5))))


COLUNAS, FILEIRAS = [0.4 + 0.6 * k for k in range(7)], [0.36 + 0.6 * k for k in range(8)]


def _pecas(faltam=()):
    return [(s, s + 0.6, t - 0.24, t + 0.24) for i, t in enumerate(FILEIRAS) for j, s in enumerate(COLUNAS)
            if (i, j) not in faltam]


def test_fora_dos_casos_lidos_nao_ha_malha():
    furo = (1.7, 2.1, 1.4, 1.7)
    assert malha(_pecas({(2, 2)}), 0.6) is None                                        # peça que falta sem furo
    assert malha(_pecas(), 0.6, [furo]) is None                                        # peça debaixo do furo
    assert malha(_pecas({(2, 0)}), 0.6, [(0.5, 0.9, 1.4, 1.7)]) is None                # furo na primeira coluna
    assert malha(_pecas({(0, 2)}), 0.6, [(1.7, 2.1, 0.2, 0.5)]) is not None            # primeira fileira: lida na D-2733
    assert malha(_pecas({(3, 3)}), 0.6, [], [(2.2, 2.8, 1.9, 2.4)], (0.1, 4.9)) is None    # capitel no meio
    assert malha(_pecas(), 0.6).novas == {}


def test_furo_pequeno_dentro_de_uma_peca():
    """Uma peça só: transversais no meio de 1,60–1,70 e 2,10–2,20 e, de cada lado do furo, a tira da fileira."""
    m = malha(_pecas({(2, 2)}), 0.6, [(1.7, 2.1, 1.4, 1.7)])
    assert sorted(c for e, c in m.novas if e == "t") == pytest.approx([1.65, 2.15])
    assert {c: v[0][2] for (e, c), v in m.larguras.items() if e == "s"} == pytest.approx({1.36: 0.08, 1.75: 0.1})
    assert m.cortadas == {}
