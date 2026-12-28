"""AS.2l (D-4166): torção na verificação das vigas de aço, com os esforços do pórtico. As contas de referência estão feitas à mão em cada teste."""
from __future__ import annotations

import dataclasses
import math

import numpy as np
import pytest

from estructo.aco import torcao_barras as tb
from estructo.aco import verificacao_edificio as ve
from estructo.aco.materiais import GAMA_A1, E, G
from estructo.aco.secoes import secao
from estructo.aplicacoes import pilares_do_modelo as pdm
from estructo.modelo import Edificio, Material, Pavimento, Projeto
from estructo.modelo import elementos as el

W, HP, U = "W 310 × 38,7", "HP 250 × 62,0", 'U 12" × 30,80'
BRACO = 0.165 / 2 + 0.246 / 2                                # m, das faces encostadas (D-4165)


def _a(s):
    return math.sqrt(E * s.cw / (G * s.j))


def _diagrama(L, z, n=24, t=1.0):
    """(x, T) da barra de pontas em garfo com o torque `t` em z: t·(1 − z/L) antes dele e −t·z/L depois, com a seção dele dos dois lados."""
    x = np.sort(np.concatenate([np.linspace(0.0, L, n + 1)[np.abs(np.linspace(0.0, L, n + 1) - z) > 1e-9], [z, z]]))
    depois = np.arange(len(x)) > np.flatnonzero(np.abs(x - z) < 1e-9)[0]
    return x, np.where(depois, -t * z / L, t * (1 - z / L))


# --- a barra ----------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("z", [1.0, 3.0, 4.5])
def test_do_diagrama_pela_formula_fechada(z):
    """Vlasov, com T unitário em z. Pontas livres para empenar: B(z) = a·senh(z/a)·senh((L − z)/a)/senh(L/a). Uma presa: B nela pelo método das forças,
    [(1 − z/L) − senh((L − z)/a)/senh(L/a)]/[coth(L/a)/a − 1/L]. As duas presas e z no meio: a/2·tanh(L/4a), menor que a de uma só."""
    s, L = secao(W), 6.0
    a = _a(s)
    x, t = _diagrama(L, z)
    bim, livre, empenada, inteira = tb.do_diagrama(s, x, t[None], [0.0, L], [])
    na_carga = a * math.sinh(z / a) * math.sinh((L - z) / a) / math.sinh(L / a)
    presa = lambda z: ((1 - z / L) - math.sinh((L - z) / a) / math.sinh(L / a)) / (1 / math.tanh(L / a) / a - 1 / L)  # noqa: E731
    k = int(np.flatnonzero(np.abs(x - z) < 1e-9)[0])
    assert bim[0, k] == pytest.approx(na_carga, rel=1e-9)
    assert (bim[0, 0], bim[0, -1]) == (pytest.approx(presa(z), rel=1e-9), pytest.approx(presa(L - z), rel=1e-9))
    # na ponta presa a torção inteira é a do empenamento, e o apoio leva a parte da estática mais B/L; livre, a de Saint-Venant
    assert empenada[0, 0] == pytest.approx(1 - z / L + presa(z) / L, rel=1e-9)
    assert inteira[0, 0] == pytest.approx(empenada[0, 0], rel=1e-9) and inteira[0, 0] < livre[0, 0] + empenada[0, 0] - 0.05
    assert livre[0, 0] == pytest.approx((1 - z / L) - math.sinh((L - z) / a) / math.sinh(L / a), rel=1e-9)


