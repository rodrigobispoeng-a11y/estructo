"""TK.4f (D-3657 e D-3658): as barras do cálculo mudadas no Tekla na planta de armação da laje, e as inclinadas em relação a ela. Oráculo: a mudança
feita à mão nas barras lidas, com as quantidades, os lugares e os comprimentos contados no próprio teste.

A laje L1 de `test_fatia_laje`: 7,00 × 3,00 m, h = 10 cm. Positiva: N1 (53 ø6,3 em y, C=324) e N2 (14 ø5 em x, C=722). Negativa: N1 ø6,3, C=100, nas quatro
bordas: 43 em y0, 43 em y1, 16 em x0 e 16 em x1.
"""
import copy
import math
from collections import Counter

import pytest

from estructo.desenho import comandos_documento as cd
from estructo.desenho import ferro_desenho as fdz
from estructo.modelo import comandos
from estructo.tekla.armaduras import armaduras_do_edificio, armaduras_para_tekla
from estructo.tekla.atualizar import planejar
from estructo.tekla.enviar import edificio_para_tekla
from tekla_de_mentira import armaduras_lidas
from test_tekla_armaduras_forma import NADA
from test_tekla_armaduras_parte import _na_laje, _planta, laje_enviada
from test_tekla_armaduras_volta import _aplicar, _tabela


@pytest.fixture(scope="module")
def _laje(lajes_padrao_tqs_d2463):
    """Com os critérios das lajes de hoje; o conftest troca pelos de antes de D-2463."""
    feita = laje_enviada()
    return lambda: copy.deepcopy(feita)


def _grupos(lido, nome):
    return [r for r in lido["armaduras"] if r["nome"] == nome]


def _positiva(lido, nome="N1 positiva"):
    """A faixa única da posição, com as barras na ordem do lugar."""
    (r,) = _grupos(lido, nome)
    r["barras"].sort(key=min)
    return r


def _borda(lido, lado):
    """O grupo do N1 negativo numa das bordas."""
    def onde(r):
        xs, ys = ([p[k] for b in r["barras"] for p in b] for k in (0, 1))
        return ("x" if max(ys) - min(ys) > max(xs) - min(xs) and max(xs) - min(xs) < 1000 else "y") + str(int((sum(xs) / len(xs) > 3500) if max(xs) - min(xs) < 1000 else (
            sum(ys) / len(ys) > 1500)))
    (r,) = [r for r in _grupos(lido, "N1 negativa") if onde(r) == lado]
    r["barras"].sort(key=min)
    return r


def _tirar(lido, r, quais, **muda):
    """As barras `quais` do grupo passam a outro, como no Tekla ao explodir e mudar algumas."""
    n = {**copy.deepcopy(r), "guid": f"p{len(lido['armaduras'])}", "barras": [r["barras"][k] for k in quais], **muda}
    r["barras"] = [b for k, b in enumerate(r["barras"]) if k not in quais]
    lido["armaduras"].append(n)
    return n


def _ferros(d, marca):
    return sorted((o.ferro for o in d.objetos if o.ferro is not None and o.ferro.marca == marca), key=lambda f: tuple(min(map(tuple, f.faixa[:2]))))


def _3d_e_o_de_la(e, lido):
    """Cada barra do 3D está onde está no Tekla (até o arredondamento), com a mesma bitola, e a tabela conta as mesmas."""
    def centro(p):
        return tuple(sum(q[k] for q in p) / len(p) for k in range(3))
    barras, _ = armaduras_do_edificio(e)
    la = [(round(float(r["bitola"]), 1), centro(b)) for r in lido["armaduras"] for b in r["barras"]]
    assert len(barras) == len(la)
    for b in barras:
        c = centro([[1000 * v for v in q] for q in b.pontos])
        perto = min(la, key=lambda q: math.dist(q[1], c) + 1000 * (q[0] != round(float(b.bitola), 1)))
        assert math.dist(perto[1], c) < 3.0 and perto[0] == round(float(b.bitola), 1), (b.posicao, c, perto)
        la.remove(perto)
    do_3d = Counter((b.posicao, round(float(b.bitola), 1)) for b in barras)
    da_tabela = Counter({(f"N{m} {'positiva' if d.nome.endswith('positiva') else 'negativa'}", b): n for d in e.documentos for m, (b, n) in _tabela(d).items()})
    assert do_3d == da_tabela


