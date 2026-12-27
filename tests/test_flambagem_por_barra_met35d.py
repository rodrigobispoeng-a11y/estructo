"""MET.35d: comprimentos de flambagem e travamento de cada mesa digitados na peça (D-4311).

Oráculos: contas à mão da NBR 8800:2024 (5.3 e Anexo D) com as propriedades de tabela do W 200 × 46,1 do fabricante: A = 58,6 cm²,
Ix = 4543 cm⁴, Iy = 1535 cm⁴, Wx = 447,6 cm³, Zx = 495,3 cm³, It = 22,01 cm⁴, Cw = 141 342 cm⁶; aço de fy = 345 MPa."""
from __future__ import annotations

import math

import numpy as np
import pytest

from estructo.aco import altura_variavel as av
from estructo.aco import barras as ba
from estructo.aco import verificacao_edificio as ve
from estructo.aco.secoes import secao
from estructo.modelo import cargas_3d as c3
from estructo.modelo import comandos as cm
from estructo.modelo import flambagem as fl
from tests.test_barras_no_portico_met20c2 import _barra
from tests.test_nos_e_barras_met20g import _b, _vazio
from tests.test_verificacao_metalica_met21 import GR50, W, _de, _peca, _v, _verificar
from tests.test_vistas_de_trabalho_met20c import _galpao

W200 = "W 200 × 46,1"
NPL, MPL = 58.6e-4 * 345e3, 495.3e-6 * 345e3             # kN e kN·m


def _digitada(perfil, L, tipo="Barra", **valores):
    p = _peca(perfil, L, tipo, flambagem=valores)
    p.usar_digitados()
    return p


def _compressao(p, n=500.0, perfil=GR50):
    esf = np.zeros((1, 9, 6))
    esf[0, :, 0] = -n
    return ve._verificar_peca(p, perfil, ["C1"], np.linspace(0, p.L, 9), esf)[0]                 # noqa: SLF001


def _rd(ne):
    lam0 = math.sqrt(NPL / ne)
    return (0.658 ** lam0 ** 2 if lam0 <= 1.5 else 0.877 / lam0 ** 2) * NPL / 1.10


def test_compressao_com_cada_comprimento_a_mao():
    """Barra de 6 m. Em y, Ne = π²·2e8·1535e-8/KLy²; na torção, (π²·E·Cw/KLz² + G·It)/r0², com r0² = (Ix + Iy)/A."""
    def ney(kl):
        return math.pi ** 2 * 2e8 * 1535e-8 / kl ** 2

    def nez(kl):
        return (math.pi ** 2 * 2e8 * 141342e-12 / kl ** 2 + 77e6 * 22.01e-8) / ((4543 + 1535) / 58.6 * 1e-4)
    assert _compressao(_digitada(W200, 6.0))["Compressão"].resistente == pytest.approx(_rd(ney(6.0)), rel=5e-3)
    v = _compressao(_digitada(W200, 6.0, kly=4.0))
    assert v["Compressão"].resistente == pytest.approx(_rd(ney(4.0)), rel=5e-3)
    assert v["Esbeltez"].solicitante == pytest.approx(4.0 / 0.0512, rel=5e-3)                       # em x, 6/0,0881 = 68
    v = _compressao(_digitada(W200, 6.0, klx=3.0, kly=2.0, klz=8.0))["Compressão"]
    assert v.modo == "Torção" and v.resistente == pytest.approx(_rd(nez(8.0)), rel=5e-3)
    # sem o KLz digitado, a torção continua com os 6 m do automático
    v = _compressao(_digitada(W200, 6.0, klx=3.0, kly=2.0))["Compressão"]
    assert v.modo == "Torção" and v.resistente == pytest.approx(_rd(nez(6.0)), rel=5e-3)