def test_do_diagrama_no_balanco_e_na_continua():
    """Balanço de 2 m com torque na ponta: no apoio, a·tanh(c/a) com o empenamento preso. Contínua de dois vãos com o torque só no primeiro: no segundo, sem torque, o
    bimomento do apoio do meio morre até a ponta."""
    s = secao(W)
    a, x = _a(s), np.linspace(0.0, 2.0, 9)
    bim, _l, empenada, _i = tb.do_diagrama(s, x, np.ones((1, 9)), [0.0], ["j"])
    assert bim[0, 0] == pytest.approx(a * math.tanh(2.0 / a), rel=1e-9) and bim[0, -1] == pytest.approx(0.0, abs=1e-12) and empenada[0, 0] == pytest.approx(1.0)
    x1, t1 = _diagrama(4.0, 2.0)
    x, t = np.concatenate([x1, 4.0 + np.linspace(0.0, 4.0, 13)]), np.concatenate([t1, np.zeros(13)])
    bim = tb.do_diagrama(s, x, t[None], [0.0, 4.0, 8.0], [])[0][0]
    # três momentos, pontas livres: B1·2·(coth(L/a)/a − 1/L) = giro da ponta do 1.º vão com o torque no meio
    giro = 0.5 - math.sinh(2.0 / a) / math.sinh(4.0 / a)
    unido = giro / (2 * (1 / math.tanh(4.0 / a) / a - 0.25))
    segundo = bim[len(x1):]
    assert unido <= segundo[0] * (1 + 1e-9) and segundo[0] > segundo[3] > segundo[6] > segundo[9]


def test_do_diagrama_por_diferencas_finitas():
    """E·Cw·φ⁗ − G·J·φ″ = t em três vãos com balanço, cinco torques e molas ao acaso no empenamento dos apoios: nenhuma passa do que a conta dá. O diagrama de entrada é o da
    barra sem empenamento, o do pórtico."""
    s, L, apoios = secao(U), 9.0, [0.0, 3.0, 7.0]
    torques, n = [(1.2, 1.0), (2.4, -0.6), (4.0, 1.5), (6.1, 0.8), (9.0, 0.7)], 1801
    h, ej, gj, sorteio = L / (n - 1), 1e3 * E * s.cw, 1e3 * G * s.j, np.random.default_rng(5)
    d2 = (np.diag(np.full(n - 1, 1.0), 1) + np.diag(np.full(n - 1, 1.0), -1) - 2 * np.eye(n))[1:-1] / h ** 2
    d1 = (np.eye(n, k=1) - np.eye(n))[:-1] / h
    f = np.zeros(n)
    for p, q in torques:
        f[round(p / h)] += q

    def resolver(ej, molas):
        k = h * (ej * d2.T @ d2 + gj * d1.T @ d1)
        for p in apoios:
            k[round(p / h), round(p / h)] += 1e9
        for p, r in zip(apoios, molas):
            i = max(round(p / h), 1)
            k[np.ix_((i - 1, i + 1), (i - 1, i + 1))] += r / (4 * h * h) * np.array([[1, -1], [-1, 1]])
        return np.linalg.solve(k, f)
    x = np.sort(np.concatenate([np.linspace(0.0, L, 91), *([p, p] for p in (1.2, 2.4, 3.0, 4.0, 6.1, 7.0))]).round(6))
    x = np.array([v for k, v in enumerate(x) if k < 2 or v != x[k - 2]])
    puro = gj * d1 @ resolver(0.0, (0, 0, 0))                                  # por trecho da malha
    lado = np.array([-0.5 if k + 1 < len(x) and x[k + 1] == v or k == len(x) - 1 else 0.5 for k, v in enumerate(x)])
    t = puro[np.clip((x / h + lado).astype(int), 0, n - 2)]
    bim, livre, *_ = tb.do_diagrama(s, x, t[None], apoios, ["j"])
    perto = 0.0
    for q in range(14):
        phi = resolver(ej, [0.0] * 3 if q == 0 else 10 ** sorteio.uniform(-1, 6, 3))
        meu = np.interp(np.linspace(h, L - h, n - 2), x, bim[0])
        assert (np.abs(ej * d2 @ phi) <= meu * 1.02 + 0.01).all()
        assert (np.abs(gj * d1 @ phi) <= np.interp(np.linspace(h / 2, L - h / 2, n - 1), x, livre[0]) * 1.02 + 0.03).all()
        perto = max(perto, float((np.abs(ej * d2 @ phi)).max()))
    assert perto > 0.7 * bim.max()                                             # e a conta não se afasta delas


def test_varias_combinacoes_de_uma_vez():
    s = secao(W)
    x, t = _diagrama(6.0, 2.0)
    juntas = tb.do_diagrama(s, x, np.stack([t, -3 * t, 0 * t]), [0.0, 6.0], [])
    uma = tb.do_diagrama(s, x, t[None], [0.0, 6.0], [])
    for q, r in zip(juntas, uma):
        assert q[0] == pytest.approx(r[0]) and q[1] == pytest.approx(3 * r[0]) and np.abs(q[2]).max() == 0.0