def _vem_e_fica(e, lido, *linhas):
    antes = copy.deepcopy(e.documentos)
    plano = _aplicar(e, lido)
    for q in linhas:
        assert q in plano.linhas, plano.linhas
    _3d_e_o_de_la(e, lido)
    assert planejar(e, lido).linhas == NADA
    depois = copy.deepcopy(e.documentos)
    comandos.aplicar(e, plano.diferenca.inversa())
    assert e.documentos == antes
    comandos.aplicar(e, plano.diferenca)
    assert e.documentos == depois
    return plano


P, N = "Armadura de Térreo - Armadura positiva", "Armadura de Térreo - Armadura negativa"


def test_bitola_da_faixa_inteira(_laje):
    e, lido = _laje()
    antes = copy.deepcopy(_planta(e, "positiva"))
    _positiva(lido)["bitola"] = "10"
    _vem_e_fica(e, lido, ("Muda", f"{P} N1: na L1, ø6,3 → ø10"))
    d = _planta(e, "positiva")
    assert _tabela(d) == {1: (10.0, 53), 2: (5.0, 14)} and d.verificacao == "Editada"
    (f,), (g,) = _ferros(d, 1), _ferros(antes, 1)
    assert f.pontos == g.pontos and f.faixa == g.faixa and f.comprimento_cm == g.comprimento_cm == 324      # só a bitola mudou no desenho


def test_a_barra_mais_grossa_nao_levanta_a_outra_camada(_laje):
    e, lido = _laje()
    _positiva(lido)["bitola"] = "20"
    antes = sorted(b.pontos for b in armaduras_do_edificio(e)[0] if b.posicao == "N2 positiva")
    _vem_e_fica(e, lido)
    assert sorted(b.pontos for b in armaduras_do_edificio(e)[0] if b.posicao == "N2 positiva") == antes


def test_espacamento_mudado(_laje):
    e, lido = _laje()
    r = _positiva(lido)
    a, b = r["barras"][0], r["barras"][-1]
    r["barras"] = [[[p[0] + (b[0][0] - a[0][0]) * k / 66, *p[1:]] for p in a] for k in range(67)]                # 67 barras, 6670/66 = 101 mm
    _vem_e_fica(e, lido, ("Muda", f"{P} N1: na L1, 53 barras c/12,8 → 67 barras c/10,1"))
    (f,) = _ferros(_planta(e, "positiva"), 1)
    assert f.faixa[3] == 67 and f.faixa[2] == pytest.approx(0.101) and [f.faixa[k][0] for k in (0, 1)] == [0.1, 6.9]


def test_ponta_da_faixa_encurtada(_laje):
    e, lido = _laje()
    r = _positiva(lido)
    del r["barras"][:10]
    plano = _vem_e_fica(e, lido)
    (f,) = _ferros(_planta(e, "positiva"), 1)
    assert f.faixa[3] == 43 and f.faixa[2] == 0.13                               # o espaçamento escrito continua o do cálculo
    assert f.faixa[0][0] == pytest.approx(0.1 + 10 * 6.67 / 52, abs=0.002) and f.faixa[1][0] == 6.9
    assert any(q == "Confira" and "diminuiu 19 %" in t for q, t in plano.linhas)            # 10 de 53


