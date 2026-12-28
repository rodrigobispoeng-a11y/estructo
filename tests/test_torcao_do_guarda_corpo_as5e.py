"""AS.5e (D-3724 e D-3725): a torção que a força no corrimão causa na viga em que o guarda-corpo se apoia. As contas de referência estão feitas à mão em cada teste."""
from __future__ import annotations

import copy
import math
from types import SimpleNamespace as Ns

import numpy as np
import pytest

from estructo.aco import torcao_barras as tb
from estructo.aco import verificacao_edificio as ve
from estructo.aco.materiais import GAMA_A1, E, G
from estructo.aco.secoes import secao
from estructo.aplicacoes import pilares_do_modelo as pdm
from estructo.modelo import Edificio, Material, Pavimento, Projeto
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import comandos as cm
from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo import elementos as el
from estructo.vigas import guarda_corpo as gc
from estructo.vigas import processamento as pr
from tests.test_macros_metalicas_met20d import _por

W, HP, U = "W 310 × 38,7", "HP 250 × 62,0", 'U 12" × 30,80'
PRESO, TALVEZ = tb.PRESO, tb.TALVEZ


# --- a barra com empenamento ------------------------------------------------------------------------------------------
def _a(s):
    return math.sqrt(E * s.cw / (G * s.j))


def _na_ponta_presa(z, L, a):
    """B na ponta x = 0, presa contra o empenamento, com T = 1 em `z` e a outra ponta livre para empenar (as duas sem girar). Pelo método das forças: com as duas livres,
    G·J·φ′(0) = (1 − z/L) − senh((L − z)/a)/senh(L/a); um bimomento unitário na ponta dá coth(L/a)/a − 1/L; B anula a soma."""
    return ((1 - z / L) - math.sinh((L - z) / a) / math.sinh(L / a)) / (1 / math.tanh(L / a) / a - 1 / L)


def test_uma_torcao_no_meio_e_o_balanco_pela_formula_fechada():
    s, L = secao(W), 6.0
    a = _a(s)
    assert a == pytest.approx(math.sqrt(200000 * 163890 / (77000 * 13.164)) / 100, rel=1e-3)         # Cw em cm⁶ e J em cm⁴
    bim, livre, empenada = tb.empenamento(s, L, [(3.0, 1.0)], [(0.0, PRESO), (6.0, PRESO)], [0.0, 3.0])
    # com as pontas livres para empenar, no meio, T·a/2·tanh(L/2a); com uma presa e a outra livre, o maior na presa (`_na_ponta_presa`)
    assert bim[1] == pytest.approx(a / 2 * math.tanh(L / 2 / a), rel=1e-3)
    assert bim[0] == pytest.approx(_na_ponta_presa(3.0, L, a), rel=1e-3) and bim[0] > a / 2 * math.tanh(L / 4 / a)
    # na ponta livre, G·J·φ′ = T/2·(1 − 1/cosh(L/2a)); na presa, a reação inteira vai pelo empenamento, e por equilíbrio ela é T/2 + B/L
    assert livre[0] == pytest.approx((1 - 1 / math.cosh(L / 2 / a)) / 2, rel=2e-3) and empenada[0] == pytest.approx(0.5 + bim[0] / L, rel=2e-3)
    # balanço com a ponta livre: no engaste, T·a·tanh(L/a); com a ponta presa contra o empenamento, T·a·tanh(L/2a), menor
    bim, _l, empenada = tb.empenamento(s, 2.0, [(2.0, 1.0)], [(0.0, PRESO)], [0.0])
    assert bim[0] == pytest.approx(a * math.tanh(2.0 / a), rel=1e-3) and empenada[0] == pytest.approx(1.0, rel=1e-3)