# --- a viga no pórtico ------------------------------------------------------------------------------------------------
def _modelo(perfil=W, vao=6.0, x=3.0, lado=1.0, carga=0.0, balanco=0.0, meia=0.165 / 2):
    """Dois pilares, a viga V1 e o P9, de topo solto, preso no lado dela em `x`. `carga`: kN/m permanentes na V1; `meia`: a meia largura dela."""
    pavs = [Pavimento("Fundação", 0.0, 1.0, "Fundação"), Pavimento("Piso", 3.4, 3.4, "Tipo"), Pavimento("Cobertura", 12.4, 9.0, "Cobertura")]
    e = Edificio("Teste", "Residencial", pavimentos=pavs)
    e.pilares = [el.Pilar(nome=f"P{n}", x=px, y=0.0, nasce_pavimento_id=pavs[0].id, morre_pavimento_id=pavs[1].id, lances=[el.LancePilar(pavs[1].id, perfil=HP)])
                 for n, px in enumerate((0.0, vao), 1)]
    v = el.Viga(nome="V1", pontos=[(0.0, 0.0), (vao + balanco, 0.0)], apoios=[q.id for q in e.pilares], perfil=perfil)
    if carga:
        v.cargas = [el.CargaAplicada(valor=carga)]
    pavs[1].vigas.append(v)
    if x is not None:
        e.pilares.append(el.Pilar(nome="P9", x=x, y=lado * (meia + 0.123), nasce_em="Viga", nasce_pavimento_id=pavs[1].id, morre_pavimento_id=pavs[2].id,
                                  lances=[el.LancePilar(pavs[2].id, perfil=HP)]))
    return Projeto(edificios=[e], materiais=[Material("C30", 30.0)]), e


def _resolver(p, e):
    v = ve.Verificador(p, e, pdm.portico_resolvido(p, e))
    return v, v.resultado()


def _torcao(r, nome="V1"):
    return next((q for x in r.perfis if x.nome.startswith(nome) for q in x.verificacoes if q.nome == ve.TORCAO), None)


def _passo(q, simbolo):
    return next(y.valor for y in q.passos if y.simbolo == simbolo)


@pytest.mark.parametrize("lado", [1.0, -1.0])
def test_pilar_no_lado_da_viga_a_mao(lado):
    """G = 62 kg/m · 9 m; na combinação do peso próprio, 1,25·G (Tabela 1, perfis de aço). O torque G·e no meio de 6 m."""
    _v, r = _resolver(*_modelo(lado=lado))
    q, s, L = _torcao(r), secao(W), 6.0
    t = 1.25 * 62.0 * 9.80665 / 1000.0 * 9.0 * BRACO
    a = _a(s)
    # o maior bimomento: numa ponta presa contra o empenamento, com a outra livre
    bim = t * (0.5 - math.sinh(3.0 / a) / math.sinh(L / a)) / (1 / math.tanh(L / a) / a - 1 / L)
    meio = t * a / 2 * math.tanh(L / 2 / a)
    assert q.item == "5.5.2.3" and not q.combinacao.endswith("corrimão")
    assert _passo(q, "bimomento") == pytest.approx(bim, rel=0.02) or _passo(q, "bimomento") == pytest.approx(meio, rel=0.02)
    # σ = B·ω/Cw, ω = (0,31 − 0,0097)·0,165/4, sobre 345/1,10, mais a flexão
    sigma = _passo(q, "bimomento") * (0.31 - 0.0097) * 0.165 / 4 / s.cw / 1e3 / (345 / GAMA_A1)
    assert sigma < q.aproveitamento < sigma * 1.25 + 0.15
    assert all(_torcao(r, n) is None for n in ("P1", "P2", "P9"))


def test_sem_excentricidade_nao_ha_linha():
    for x in (None, 3.0):
        p, e = _modelo(x=x)
        if x:
            e.pilares[-1].y = 0.0
        assert _torcao(_resolver(p, e)[1]) is None


