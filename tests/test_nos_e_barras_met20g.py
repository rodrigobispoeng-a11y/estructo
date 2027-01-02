"""MET.20g: o edifício metálico por nós e barras em 3D. Oráculos à mão, nos comentários."""
from __future__ import annotations

import math

import pytest

from estructo import processamento as prc
from estructo.aplicacoes import estrutura_3d as e3
from estructo.aplicacoes import pilares_do_modelo as pm
from estructo.aplicacoes import vista_de_trabalho as av
from estructo.analitico import vento as vt
from estructo.analitico.solver.snapshot import MecanismoLocalizado
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import comandos as cm
from estructo.modelo import nos_metalicos as nm
from tests.test_vistas_de_trabalho_met20c import HP, W, _galpao


def _vazio(v0: float = 0.0, vigas=False):
    """O edifício dos testes de vista de trabalho (pisos em 0 e 7 m) sem pilares nem vigas."""
    p, e = _galpao()
    e.pilares.clear()
    if not vigas:
        for pav in e.pavimentos:
            pav.vigas.clear()
    e.vento.v0 = v0
    return p, e


def _b(e, a, b, **campos):
    barra = bm.BarraMetalica(bm.proximo_nome(e), inicio=a, fim=b, perfil=campos.pop("perfil", HP), **campos)
    e.barras_metalicas.append(barra)
    return barra


def _no(e, ponto, vinculo=nm.AUTOMATICO, cargas=(), **campos):
    n = nm.NoMetalico(f"N{len(e.nos_metalicos) + 1}", ponto=ponto, vinculo=vinculo, cargas=[nm.CargaNoNo(**c) for c in cargas], **campos)
    e.nos_metalicos.append(n)
    return n


def _resolver(p, e):
    snap, casos, *_ = pm.portico_resolvido(p, e)
    assert not [d for d in snap.diagnosticos if d.gravidade == "erro"], snap.diagnosticos
    return snap, casos


def _reacao(snap, casos, caso, ponto):
    no = min(snap.nos, key=lambda n: math.dist((n.x, n.y, n.z), ponto))
    return casos[caso].reacoes[no.id]


# --- cargas e vínculos no pórtico -----------------------------------------------------------------------------------
def test_forca_no_topo_do_poste():
    """Poste de 5 m engastado, com 10 kN em X e 20 kN para baixo no topo: reações −10 e 20 kN e momento 10 × 5 = 50 kN·m em Y."""
    p, e = _vazio()
    _b(e, (0.0, 0.0, 0.0), (0.0, 0.0, 5.0))
    _no(e, (0.0, 0.0, 5.0), cargas=[dict(natureza="Variável", fx=10.0, fz=20.0)])
    snap, casos = _resolver(p, e)
    r = _reacao(snap, casos, "Variável", (0.0, 0.0, 0.0))
    assert r[0] == pytest.approx(-10.0) and r[2] == pytest.approx(20.0) and abs(r[4]) == pytest.approx(50.0)


@pytest.mark.parametrize("vinculo, momento", [(nm.ENGASTADO, True), (nm.ARTICULADO, False)])
def test_base_engastada_e_articulada(vinculo, momento):
    """Pórtico de um vão: com as bases articuladas não há momento no pé e o empuxo se divide ao meio (H = 5 kN); a reação vertical vem do
    tombamento, 10 × 5 / 6 = 8,33 kN."""
    p, e = _vazio()
    _b(e, (0.0, 0.0, 0.0), (0.0, 0.0, 5.0))
    _b(e, (6.0, 0.0, 0.0), (6.0, 0.0, 5.0))
    _b(e, (0.0, 0.0, 5.0), (6.0, 0.0, 5.0))
    for x in (0.0, 6.0):
        _no(e, (x, 0.0, 0.0), vinculo)
    if vinculo == nm.ARTICULADO:                        # fora do plano, os topos presos em Y
        for x in (0.0, 6.0):
            _no(e, (x, 0.0, 5.0), nm.OUTRO, restricoes=(False, True, False, False, False, False))
    _no(e, (3.0, 0.0, 5.0), cargas=[dict(natureza="Variável", fx=10.0)])
    snap, casos = _resolver(p, e)
    r0, r6 = (_reacao(snap, casos, "Variável", (x, 0.0, 0.0)) for x in (0.0, 6.0))
    assert r0[0] == pytest.approx(-5.0, abs=1e-6) and r6[0] == pytest.approx(-5.0, abs=1e-6)
    if momento:
        assert abs(r0[4]) > 1.0
    else:
        assert max(abs(m) for m in r0[3:] + r6[3:]) < 1e-9
        assert r6[2] == pytest.approx(50.0 / 6.0) and r0[2] == pytest.approx(-50.0 / 6.0)