def test_o_maior_cobre_qualquer_rigidez_das_molas_e_nao_passa_do_limite_geral():
    s, L = secao(U), 7.0
    torques, x = [(p, 1.0) for p in (0.4, 1.6, 2.8, 4.0, 5.2, 6.6)], np.linspace(0.0, L, 15)
    nos = [(0.0, PRESO), (2.5, TALVEZ), (4.5, TALVEZ), (7.0, TALVEZ)]
    maior = tb.empenamento(s, L, torques, nos, x)
    # a mesma barra por diferenças finitas independentes: E·Cw·φ⁗ − G·J·φ″ = t, com molas ao acaso no giro e no empenamento
    n = 1401
    h = L / (n - 1)
    ej, gj, gera = 1e3 * E * s.cw, 1e3 * G * s.j, np.random.default_rng(3)
    d2 = (np.diag(np.full(n - 1, 1.0), 1) + np.diag(np.full(n - 1, 1.0), -1) - 2 * np.eye(n))[1:-1] / h ** 2
    d1 = (np.eye(n, k=1) - np.eye(n))[:-1] / h
    base = h * (ej * d2.T @ d2 + gj * d1.T @ d1)             # energia mínima
    f = np.zeros(n)
    for p, t in torques:
        f[round(p / h)] += t
    for _ in range(12):
        k = base.copy()
        for p, forca in ((0.0, 1e9), *((p, 10 ** gera.uniform(-1, 6)) for p in (2.5, 4.5, 7.0))):
            k[round(p / h), round(p / h)] += forca
        for i, j in ((0, 1), (n - 1, n - 2)):
            r = 10 ** gera.uniform(-1, 6) / h ** 2
            k[np.ix_((i, j), (i, j))] += r * np.array([[1, -1], [-1, 1]])
        bim = np.abs(ej * d2 @ np.linalg.solve(k, f))
        assert (np.interp(x[1:-1], np.linspace(h, L - h, n - 2), bim) <= 1.02 * maior[0][1:-1] + 0.01).all()
    # D-3813: |B| ≤ a·T*, com T* = 6 kN·m numa ponta só
    assert maior[0].max() <= _a(s) * 6.0 * (1 + 1e-6)


# --- a viga de aço no pórtico -----------------------------------------------------------------------------------------
def _modelo(vao: float = 6.0, perfil: str = W, balanco: float = 0.0, com_guarda: bool = True, **v):
    """Dois pilares e uma viga, com o balanço depois do segundo."""
    pavs = [Pavimento("Fundação", 0.0, 1.0, "Fundação"), Pavimento("Piso", 3.4, 3.4, "Cobertura")]
    e = Edificio("Teste", "Residencial", pavimentos=pavs)
    aco = {"perfil": HP} if perfil else {}
    e.pilares = [el.Pilar(nome=f"P{n}", x=x, y=0.0, nasce_pavimento_id=pavs[0].id, morre_pavimento_id=pavs[1].id, lances=[el.LancePilar(pavs[1].id, **aco)])
                 for n, x in enumerate((0.0, vao), 1)]
    viga = el.Viga(nome="V1", pontos=[(0.0, 0.0), (vao + balanco, 0.0)], apoios=[q.id for q in e.pilares], **({"perfil": perfil} if perfil else {"b": 0.20, "h": 0.50}))
    pavs[1].vigas.append(viga)
    if com_guarda:
        _por(e, cj.GUARDA_CORPO, base=[viga.id], **v)
    return Projeto(edificios=[e], materiais=[Material("C30", 30.0)]), e


def _resolver(p, e):
    v = ve.Verificador(p, e, pdm.portico_resolvido(p, e))
    return v, v.resultado()


def _torcao(r, nome="V1"):
    return next((q for x in r.perfis if x.nome.startswith(nome) for q in x.verificacoes if q.nome == ve.TORCAO), None)