def test_no_balanco_o_apoio_leva_tudo():
    p, e = _modelo(vao=4.0, balanco=1.5, x=5.5)
    v, r = _resolver(p, e)
    k = max(k for k, q in enumerate(v.pecas) if q.elemento.nome == "V1")
    _b, livre, empenada, _i = v.torcao(k)
    assert (livre + empenada).max() >= 1.25 * 62.0 * 9.80665 / 1000.0 * 9.0 * BRACO * 0.98
    assert _torcao(r).aproveitamento > 0.05


def test_tubo_so_acima_de_vinte_por_cento():
    """5.5.2.2: no TR 200 × 100 × 3,75 a torção do pilar fica abaixo de 0,20·TRd e sai da conta."""
    v, r = _resolver(*_modelo("TR 200 × 100 × 3,75", vao=3.0, x=1.5, meia=0.05))
    assert _torcao(r) is None
    k = next(k for k, p in enumerate(v.pecas) if p.elemento.nome == "V1")
    p, aco, _f = v._com(k, "")                                # noqa: SLF001
    esf = v._esforcos(k)                                      # noqa: SLF001
    esf[..., 3] *= 0.5 * tb.ms.torcao(secao(p.perfil), aco, p.L).rd / np.abs(esf[..., 3]).max()
    t = np.abs(esf[..., 3])
    pior = ve._verificar_peca(p, aco, v._nomes_da(k), v._estacoes[k][1], esf, torcao=(0 * t, t, 0 * t, t))[0]          # noqa: SLF001
    q = pior[ve.TORCAO]
    assert q.item == "5.5.2.2" and q.aproveitamento == pytest.approx(
        _passo(q, "Nsd/Nrd") + _passo(q, "ΣMsd/Mrd") + (_passo(q, "ΣVsd/Vrd") + _passo(q, "TSd") / _passo(q, "TRd")) ** 2)


def test_troca_de_perfil_conta_a_torcao():
    """O perfil trocado, com os mesmos torques: o bimomento é o da fórmula fechada com a constante `a` dele."""
    outro, L, t = "W 310 × 52,0", 6.0, 1.25 * 62.0 * 9.80665 / 1000.0 * 9.0 * BRACO
    v, _r = _resolver(*_modelo())
    k = next(k for k, p in enumerate(v.pecas) if p.elemento.nome == "V1")
    achado = {}
    for nome in ("", outro):
        a = _a(secao(nome or W))
        presa = t * (0.5 - math.sinh(3.0 / a) / math.sinh(L / a)) / (1 / math.tanh(L / a) / a - 1 / L)
        q = next(q for q in v.peca(k, nome).verificacoes if q.nome == ve.TORCAO)
        meio = t * a / 2 * math.tanh(L / 2 / a)                # com as duas livres para empenar
        assert v.torcao(k, nome)[0].max() == pytest.approx(max(presa, meio), rel=0.01)
        achado[nome] = q.aproveitamento
    assert achado[outro] < achado[""]


def test_perfil_sem_conta_avisa():
    from estructo.modelo import perfis_metalicos as pf
    nome = next(q.nome for q in pf.catalogo().values() if q.forma == "2UC" and q.h > 240)
    _v, r = _resolver(*_modelo(nome, vao=3.0, x=1.5, meia=pf.perfil(nome).b / 2000))
    x = next(x for x in r.perfis if x.nome.startswith("V1"))
    assert _torcao(r) is None and any(a.startswith("Torção de até") and "não verificada" in a for a in x.avisos)


def test_soma_a_mao():
    """0,10 de axial, 0,40 de momentos e 0,20 do bimomento, com MSd/Mcr = 0,50: 0,50 + 0,20/(1 − 0,60) = 1,00. No cisalhamento, 0,10 + 0,30."""
    s = secao(W)
    q = tb.na_aberta(s)
    partes = [np.full((1, 1), v) for v in (0.20 / q.por_bimomento, 0.30 / q.livre, 0.0)]
    por_t = q.normal, q.corte                                # tensão resistente de 1 MPa
    assert float(tb.do_portico(s, por_t, 0.10, 0.40, 0.10, partes, 0.50)[0, 0]) == pytest.approx(1.0)
    assert float(tb.do_portico(s, por_t, 0.0, 0.0, 0.90, partes, 0.0)[0, 0]) == pytest.approx(1.2)