def test_cada_mesa_com_o_seu_travamento_a_mao():
    """Momento de −60 kN·m na metade esquerda (comprime em cima) e +50 na direita (embaixo). Com Lb = 2 m < Lp = 1,76·ry·√(E/fy) = 2,17 m,
    Mrd = Mpl/1,10. Com 8 m, Mcr = π²·E·Iy/Lb²·√(Cw/Iy·(1 + 0,039·It·Lb²/Cw)) = 100,4 kN·m, abaixo de 0,7·fy·Wx = 108,1: regime elástico."""
    mcr = math.pi ** 2 * 2e8 * 1535e-8 / 64 * math.sqrt(141342 / 1535 * 1e-4 * (1 + 0.039 * 22.01 * 640000 / 141342))
    assert mcr == pytest.approx(100.4, abs=0.1) and mcr < 0.7 * 345e3 * 447.6e-6
    x = np.linspace(0, 8, 10)
    esf = np.zeros((1, 10, 6))
    esf[0, :5, 4], esf[0, 5:, 4] = -60.0, 50.0

    def mx(**valores):
        return ve._verificar_peca(_digitada(W200, 8.0, **valores), GR50, ["C1"], x, esf)[0][ve.MX]          # noqa: SLF001
    v = mx(lb_cima=2.0, lb_baixo=8.0)
    assert (v.solicitante, v.resistente) == pytest.approx((50.0, mcr / 1.10), rel=5e-3)
    v = mx(lb_cima=8.0, lb_baixo=2.0)
    assert (v.solicitante, v.resistente) == pytest.approx((60.0, mcr / 1.10), rel=5e-3)
    for lb in (2.0, 0.0):                                                        # zero: a mesa travada em todo o comprimento
        v = mx(lb_cima=lb, lb_baixo=lb)
        assert (v.solicitante, v.resistente) == pytest.approx((60.0, MPL / 1.10), rel=5e-3)


@pytest.mark.parametrize("serie", ['2L 3" × ', "Ue 200 × "])
def test_as_outras_familias_tambem_leem(serie):
    from estructo.modelo import perfis_metalicos as pf
    perfil = next(n for n in pf.catalogo() if n.startswith(serie))
    x, esf = np.linspace(0, 4, 9), np.zeros((1, 9, 6))
    esf[0, :, 4] = -1.0

    def rd(**valores):
        return ve._verificar_peca(_digitada(perfil, 4.0, **valores), GR50, ["C1"], x, esf)[0][ve.MX].resistente      # noqa: SLF001
    assert rd(lb_cima=0.0, lb_baixo=0.0) >= rd(lb_cima=1.0, lb_baixo=1.0) > rd(lb_cima=8.0, lb_baixo=8.0)


def test_altura_variavel():
    from tests.test_altura_variavel_as4b import IV
    x, esf = np.linspace(0, 6, 9), np.zeros((1, 9, 6))
    esf[0, :5, 4], esf[0, 5:, 4] = -60.0, 50.0
    so_n = np.zeros((1, 9, 6))
    so_n[0, :, 0] = -100.0

    def conta(esforcos, valores):
        p, pior = _digitada(IV, 6.0, **valores), ve._Pior()                                      # noqa: SLF001
        av.verificar(pior, IV, GR50, ["C1"], x, esforcos, fracao=lambda v: v / 6.0, comprimento=6.0, lx=p.lx, ly=p.ly, trechos=p.trechos, viga=False,
                     axial_de_viga=0.05, destravados=p.lb, lz=p.lz, mesas=p.mesas)
        return pior

    def de(**valores):
        return conta(esf, valores)[ve.MX]
    so_embaixo, so_em_cima = de(lb_cima=1.0, lb_baixo=12.0), de(lb_cima=12.0, lb_baixo=1.0)
    assert so_embaixo.solicitante == pytest.approx(50.0) and so_em_cima.solicitante == pytest.approx(60.0)       # a mesa que governa
    assert de(lb_cima=6.0, lb_baixo=6.0).resistente == pytest.approx(de().resistente)
    n = {z: conta(so_n, dict(klx=1.0, kly=1.0, klz=z))["Compressão"].resistente for z in (1.0, 12.0)}
    assert n[12.0] < n[1.0]


def test_a_gravidade_comprime_a_mesa_de_cima_da_travessa():
    """Travessa biapoiada de 6 m: só o Lb da mesa de cima muda a resistência. O Cb do trecho digitado é 1."""
    p, e = _galpao()
    t = _barra(e, (0.0, 0.0, 2.0), (6.0, 0.0, 2.0), articulada_inicio=True, articulada_fim=True, carga_variavel=10.0)
    s = secao(W)
    automatico, = _de(_verificar(p, e), t)
    assert automatico.digitados == () and automatico.mesas == pytest.approx((6.0, 6.0)) and automatico.torcao == pytest.approx(6.0)
    t.flambagem = {fl.CIMA: 2.0}
    q, = _de(_verificar(p, e), t)
    assert _v(q, ve.MX).resistente == pytest.approx(ba.flexao_x(s, GR50, 2.0, 1.0).rd) and q.mesas == pytest.approx((2.0, 6.0))
    assert q.digitados == (fl.CIMA,) and q.automatico[fl.CIMA] == pytest.approx(6.0) and q.flambagem == automatico.flambagem
    t.flambagem = {fl.BAIXO: 2.0}
    q, = _de(_verificar(p, e), t)
    assert _v(q, ve.MX).resistente == pytest.approx(_v(automatico, ve.MX).resistente)