def test_base_livre_deixa_de_ser_apoio():
    """Viga de prumo a prumo com um pendural que chega ao chão: automático, o pé dele é apoio; livre, tudo vai aos dois pilares."""
    p, e = _vazio()
    for x in (0.0, 6.0):
        _b(e, (x, 0.0, 0.0), (x, 0.0, 5.0))
    _b(e, (0.0, 0.0, 5.0), (6.0, 0.0, 5.0))
    _b(e, (3.0, 0.0, 5.0), (3.0, 0.0, 0.0))
    snap, _c = _resolver(p, e)
    assert len(snap.vinculos) == 3
    _no(e, (3.0, 0.0, 0.0), nm.LIVRE, cargas=[dict(fz=12.0)])
    snap, casos = _resolver(p, e)
    assert len(snap.vinculos) == 2
    assert [_reacao(snap, casos, "Permanente", (x, 0.0, 0.0))[2] for x in (0.0, 6.0)] == pytest.approx([6.0, 6.0])


def test_carga_no_meio_da_barra_e_caso_do_usuario():
    """Carga num ponto da barra que não é ponta: a barra ganha nó ali. Balanço de 4 m com 9 kN a 3 m do engaste: M = 27 kN·m."""
    from estructo.modelo.casos_carga import CasoCarga
    p, e = _vazio()
    e.casos_carga.append(CasoCarga(nome="Talha", natureza="Variável"))
    _b(e, (0.0, 0.0, 3.0), (4.0, 0.0, 3.0))
    _no(e, (0.0, 0.0, 3.0), nm.ENGASTADO)
    _no(e, (3.0, 0.0, 3.0), cargas=[dict(natureza="Variável", caso=e.casos_carga[0].id, fz=9.0)])
    snap, casos = _resolver(p, e)
    r = _reacao(snap, casos, "Talha", (0.0, 0.0, 3.0))
    assert r[2] == pytest.approx(9.0) and abs(r[4]) == pytest.approx(27.0)


def test_no_sem_peca_impede_o_calculo():
    p, e = _vazio()
    _b(e, (0.0, 0.0, 0.0), (0.0, 0.0, 5.0))
    _no(e, (2.0, 0.0, 5.0), cargas=[dict(fz=1.0)])
    with pytest.raises(ValueError, match="nó N1"):
        pm.portico_resolvido(p, e)


def test_carga_no_pilar_e_na_viga_do_pavimento():
    """Edifício só com pilares e vigas: 30 kN no topo de um pilar vão direto à base dele."""
    p, e = _galpao()
    e.barras_metalicas.clear()
    pilar = e.pilares[0]
    antes = _resolver(p, e)
    _no(e, (pilar.x, pilar.y, 7.0), cargas=[dict(natureza="Permanente", fz=30.0)])
    snap, casos = _resolver(p, e)
    soma = sum(r[2] for r in casos["Permanente"].reacoes.values()) - sum(r[2] for r in antes[1]["Permanente"].reacoes.values())
    assert soma == pytest.approx(30.0)


def test_somatorio_conta_a_carga_do_no():
    from estructo.cargas import somatorios as som
    p, e = _vazio()
    _b(e, (0.0, 0.0, 0.0), (0.0, 0.0, 7.0))
    _no(e, (0.0, 0.0, 7.0), cargas=[dict(natureza="Variável", fz=11.0, fx=3.0)])
    pav = bm.pavimento_da_cota(e, 7.0)
    parcelas = [x for x in som.somar(p, e, pav, 1).parcelas if x.caso == "Variável"]
    assert sum(x.total for x in parcelas) == pytest.approx(11.0)