def test_barras_mais_longas_so_numa_ponta(_laje):
    e, lido = _laje()
    r = _positiva(lido, "N2 positiva")
    for b in r["barras"]:                                                       # 30 cm a mais do lado direito, com a dobra
        for p in b[2:]:
            p[0] += 300
    plano = _vem_e_fica(e, lido)
    (f,) = _ferros(_planta(e, "positiva"), 2)
    assert f.comprimento_cm == 752 and [p[0] for p in f.pontos] == [-0.07, -0.07, 7.37, 7.37] and any("30 cm mais longas" in t for _q, t in plano.linhas)
    assert [t.texto for t in fdz.representacao(f, 50, formato=fdz.FORMATO_LAJE).textos if t.texto == "744"]                 # 714 + 30


def test_dobra_tirada_e_dobra_aumentada(_laje):
    e, lido = _laje()
    r = _positiva(lido, "N2 positiva")
    r["barras"] = [b[1:] for b in r["barras"]]                                  # sem a dobra da esquerda (4 cm)
    _vem_e_fica(e, lido)
    (f,) = _ferros(_planta(e, "positiva"), 2)
    assert len(f.pontos) == 3 and f.comprimento_cm == 718                       # 722 − 4


@pytest.mark.parametrize("quais, faixas", [
    (range(5), [(3, 5), (1, 48)]), (range(20, 30), [(1, 20), (3, 10), (1, 23)]), (range(0, 53, 2), None)])
def test_parte_das_barras_vira_posicao_nova_na_faixa_dela(_laje, quais, faixas):
    e, lido = _laje()
    _tirar(lido, _positiva(lido), quais, bitola="10")
    n = len(quais)
    _vem_e_fica(e, lido, ("Muda", f"{P} N1: na L1, {n} de 53 barras mudaram (ø6,3 → ø10) e são agora a N3"))
    d = _planta(e, "positiva")
    assert _tabela(d) == {1: (6.3, 53 - n), 2: (5.0, 14), 3: (10.0, n)}
    if faixas is None:                                                          # uma sim, uma não: duas faixas de 26 cm, uma sobre a outra
        assert all(q.faixa[2] == pytest.approx(0.257, abs=0.001) for m in (1, 3) for q in _ferros(d, m))
        (a,), (b,) = _ferros(d, 1), _ferros(d, 3)
        assert abs(a.faixa[0][1] - b.faixa[0][1]) > 0.05                       # em linhas diferentes
        return
    todos = sorted((*_ferros(d, 1), *_ferros(d, 3)), key=lambda f: f.faixa[0][0])
    assert [(f.marca, f.faixa[3]) for f in todos] == faixas and all(f.faixa[2] == 0.13 for f in todos)
    assert todos[0].faixa[0][0] == 0.1 and todos[-1].faixa[1][0] == 6.9 and all(a.faixa[1][0] == b.faixa[0][0] for a, b in zip(todos, todos[1:]))
    assert set(d.aplicacao["papeis"]) >= {o.id for o in d.objetos if o.ferro is not None}


def test_uma_barra_so_e_barras_tiradas_no_meio(_laje):
    e, lido = _laje()
    r = _positiva(lido)
    _tirar(lido, r, [30], bitola="12.5")
    del r["barras"][10:14]
    plano = _vem_e_fica(e, lido)
    d = _planta(e, "positiva")
    assert _tabela(d) == {1: (6.3, 48), 2: (5.0, 14), 3: (12.5, 1)}
    assert [f.faixa[3] for f in _ferros(d, 1)] == [10, 16, 22]
    (f,) = _ferros(d, 3)
    assert f.faixa[0] == f.faixa[1] and fdz.texto_chamada(f, formato=fdz.FORMATO_LAJE) == "1 N3 ø 12.5 C=324"
    assert any("sem barras no meio da faixa" in t for _q, t in plano.linhas)


