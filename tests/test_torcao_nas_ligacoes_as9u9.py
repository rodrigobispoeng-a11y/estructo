"""AS.9u9: a torção da borda dos vãos e da quebra em planta nas ligações das pontas da viga (D-4047).

Oráculos à mão. Na barra com empenamento, a torção inteira é T = G·J·φ′ + dB/dx; com o giro preso nas duas pontas, a integral dela ao longo da barra é a diferença dos
bimomentos das pontas. No torque uniforme t com uma ponta só presa ao empenamento, T(x) = T0 − t·x e, daí, T0 = t·L/2 + B0/L."""
import math

import numpy as np
import pytest

from estructo.aco import ligacao_tipos as lt
from estructo.aco import torcao_barras as tb
from estructo.aco import torcao_com_quebra as tq
from estructo.aplicacoes import ligacoes_do_portico as lp
from estructo.aplicacoes import ligacoes_do_projeto as lj
from estructo.modelo import ligacoes_projeto as lgp
from tests.test_forca_na_borda_dos_vaos_as9u6 import BRACO, GUARDA, _k, _piso
from tests.test_ligacao_requadro_as9u import _verificador
from tests.test_macros_metalicas_met20d import _das
from tests.test_viga_com_quebra_na_borda_as9u8 import QUEBRADA, W, _eixo, _em_v, _obra


def _no_uniforme(t: float, comprimento: float) -> float:
    """kN·m: T0 na ponta presa ao empenamento, com a outra livre dele."""
    lam = math.sqrt(tb.G * W.j / (tb.E * W.cw))
    u = lam * comprimento / 2
    b0 = t / lam ** 2 * (u - math.tanh(u)) / (1 / math.tanh(2 * u) - 1 / (2 * u))
    return t * comprimento / 2 + b0 / comprimento


# --- a torção inteira -------------------------------------------------------------------------------------------------
def test_no_balanco_a_ponta_presa_leva_o_torque_inteiro_uma_vez():
    """Pela estática, T0 até o torque e nada depois; a soma dos maiores das duas partes passa disso."""
    x, nos = [0.0, 1.0, 5.0], [(0.0, tb.PRESO)]
    _b, livre, empena, inteira = tb.empenamento(W, 6.0, [(3.0, 10.0)], nos, x, inteira=True)
    assert inteira == pytest.approx([10.0, 10.0, 0.0], abs=1e-6) and livre[1] + empena[1] > 10.5
    assert tq.esforcos(W, 6.0, [(4.0, 0.8)], [(3.0, 10.0)], nos, x, True)[5][:2] == pytest.approx([10.0, 10.0], abs=1e-3)


def test_na_ponta_do_requadro_a_torcao_com_um_empenamento_preso():
    p, e, a = _piso(**GUARDA)
    v, t1 = _verificador(p, e), _das(e, a)["T1"]
    k = _k(v, t1.id)
    torcao, fletida = v.na_borda._na_ligacao(k)
    esperada = _no_uniforme(1.5 * BRACO, 2.0)
    assert esperada > 1.2 * 1.5 * BRACO                      # mais que a metade de cada lado, da viga biapoiada
    assert torcao[[0, -1]] == pytest.approx([esperada] * 2, rel=0.005) and not fletida.any()


def test_na_viga_em_v_a_ponta_leva_a_torcao_com_o_empenamento():
    """As pontas engastadas e o empenamento preso: a torção é a da rigidez G·J/(L − 2a·tanh(L/2a)), maior que a do pórtico, e o momento da ponta muda com ela."""
    l, beta, p, gj = 3.0, 0.8, 100.0, 1e3 * tb.G * W.j
    a = math.sqrt(tb.E * W.cw / (tb.G * W.j))
    t, m0, m1 = _em_v(l, beta, p, gj / l)
    real, n0, _n1 = _em_v(l, beta, p, gj / (l - 2 * a * math.tanh(l / 2 / a)))
    x = np.concatenate([np.linspace(0.0, l, 31), np.linspace(l, 2 * l, 31)])
    torcao, momento = np.repeat([t, -t], 31)[None], np.interp(np.abs(x - l), [0.0, l], [m1, m0])[None]
    ponta = (l * math.cos(beta), l * math.sin(beta))
    inteira, mx = tq.das_cargas(W, _eixo([(0.0, 0.0), ponta, (2 * ponta[0], 0.0)]), x, torcao, momento)[2]
    assert abs(real) > 1.5 * abs(t)
    # com o sinal: o primeiro trecho torce num sentido e o segundo no outro; o momento da ponta engastada é negativo
    assert np.sign(t) == np.sign(real) and max(m0, n0) < 0.0
    assert sorted([np.abs(inteira[:, 0, 0]).max(), np.abs(inteira[:, 0, -1]).max()]) == pytest.approx([abs(real)] * 2, rel=5e-3)
    assert inteira[int(t > 0), 0, 0] == pytest.approx(real, rel=5e-3) and inteira[int(t < 0), 0, -1] == pytest.approx(-real, rel=5e-3)
    assert mx[0, 0, [0, -1]] == pytest.approx([min(m0, n0)] * 2, rel=5e-3)