def test_viga_que_quebra_em_planta_fica_no_limite_geral():
    """Sem a conta da barra reta, vale |B| ≤ a·T*, da D-3813."""
    p, e = _modelo(x=1.5)
    v1 = e.pavimentos[1].vigas[0]
    v1.pontos = [(0.0, 0.0), (3.0, 0.0), (6.0, 1.0)]
    e.pilares[1].y = 1.0
    v, _r = _resolver(p, e)
    k = next(k for k, q in enumerate(v.pecas) if q.elemento.nome == "V1")
    bim, livre, empenada, _i = v.torcao(k)
    t = v._do_portico(k)[..., 3]                              # noqa: SLF001
    assert (bim.max(axis=1) >= _a(secao(W)) * np.abs(t).max(axis=1) * (1 - 1e-9)).all() and empenada == pytest.approx(2 * livre)


def test_viga_que_chega_no_meio_nao_segura_o_giro_e_a_do_apoio_segura():
    """V1 entre duas vigas: as pontas seguram. A V9, que chega no meio, é carga."""
    p, e = _modelo(x=None)
    pav = e.pavimentos[1]
    for n, x in ((3, 0.0), (4, 6.0)):
        for y in (-2.0, 2.0):
            e.pilares.append(el.Pilar(nome=f"P{n}{'a' if y < 0 else 'b'}", x=x, y=y, nasce_pavimento_id=e.pavimentos[0].id, morre_pavimento_id=pav.id, lances=[el.LancePilar(pav.id, perfil=HP)]))
        pav.vigas.append(el.Viga(nome=f"V{n}", pontos=[(x, -2.0), (x, 2.0)], apoios=[q.id for q in e.pilares[-2:]], perfil=W))
    e.pilares[-1].y = 2.0
    e.pilares = e.pilares[2:]
    pav.vigas[0].apoios = []
    e.pilares.append(el.Pilar(nome="P5", x=3.0, y=3.0, nasce_pavimento_id=e.pavimentos[0].id, morre_pavimento_id=pav.id, lances=[el.LancePilar(pav.id, perfil=HP)]))
    pav.vigas.append(el.Viga(nome="V9", pontos=[(3.0, 0.0), (3.0, 3.0)], apoios=[e.pilares[-1].id], perfil=W))
    v, _r = _resolver(p, e)
    ks = [k for k, q in enumerate(v.pecas) if q.elemento.nome == "V1"]
    presos, livres = v._torcoes._nos(ks)                      # noqa: SLF001
    assert presos == [pytest.approx(0.0), pytest.approx(6.0)] and livres == []


def _nas_pontas(v) -> list[float]:
    """kN·m nas pontas das peças da V1, o maior das combinações, como as «Ligações do projeto» recebem."""
    return [float(np.abs(v.esforcos_nas_ligacoes(k)[0][:, n, 3]).max()) for k, p in enumerate(v.pecas) if p.elemento.nome == "V1" for n in (0, -1)]


def test_a_torcao_do_empenamento_chega_as_ligacoes():
    """No meio do vão, a ponta presa leva T/2 + B/L, com o B da fórmula fechada; no balanço, o apoio leva o torque inteiro e a ponta solta não tem ligação."""
    v, r = _resolver(*_modelo())
    a, L, t = _a(secao(W)), 6.0, 1.25 * 62.0 * 9.80665 / 1000.0 * 9.0 * BRACO
    leva = t * (0.5 + (0.5 - math.sinh(3.0 / a) / math.sinh(L / a)) / (1 / math.tanh(L / a) / a - 1 / L) / L)
    assert _nas_pontas(v) == [pytest.approx(leva, abs=0.03)] * 4          # a viga são duas peças, uma de cada lado do pilar
    assert sum(a.startswith("As ligações das pontas seguram torção") for x in r.perfis if x.nome.startswith("V1") for a in x.avisos) == 2
    v, _r = _resolver(*_modelo(vao=4.0, balanco=1.5, x=5.5))
    assert max(_nas_pontas(v)) == pytest.approx(t, abs=0.03)