def test_uma_borda_da_negativa(_laje):
    e, lido = _laje()
    _borda(lido, "y1")["bitola"] = "8"
    _vem_e_fica(e, lido, ("Muda", f"{N} N1: na L1, 43 barras mudaram (ø6,3 → ø8) e são agora a N2"))
    d = _planta(e, "negativa")
    assert _tabela(d) == {1: (6.3, 75), 2: (8.0, 43)} and [q[1] for q in _ferros(d, 2)[0].faixa[:2]] == [pytest.approx(2.39)] * 2


def test_as_quatro_bordas_continuam_a_mesma_posicao(_laje):
    e, lido = _laje()
    for r in _grupos(lido, "N1 negativa"):
        r["bitola"] = "8"
    _vem_e_fica(e, lido)
    assert _tabela(_planta(e, "negativa")) == {1: (8.0, 118)}


def test_negativo_mais_longo_em_duas_bordas_e_uma_posicao_so(_laje):
    e, lido = _laje()
    for lado, k, s in (("x0", 0, 200), ("x1", 0, -200)):                        # 20 cm a mais para dentro da laje
        for b in _borda(lido, lado)["barras"]:
            x = [p[0] for p in b]
            dentro = max(x) if s > 0 else min(x)
            for p in b:
                if abs(p[0] - dentro) < 1:
                    p[k] += s
    _vem_e_fica(e, lido)
    d = _planta(e, "negativa")
    assert _tabela(d) == {1: (6.3, 86), 2: (6.3, 32)} and {f.comprimento_cm for f in _ferros(d, 2)} == {120}


def test_mudar_duas_vezes_e_reenviar(_laje):
    e, lido = _laje()
    r = _tirar(lido, _positiva(lido), range(5), bitola="10")
    _aplicar(e, lido)
    r["bitola"] = "12.5"
    _vem_e_fica(e, lido)
    assert _tabela(_planta(e, "positiva"))[3] == (12.5, 5)
    armaduras, _ = armaduras_para_tekla(armaduras_do_edificio(e)[0], edificio_para_tekla(e))
    lido["armaduras"] = armaduras_lidas(armaduras)                              # o envio dá às barras os números daqui
    assert planejar(e, lido).linhas == NADA and any(q["nome"] == "N3 positiva" for q in lido["armaduras"])
    _tirar(lido, _positiva(lido), range(4), bitola="8")
    _vem_e_fica(e, lido)
    assert _tabela(_planta(e, "positiva")) == {1: (6.3, 44), 2: (5.0, 14), 3: (12.5, 5), 4: (8.0, 4)}


def test_editada_aqui_depois_o_3d_segue_a_planta(_laje):
    e, lido = _laje()
    _tirar(lido, _positiva(lido), range(5), bitola="10")
    _aplicar(e, lido)
    d = _planta(e, "positiva")
    o = next(o for o in d.objetos if o.ferro is not None and o.ferro.marca == 3)
    cd.HistoricoDocumento(d).executar(cd.editar_ferro(d, o.id, faixa=[*o.ferro.faixa[:3], 7]))
    assert Counter(b.posicao for b in armaduras_do_edificio(e)[0])["N3 positiva"] == 7
    assert not planejar(e, lido).diferenca.alterados                            # mudou dos dois lados: fica a daqui


def test_renumerar_depois(_laje):
    e, lido = _laje()
    _tirar(lido, _positiva(lido), range(5), bitola="10")
    _aplicar(e, lido)
    d = _planta(e, "positiva")
    cd.HistoricoDocumento(d).executar(cd.renumerar_ferros(d))
    _3d_e_o_de_la(e, lido)


def test_mudou_aqui_e_la_e_conflito(_laje):
    e, lido = _laje()
    d = _planta(e, "positiva")
    o = next(o for o in d.objetos if o.ferro is not None and o.ferro.marca == 1)
    cd.HistoricoDocumento(d).executar(cd.editar_ferro(d, o.id, bitola=8.0, aco="50A"))
    _positiva(lido)["bitola"] = "10"
    plano = planejar(e, lido)
    assert plano.diferenca.vazia and any(q == "Conflito" for q, _t in plano.linhas)


