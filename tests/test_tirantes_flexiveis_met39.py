"""MET.39: tirante flexível (barra redonda ou perfil «Só à tração» sem par em X), D-4300 a D-4302.

Oráculos: o mesmo pórtico sem o tirante, que é o que resta quando ele afrouxa; e, na resistência, a área do círculo de
3/4" (285,0 mm²) com o ASTM A36 (fy = 250, fu = 400 MPa): escoamento 285,0·250/1,10 = 64,8 kN e rosca 0,75·285,0·400/1,35 = 63,3 kN.
"""
import math

import numpy as np
import pytest

from estructo.aco import verificacao_edificio as ve
from estructo.aplicacoes import vista_de_trabalho as av
from estructo.aplicacoes.pilares_do_modelo import portico_resolvido
from estructo.modelo import barras_de_aco as ba
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import comandos as cm
from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo import perfis_metalicos as pf
from tests.test_barras_no_portico_met20c2 import _barra
from tests.test_diagonal_so_tracao_met21c import TUBO, _com_vento, _normais, _verificador, _x
from tests.test_vistas_de_trabalho_met20c import _galpao

REDONDA = 'Ø 3/4"'
RD = 0.75 * math.pi * 19.05 ** 2 / 4 * 400 / 1.35 / 1000
TIRANTE = dict(funcao="Contraventamento", articulada_inicio=True, articulada_fim=True, so_tracao=True)


def _peca(v, elemento):
    return next(i for i, q in enumerate(v.pecas) if q.elemento is elemento)


@pytest.mark.parametrize("perfil", [TUBO, REDONDA])
def test_frouxo_e_o_portico_sem_o_tirante(perfil):
    """Onde ele seria comprimido, os outros esforços são os do mesmo galpão sem ele; onde é tracionado, os do pórtico elástico com ele."""
    p, e = _com_vento()
    a, = _x(e, quais=(0,), perfil=perfil)
    v = _verificador(p, e)
    p0, e0 = _com_vento()
    v0 = _verificador(p0, e0)
    na = _normais(v, a)
    frouxas = [n for n, x in na.items() if x < 0.1]
    assert len(frouxas) > 10 and max(na.values()) > 15.0 and min(na.values()) >= 0.0
    for qual in (lambda ed: ed.pilares[0], lambda ed: ed.pilares[1], lambda ed: ed.pavimentos[1].vigas[0]):
        esf, esf0 = (dict(zip(q._nomes, q._esforcos(_peca(q, qual(ed))))) for q, ed in ((v, e), (v0, e0)))                # noqa: SLF001
        de_vento = [n for n in frouxas if n in esf0]
        # a menos do peso do próprio tirante (até 0,5 kN) e do γz, que muda com a rigidez
        assert max(np.abs(esf[n] - esf0[n])[..., 0].max() for n in de_vento) < 1.0
        assert max(np.abs(esf[n] - esf0[n])[..., 5].max() for n in de_vento) < max(0.5, 0.03 * max(np.abs(esf0[n])[..., 5].max() for n in de_vento))
    for c in v.ultimas:                                            # esticado: nada se soma ao pórtico elástico
        assert any(n.startswith("Tirante frouxo") for n, _f in c.parcelas) == (na.get(c.nome, 0.0) < 0.1)


def test_o_encurtamento_nao_desequilibra_os_nos():
    """A parcela do tirante frouxo é um estado sem carga: a soma das reações dela é zero."""
    p, e = _com_vento()
    _x(e, quais=(0,))
    v = _verificador(p, e)
    (nome, r), = [(n, r) for n, r in v.resultados.items() if n.startswith("Tirante frouxo")]
    soma = np.sum([q[:3] for q in r.reacoes.values()], axis=0)
    maior = max(np.abs(q[:3]).max() for q in r.reacoes.values())
    assert maior > 1e-3 and np.allclose(soma, 0.0, atol=1e-6 * maior)
    assert any(nome in dict(c.parcelas) for c in v.ultimas)
    assert any("Tirantes que afrouxam" in t and "D-4301" in t for t in v.avisos)