# --- o que a ligação recebe -------------------------------------------------------------------------------------------
def _lidos(v):
    lidos = object.__new__(lp.Esforcos)
    lidos.v, lidos.xyz = v, {n.id: np.array((n.x, n.y, n.z)) for n in v.snap.nos}
    lidos.eixos, lidos._prontos = v._juncoes.eixos, {}
    lidos.da_peca = {p.elemento.id: [k] for k, p in enumerate(v.pecas)}
    return lidos


def _lugar(b, no=lgp.MESA) -> lp.Lugar:
    return lp.Lugar((b.id, "apoio"), no, b.inicio, (b.perfil, "HP 250 × 62,0"), (lp.Ponta(b.id, b.inicio, (0.0, 1.0, 0.0), (-1.0, 0.0, 0.0), (0.0, 0.0, 1.0)),))


def test_a_ponta_articulada_leva_a_torcao_para_os_dois_lados_e_nenhum_momento():
    p, e, a = _piso(**GUARDA)
    v, t1 = _verificador(p, e), _das(e, a)["T1"]
    d = _lidos(v).no_lugar(_lugar(t1))
    esperada = _no_uniforme(1.5 * BRACO, 2.0)
    assert d.rotulada and not d.valores[:, 4:].any() and len(set(d.nomes)) == len(d) == 4 * len(v._nomes_da(_k(v, t1.id)))
    assert (d.valores[:, 3].max(), -d.valores[:, 3].min()) == pytest.approx((esperada, esperada), rel=0.005)
    # os casos que vão à análise por elementos finitos levam a torção nos dois sentidos, com o cortante
    casos = lp.casos_de_calculo({"T1": d}, lp.resistencias(t1.perfil, 345.0))
    assert {np.sign(c[3]) for c in casos.values() if abs(c[3]) > 0.99 * esperada and abs(c[2]) > 10.0} == {-1.0, 1.0}


def test_com_torcao_que_conte_a_partida_e_a_chapa_de_topo():
    """O limite é 5 % de Zy·fy/γa1, com o aço de 250 MPa: perto de 1 kN·m no W 410 × 38,8."""
    p, e, a = _piso(**GUARDA)
    v, t1 = _verificador(p, e), _das(e, a)["T1"]
    x, d = _lugar(t1), _lidos(v).no_lugar(_lugar(t1))
    assert lp.tipo_de_partida(x, d) == lt.TOPO
    limite = 0.05 * W.zy * 250e3 / 1.1
    for torcao, tipo in ((0.99 * limite, lt.CHAPA_SIMPLES), (1.01 * limite, lt.TOPO)):
        assert lp.tipo_de_partida(x, lp.Demanda(["ELU"], np.array([[0.0, 0.0, -20.0, -torcao, 0.0, 0.0]]), True)) == tipo


def test_a_quebra_chega_a_ligacao_sem_a_borda():
    """A ligação recebe a menor e a maior torção, cada uma com o menor e o maior momento, que podem trocar de sinal; o resto não muda."""
    v, k = _obra("W 410 × 38,8", QUEBRADA)
    antes, (torcao, mx) = v._sem_a_borda(k), v._da_quebra(k, v.pecas[k])[2]
    v.__dict__["na_borda"] = None
    esf, nomes = v.esforcos_nas_ligacoes(k)
    n = len(antes)
    assert len(set(nomes)) == len(nomes) == 4 * n
    partes = esf.reshape(4, *antes.shape)
    assert partes[..., 3].min(axis=0) == pytest.approx(torcao[0]) and partes[..., 3].max(axis=0) == pytest.approx(torcao[1])
    assert partes[..., 4].min(axis=0) == pytest.approx(-mx[1]) and partes[..., 4].max(axis=0) == pytest.approx(-mx[0])
    # o do pórtico fica entre os dois
    assert (torcao[0] <= antes[..., 3] + 1e-9).all() and (torcao[1] >= antes[..., 3] - 1e-9).all()
    assert (mx[0] <= -antes[..., 4] + 1e-9).all() and (mx[1] >= -antes[..., 4] - 1e-9).all()
    for parte in partes:
        assert parte[..., [0, 1, 2, 5]] == pytest.approx(antes[..., [0, 1, 2, 5]])
    # na ponta engastada, em que o pórtico só traciona em cima, a tração embaixo também vai
    assert -antes[:, 0, 4].max() < 0.0 < mx[1][:, 0].max()
    assert np.abs(torcao[..., [0, -1]]).max() > 1.5 * np.abs(antes[:, [0, -1], 3]).max()