def test_a_combinacao_sem_torcao_nao_entra_na_soma():
    """ELU1 com 0,95 do momento resistente e sem torção; ELU2 com pouco momento e o bimomento. A linha é a da ELU2: a soma elástica da ELU1 daria mais que 1."""
    v, _r = _resolver(*_modelo())
    k = next(k for k, p in enumerate(v.pecas) if p.elemento.nome == "V1")
    p, aco, _f = v._com(k, "")                                # noqa: SLF001
    p = dataclasses.replace(p, trechos=[(0.0, 0.5), (0.5, 1.0)], lb={})
    x, esf = np.array([0.0, 1.0]), np.zeros((2, 2, 6))
    esf[:, :, 4] = np.array([[0.95], [0.10]]) * ve.ba.flexao_x(secao(W), aco, 0.5).rd
    bim = np.array([[0.0, 0.0], [0.1, 0.1]])
    pior = ve._verificar_peca(p, aco, ["ELU1", "ELU2"], x, esf, torcao=(bim, 0 * bim, 0 * bim, 0 * bim))[0]          # noqa: SLF001
    q = pior[ve.TORCAO]
    assert q.combinacao == "ELU2" and q.aproveitamento < 0.3 and max(z.aproveitamento for z in pior.values()) == pytest.approx(0.95, abs=0.01)


def test_as_combinacoes_do_portico_sao_as_primeiras():
    """Com o guarda-corpo há mais combinações do que linhas na torção do pórtico: a dela se soma aos esforços da mesma combinação, não aos das últimas."""
    v, _r = _resolver(*_modelo())
    k = next(k for k, p in enumerate(v.pecas) if p.elemento.nome == "V1")
    p, aco, _f = v._com(k, "")                                # noqa: SLF001
    esf, bim = np.zeros((2, 2, 6)), np.full((1, 2), 0.1)
    esf[:, :, 4] = np.array([[0.05], [0.60]]) * ve.ba.flexao_x(secao(W), aco, p.L).rd
    q = ve._verificar_peca(p, aco, ["ELU1", "ELU1" + ve.SOMAS[0]], np.array([0.0, 1.0]), esf, torcao=(bim, 0 * bim, 0 * bim, 0 * bim))[0][ve.TORCAO]          # noqa: SLF001
    assert q.combinacao == "ELU1" and _passo(q, "ΣMsd/Mrd") < 0.10


def test_a_viga_emendada_fica_no_limite_geral():
    v, _r = _resolver(*_modelo())
    outra, _r = _resolver(*_modelo())
    k = next(k for k, p in enumerate(outra.pecas) if p.elemento.nome == "V1")
    outra._juncoes.ids_emendadas.add(outra.pecas[k].elemento.id)          # noqa: SLF001
    outra._torcoes._feitas.clear()                            # noqa: SLF001
    assert outra.torcao(k)[0].min(axis=1).max() > v.torcao(k)[0].max()


def test_o_empenamento_cresce_com_o_momento_da_verificacao():
    """MSd/Mcr sai da viga, com a carga dela: Mcr = π²·E·Iy/Lb²·√(Cw/Iy·(1 + 0,039·J·Lb²/Cw)), com Cb = 1 (Anexo G da edição de 2008)."""
    v, r = _resolver(*_modelo(carga=8.0))
    q, s = _torcao(r), secao(W)
    k = next(k for k, p in enumerate(v.pecas) if p.elemento.nome == "V1")
    lb = v.pecas[k].L
    mcr = math.pi ** 2 * E * 1e3 * s.iy / lb ** 2 * math.sqrt(s.cw / s.iy * (1 + 0.039 * s.j * lb ** 2 / s.cw))
    c, onde = v._nomes_da(k).index(q.combinacao), int(np.abs(v._estacoes[k][1] - q.x).argmin())          # noqa: SLF001
    m = abs(v._esforcos(k)[c, onde, 4])                       # noqa: SLF001
    sigma = _passo(q, "bimomento") * (0.31 - 0.0097) * 0.165 / 4 / s.cw / 1e3 / (345 / GAMA_A1)
    assert _passo(q, "MSd/Mcr") == pytest.approx(m / mcr, rel=0.03) and m / mcr > 0.1
    # a menos da diferença entre os filetes do catálogo e a chapa da conta à mão
    assert q.aproveitamento == pytest.approx(_passo(q, "Nsd/Nrd") + _passo(q, "ΣMsd/Mrd") + sigma / (1 - _passo(q, "Nsd/Nrd") - m / mcr), rel=0.03)