def test_resistencia_da_barra_redonda_a_mao():
    p, e = _com_vento()
    a, b = _x(e, perfil=REDONDA)
    r = ve.verificar(p, e, portico_resolvido(p, e, "teste"))
    v = _verificador(p, e)
    for x in (a, b):
        q = next(y for y in r.perfis if y.elemento_id == x.id)
        t, = (y for y in q.verificacoes if y.item != "4.12" and y.nome != "Esticador")     # nem compressão, nem flexão, nem esbeltez; o resto é do travamento do pilar
        assert t.nome == "Tração" and t.resistente == pytest.approx(RD, abs=0.01) and t.resistente == pytest.approx(63.34, abs=0.01)
        assert t.solicitante == pytest.approx(max(_normais(v, x).values()), abs=0.1) and t.ok


def test_sem_o_tirante_a_estrutura_cai():
    """Um nó pendurado por duas barras articuladas desce com o peso e comprime o tirante que vem de baixo: sem ele, não há quem segure o nó."""
    p, e = _galpao()
    topo = (3.0, 2.0, 2.5)
    escora = _barra(e, (6.0, 0.0, 0.0), topo, perfil=REDONDA, **{**TIRANTE, "funcao": "Tirante"})
    for ponta in ((0.0, 0.0, 4.0), (0.0, 5.0, 4.0)):
        _barra(e, topo, ponta, perfil="W 310 × 38,7", articulada_inicio=True, articulada_fim=True)
    resolvido = portico_resolvido(p, e, "teste")
    v = ve.Verificador(p, e, resolvido)
    assert min(_normais(v, escora).values()) < -0.1
    assert any("não se sustenta" in t and escora.nome in t for t in v.avisos)
    q = next(y for y in ve.verificar(p, e, resolvido).perfis if y.elemento_id == escora.id)
    assert not q.ok and next(t for t in q.verificacoes if t.nome == "Compressão").resistente == 0.0


def test_um_tirante_so_nao_trava_e_dois_contrarios_travam():
    """D-4302: o tirante só puxa; a linha fica segura quando outro puxa para o lado contrário."""
    def segura(quais_puxam):
        p, e = _com_vento()
        for (x0, x1) in quais_puxam:
            _barra(e, (x0, 0.0, 0.0), (x1, 0.0, 4.0), perfil=REDONDA, **TIRANTE)
        v = _verificador(p, e)
        k = _peca(v, e.pavimentos[1].vigas[0])
        b = v.pecas[k].barras[0]
        return v._juncoes._contraventada(b.no_i, v._juncoes.direcao(b))                                                      # noqa: SLF001
    assert not segura([(0.0, 6.0)])
    assert segura([(0.0, 6.0), (12.0, 6.0)]) and not segura([(0.0, 6.0), (6.0, 12.0)])


def test_varios_tirantes_e_um_x_juntos():
    """Com um X, dois tirantes soltos e um mais no outro lado: em cada combinação de vento, o pórtico refeito só com os esticados."""
    soltos = [((6.0, 0.0, 0.0), (12.0, 0.0, 4.0)), ((12.0, 5.0, 0.0), (6.0, 5.0, 4.0)), ((0.0, 5.0, 0.0), (6.0, 5.0, 4.0))]

    def monta(quais):
        p, e = _com_vento()
        _x(e, perfil=TUBO)
        bs = [_barra(e, *soltos[i], perfil=TUBO, **TIRANTE) for i in quais]
        return _verificador(p, e), e, bs
    v, e, bs = monta(range(3))
    normais = [_normais(v, b) for b in bs]
    padroes = {}
    for c in v.ultimas:
        padroes.setdefault(tuple(i for i in range(3) if normais[i][c.nome] > 0.2), []).append(c.nome)
    assert len(padroes) >= 2
    for quais, nomes in padroes.items():
        w, e1, _bs = monta(quais)
        a, b = (dict(zip(q._nomes, q._esforcos(_peca(q, ed.pavimentos[1].vigas[0])))) for q, ed in ((v, e), (w, e1)))              # noqa: SLF001
        for n in nomes:
            if n in b:
                assert np.abs(a[n] - b[n])[..., 0].max() < 1.0 + 0.03 * np.abs(b[n])[..., 0].max(), (quais, n)