# --- vento e flambagem das barras de prumo --------------------------------------------------------------------------
def _portico_de_barras(v0=40.0, partido=False):
    p, e = _vazio(v0)
    for x in (0.0, 6.0, 12.0):
        for y in (0.0, 5.0):
            if partido:
                _b(e, (x, y, 0.0), (x, y, 3.0), funcao=bm.PILAR)
                _b(e, (x, y, 7.0), (x, y, 3.0), funcao=bm.PILAR)
            else:
                _b(e, (x, y, 0.0), (x, y, 7.0), funcao=bm.PILAR)
        _b(e, (x, 0.0, 7.0), (x, 5.0, 7.0), funcao="Viga de cobertura")
    for x in (0.0, 6.0):
        for y in (0.0, 5.0):
            _b(e, (x, y, 7.0), (x + 6.0, y, 7.0))
    return p, e


@pytest.mark.parametrize("partido", [False, True])
def test_vento_nas_barras_com_funcao_pilar(partido):
    """A soma das reações de cada caso de vento é Ca·q·Ae, a força do cálculo do vento, em equilíbrio com o que entrou nos nós dos pisos."""
    p, e = _portico_de_barras(partido=partido)
    snap, casos = _resolver(p, e)
    do_vento, avisos = vt.casos_do_edificio(p, e)
    assert do_vento and not [a for a in avisos if "VENTO-CA" in a]
    for c in do_vento:
        total = sum(x.forca for x in c.forcas.pisos) + c.forcas.na_base
        assert total > 1.0
        com_pressao = [n for n in casos if n.startswith(c.nome)]                   # um por cpi, com a parede ao longo dos pilares
        assert len(com_pressao) == 2
        for nome in com_pressao:
            soma = [sum(r[k] for r in casos[nome].reacoes.values()) for k in (0, 1)]
            assert soma == pytest.approx([-total * math.cos(c.angulo), -total * math.sin(c.angulo)], abs=1e-4)


def test_pilar_partido_flamba_inteiro():
    """Partir o prumo num nó sem nada que o segure não muda a flambagem: KL = 7 m nos dois eixos, como o de uma barra só."""
    from estructo.aco import verificacao_edificio as ve
    kl = {}
    for partido in (False, True):
        p, e = _portico_de_barras(partido=partido)
        r = ve.verificar(p, e, pm.portico_resolvido(p, e))
        pilares = [q for q in r.perfis if q.tipo == "Pilar"]
        assert len(pilares) == (12 if partido else 6) and all(q.verificado for q in pilares)
        kl[partido] = {tuple(round(v, 3) for v in q.flambagem) for q in pilares}
    assert kl[False] == kl[True] == {(7.0, 7.0)}


def test_barras_emendadas_em_linha():
    """D-3181: a escora de 6 m lançada em duas de 3 m flamba com 6 m e o relatório avisa."""
    from estructo.aco import verificacao_edificio as ve
    p, e = _portico_de_barras()
    alvo = next(b for b in e.barras_metalicas if b.funcao == "Barra")
    a, c = alvo.inicio, alvo.fim
    meio = tuple((x + y) / 2 for x, y in zip(a, c))
    alvo.fim = meio
    outra = _b(e, meio, c)
    r = ve.verificar(p, e, pm.portico_resolvido(p, e))
    kl = {q.elemento_id: q.flambagem for q in r.perfis}
    assert kl[alvo.id] == pytest.approx((6.0, 6.0)) and kl[outra.id] == pytest.approx((6.0, 6.0))
    assert any("emendadas" in a for a in r.avisos)


def test_global_sem_nenhum_pilar():
    """O processamento global roda com o edifício só de barras."""
    from estructo import execucao_global as eg
    p, e = _portico_de_barras()
    r = eg.executar(p, e, prc.CHAVES, processos=1, detalhar=True)
    assert not r.erros
    assert r.metalicas is not None and all(q.verificado for q in r.metalicas.perfis)