def test_viga_de_aco_entre_dois_pilares_a_mao():
    p, e = _modelo()
    v, r = _resolver(p, e)
    # 1,5 · 1,0 kN/m, do eixo do corrimão (alto em 1,10 m, tubo Ø42,2) ao da viga: 1,10 − 0,0211 + 0,31/2 = 1,2339 m; cada montante leva o corrimão dele
    from estructo.cargas.forca_no_corrimao import montantes
    from estructo.modelo.ligacoes_modelo import dos_perfis
    c = e.conjuntos_metalicos[0]
    lista = montantes(e, c, {b.id: b for b in e.barras_metalicas}, dos_perfis(e)).lista
    comprimento = sum(m.leva for m in lista)
    assert 6.0 <= comprimento <= 7.3                         # as pontas levam ao menos os 0,60 m do painel
    t = [(m.barra.inicio[0], 1.5 * m.leva * 1.2339) for m in lista]
    s, L = secao(W), 6.0
    a = _a(s)
    bim = max(sum(m * _na_ponta_presa(z, L, a) for z, m in t if 0 < z < L), sum(m * _na_ponta_presa(L - z, L, a) for z, m in t if 0 < z < L))
    q = _torcao(r)
    dela = next(y.valor for y in q.passos if y.simbolo == "bimomento do guarda-corpo")
    assert dela == pytest.approx(bim, rel=5e-3)
    # σ = B·ω/Cw, ω = (0,31 − 0,0097)·0,165/4; fy/1,10 = 345/1,10; a flexão nessa seção é pequena
    sigma = bim * (0.31 - 0.0097) * 0.165 / 4 / s.cw / 1e3
    assert q.aproveitamento == pytest.approx(sigma / (345 / GAMA_A1), rel=0.06) and q.aproveitamento > sigma / (345 / GAMA_A1)
    assert q.item == "5.5.2.3" and q.combinacao.endswith("com a força no corrimão")
    # a força também flete a viga de lado: q·L²/8 com as pontas livres e q·L²/24 com elas presas
    my = next(y for x in r.perfis if x.nome == "V1" for y in x.verificacoes if y.nome == ve.MY).solicitante
    assert 1.5 * L ** 2 / 24 < my < 1.10 * 1.5 * L ** 2 / 8
    # e chega ao pilar
    assert any(y.combinacao.endswith("com a força no corrimão") for x in r.perfis if x.tipo == "Pilar" for y in x.verificacoes)
    assert any("ligação rotulada ou sem conta das pontas de V1" in x for x in r.avisos)
    assert v.corrimao.nas_pontas["V1"] <= sum(m for _z, m in t) * (1 + 1e-6)          # nunca mais que tudo o que se aplicou


@pytest.mark.parametrize("balanco", [0.0, 1.5])
def test_pavimento_repetido_da_o_mesmo_que_dois_pavimentos(balanco):
    """O guarda-corpo está só na primeira repetição. A referência é o mesmo edifício com os dois pisos lançados à parte."""
    def feito(repetido: bool):
        p, e = _modelo(balanco=balanco)
        piso = e.pavimentos[1]
        if repetido:
            piso.repeticoes = 2
        else:
            alto = copy.deepcopy(piso)
            alto.id, alto.nome, alto.cota, alto.vigas[0].id = "PISO2", "Piso 2", 6.8, "V1ALTA"
            e.pavimentos.append(alto)
            for q in e.pilares:
                q.morre_pavimento_id = alto.id
                q.lances.append(el.LancePilar(alto.id, perfil=HP))
        v, r = _resolver(p, e)
        vigas = [(k, x) for k, x in enumerate(v.pecas) if x.tipo == "Viga"]
        diretas = [v.corrimao.direta(k, x, v._estacoes[k][1]) for k, x in vigas]
        return [None if d is None else np.array(d) for d in diretas], [r.perfis[k].aproveitamento for k, _x in vigas], v.corrimao.nas_pontas["V1"]
    (diretas, usos, na_ponta), (alvo, dos_dois, ponta) = feito(True), feito(False)
    n = len(alvo) // 2
    assert [d is None for d in diretas] == [d is None for d in alvo] == [False] * n + [True] * n
    for d, a in zip(diretas[:n], alvo):
        assert d == pytest.approx(a)
    assert usos == pytest.approx(dos_dois) and na_ponta == pytest.approx(ponta) and max(usos[n:]) < 0.05


def test_balanco_soma_tudo_no_pilar_e_o_u_tem_conta():
    p, e = _modelo(4.0, HP, balanco=1.5)
    v, r = _resolver(p, e)
    k = next(k for k, x in enumerate(v.pecas) if x.livre)
    _b, livre, empenada = v.corrimao.direta(k, v.pecas[k], v._estacoes[k][1])                       # noqa: SLF001
    no_balanco = sum(abs(float(t[0])) for q in v.corrimao._torques for lista in q.values() for z, t in lista if z > 4.0 + 1e-6)          # noqa: SLF001
    # no pilar, o torque inteiro do balanço; na ponta livre, nada
    assert max(livre[0] + empenada[0], livre[-1] + empenada[-1]) >= no_balanco * (1 - 1e-6) > 0.0
    vaos = v.corrimao._vinculos(e.pavimentos[-1].vigas[0].id)[1]                                    # noqa: SLF001
    assert vaos == [(pytest.approx(0.0), PRESO), (pytest.approx(4.0), PRESO)]
    p, e = _modelo(3.0, U)
    _v, r = _resolver(p, e)
    assert _torcao(r).aproveitamento > 0.0 and not any("sem verificação da torção" in a for a in r.avisos)