def test_cada_sentido_da_torcao_vai_com_o_maior_cortante():
    linhas = [[0.0, 0.0, vz, t, 0.0, 0.0] for t in (3.0, -3.0) for vz in (-19.0, -60.0)]
    casos = lp.casos_de_calculo({"A": lp.Demanda(["1", "2", "3", "4"], np.array(linhas), True)}, lp.resistencias(W.nome, 345.0))
    assert {(c[2], c[3]) for c in casos.values()} >= {(-60.0, 3.0), (-60.0, -3.0)}


def test_o_encontro_lido_da_obra_leva_a_torcao():
    """As pontas do requadro como `lugares` as acha: na viga que as apoia, ainda sem cálculo na calculadora."""
    p, e, a = _piso(**GUARDA)
    v, t1 = _verificador(p, e), _das(e, a)["T1"]
    deles = [x for x in lp.lugares(e) if x.pecas[0] == t1.id and x.pontas]
    assert deles
    for x in deles:
        assert np.abs(_lidos(v).no_lugar(x).valores[:, 3]).max() > 1.5 * BRACO


def test_na_viga_reta_sem_borda_so_a_torcao_muda():
    """A do empenamento (D-4166) entra no lugar da do pórtico onde é maior; o resto é o do pórtico."""
    p, e, _a = _piso()
    v = _verificador(p, e)
    for k in range(len(v.pecas)):
        esf, nomes = v.esforcos_nas_ligacoes(k)
        do_portico = v._sem_a_borda(k)
        assert nomes == list(v._nomes_da(k)) and (np.delete(esf, 3, axis=2) == np.delete(do_portico, 3, axis=2)).all()
        assert (np.abs(esf[..., 3]) >= np.abs(do_portico[..., 3]) - 1e-12).all() and (v.torcao(k) is not None or (esf == do_portico).all())


# --- no relatório -----------------------------------------------------------------------------------------------------
def _nota(v, k: int, perfil: str = "") -> list[str]:
    return [x for x in v.peca(k, perfil).avisos if x.startswith("As ligações das pontas")]


def test_a_nota_diz_a_torcao_e_onde_se_verifica():
    p, e, a = _piso(**GUARDA)
    v = _verificador(p, e)
    k = _k(v, _das(e, a)["T1"].id)
    nota, = _nota(v, k)
    assert f"{_no_uniforme(1.5 * BRACO, 2.0) / 9.80665:.2f}".replace(".", ",") in nota and "dimensione-as lá ou" in nota
    # o tubo gira por Saint-Venant, e cada ponta leva a metade; a calculadora também tem esse perfil (MET.28m)
    nota, = _nota(v, k, "TQ 200 × 6,30")
    assert "dimensione-as lá ou" in nota and "0,2" in nota
    assert not _nota(v, _k(v, next(q.id for x in e.pavimentos for q in x.vigas if q.nome == "V2")))


def test_a_ligacao_calculada_sem_a_torcao_deixa_de_valer():
    """O resultado guardado antes da borda cai quando os esforços se releem."""
    p, e, a = _piso(**GUARDA)
    v, t1 = _verificador(p, e), _das(e, a)["T1"]
    x = _lugar(t1)
    com = lj.Leitura(p, e, [x], _lidos(v), "com")
    sem = lj.Leitura(p, e, [x], None, "sem")
    d = com.demanda(x)
    sem._demandas[x.pecas] = lp.Demanda(d.nomes, d.valores * np.array([1, 1, 1, 0, 1, 1]), True)
    sem.esforcos = com.esforcos
    velha = lj.nova(sem, [x])
    velha.resultado = {"ok": True, "assinatura": lgp.assinatura(velha.entrada)}
    assert velha.entrada["tipo"] == lt.CHAPA_SIMPLES and lj.nova(com, [x]).entrada["tipo"] == lt.TOPO
    nova = lj.reler(com, velha)
    assert nova.resultado["assinatura"] != lgp.assinatura(nova.entrada)