@pytest.mark.parametrize(("pontas", "ly"), [([6.0], 4.0), ([6.0, -6.0], 2.0)])
def test_pilar_so_fica_travado_com_tirantes_contrarios(pontas, ly):
    p, e = _galpao()
    for x in pontas:
        _barra(e, (6.0, 0.0, 2.0), (6.0 + x, 0.0, 0.0), perfil=REDONDA, **TIRANTE)
    v = _verificador(p, e)
    q = next(q for q in v.pecas if q.elemento is e.pilares[1] and min(v._juncoes.xyz[b.no_i][2] for b in q.barras) < 0.01)         # noqa: SLF001
    assert min(q.lx, q.ly) == pytest.approx(ly)


@pytest.mark.parametrize(("lados", "trava"), [([1.0], False), ([1.0, -1.0], True)])
def test_corrente_flexivel_trava_com_apoio_dos_dois_lados(lados, trava):
    p, e = _galpao()
    t = _barra(e, (0.0, 2.5, 7.0), (6.0, 2.5, 7.0), perfil="Ue 200 × 75 × 25 × 2,65", funcao="Terça", articulada_inicio=True, articulada_fim=True)
    for y in (0.0, 5.0):
        _barra(e, (0.0, y, 7.0), (0.0, 2.5, 7.0), perfil="W 310 × 38,7")
        _barra(e, (6.0, y, 7.0), (6.0, 2.5, 7.0), perfil="W 310 × 38,7")
    for s in lados:
        _barra(e, (3.0, 2.5, 7.0), (0.0, 2.5 + 2.5 * s, 7.0), perfil=REDONDA, **{**TIRANTE, "funcao": "Corrente"})
    v = _verificador(p, e)
    j = v._juncoes                                                                                                              # noqa: SLF001
    no = next(n for n, x in j.xyz.items() if math.dist(x, (3.0, 2.5, 7.0)) < 1e-6)
    assert j.corrente_segura(no, j.direcao(next(b for q in v.pecas if q.elemento is t for b in q.barras))) is trava


@pytest.mark.parametrize("flexivel", [True, False])
def test_forca_de_travamento_na_linha_de_correntes_flexiveis(flexivel):
    """Duas terças entre duas vigas, ligadas por três correntes. As de barra redonda só puxam: num sentido, a da ponta leva as duas terças, a do meio
    leva uma, e a da frente nada. As que também empurram dividem, e a da ponta leva menos."""
    p, e = _galpao()
    for x in (0.0, 6.0):
        _barra(e, (x, 0.0, 7.0), (x, 6.0, 7.0), perfil="W 310 × 38,7")
    for y in (0.0, 6.0):
        _barra(e, (0.0, y, 7.0), (6.0, y, 7.0), perfil="W 310 × 38,7")
    for y in (2.0, 4.0):
        _barra(e, (0.0, y, 7.0), (6.0, y, 7.0), perfil="Ue 200 × 75 × 25 × 2,65", funcao="Terça", articulada_inicio=True, articulada_fim=True,
               carga_permanente=1.0)
    rotulada = {"articulada_inicio": True, "articulada_fim": True, "funcao": "Corrente"}
    correntes = [_barra(e, (3.0, y, 7.0), (3.0, y + 2.0, 7.0), **({"perfil": REDONDA, **TIRANTE, "funcao": "Corrente"} if flexivel else
                                                                 {"perfil": 'L 2.1/2" × 1/4"', **rotulada})) for y in (0.0, 2.0, 4.0)]
    v = _verificador(p, e)
    x = v._travamento                                                                                                          # noqa: SLF001
    linha, = {id(q): q for qs in x._linhas.values() for q in qs if q.correntes}.values()                                        # noqa: SLF001
    f1, f2 = (n.forca for n in linha.nos.values())
    ks = [next(k for k, q in enumerate(v.pecas) if q.elemento is c) for c in correntes]
    puxa = [x.exigido[k].forca.get(1, (0.0,))[0] for k in ks]
    assert min(f1.max(), f2.max()) > 0.1
    if flexivel:
        assert puxa == pytest.approx([(f1 + f2).max(), max(f1.max(), f2.max()), (f1 + f2).max()], rel=1e-6)
        assert all(-1 not in x.exigido[k].forca for k in ks)
        redonda = next(q for q in v.resultado().perfis if q.elemento_id == correntes[0].id)
        assert next(y for y in redonda.verificacoes if y.nome == "Força de travamento").resistente == pytest.approx(RD, abs=0.01)          # com a rosca
    else:
        assert puxa[0] == pytest.approx((f1 + f2).max() / 2, rel=1e-2) and -1 in x.exigido[ks[0]].forca