def test_pilar_que_nasce_na_viga_nao_segura_o_giro():
    p, e = _modelo()
    viga = e.pavimentos[-1].vigas[0]
    cima = Pavimento("Cobertura", 6.8, 3.4, "Cobertura")
    e.pavimentos.append(cima)
    e.pilares.append(el.Pilar(nome="P9", x=3.0, y=0.0, nasce_em="Viga", nasce_pavimento_id=e.pavimentos[1].id, morre_pavimento_id=cima.id, lances=[el.LancePilar(cima.id, perfil=HP)]))
    v, _r = _resolver(p, e)
    assert v.corrimao._vinculos(viga.id)[1] == [(pytest.approx(0.0), PRESO), (pytest.approx(3.0), TALVEZ), (pytest.approx(6.0), PRESO)]        # noqa: SLF001


def test_o_piso_dispensa_e_sem_guarda_corpo_nada_muda():
    p, e = _modelo(com_guarda=False)
    _v, antes = _resolver(p, e)
    g = _por(e, cj.GUARDA_CORPO, base=[e.pavimentos[-1].vigas[0].id])
    m = copy.deepcopy(g)
    m.parametros["piso_segura"] = True
    cm.aplicar(e, cj.lancar(e, m))
    _v, r = _resolver(p, e)
    assert _torcao(r) is None and _torcao(antes) is None
    x = next(x for x in r.perfis if x.tipo == "Guarda-corpo")
    assert any("o piso a segura" in a for a in x.avisos) and not any("torção" in a for a in r.avisos)


@pytest.mark.parametrize("perfil", ["TR 200 × 100 × 3,75", "TR 200 × 100 × 12,50"])
def test_no_tubo_vale_a_resistencia_a_torcao(perfil):
    p, e = _modelo(3.0, perfil, fixacao=cj.EM_CIMA)
    v, r = _resolver(p, e)
    q = _torcao(r)
    total = sum(abs(float(t[0])) for d in v.corrimao._torques for lista in d.values() for _z, t in lista)          # noqa: SLF001
    # uma ponta só segurando tudo (D-3813)
    assert q is None or q.item == "5.5.2.2"                 # sem a linha, a torção não passa de 20 % de TRd
    s = secao(perfil)
    # TRd = 0,60·fy·2·Ae·t/1,10 com Ae entre os eixos das paredes (sem flambagem nessas espessuras; os cantos arredondados tiram até 6 %)
    trd = 0.60 * v._com(0, "")[1].fy * 2 * (0.2 - s.tw) * (0.1 - s.tw) * s.tw / GAMA_A1 * 1e3          # noqa: SLF001
    assert not 0.17 < total / trd < 0.23 and (q is None) == (total <= 0.2 * trd)
    assert v.corrimao.nas_pontas["V1"] == pytest.approx(total, rel=1e-6)


def test_barra_que_continua_noutra_sem_apoio_fica_em_aviso():
    p, e = _modelo(com_guarda=False)
    z = 3.4
    meio = [bm.BarraMetalica(nome=n, inicio=a, fim=b, perfil=W, funcao="Barra") for n, a, b in (("B1", (0.0, 0.0, z), (2.0, 0.0, z)), ("B2", (2.0, 0.0, z), (6.0, 0.0, z)))]
    e.pavimentos[-1].vigas.clear()
    e.barras_metalicas += meio
    _por(e, cj.GUARDA_CORPO, base=[b.id for b in meio])
    v, r = _resolver(p, e)
    assert v._juncoes.emendadas                               # noqa: SLF001
    assert any("torção que ele causa em B1" in a for a in r.avisos)