@pytest.mark.parametrize("mexer, motivo", [
    (lambda r: r["barras"].clear(), "Apague as barras"),
    (lambda r: r.update(barras=[[[*p[:2], p[2] + 60] for p in b] for b in r["barras"]]), "outra face"),
    (lambda r: r.update(barras=[[[p[0] + 30 * (k % 3) ** 2, *p[1:]] for p in b] for k, b in enumerate(r["barras"])]), "igualmente espaçadas"),
    (lambda r: r.update(bitola="7"), "não é bitola")])
def test_o_que_a_planta_nao_mostra_e_listado(_laje, mexer, motivo):
    e, lido = _laje()
    mexer(_positiva(lido))
    lido["armaduras"] = [r for r in lido["armaduras"] if r["barras"]]
    plano = planejar(e, lido)
    assert plano.diferenca.vazia and any(q == "Não veio" and motivo in t for q, t in plano.linhas), plano.linhas


# --- barras inclinadas em relação à laje (D-3658) ---------------------------------------------------------------------
def _inclinadas(graus, n=6, passo=150.0, comprimento=1500.0, z=2935.0, dobra=0.0, centro=(3500.0, 1500.0)):
    c, s = math.cos(math.radians(graus)), math.sin(math.radians(graus))
    saida = []
    for k in range(n):
        t = (k - (n - 1) / 2) * passo
        a, b = ((centro[0] + v * c - t * s, centro[1] + v * s + t * c) for v in (-comprimento / 2, comprimento / 2))
        saida.append([[*a, z + dobra]] * bool(dobra) + [[*a, z], [*b, z]] + [[*b, z + dobra]] * bool(dobra))
    return saida


@pytest.mark.parametrize("graus", [45, 30, -45, -60, 135])
def test_reforco_inclinado_na_positiva(_laje, graus):
    e, lido = _laje()
    _na_laje(lido, _inclinadas(graus))
    _vem_e_fica(e, lido, ("Nova", f"{P} N3: na L1, 6 barras ø10 c/15, C=150, feita no Tekla («REFORCO»)"))
    d = _planta(e, "positiva")
    (f,) = _ferros(d, 3)
    a, b = f.pontos
    g = math.degrees(math.atan2(b[1] - a[1], b[0] - a[0]))
    assert math.isclose((g - graus + 90) % 180, 90, abs_tol=0.01) and math.dist(a, b) == pytest.approx(1.5, abs=1e-4)
    p, q = f.faixa[:2]
    assert abs((q[0] - p[0]) * (b[0] - a[0]) + (q[1] - p[1]) * (b[1] - a[1])) < 1e-4 and math.dist(p, q) == pytest.approx(0.90, abs=1e-4)       # 5 × 15 + 15
    assert [sum(v) / 2 for v in zip(p, q)] != [0, 0] and f.faixa[2:] == [0.15, 6]
    # a barra desenhada é uma das de lá
    assert any(max(math.dist(u, [c / 1000 for c in v[:2]]) for u, v in zip(sorted(map(tuple, (a, b))), sorted(r[:2] for r in w))) < 1e-3
               for w in lido["armaduras"][-1]["barras"])


def test_inclinada_de_cima_com_dobras_vai_para_a_negativa_e_muda_de_novo(_laje):
    e, lido = _laje()
    r = _na_laje(lido, _inclinadas(45, z=2965.0, dobra=-50.0, n=5))
    _vem_e_fica(e, lido)
    d = _planta(e, "negativa")
    (f,) = _ferros(d, 2)
    # rebatidas para baixo e para a direita, como as outras da negativa: 5 cm na normal da barra
    for k, j in ((0, 1), (3, 2)):
        v = [x - y for x, y in zip(f.pontos[k], f.pontos[j])]
        assert v == pytest.approx([0.05 / math.sqrt(2), -0.05 / math.sqrt(2)], abs=1e-4)
    r["barras"], r["bitola"] = _inclinadas(45, z=2965.0, dobra=-50.0, n=8), "8"
    _vem_e_fica(e, lido)
    assert _tabela(_planta(e, "negativa"))[2] == (8.0, 8)