def test_no_pilar_a_mesa_de_cima_e_a_do_lado_do_y_da_secao():
    """Barra de prumo engastada na base, empurrada no topo para o lado do y da seção: a base encurta desse lado, que é a mesa «de cima»."""
    from estructo.modelo.barras_metalicas import PILAR, eixos_locais
    for valores, muda in (({fl.CIMA: 1.0}, True), ({fl.BAIXO: 1.0}, False)):
        p, e = _vazio()
        b = _b(e, (0.0, 0.0, 0.0), (0.0, 0.0, 5.0), funcao=PILAR)
        _x, _largura, altura = eixos_locais(b.inicio, b.fim, b.angulo)
        eixo = 0 if abs(altura[0]) > 0.5 else 1
        b.cargas_3d = [c3.CargaNaBarra(tipo=c3.CONCENTRADA, direcao=(c3.X, c3.Y)[eixo], valor=20.0 * altura[eixo], inicio=5.0, natureza="Variável")]
        antes = _v(_de(_verificar(p, e), b)[0], ve.MX)
        b.flambagem = valores
        depois = _v(_de(_verificar(p, e), b)[0], ve.MX)
        assert (depois.resistente > antes.resistente * 1.02) is muda


def test_so_o_digitado_fica_guardado():
    from dataclasses import asdict

    from estructo.modelo.pre_moldado import sem_dados_inativos
    assert fl.com({}, fl.KLX, 3) == {fl.KLX: 3.0} and fl.com({fl.KLX: 3.0}, fl.KLX, None) == {}
    assert fl.juntos([{fl.KLX: 3.0, fl.KLY: 1.0}, {fl.KLX: 4.0}]) == {fl.KLX: 4.0}
    assert fl.juntos([{fl.KLY: 1.0}, {}], {c: 2.0 for c in fl.CAMPOS}) == {fl.KLY: 2.0}                # o lance sem valor segue no automático
    assert fl.juntos([{}, {}], {c: 2.0 for c in fl.CAMPOS}) == {}
    assert fl.defeito({fl.KLX: 0.0}) and fl.defeito({fl.CIMA: -1.0}) and fl.defeito({"k": 1.0}) and not fl.defeito({fl.CIMA: 0.0, fl.KLZ: 2.0})
    _p, e = _vazio()
    b = _b(e, (0.0, 0.0, 0.0), (6.0, 0.0, 0.0))
    assert "flambagem" not in sem_dados_inativos(asdict(e))["barras_metalicas"][0]                     # a assinatura de antes
    cm.aplicar(e, cm.alterar(e, b.id, flambagem={fl.KLX: 2.0}))
    assert sem_dados_inativos(asdict(e))["barras_metalicas"][0]["flambagem"] == {fl.KLX: 2.0}


def test_arquivo_copia_uniao_e_lances(tmp_path):
    from estructo.modelo.arquivo_provisorio import abrir, salvar
    p, e = _galpao()
    pav = next(x for x in e.pavimentos if x.vigas)
    v, pilar = pav.vigas[0], e.pilares[0]
    v.flambagem, pilar.lances[0].flambagem = {fl.CIMA: 1.5, fl.KLY: 3.0}, {fl.KLX: 7.0}
    salvar(p, tmp_path / "a.estructo")
    lido = abrir(tmp_path / "a.estructo").edificios[0]
    assert next(x for x in lido.pilares if x.id == pilar.id).lances[0].flambagem == {fl.KLX: 7.0}
    assert next(x for y in lido.pavimentos for x in y.vigas if x.id == v.id).flambagem == {fl.CIMA: 1.5, fl.KLY: 3.0}
    cm.aplicar(e, cm.dividir_viga(e, v.id, 2.0, "V99"))
    nova = next(x for x in pav.vigas if x.nome == "V99")
    assert nova.flambagem == {fl.CIMA: 1.5, fl.KLY: 3.0}
    nova.flambagem = {fl.CIMA: 2.5}
    cm.aplicar(e, cm.unir_vigas(e, v.id, nova.id))
    assert next(x for x in pav.vigas if x.id in (v.id, nova.id)).flambagem == {fl.CIMA: 2.5}
    q = next(x for x in _de(_verificar(p, e), pilar))
    assert q.flambagem[0] == pytest.approx(7.0) and q.digitados == (fl.KLX,)