def _avisos_com_piso(contorno=None, rebaixo=0.0, chapa=None, **v):
    p, e = _modelo(com_guarda=False)
    pav = e.pavimentos[-1]
    if contorno:
        pav.lajes.append(el.Laje(nome="L1", contorno=contorno, espessura=0.10, rebaixo=rebaixo))
    if chapa:
        e.chapas_metalicas.append(chapa)
    _por(e, cj.GUARDA_CORPO, base=[pav.vigas[0].id], **v)
    _v, r = _resolver(p, e)
    return r


def test_sugere_a_marca_quando_ha_piso_junto_da_viga():
    from estructo.modelo.pecas_soldadas import GRADES, ChapaMetalica, altura_da_grade
    def dica(r):
        return [a for a in r.avisos if "marque «O piso segura a viga»" in a]
    laje = [(0.0, 0.0), (6.0, 0.0), (6.0, 3.0), (0.0, 3.0)]
    com = _avisos_com_piso(laje)
    assert dica(com) == ["Guarda-corpo (GC1): laje L1 junto de V1: se estiver presa nela, marque «O piso segura a viga», e a força no corrimão deixa de torcer a viga e de "
                         "fleti-la de lado."]
    # só sugere: a conta continua, e a rotação em serviço sai na lista do que falta
    assert _torcao(com).aproveitamento > 1.0 and any("sem verificação da rotação de V1 em serviço" in a for a in com.avisos)
    assert any("marque «O piso segura a viga»" in a for x in com.perfis if x.tipo == "Guarda-corpo" for a in x.avisos)
    # marcada, some tudo; sem laje, com ela longe, só num pedaço ou noutra altura, não sugere
    marcada = _avisos_com_piso(laje, piso_segura=True)
    assert not dica(marcada) and not any("rotação de V1" in a for a in marcada.avisos)
    for contorno, rebaixo in ((None, 0.0), ([(x, y + 1.0) for x, y in laje], 0.0), ([(x / 3, y) for x, y in laje], 0.0), (laje, 1.0)):
        assert not dica(_avisos_com_piso(contorno, rebaixo))
    grade = ChapaMetalica(nome="GR1", origem=(0.0, 0.0, 3.4), u=(1.0, 0.0, 0.0), v=(0.0, 1.0, 0.0), contorno=laje, grade=GRADES[2], espessura=altura_da_grade(GRADES[2]))
    assert dica(_avisos_com_piso(chapa=grade))[0].startswith("Guarda-corpo (GC1): piso de grade ou de chapa junto de V1: se estiver preso nela")


def test_viga_de_altura_variavel_fica_em_aviso():
    from estructo.modelo.perfis_metalicos import nome_variavel
    p, e = _modelo(4.0, com_guarda=False)
    e.pavimentos[-1].vigas.clear()
    b = bm.BarraMetalica(nome="B1", inicio=(0.0, 0.0, 3.4), fim=(4.0, 0.0, 3.4), perfil=nome_variavel(300, 450, 200, 6.3, 12.5), funcao="Barra")
    e.barras_metalicas.append(b)
    _por(e, cj.GUARDA_CORPO, base=[b.id])
    _v, r = _resolver(p, e)
    assert _torcao(r, "B1") is None and any("torção que ele causa em B1, de até" in a for a in r.avisos)


def test_vao_quebrado_varia_pouco_a_pouco():
    """Estações e montantes a décimos de milímetro uns dos outros não estragam a conta."""
    valores = [_torcao(_resolver(*_modelo(v))[1]).aproveitamento for v in (5.17, 5.1705, 5.18, 5.32, 5.3287, 5.33, 5.4982, 5.50, 5.7807)]
    assert valores == sorted(valores) and valores[0] == pytest.approx(1.20, abs=0.02) and valores[-1] < 1.5
    s, a = secao(W), _a(secao(W))
    for longe in (0.0, 1e-5, 2e-5, 1e-4, 1e-3, 3e-3):
        bim, _l, _e = tb.empenamento(s, 6.0, [(3.0 + longe, 1.0)], [(0.0, PRESO), (6.0, PRESO)], [0.0, 3.0])
        assert bim[0] == pytest.approx(_na_ponta_presa(3.0, 6.0, a), rel=2e-3)