def test_a_do_calculo_girada_vira_posicao_inclinada(_laje):
    e, lido = _laje()
    r = _tirar(lido, _positiva(lido), range(20, 26))
    r["barras"] = _inclinadas(45, comprimento=2000.0, z=r["barras"][0][1][2])
    _vem_e_fica(e, lido)
    d = _planta(e, "positiva")
    assert _tabela(d) == {1: (6.3, 47), 2: (5.0, 14), 3: (6.3, 6)}
    (f,) = _ferros(d, 3)
    assert fdz.comprimento_cm(f) == 200 and math.degrees(math.atan2(*(f.pontos[1][k] - f.pontos[0][k] for k in (1, 0)))) == pytest.approx(45, abs=0.01)


def test_os_textos_da_inclinada_nao_ficam_sobre_os_outros(_laje):
    from estructo.aplicacoes import ferro_na_laje as fl
    e, lido = _laje()
    _na_laje(lido, _inclinadas(45, comprimento=1800.0))
    _aplicar(e, lido)
    d = _planta(e, "positiva")
    o = next(o for o in d.objetos if o.ferro is not None and o.ferro.marca == 3)
    textos, _linhas = fl.o_que_ja_ha(d, {o.id})
    meus = [fl._caixa(t, 0.05, True) for t in fdz.representacao(o.ferro, 50, formato=fdz.FORMATO_LAJE).textos]
    assert meus and not any(fl._tocam(a[1], b[1]) for a in meus for b in textos)


# --- outras lajes, e o detalhe mudado aqui depois da volta (revisão de 27/12/2026) -------------------------------------
@pytest.fixture(scope="module")
def _outras(lajes_padrao_tqs_d2463):
    """"duas": lajes contínuas (a N2 negativa passa sobre a viga comum; as positivas N1 e N3 se encontram nela). "nervurada": com capa e tela."""
    from estructo.aplicacoes import detalhar as dt
    from test_fatia_laje_continuidade import caso_duas
    from test_fatia_laje_nervurada import caso as caso_nervurada
    from test_tekla_armaduras_volta import _enviado
    feitas = {}
    for nome, (p, e, *_r) in (("duas", caso_duas(ly=7.0, hv=0.6, peso_vigas=True, carga=2.0)), ("nervurada", caso_nervurada(lajes=2))):
        comandos.aplicar(e, dt.detalhar(p, e, ("lajes",)).diferenca)
        feitas[nome] = e, _enviado(e)[1]
    return lambda nome: copy.deepcopy(feitas[nome])


def _editar(e, face, marca, k=0, **campos):
    d = _planta(e, face)
    o = _objetos(d, marca)[k]
    cd.HistoricoDocumento(d).executar(cd.editar_ferro(d, o.id, **campos))
    return d


def _objetos(d, marca):
    return sorted((o for o in d.objetos if o.ferro is not None and o.ferro.marca == marca), key=lambda o: tuple(min(map(tuple, o.ferro.faixa[:2]))))


def _onde_estao(e, posicao):
    return sorted(b.pontos for b in armaduras_do_edificio(e)[0] if b.posicao.startswith(posicao))