# --- os nós no modelo -----------------------------------------------------------------------------------------------
def test_nos_nascem_das_pontas():
    p, e = _vazio()
    a = _b(e, (0.0, 0.0, 0.0), (0.0, 0.0, 5.0))
    b = _b(e, (0.0, 0.0, 5.0), (4.0, 0.0, 5.0))
    vistos = nm.nos(e)
    assert [n.ponto for n in vistos] == [(0.0, 0.0, 0.0), (0.0, 0.0, 5.0), (4.0, 0.0, 5.0)]
    assert [n.nome for n in vistos] == ["N1", "N2", "N3"] and set(vistos[1].pecas) == {a.id, b.id}


def test_definir_mover_e_desfazer():
    from estructo.modelo import arquivo_provisorio as ap
    p, e = _vazio()
    _b(e, (0.0, 0.0, 0.0), (0.0, 0.0, 5.0))
    viga = _b(e, (0.0, 0.0, 5.0), (4.0, 0.0, 5.0))
    antes = ap.para_dicionario(p)
    d1 = nm.definir(e, [(0.0, 0.0, 5.0)], nm.AUTOMATICO, cargas=[nm.CargaNoNo(fz=5.0)])
    cm.aplicar(e, d1)
    assert [n.nome for n in e.nos_metalicos] == ["N2"]
    d2 = nm.mover_no(e, (0.0, 0.0, 5.0), (0.5, 0.0, 6.0))
    cm.aplicar(e, d2)
    assert e.barras_metalicas[0].fim == viga.inicio == e.nos_metalicos[0].ponto == (0.5, 0.0, 6.0)
    cm.reverter(e, d2)
    cm.reverter(e, d1)
    assert not e.nos_metalicos and e.barras_metalicas[0].fim == (0.0, 0.0, 5.0)
    assert ap.para_dicionario(p) == antes


def test_copiar_portico_ligando_os_nos():
    """Um pórtico copiado duas vezes a cada 6 m com escoras: 3 × 3 barras mais 2 nós de cima × 2 vãos."""
    p, e = _vazio()
    ids = [_b(e, (0.0, 0.0, 0.0), (0.0, 0.0, 5.0), funcao=bm.PILAR).id, _b(e, (0.0, 8.0, 0.0), (0.0, 8.0, 5.0), funcao=bm.PILAR).id,
           _b(e, (0.0, 0.0, 5.0), (0.0, 8.0, 5.0)).id]
    _no(e, (0.0, 0.0, 0.0), nm.ARTICULADO)
    cm.aplicar(e, nm.copiar(e, ids, (6.0, 0.0, 0.0), 2, perfil=W, modo=av.SO_BARRA))
    assert len(e.barras_metalicas) == 9 + 4 and len(e.nos_metalicos) == 3
    ligam = [b for b in e.barras_metalicas if b.perfil == W]
    assert all(b.inicio[2] == b.fim[2] == 5.0 and b.comprimento == pytest.approx(6.0) for b in ligam) and len(ligam) == 4
    assert len({b.nome for b in e.barras_metalicas}) == 13
    with pytest.raises(cm.ComandoRecusado):
        nm.copiar(e, ids, (6.0, 0.0, 0.0), 1)


def test_girar_leva_as_forcas():
    """Giro de 90°: a força em X vira força em Y e o momento em Y vira momento em −X."""
    n = nm.NoMetalico(ponto=(2.0, 0.0, 3.0), cargas=[nm.CargaNoNo(fx=5.0, my=7.0)])
    nm.transformar_em_planta(n, lambda q: (-q[1], q[0]))
    assert n.ponto == (0.0, 2.0, 3.0)
    assert (n.cargas[0].fx, n.cargas[0].fy) == pytest.approx((0.0, 5.0)) and (n.cargas[0].mx, n.cargas[0].my) == pytest.approx((-7.0, 0.0))