def test_tirante_sozinho_nao_trava_empurrando():
    """Dois tirantes contrários no pilar: em cada sentido trabalha um só, com toda a força, e nenhum recebe compressão do travamento."""
    p, e = _galpao()
    ts = [_barra(e, (6.0, 0.0, 2.0), (6.0 + x, 0.0, 0.0), perfil=REDONDA, **TIRANTE) for x in (6.0, -6.0)]
    v = _verificador(p, e)
    x = v._travamento                                                                                                          # noqa: SLF001
    exigidos = [x.exigido[k].forca for k, q in enumerate(v.pecas) if q.elemento in ts and k in x.exigido]
    assert len(exigidos) == 2 and all(set(f) == {1} for f in exigidos)
    assert exigidos[0][1][0] == pytest.approx(exigidos[1][1][0], rel=1e-6)


# --- modelo ---------------------------------------------------------------------------------------------------------
def test_lancar_barra_redonda_ja_sai_tirante():
    p, e = _galpao()
    dif = av.lancar(e, (0.0, 0.0, 0.0), (6.0, 0.0, 4.0), REDONDA)
    b = dif.criados[0].objeto
    assert (b.funcao, b.so_tracao, b.articulada_inicio, b.articulada_fim) == ("Contraventamento", True, True, True)
    c = av.lancar(e, (0.0, 0.0, 0.0), (0.0, 0.0, 4.0), REDONDA, funcao="Tirante").criados[0]
    assert c.tipo == "BarraMetalica" and c.objeto.funcao == "Tirante"          # de prumo entre dois pavimentos, não vira pilar
    cm.Historico(p).executar(dif)
    assert e.barras_metalicas[0].perfil == REDONDA


@pytest.mark.parametrize(("muda", "motivo"), [
    ({"funcao": "Terça"}, "só trabalha esticada"), ({"so_tracao": False}, "só trabalha à tração"),
    ({"articulada_fim": False}, "rotulada nas duas pontas"), ({"carga_variavel": 1.0}, "não resiste à flexão")])
def test_barra_redonda_recusa_o_que_nao_aguenta(muda, motivo):
    _p, e = _galpao()
    b = _x(e, quais=(0,), perfil=REDONDA)[0]
    assert not bm.erro_do_tirante(b)
    with pytest.raises(cm.ComandoRecusado, match=motivo):
        cm.Historico(_p).executar(cm.alterar(e, b.id, **muda))


def test_trocar_para_barra_redonda_solta_os_extremos():
    p, e = _galpao()
    a = _barra(e, (0.0, 0.0, 0.0), (6.0, 0.0, 4.0), perfil=TUBO, funcao="Contraventamento")
    cm.Historico(p).executar(ba.trocar_perfis(e, [{"id": a.id, "perfil": REDONDA}]))
    b = e.barras_metalicas[0]
    assert b.perfil == REDONDA and b.so_tracao and b.articulada_inicio and b.articulada_fim