@pytest.mark.parametrize("escopo, mudam", [("atual", 1), ("todas", 2)])
def test_painel_do_pilar(escopo, mudam):
    from estructo.modelo.elementos import LancePilar
    from estructo_ui.janelas import elementos as je
    _p, e = _galpao()
    pilar = e.pilares[0]
    pilar.lances = [LancePilar(pilar.lances[0].pavimento_id, perfil=W), LancePilar("outra", perfil=W), LancePilar("concreto")]
    a = je.AtributosPilar(e, pilar, pilar.lances[0].pavimento_id)
    a["escopo"] = escopo
    a[f"flamb_{fl.KLY}"] = 2.5
    assert [x.flambagem for x in pilar.lances] == [{fl.KLY: 2.5}] * mudam + [{}] * (3 - mudam)
    rotulos = {q.chave: q.rotulo for q in je.descricao_pilar(e, [a]).propriedades}
    assert rotulos[f"flamb_{fl.CIMA}"] == "Lb da mesa do lado +y"
    assert "flambagem_x" in a.ocultos_para({"perfil_familia": "Perfil W"}) and f"flamb_{fl.KLX}" in a.ocultos_para({"perfil_familia": ""})


def test_painel_da_janela_e_relatorio(qtbot):
    """O painel mostra o automático do último processamento, guarda o digitado, volta com o campo em branco e com o Ctrl+Z."""
    from types import SimpleNamespace

    from estructo.aco import relatorio
    from estructo_ui.janela_principal import JanelaPrincipal
    p, e = _galpao()
    t = _barra(e, (0.0, 0.0, 2.0), (6.0, 0.0, 2.0), articulada_inicio=True, articulada_fim=True, carga_variavel=10.0)
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.definir_projeto(p)
    p, e = j.projeto, j.projeto.edificios[0]
    t, v = e.barras_metalicas[0], next(x for y in e.pavimentos for x in y.vigas)
    from estructo_ui.janelas import elementos as je

    def painel(x):
        a = [je.AtributosBarraMetalica(x, e)] if x is t else [je.AtributosViga(x)]
        j._com_os_verificados(a, [x])                                             # noqa: SLF001
        j.inspector.mostrar(je.descricao_barra_metalica(e, a) if x is t else je.descricao_viga(e, a), a, x.nome)
        return a[0]
    assert painel(t).get("flamb_automatico").startswith("Aparece depois")
    r = _verificar(p, e)
    j.resultado_global = (e.id, SimpleNamespace(metalicas=r), "", 0.0)
    for x in (t, v):
        assert painel(x).get("flamb_automatico").startswith("KLx 6,00 m, KLy 6,00 m, KLz 6,00 m, Lb 6,00 m")
        j._aplicar_propriedades({f"flamb_{fl.CIMA}": 2.0, f"flamb_{fl.KLY}": 3.0})           # noqa: SLF001
        assert x.flambagem == {fl.CIMA: 2.0, fl.KLY: 3.0} and painel(x).get(f"flamb_{fl.KLY}") == 3.0
        j._aplicar_propriedades({f"flamb_{fl.KLY}": None})                                    # noqa: SLF001
        assert x.flambagem == {fl.CIMA: 2.0}
        j.pilha_desfazer.undo()
        assert x.flambagem == {fl.CIMA: 2.0, fl.KLY: 3.0}
    q, = _de(_verificar(p, e), t)
    texto = relatorio._comprimentos(q)                                            # noqa: SLF001
    assert "KLy = 3,00 m (digitado; automático, 6,00 m)" in texto and "Lb da mesa de baixo = 6,00 m" in texto and "KLz = 6,00 m;" in texto
    assert relatorio._comprimentos(_de(r, t)[0]) == "KLx = 6,00 m; KLy = 6,00 m; distância entre travamentos laterais Lb = 6,00 m"      # noqa: SLF001