def test_muitas_vigas_que_chegam(monkeypatch):
    """Acima de 16 vínculos incertos nem todas as combinações entram: comparada com a de todas elas."""
    s, L = secao(W), 13.5
    nos = [(0.0, PRESO), *((1.5 * k, TALVEZ) for k in range(1, 9)), (L, PRESO)]                  # 18 vínculos
    torques, x = [(0.3 + 1.17 * k, 1.0) for k in range(12)], np.linspace(0.0, L, 28)
    janelas = tb.empenamento(s, L, torques, nos, x)
    monkeypatch.setattr(tb, "CHAVES", 18)
    todos = tb.empenamento(s, L, torques, nos, x)
    for a, b in zip(janelas, todos):
        assert a.max() == pytest.approx(b.max(), rel=1e-6) and (a <= b * (1 + 1e-9)).all() and (a >= 0.98 * b).all()


def test_barra_inclinada_e_viga_em_l():
    for dz in (0.1, 0.8, 1.0, 1.5):
        p, e = _modelo(com_guarda=False)
        e.pavimentos[-1].vigas.clear()
        b = bm.BarraMetalica(nome="B1", inicio=(0.0, 0.0, 3.4), fim=(6.0, 0.0, 3.4 + dz), perfil=W, funcao="Barra")
        e.barras_metalicas.append(b)
        _por(e, cj.GUARDA_CORPO, base=[b.id])
        assert _torcao(_resolver(p, e)[1], "B1").aproveitamento > 1.0
    # a L sem pilar no canto não tem a conta da barra reta: vale o limite, maior, e a Central avisa
    for curto in (1.0, 3.0):
        p, e = _modelo(5.0, com_guarda=False)
        viga = e.pavimentos[-1].vigas[0]
        e.pilares[0].x, e.pilares[0].y = 0.0, curto
        viga.pontos = [(0.0, curto), (0.0, 0.0), (5.0, 0.0)]
        _por(e, cj.GUARDA_CORPO, base=[viga.id])
        _v, r = _resolver(p, e)
        assert _torcao(r).aproveitamento > 1.2 and any("torção que ele causa em V1" in a for a in r.avisos)


# --- a viga de concreto -----------------------------------------------------------------------------------------------
def _vaos(apoios, *vaos):
    """`apoios`: um a mais que os `vaos` (s0, s1); P, V ou nada."""
    q = [Ns(tipo={"P": "pilar", "V": "viga"}[a]) if a != "-" else None for a in apoios]
    return [Ns(s0=a, s1=b, apoio_esq=q[k], apoio_dir=q[k + 1]) for k, (a, b) in enumerate(vaos)]


def test_torcao_do_vao_a_mao():
    cargas = [(0.0, 9.0), (1.0, 2.0), (3.0, 2.0), (4.0, 9.0)]                                    # as das faces não torcem o vão
    um = (0.0, 4.0)
    # à esquerda: (2·3 + 2·1)/4 = 2,0; entre os montantes, 2 − 2 = 0; à direita, −2
    assert [gc.torcao(_vaos("PP", um), cargas, x) for x in (0.0, 2.0, 4.0, -0.1, 4.1)] == pytest.approx([2.0, 0.0, 2.0, 2.0, 2.0])
    # a viga da direita cede: o pilar leva os 4,0 e mais o montante que está na face dela
    assert gc.torcao(_vaos("PV", um), cargas[:3], 0.0) == pytest.approx(4.0) and gc.torcao(_vaos("VP", um), cargas[1:], 4.0) == pytest.approx(4.0)
    # balanço, de cada lado
    assert gc.torcao(_vaos("P-", um), cargas[:3], 0.0) == pytest.approx(4.0) and gc.torcao(_vaos("-P", um), cargas[1:], 4.0) == pytest.approx(4.0)
    assert gc.torcao(_vaos("-P", um), cargas[1:3], 0.0) == pytest.approx(0.0)