def test_arquivo_guarda_os_nos(tmp_path):
    from estructo.modelo import arquivo_provisorio as ap
    p, e = _vazio()
    _b(e, (0.0, 0.0, 0.0), (0.0, 0.0, 5.0))
    _no(e, (0.0, 0.0, 5.0), nm.OUTRO, [dict(fz=2.0, mx=1.0)], restricoes=(True, False, False, False, False, True))
    ap.salvar(p, tmp_path / "x.estructo.json")
    lido = ap.abrir(tmp_path / "x.estructo.json")
    assert lido.edificios[0].nos_metalicos == e.nos_metalicos


def test_apagar_a_barra_leva_o_no():
    p, e = _vazio()
    b = _b(e, (0.0, 0.0, 0.0), (0.0, 0.0, 5.0))
    _no(e, (0.0, 0.0, 5.0), cargas=[dict(fz=2.0)])
    cm.aplicar(e, cm.apagar(e, [b.id]))
    assert not e.barras_metalicas and not e.nos_metalicos


def test_parede_igual_com_o_pilar_inteiro_ou_partido():
    """D-3180: partir o prumo em duas barras não divide a fachada de outro jeito: as reações do vento são as mesmas."""
    reacoes = []
    for partido in (False, True):
        _snap, casos = _resolver(*_portico_de_barras(partido=partido))
        reacoes.append({k: sorted(round(float(r[1]), 3) for r in c.reacoes.values()) for k, c in casos.items() if k.startswith("Vento 90")})
    for k, r in reacoes[0].items():
        assert r == pytest.approx(reacoes[1][k], abs=2e-3)


def test_mecanismo_diz_que_falta_apoio():
    """Poste só com a base articulada cai: o cálculo acusa em vez de devolver número."""
    p, e = _vazio()
    _b(e, (0.0, 0.0, 0.0), (0.0, 0.0, 5.0))
    _no(e, (0.0, 0.0, 0.0), nm.ARTICULADO)
    _no(e, (0.0, 0.0, 5.0), cargas=[dict(fx=1.0)])
    with pytest.raises(MecanismoLocalizado):
        pm.portico_resolvido(p, e)


def test_apagar_o_no_leva_as_barras():
    p, e = _vazio()
    for a, b in (((0.0, 0.0, 0.0), (0.0, 0.0, 5.0)), ((0.0, 0.0, 5.0), (4.0, 0.0, 5.0)), ((4.0, 0.0, 5.0), (4.0, 0.0, 0.0))):
        _b(e, a, b)
    cm.aplicar(e, nm.apagar_nos(e, [(0.0, 0.0, 5.0)]))
    assert [b.fim for b in e.barras_metalicas] == [(4.0, 0.0, 0.0)]


# --- a câmera, as capturas e a janela -------------------------------------------------------------------------------
def _camera(giro, altura):
    """10 px por metro, tela de 200 × 100 e o alvo na origem: a origem cai em (100, 50)."""
    return e3.Camera(math.radians(giro), math.radians(altura), 10.0, (0.0, 0.0, 0.0), 200.0, 100.0)


def test_projecao_de_frente_e_de_cima():
    frente, cima = _camera(90.0, 0.0), _camera(90.0, 90.0)
    assert frente.na_tela((3.0, 7.0, 2.0)) == pytest.approx((130.0, 30.0))         # X para a direita, Z para cima, o Y não aparece
    assert cima.na_tela((3.0, 2.0, 7.0)) == pytest.approx((130.0, 30.0))           # X para a direita, Y para cima
    assert frente.fundo((0.0, 5.0, 0.0)) == pytest.approx(5.0)                     # maior Y fica mais longe


def test_ida_e_volta_no_plano():
    c = _camera(35.0, 25.0)
    p = (2.5, -1.75, 4.0)
    for eixo in range(3):
        assert c.no_plano(c.na_tela(p), eixo, p[eixo]) == pytest.approx(p)