@pytest.mark.parametrize("n", [10, 38])
def test_o_negativo_de_continuidade_encurtado_nao_se_repete(_outras, n):
    e, lido = _outras("duas")
    (r,) = _grupos(lido, "N2 negativa")
    r["barras"].sort(key=min)
    assert len(r["barras"]) == 38
    m = _tirar(lido, r, range(n)) if n < 38 else r
    for b in m["barras"]:                                                       # 40 cm a menos só do lado da L1: o meio da barra passa para a L2
        x0 = min(p[0] for p in b)
        for p in b:
            p[0] += 400 * (abs(p[0] - x0) < 1)
    antes = _tabela(_planta(e, "negativa"))
    _vem_e_fica(e, lido)
    depois = _tabela(_planta(e, "negativa"))
    assert depois == ({**antes, 2: (6.3, 28), 3: (6.3, 10)} if n < 38 else antes)


def test_a_vizinha_na_viga_comum_nao_anda(_outras):
    e, lido = _outras("duas")
    antes = _onde_estao(e, "N3 positiva")
    r = _positiva(lido)
    r["bitola"] = "10"
    for b in r["barras"]:                                                       # e 3 cm mais longa na ponta de fora
        x0 = min(p[0] for p in b)
        for p in b:
            p[0] -= 30 * (abs(p[0] - x0) < 1)
    _vem_e_fica(e, lido)
    assert _onde_estao(e, "N3 positiva") == antes and len(antes) == 38


def test_a_tela_da_nervurada_fica_onde_estava_e_a_mudada_e_listada(_outras):
    e, lido = _outras("nervurada")
    antes = _onde_estao(e, "TELA")
    for r in _grupos(lido, "N1 negativa"):
        r["bitola"] = "16"
    _aplicar(e, lido)
    assert antes and _onde_estao(e, "TELA") == antes and planejar(e, lido).linhas == NADA
    tela = next(r for r in lido["armaduras"] if r["nome"].startswith("TELA"))
    tela["bitola"] = "4.2"
    plano = planejar(e, lido)
    assert plano.diferenca.vazia and any(q == "Não veio" and "A tela" in t for q, t in plano.linhas)


def test_duas_posicoes_mudadas_na_segunda_volta(_laje):
    e, lido = _laje()
    r = _tirar(lido, _positiva(lido), range(5), bitola="10")
    _aplicar(e, lido)
    r["bitola"] = "12.5"
    next(q for q in _grupos(lido, "N1 positiva") if q is not r)["bitola"] = "8"
    _vem_e_fica(e, lido)
    assert _tabela(_planta(e, "positiva")) == {1: (8.0, 48), 2: (5.0, 14), 3: (12.5, 5)}


def test_renumerada_depois_a_igual_fica_e_a_mudanca_nova_e_listada(_laje):
    e, lido = _laje()
    r = _tirar(lido, _positiva(lido), range(5), bitola="10")
    _aplicar(e, lido)
    d = _planta(e, "positiva")
    cd.HistoricoDocumento(d).executar(cd.renumerar_ferros(d))
    assert _tabela(d) == {1: (6.3, 48), 2: (10.0, 5), 3: (5.0, 14)}             # N3 → N2 e N2 → N3; no Tekla continuam N1 e N2
    assert planejar(e, lido).linhas == NADA
    r["bitola"] = "12.5"
    plano = planejar(e, lido)
    assert plano.diferenca.vazia and any(q == "Não veio" and "renumerado" in t for q, t in plano.linhas)


@pytest.mark.parametrize("marca, k, tabela", [(1, 1, {1: (6.3, 20), 2: (5.0, 14), 3: (10.0, 6), 4: (8.0, 27)}), (3, 0, {1: (6.3, 47), 2: (5.0, 14), 3: (8.0, 6)})])
def test_uma_faixa_editada_aqui_depois_nao_volta(_laje, marca, k, tabela):
    e, lido = _laje()
    r = _tirar(lido, _positiva(lido), range(20, 26), bitola="10")
    _aplicar(e, lido)
    d = _editar(e, "positiva", marca, k, bitola=8.0, aco="50A")
    assert _tabela(d) == tabela
    plano = planejar(e, lido)
    assert plano.diferenca.vazia and not plano.conflitos and [q for q, _t in plano.linhas].count("Confira") == 1, plano.linhas