@pytest.mark.parametrize(("tipo", "chave"), [(t, q.chave) for t in cj.TIPOS for q in cj.PARAMETROS[t] if q.perfil])
def test_macros_so_aceitam_barra_redonda_no_que_estica(tipo, chave):
    v = {**cj.padroes(tipo), chave: REDONDA}
    for q in cj.PARAMETROS[tipo]:                                             # as condições que põem a peça no jogo
        if q.chave == chave:
            v |= {c[-1] if isinstance(c, tuple) else c: valores[-1] for c, valores in (q.se or ())}          # com duas escolhas possíveis (MET.37d), basta uma
    if (tipo, chave) in cj.ESTICADAS:
        assert cj.conferir(tipo, v)[chave] == REDONDA
    else:
        with pytest.raises(cj.ConjuntoInvalido, match="só trabalha esticada"):
            cj.conferir(tipo, v)


def test_macro_do_x_com_barra_redonda():
    _p, e = _galpao()
    v = cj.conferir(cj.VERTICAL, {"perfil": REDONDA})
    c = cj.ConjuntoMetalico("X1", cj.VERTICAL, [(0.0, 0.0, 0.0), (6.0, 0.0, 0.0), (6.0, 0.0, 4.0), (0.0, 0.0, 4.0)], parametros=v)
    diagonais = [b for b in cj.gerar(c).values() if b.perfil == REDONDA]
    assert len(diagonais) == 2 and all(b.so_tracao and b.articulada_inicio and b.articulada_fim for b in diagonais)


def test_geometria_da_barra_redonda():
    p = pf.perfil(REDONDA)
    xy = np.array(pf.contorno(p))
    assert np.allclose(np.hypot(*xy.T), p.h / 2000 if np.abs(xy).max() < 1 else p.h / 2)
    assert p.massa == pytest.approx(2.24, abs=0.01)                          # 285,0 mm² × 7850 kg/m³


# --- tela -----------------------------------------------------------------------------------------------------------
@pytest.fixture
def vista(qtbot):
    from estructo_ui.vista_trabalho.janela import JanelaVistaTrabalho
    p, e = _galpao()
    h = cm.Historico(p)
    v = JanelaVistaTrabalho(p, e, lambda dif: h.executar(dif) or True)
    qtbot.addWidget(v)
    return v, e


def test_botao_tirante_lanca_a_barra_redonda(vista):
    from estructo_ui.vista_trabalho import quadro as qd
    v, e = vista
    antes = {c: x.valor() for c, x in v.campos.items()}
    v.acoes[qd.TIRANTE].trigger()
    assert v.acoes[qd.TIRANTE].isChecked() and v.quadro.ferramenta == qd.BARRA and not v.campos["extremos"].isEnabled()
    assert v.campos["perfil"].valor() == ba.PADRAO_DO_TIRANTE == REDONDA and v.campos["funcao"].valor() == "Contraventamento"
    v._pontos_marcados(v.quadro.ferramenta, [(0.0, 0.0, 0.0), (6.0, 0.0, 4.0)])                                                # noqa: SLF001
    b = e.barras_metalicas[-1]
    assert (b.perfil, b.funcao, b.so_tracao) == (REDONDA, "Contraventamento", True)
    v.usar(qd.BARRA)                                                          # «Lançar perfil» volta ao perfil de antes
    assert {c: x.valor() for c, x in v.campos.items()} == antes and v.campos["extremos"].isEnabled()


def test_tirante_segue_no_3d_e_guarda_o_diametro(vista):
    from estructo_ui.vista_trabalho import quadro as qd
    v, e = vista
    v.usar(qd.TIRANTE)
    v._mostrar_perfil('Ø 1"')                                                                                                  # noqa: SLF001
    v.campos["funcao"].definir_valor("Tirante")
    v.abrir_3d()
    assert v.em_3d and v.acoes[qd.TIRANTE].isChecked() and v.campos["perfil"].valor() == 'Ø 1"'
    assert v.lancar((0.0, 0.0, 0.0), (0.0, 5.0, 4.0))
    assert (e.barras_metalicas[-1].perfil, e.barras_metalicas[-1].funcao) == ('Ø 1"', "Tirante")


def test_painel_troca_a_barra_para_redonda(vista):
    from estructo_ui.janelas import elementos as je
    v, e = vista
    a = _barra(e, (0.0, 0.0, 0.0), (6.0, 0.0, 4.0), perfil=TUBO, funcao="Contraventamento")
    o = je.AtributosBarraMetalica(a, e)
    dif = o.comando(e, [o], {"perfil": REDONDA})
    assert dif.alterados[0].depois.so_tracao and dif.alterados[0].depois.articulada_fim