def test_capturas_do_cursor():
    p, e = _vazio()
    _b(e, (0.0, 0.0, 0.0), (0.0, 0.0, 5.0))
    _b(e, (6.0, 0.0, 0.0), (6.0, 0.0, 5.0))
    s, c = e3.estrutura(e), _camera(60.0, 25.0)
    c.escala = 60.0

    def em(ponto, dx=0.0, dy=0.0, **k):
        x, y = c.na_tela(ponto)
        return e3.apontar(s, c, (x + dx, y + dy), **k)
    a = em((0.0, 0.0, 5.0), 5.0, -4.0)
    assert (a.tipo, a.ponto) == ("Nó", (0.0, 0.0, 5.0))
    a = em((0.0, 0.0, 2.5), 3.0)
    assert (a.tipo, a.ponto) == ("Meio", (0.0, 0.0, 2.5))
    a = em((3.02, 0.0, 5.0), 0.0, 3.0, anterior=(0.0, 0.0, 5.0))                   # preso em X, com a medida redonda
    assert a.tipo == "Eixo X" and a.ponto[1:] == (0.0, 5.0) and a.ponto[0] == pytest.approx(3.0, abs=0.11)
    a = em((0.0, 4.0, 4.98), anterior=(0.0, 4.0, 0.0))                             # subindo, alinha com a altura dos nós
    assert a.tipo == "Eixo Z" and a.ponto == (0.0, 4.0, 5.0) and a.nome
    a = em((3.0, 2.0, 0.0))                                                        # o ponto livre cai no nível
    assert a.tipo == "" and a.ponto == pytest.approx((3.0, 2.0, 0.0), abs=0.13) and a.ponto[2] == 0.0
    a = em((3.0, 1.0, 0.0), anterior=(0.0, 0.0, 0.0), preso=True)                  # Shift só anda num eixo
    assert a.eixo in (0, 1) and sum(abs(v) > 1e-9 for v in a.ponto) == 1


@pytest.mark.parametrize("texto, esperado", [("1;2;3", (1.0, 2.0, 3.0)), ("1,5;2", (1.5, 2.0, 7.0)), ("@1;0;-2", (11.0, 20.0, 28.0)),
                                             ("@0;3", (10.0, 23.0, 30.0)), ("5", (10.0, 20.0, 35.0))])
def test_coordenada_digitada(texto, esperado):
    anterior = (10.0, 20.0, 30.0) if texto[0] == "@" or texto == "5" else None
    assert e3.ponto_digitado(texto, anterior, (10.0, 20.0, 31.0), 7.0) == pytest.approx(esperado)


def test_coordenada_recusada():
    for texto in ("", "@1;2;3", "5", "1;2;3;4", "a;b;c"):
        with pytest.raises(ValueError):
            e3.ponto_digitado(texto)


def test_prumo_do_chao_vira_pilar():
    p, e = _vazio()
    assert e3.funcao_do_traco(e, (0.0, 0.0, 5.0), (0.0, 0.0, 0.0), "Barra") == bm.PILAR
    assert e3.funcao_do_traco(e, (0.0, 0.0, 2.0), (0.0, 0.0, 5.0), "Barra") == "Barra"            # pendurada
    assert e3.funcao_do_traco(e, (0.0, 0.0, 0.0), (0.0, 0.0, 5.0), "Montante") == "Montante"
    _b(e, (0.0, 0.0, 0.0), (0.0, 0.0, 2.0), funcao=bm.PILAR)
    assert e3.funcao_do_traco(e, (0.0, 0.0, 2.0), (0.0, 0.0, 5.0), "Barra") == bm.PILAR           # segue o de baixo