# --- a borda junto com o resto (junção de 28/12/2026) ------------------------------------------------------------------
@pytest.mark.parametrize("perfil", ["W 410 × 38,8", "TQ 150 × 3,75"])
def test_na_peca_a_torcao_do_portico_soma_se_a_da_borda(perfil):
    """As duas torcem a mesma seção: a conta da borda recebe a torção dela mais a do pórtico, combinação por combinação."""
    p, e, a = _piso(**GUARDA)
    v = _verificador(p, e)
    k = _k(v, _das(e, a)["T1"].id)
    q, aco, _fator = v._com(k, perfil)
    borda = v._da_calha(k, q, aco)[0].direta
    n, m = v._do_portico(k)[..., 3].shape
    da_estatica = np.full((n, m), 2.0)
    if perfil.startswith("TQ"):
        v._do_portico = lambda i, antes=v._do_portico: antes(i) if i != k else np.concatenate([antes(i)[..., :3], da_estatica[..., None], antes(i)[..., 4:]], axis=2)
        esperada = [0.0, 2.0, 0.0]
    else:                                                    # as três partes da conta do pórtico (D-4240), postas à mão
        esperada = [0.3, 2.0, 0.7]
        v._torcao = lambda _k, _p: tuple(np.full((n, m), z) for z in esperada)
    mais = v._da_calha(k, q, aco)[0].direta - borda
    assert mais == pytest.approx(np.broadcast_to(np.array(esperada)[:, None, None], mais.shape))


def test_a_borda_de_uma_viga_com_a_escada_da_outra_se_emparelham():
    """Uma peça separa os sentidos da borda; a outra, os da força de quem sobe na escada. Cada combinação da escada vai com os dois sentidos da borda."""
    from estructo.aco import verificacao_edificio as ve
    um = {("ELU1", 0): 1, ("ELU1" + ve.SOMA, 0): 2, ("ELU1" + ve.SOMA, 1): 3}
    outro = {("ELU1, borda do vão tracionando", 0): 10, ("ELU1, borda do vão comprimindo", 0): 20}
    pares = {tuple(v) for _n, v in lp._emparelhadas([um, outro])}
    assert pares >= {(1, 10), (1, 20), (2, 10), (2, 20), (3, 10), (3, 20)}


def test_a_solda_entre_a_peca_da_borda_e_outra_ve_os_dois_sentidos():
    """Só uma das duas peças recebe a força da borda: a outra entra com a mesma linha nos dois sentidos, e a soma dá 10 + 1 e 20 + 1 kN."""
    from estructo.aplicacoes.soldas_do_modelo import Verificador
    da_borda, zero = np.zeros((2, 3)), np.zeros(3)
    da_borda[:, 0] = 10.0, 20.0
    nomes, partes = Verificador.alinhar([(["ELU1, borda do vão tracionando", "ELU1, borda do vão comprimindo"], da_borda, 0 * da_borda, zero),
                                         (["ELU1"], np.array([[1.0, 0.0, 0.0]]), np.zeros((1, 3)), zero)])
    assert len(nomes) == 2 and sorted(sum(F for F, _M, _o in partes)[:, 0]) == [11.0, 21.0]


def test_pilar_encostado_por_fora_do_canto_nao_cria_outra_quebra():
    """O pilar a 0,20 m do canto põe o nó fora da viga: os eixos dos dois trechos continuam a se encontrar no canto, com a quebra de 0,5 rad e 3 + 3 m."""
    from types import SimpleNamespace as Ns
    canto, fora, giro = np.array([3.0, 0.0, 0.0]), np.array([0.05, -0.19, 0.0]), 0.5
    fim = canto + 3.0 * np.array([math.cos(giro), math.sin(giro), 0.0])
    barras = [Ns(id="a", no_i="0", no_j="1", offset_i=None, offset_j="o"), Ns(id="b", no_i="1", no_j="2", offset_i="o", offset_j=None)]
    rumos = {"a": np.array([1.0, 0.0, 0.0]), "b": np.array([math.cos(giro), math.sin(giro), 0.0])}
    v = Ns(pecas=[Ns(barras=barras)], snap=Ns(offset=lambda _o: Ns(vetor=tuple(-fora))),
           _juncoes=Ns(xyz={"0": (0.0, 0.0, 0.0), "1": tuple(canto + fora), "2": tuple(fim)}, direcao=lambda b: rumos[b.id], raiz=lambda n: n))
    from estructo.analitico import combinacoes as cm
    antes, cm._comprimento = cm._comprimento, lambda _s, _b: 3.0
    try:
        eixo = tq.da_viga(v, [0])
    finally:
        cm._comprimento = antes
    assert eixo.comprimento == pytest.approx(6.0) and eixo.quebras == [(pytest.approx(3.0), pytest.approx(giro))]