def test_torcao_da_viga_continua_sobre_outra_viga():
    """Pilar, viga e pilar, 2 + 8 m, 1 kN·m a cada metro: se a viga do meio cede, o vão é de 10 m."""
    cargas = [(k + 0.5, 1.0) for k in range(10)]
    pvp, ppp = _vaos("PVP", (0.0, 1.9), (2.1, 10.0)), _vaos("PPP", (0.0, 1.9), (2.1, 10.0))
    assert gc.torcao(pvp, cargas, 0.0) == pytest.approx(sum(10 - k - 0.5 for k in range(10)) / 10) == pytest.approx(5.0)
    assert gc.torcao(ppp, cargas, 0.0) == pytest.approx((1.4 + 0.4) / 1.9)
    # dos dois lados do apoio do meio: segurando, o vão de 7,9 m dá a maior
    assert gc.torcao(pvp, cargas, 2.0) == pytest.approx(sum(10 - k - 0.5 for k in range(2, 10)) / 7.9)
    # sem pilar nenhum, uma das vigas segura tudo
    assert gc.torcao(_vaos("VV", (0.0, 10.0)), cargas, 0.0) == pytest.approx(10.0)


def _processar(**v):
    p, e = _modelo(5.0, "", **v)
    pav = e.pavimentos[-1]
    return next(iter(pr.processar_pavimento(p, e, pav.id).vigas.values()))


def test_viga_de_concreto_com_laje_sugere_a_marca():
    p, e = _modelo(5.0, "", com_guarda=False)
    pav = e.pavimentos[-1]
    pav.lajes.append(el.Laje(nome="L1", contorno=[(0.0, 0.0), (5.0, 0.0), (5.0, 3.0), (0.0, 3.0)], espessura=0.10))
    _por(e, cj.GUARDA_CORPO, base=[pav.vigas[0].id])
    vp = next(iter(pr.processar_pavimento(p, e, pav.id).vigas.values()))
    assert any(a.startswith("Laje junto de V1: se estiver presa nela, marque") for a in vp.avisos) and not any("flexão de lado da força" in a for a in vp.avisos)


def test_viga_de_concreto_em_l_avisa_quando_nao_ha_pilar_no_canto():
    for no_canto in (False, True):
        p, e = _modelo(5.0, "", com_guarda=False)
        pav, viga = e.pavimentos[-1], e.pavimentos[-1].vigas[0]
        novo = copy.deepcopy(e.pilares[0])
        novo.id, novo.nome, novo.y = "p3", "P3", 3.0
        e.pilares = [novo, *e.pilares] if no_canto else [novo, e.pilares[1]]
        viga.pontos, viga.apoios = [(0.0, 3.0), (0.0, 0.0), (5.0, 0.0)], [q.id for q in e.pilares]
        _por(e, cj.GUARDA_CORPO, base=[viga.id])
        r = next(iter(pr.processar_pavimento(p, e, pav.id).vigas.values()))
        assert r.erro is None and any("muda de direção sem pilar no canto" in a for a in r.avisos) != no_canto


def test_viga_de_concreto_leva_a_torcao_no_estribo():
    sem, com = _processar(com_guarda=False), _processar()
    assert sem.erro is None and com.erro is None
    antes, depois = sem.dimensionamento.cortante[0], com.dimensionamento.cortante[0]
    # três montantes no vão, a cada 1,20 m (os das pontas ficam sobre os pilares): 1,4 · 1,0 kN/m · 1,20 m · (1,10 − 0,0211 + 0,25) m = 2,233 kN·m cada; metade em cada pilar
    assert antes.tsd < 0.05 and depois.tsd == pytest.approx(3 * 2.2326 / 2, rel=1e-3)
    # A90/s = T/(2·Ae·fywd), θ = 45°, com Ae pela parede equivalente e o CA-50 com 5.000 kgf/cm²
    t = depois.torcao
    assert t.a90 == pytest.approx(100 * depois.tsd / (2 * t.parede.ae * 49.033 / 1.15), rel=1e-4)
    # com 1,0 kN/m o mínimo ainda governa o estribo; com 3,0, a torção pede mais que ele
    forte = _processar(horizontal=3.0).dimensionamento.cortante[0]
    assert forte.tsd == pytest.approx(3 * depois.tsd) and forte.estribos.por_ramo >= forte.torcao.a90 > antes.estribos.por_ramo and forte.estribos.total > antes.estribos.total
    assert any("torção do guarda-corpo" in a for a in com.avisos) and any("flexão de lado" in a for a in com.avisos)
    segura = _processar(piso_segura=True)
    assert segura.dimensionamento.cortante[0].tsd == pytest.approx(antes.tsd) and not any("guarda-corpo" in a for a in segura.avisos)