def test_janela_de_ponta_a_ponta(qtbot):
    """Dois pilares e a viga pelo mouse, a carga pelo painel, o pórtico copiado, o nó movido e tudo desfeito."""
    from PySide6.QtCore import QPoint, Qt

    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.vista_trabalho import quadro as qd
    from estructo_ui.vista_trabalho.quadro3d import MOVER, NO
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.show()
    p, e = _vazio()
    j.definir_projeto(p)
    j.trocar_etapa(2)
    assert not j.ribbon.botoes["metalica.nos_e_barras"].isHidden()
    j.registro.executar("metalica.nos_e_barras")
    w, = j.vistas_de_trabalho
    assert w.em_3d and w.quadro is w.quadro_3d and w.quadro.ferramenta == qd.BARRA
    w.resize(1300, 850)
    qtbot.waitExposed(w)
    qtbot.wait(50)                                                 # a janela assenta no tamanho pedido antes do primeiro clique
    w.quadro.grab()
    w.campos["modo"].definir_valor(av.SO_BARRA)
    w.campos["perfil"].definir_valor(W)

    def clicar(ponto, botao=Qt.MouseButton.LeftButton, tecla=Qt.KeyboardModifier.NoModifier):
        q = QPoint(*(round(c) for c in w.quadro_3d._camera().na_tela(ponto)))
        qtbot.mouseMove(w.quadro_3d, q)
        qtbot.mouseClick(w.quadro_3d, botao, tecla, q)
        qtbot.wait(20)
    clicar((0.0, 0.0, 0.0))
    for texto in ("@0;0;7", "@6;0;0"):
        w.coordenada.setText(texto)
        w._ponto_digitado()
        qtbot.wait(20)
    clicar((6.0, 0.0, 0.0))                                        # desce preso ao Z até a cota dos outros nós
    clicar((6.0, 0.0, 0.0), Qt.MouseButton.RightButton)
    assert not w.quadro_3d.marcados
    assert [(b.inicio, b.fim) for b in e.barras_metalicas] == [((0.0, 0.0, 0.0), (0.0, 0.0, 7.0)), ((0.0, 0.0, 7.0), (6.0, 0.0, 7.0)),
                                                               ((6.0, 0.0, 7.0), (6.0, 0.0, 0.0))]
    assert [b.funcao for b in e.barras_metalicas] == [bm.PILAR, "Barra", bm.PILAR]

    w.usar(qd.SELECIONAR)
    clicar((6.0, 0.0, 7.0))
    assert w.painel_nos.titulo.text() == "Nó N4" and w.painel_nos.xyz[0].valor() == 6.0
    w.painel_nos._por_carga(nm.CargaNoNo())
    w.painel_nos.linhas[0].campos["fz"].editor.setText("1")
    w.painel_nos.linhas[0].campos["fz"].editor.textEdited.emit("1")
    assert w.painel_nos.botao_aplicar.isEnabled() and w.aplicar_no()
    assert e.nos_metalicos[0].cargas[0].fz == pytest.approx(9.80665, abs=1e-3)              # 1 tf na tela
    qtbot.wait(20)

    w._janela_escolheu([b.id for b in e.barras_metalicas], [], False)
    w.painel_nos.vetor[0].definir_valor(0.0)
    w.painel_nos.vetor[1].definir_valor(5.0)
    assert w.copiar_escolhidas(), w.statusBar().currentMessage()
    qtbot.wait(20)
    assert len(e.barras_metalicas) == 8 and len(e.nos_metalicos) == 2
    w.usar(MOVER)
    w._pontos_marcados_3d(MOVER, [(6.0, 0.0, 7.0), (6.0, 0.0, 8.0)])
    qtbot.wait(20)
    assert sum((6.0, 0.0, 8.0) in (b.inicio, b.fim) for b in e.barras_metalicas) == 3 and e.nos_metalicos[0].ponto == (6.0, 0.0, 8.0)
    w.usar(NO)
    w._pontos_marcados_3d(NO, [(3.0, 2.0, 0.0)])
    qtbot.wait(20)
    w._nos_escolhidos([(3.0, 2.0, 0.0)], False)
    assert len(e.nos_metalicos) == 3 and w.apagar_escolhidos() and len(e.nos_metalicos) == 2
    for _ in range(8):
        w.desfazer()
    assert not e.barras_metalicas and not e.nos_metalicos
    w.usar("Pilar treliçado")                                      # a macro volta para a vista plana; a tesoura fica no 3D (MET.44)
    assert not w.em_3d and w.quadro is w.quadro_plano and w.tipo_da_macro == "Pilar treliçado"
    w.close()