# --- saídas ---------------------------------------------------------------------------------------------------------
def _com_x_redondo():
    p, e = _galpao()
    for a, b in (((0.0, 0.0, 0.0), (6.0, 0.0, 4.0)), ((6.0, 0.0, 0.0), (0.0, 0.0, 4.0))):
        _barra(e, a, b, perfil=REDONDA, **TIRANTE)
    return p, e


def test_redondas_do_x_nao_sao_choque():
    from estructo.aco import conferencia_modelo as cma
    _p, e = _com_x_redondo()
    assert not [c for c in cma.conferir(e) if c.tipo == cma.CHOQUE]
    for b in e.barras_metalicas:
        b.perfil = "TC 60,30 × 3,00"
    assert [c for c in cma.conferir(e) if c.tipo == cma.CHOQUE]


def test_ida_e_volta_no_tekla():
    from estructo.tekla.enviar import edificio_para_tekla
    from estructo.tekla.receber import tekla_para_edificio
    from estructo.tekla.simular import leitura
    _p, e = _com_x_redondo()
    envio = edificio_para_tekla(e)
    assert "D19.05" in str(envio)
    novo, _avisos = tekla_para_edificio(leitura(envio))
    assert [(b.perfil, b.funcao, b.so_tracao, b.articulada_fim) for b in novo.barras_metalicas] == [(REDONDA, "Contraventamento", True, True)] * 2


def test_barra_que_vira_redonda_no_tekla():
    from estructo.tekla.atualizar import _Plano
    from types import SimpleNamespace as NS
    _p, e = _galpao()
    b = _barra(e, (0.0, 0.0, 0.0), (6.0, 0.0, 4.0), perfil=TUBO)
    _Plano._por(NS(), b, "perfil", REDONDA, "")                                                                                # noqa: SLF001
    assert not bm.erro_do_tirante(b) and b.funcao == "Contraventamento"


def test_lista_e_cnc():
    from estructo.aplicacoes import exportar_cnc as xc
    _p, e = _com_x_redondo()
    da_redonda = [x for x in xc.linhas(e) if REDONDA in x.descricao]          # MET.39b: em dois pedaços, com o esticador no meio
    assert [(x.quantidade, x.peca) for x in da_redonda] == [(2, None)] * 2
    assert bm.massa(e.barras_metalicas[0]) == pytest.approx(2.24 * math.hypot(6.0, 4.0), rel=0.01)


def test_barra_redonda_propria_pelo_diametro():
    from estructo.aco import biblioteca as bb
    from estructo.aco.secoes import de_perfil
    p = bb.perfil(bb.PerfilProprio("Ø 20 mm", bb.BARRA_REDONDA, h=20.0))
    assert p.familia == pf.REDONDA and de_perfil(p).area == pytest.approx(math.pi * 1e-4) and p.massa == pytest.approx(2.47, abs=0.01)


def test_carga_em_3d_nao_vai_na_barra_redonda():
    """MET.35: nem lançada na barra, nem pela carga em plano que alguém manda para o tirante."""
    from estructo.modelo import cargas_3d as c3
    p, e = _com_vento()
    a, = _x(e, quais=(0,), perfil=REDONDA)
    assert next(q for q in _verificador(p, e).resultado().perfis if q.elemento_id == a.id).motivo == ""
    with pytest.raises(cm.ComandoRecusado, match="não resiste à flexão"):
        c3.acrescentar(e, [a.id], [c3.CargaNaBarra(valor=1.0)])
    (x0, y0, z0), (x1, y1, z1) = a.inicio, a.fim
    cm.aplicar(e, c3.lancar_no_plano(e, [(x0, y0, z0), (x1, y1, z0), (x1, y1, z1), (x0, y0, z1)], valor=1.0, recebem_tambem=[a.id]))
    assert "carga no vão" in next(q for q in _verificador(p, e).resultado().perfis if q.elemento_id == a.id).motivo