def test_tensao_soma_o_bimomento_do_portico():
    """No meio do vão, σ = B·ω/Cw sobre fy, com o B da fórmula fechada, mais a flexão que já havia."""
    v, _r = _resolver(*_modelo())
    ident, a, s = next(p.elemento.id for p in v.pecas if p.elemento.nome == "V1"), _a(secao(W)), secao(W)
    com = v.tensao(ident)
    v.torcao = lambda *_a: None
    bim = 1.25 * 62.0 * 9.80665 / 1000.0 * 9.0 * BRACO * a / 2 * math.tanh(3.0 / a)
    assert com - v.tensao(ident) == pytest.approx(bim * (0.31 - 0.0097) * 0.165 / 4 / s.cw / 1e3 / 345, rel=0.03)


def test_so_a_ocorrencia_do_pavimento_que_tem_o_pilar_recebe_a_torcao():
    p, e = _modelo()
    e.pavimentos[1].repeticoes = 2
    for q in e.pavimentos[2:]:
        q.cota += 3.4
    v, _r = _resolver(p, e)
    partes = [v.torcao(k) for k, q in enumerate(v.pecas) if q.elemento.nome == "V1"]
    assert any(q is None for q in partes) and any(q is not None for q in partes)


def test_no_u_avisa_do_centro_de_torcao():
    _v, r = _resolver(*_modelo(U, meia=secao(U).b / 2))
    assert any("centro de torção" in a for x in r.perfis if x.nome.startswith("V1") for a in x.avisos)


def test_viga_em_balanco_apoiada_so_em_vigas():
    """V1 de 0 a 6 sobre vigas em x = 1 e 6: a ponta de x = 0 é livre, e a viga de x = 1, que vem depois dela, segura o giro."""
    p, e = _modelo(x=None)
    pav = e.pavimentos[1]
    e.pilares = []
    for n, x in ((3, 1.0), (4, 6.0)):
        for y in (-2.0, 2.0):
            e.pilares.append(el.Pilar(nome=f"P{n}{'a' if y < 0 else 'b'}", x=x, y=y, nasce_pavimento_id=e.pavimentos[0].id, morre_pavimento_id=pav.id, lances=[el.LancePilar(pav.id, perfil=HP)]))
        pav.vigas.append(el.Viga(nome=f"V{n}", pontos=[(x, -2.0), (x, 2.0)], apoios=[q.id for q in e.pilares[-2:]], perfil=W))
    pav.vigas[0].apoios = []
    v, _r = _resolver(p, e)
    presos, livres = v._torcoes._nos([k for k, q in enumerate(v.pecas) if q.elemento.nome == "V1"])          # noqa: SLF001
    assert presos == [pytest.approx(1.0), pytest.approx(6.0)] and livres == ["i"]


def test_com_o_guarda_corpo_as_combinacoes_do_portico_nao_se_trocam():
    """O guarda-corpo põe as dele depois: a torção do pilar entra nas mesmas combinações de antes, e o aviso das ligações continua."""
    from estructo.modelo import conjuntos_metalicos as cj
    from tests.test_macros_metalicas_met20d import _por
    p, e = _modelo()
    antes, _r = _resolver(p, e)
    _por(e, cj.GUARDA_CORPO, base=[e.pavimentos[1].vigas[0].id])
    com, r = _resolver(p, e)
    k, m = (next(k for k, q in enumerate(v.pecas) if q.elemento.nome == "V1") for v in (antes, com))
    nomes = com._nomes_da(m)                                  # noqa: SLF001
    n = len(com.torcao(m)[0])
    assert len(nomes) > n == len(antes.torcao(k)[0]) and not any(q.endswith(ve.SOMAS) for q in nomes[:n]) and all(q.endswith(ve.SOMAS) for q in nomes[n:])
    assert com.torcao(m)[0].max(axis=1) == pytest.approx(antes.torcao(k)[0].max(axis=1), rel=0.05)
    assert _torcao(r).combinacao.endswith(ve.SOMAS) and max(_nas_pontas(com)) > 0.0