def test_janela_de_selecao():
    """Da esquerda para a direita só o que está inteiro dentro; ao contrário, também o que ela corta."""
    p, e = _vazio()
    a = _b(e, (0.0, 0.0, 0.0), (0.0, 0.0, 5.0))
    b = _b(e, (0.0, 0.0, 5.0), (6.0, 0.0, 5.0))
    s, c = e3.estrutura(e), _camera(90.0, 0.0)
    canto, outro = (90.0, 70.0), (120.0, -10.0)                    # pega o prumo em x = 100 e corta a viga, de 100 a 160
    assert e3.na_janela(s, c, canto, outro)[0] == [a.id]
    assert set(e3.na_janela(s, c, outro, canto)[0]) == {a.id, b.id}


def test_nome_alinhado_com_a_barra(qtbot, monkeypatch):
    """O nome gira com a barra na tela, sem ficar de cabeça para baixo; de prumo, lê-se de baixo para cima."""
    from estructo_ui.vista_trabalho import quadro3d as q3
    p, e = _vazio()
    _b(e, (0.0, 0.0, 0.0), (0.0, 0.0, 6.0))
    _b(e, (8.0, 0.0, 6.0), (0.0, 0.0, 6.0))                         # da direita para a esquerda
    _b(e, (0.0, 0.0, 0.0), (8.0, 0.0, 6.0))
    w = q3.Quadro3D()
    qtbot.addWidget(w)
    w.resize(900, 700)
    w.definir_conteudo(e3.estrutura(e))
    w.olhar(90.0, 0.0)                                              # de frente: a tela é o plano XZ
    angulos, girar = {}, q3.QPainter.rotate

    class Pintor(q3.QPainter):
        def rotate(self, ang):
            self.ang = ang
            girar(self, ang)

        def drawText(self, *args):  # noqa: N802
            if isinstance(args[-1], str) and args[-1].startswith("B"):
                angulos[args[-1].split()[0]] = self.ang
            super().drawText(*args)
    monkeypatch.setattr(q3, "QPainter", Pintor)
    w.grab()
    subida = math.degrees(math.atan2(6.0, 8.0))
    nomes = [b.nome for b in e.barras_metalicas]
    assert abs(angulos[nomes[0]]) == pytest.approx(90.0, abs=0.01) and angulos[nomes[0]] < 0
    assert angulos[nomes[1]] == pytest.approx(0.0, abs=0.01) and abs(angulos[nomes[2]]) == pytest.approx(subida, abs=0.01)


def test_rotulos_somem_de_longe_e_nao_se_sobrepoem(qtbot, monkeypatch):
    """De longe só fica o nome do escolhido; de perto saem todos; no meio, nenhum texto cai sobre outro."""
    from estructo_ui.vista_trabalho import quadro3d as q3
    p, e = _portico_de_barras()
    w = q3.Quadro3D()
    qtbot.addWidget(w)
    w.resize(1100, 800)
    w.definir_conteudo(e3.estrutura(e), True)
    w.grab()
    escritos = []

    class Pintor(q3.QPainter):
        def drawText(self, *args):  # noqa: N802
            if isinstance(args[-1], str) and args[-1][0] in "BN" and args[-1][1:2].isdigit():
                r = self.transform().mapRect(args[0]) if abs(self.transform().m12()) < 1e-6 else None
                escritos.append((args[-1].split()[0], r))
            super().drawText(*args)
    monkeypatch.setattr(q3, "QPainter", Pintor)
    mediana = w._mediana
    w.camera.escala = 0.9 * q3.NOMES_PX / mediana
    w.selecao = {e.barras_metalicas[0].id}
    w.grab()
    assert {n for n, _r in escritos} <= {e.barras_metalicas[0].nome}
    w.selecao = set()
    for escala in (1.05 * q3.NOMES_PX / mediana, 60.0):
        escritos.clear()
        w.camera.escala = escala
        w.grab()
        retos = [r for _n, r in escritos if r is not None]
        assert escritos and not any(a.intersects(b) for i, a in enumerate(retos) for b in retos[:i])