@pytest.mark.parametrize("mexer", [
    lambda bs: ("bitola", bs), lambda bs: ("", bs[::2]), lambda bs: ("", [[[p[0] - 40, *p[1:]] for p in b] for b in bs]),
    lambda bs: ("", [[[p[0], p[1] + 200 * (p[1] > 1500), p[2]] for p in b] for b in bs])])
def test_a_faixa_editada_aqui_e_mudada_la_e_conflito(_laje, mexer):
    e, lido = _laje()
    r = _positiva(lido)
    _tirar(lido, r, range(20, 26), bitola="10")
    fim = _tirar(lido, r, range(20, 47))                                        # as 27 do fim, noutro grupo, ainda iguais
    _aplicar(e, lido)
    d = _editar(e, "positiva", 1, 1, bitola=8.0, aco="50A")
    tabela = {1: (6.3, 20), 2: (5.0, 14), 3: (10.0, 6), 4: (8.0, 27)}
    assert _tabela(d) == tabela
    campo, fim["barras"] = mexer(fim["barras"])
    if campo:
        fim[campo] = "12.5"
    plano = _aplicar(e, lido)
    assert plano.conflitos == 1 and _tabela(_planta(e, "positiva")) == tabela, plano.linhas


def test_faixa_apagada_aqui_depois_e_avisada(_laje):
    e, lido = _laje()
    _tirar(lido, _positiva(lido), range(5), bitola="10")
    _aplicar(e, lido)
    d = _planta(e, "positiva")
    cd.HistoricoDocumento(d).executar(cd.apagar(d, [_objetos(d, 3)[0].id]))
    plano = planejar(e, lido)
    assert plano.diferenca.vazia and any(q == "Confira" and "5 barras apagadas aqui" in t for q, t in plano.linhas)


def test_renumerar_junta_duas_iguais_e_as_barras_nao_andam(_laje):
    e, lido = _laje()
    r = _positiva(lido)
    _tirar(lido, r, range(5), bitola="10")
    outra = _tirar(lido, r, range(20, 25), bitola="12.5")
    for b in outra["barras"]:
        for p in b:
            p[0] += 9
    _aplicar(e, lido)
    d = _editar(e, "positiva", 4, bitola=10.0, aco="50A", comprimento_cm=324)
    cd.HistoricoDocumento(d).executar(cd.renumerar_ferros(d))
    assert sorted(_tabela(d).values()) == [(5.0, 14), (6.3, 43), (10.0, 10)]
    la = sorted(sorted(c[0] / 1000 for c in b)[0] for q in lido["armaduras"] if q["nome"] == "N1 positiva" and q["bitola"] == "10" for b in q["barras"])
    aqui = sorted(b.pontos[0][0] for b in armaduras_do_edificio(e)[0] if b.posicao.endswith("positiva") and b.bitola == 10)
    assert aqui[:5] == pytest.approx(la, abs=1e-4)


def test_a_inclinada_do_calculo_editada_aqui_continua_inclinada_e_aceita_mudanca(_laje):
    e, lido = _laje()
    r = _tirar(lido, _positiva(lido), range(20, 26))
    r["barras"] = _inclinadas(45, comprimento=2000.0, z=r["barras"][0][1][2])
    _aplicar(e, lido)
    antes, outra = _onde_estao(e, "N3 positiva"), copy.deepcopy(e)
    _editar(outra, "positiva", 3, bitola=8.0, aco="50A")
    depois = _onde_estao(outra, "N3 positiva")
    assert len(depois) == 6 and all(math.dist(p[:2], q[:2]) < 1e-3 for a, b in zip(antes, depois) for p, q in zip(sorted(a), sorted(b)))
    assert planejar(outra, lido).diferenca.vazia
    del r["barras"][4:]
    _vem_e_fica(e, lido)
    assert _tabela(_planta(e, "positiva"))[3] == (6.3, 4)
