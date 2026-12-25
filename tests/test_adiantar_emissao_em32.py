"""EM.31 e EM.32 (24/12/2026): a 1ª emissão depois de atualizar o programa refaz todas as plantas, cortes e notas.

EM.31: cada desenho com menos trabalho (os sólidos do edifício uma vez por processo, a assinatura contada uma vez).
EM.32: os desenhos fora de dia já são refeitos com a janela «Emitir» aberta, e a emissão usa só os de mesma entrada.

Oráculos: a emissão num processo só, sem adiantar nada (os mesmos arquivos), a contagem de chamadas da conta do desenho e
as contas de antes, repetidas aqui.
"""
from __future__ import annotations

import copy
import math
from concurrent.futures import wait

from estructo.desenho import emitir as emt
from estructo.desenho import folha as fl
from estructo.desenho import planta_folha as plf
from estructo.modelo import Viga
from estructo.modelo import comandos as cm
from estructo.modelo import enchimentos as en
from estructo.modelo.formas_nervura import FormaNervura
from tests.test_marca_entrada_em19 import CONTAGEM, _chamadas, desenho_contado
from tests.test_emitir_refazer_em15 import _com_formas, _iguais
from tests.test_planta_corte_na_folha_27_11 import _retangulo
from tests.test_processos_prontos_em26 import em_spawn  # noqa: F401


def _entrada(projeto, edificio):
    """No módulo, para ir em pickle aos processos."""
    return plf.entrada_do_modelo(projeto, edificio)


def _emitir(projeto, e, pasta, processos=1, prontos=None):
    def refazer(excluir=frozenset(), folhas=None):
        """O refazer da tela, para as folhas que ficam neste processo."""
        escolhidas = [f for f in e.folhas if folhas is None or f.id in folhas]
        for f in escolhidas:
            ids = [v.documento_id for v in e.vistas_folha if v.folha_id == f.id and v.documento_id not in excluir]
            for v in [v for v in e.vistas_folha if v.documento_id in ids]:
                doc = next(d for d in e.documentos if d.id == v.documento_id)
                if plf.e_planta(doc):
                    dxf = _retangulo(12000, 6000, "FORMA-NOVA")
                    if not plf.mesmo_desenho(doc, dxf):
                        cm.aplicar(e, plf.trocar_dxf(e, doc.id, dxf))
    r = emt.emitir(projeto, e, [f.id for f in e.folhas], pasta, "24/12/2026",
                   gravar_planta=lambda pav, caminho: open(caminho, "w").close(), processos=processos, prontos=prontos,
                   refazer=refazer, desenho_no_processo=desenho_contado if processos > 1 else None,
                   entrada=_entrada(projeto, e))
    for dif in r.trocas:
        cm.aplicar(e, dif)
    return r


def test_desenho_adiantado_com_a_janela_aberta_sai_igual_e_nao_e_refeito(tmp_path, em_spawn, monkeypatch):  # noqa: F811
    contagem = tmp_path / "contagem.txt"
    monkeypatch.setenv(CONTAGEM, str(contagem))
    monkeypatch.setattr(emt._Paralelo, "pegar", lambda self, com_refazer: None)
    projeto, e = _com_formas()
    copia = copy.deepcopy(projeto)
    um = _emitir(copia, next(x for x in copia.edificios if x.id == e.id), tmp_path / "um")
    prontos = emt.processos_prontos(e, 2)
    try:
        prontos.adiantar(projeto, e, desenho_contado, _entrada)
        prontos._adianta.join()
        assert prontos._adiantadas and not wait(prontos._adiantadas, 120).not_done
        assert all(f.exception() is None for f in prontos._adiantadas)
        n = _chamadas(contagem)
        assert n > 0
        _iguais(um, _emitir(projeto, e, tmp_path / "dois", 2, prontos))
    finally:
        prontos.fechar()
    assert _chamadas(contagem) == n
    assert all("entrada" in d.aplicacao for d in e.documentos if plf.e_planta(d))


def test_modelo_mudado_depois_de_adiantar_e_refeito(tmp_path, em_spawn, monkeypatch):  # noqa: F811
    contagem = tmp_path / "contagem.txt"
    monkeypatch.setenv(CONTAGEM, str(contagem))
    monkeypatch.setattr(emt._Paralelo, "pegar", lambda self, com_refazer: None)
    projeto, e = _com_formas()
    prontos = emt.processos_prontos(e, 2)
    try:
        prontos.adiantar(projeto, e, desenho_contado, _entrada)
        prontos._adianta.join()
        wait(prontos._adiantadas, 120)
        n = _chamadas(contagem)
        projeto.criterios_pranchas.texto_minimo_corte += 0.5
        _emitir(projeto, e, tmp_path / "dois", 2, prontos)
    finally:
        prontos.fechar()
    assert _chamadas(contagem) == 2 * n


def test_processo_morto_no_meio_do_adiantar_nao_derruba_a_emissao(tmp_path, em_spawn, monkeypatch):  # noqa: F811
    monkeypatch.setenv(CONTAGEM, str(tmp_path / "contagem.txt"))
    projeto, e = _com_formas()
    copia = copy.deepcopy(projeto)
    um = _emitir(copia, next(x for x in copia.edificios if x.id == e.id), tmp_path / "um")
    prontos = emt.processos_prontos(e, 2)
    try:
        prontos.adiantar(projeto, e, desenho_contado, _entrada)
        prontos._adianta.join()
        for p in list(prontos._executor._processes.values()):
            p.kill()
            p.join()
        _iguais(um, _emitir(projeto, e, tmp_path / "dois", 2, prontos))
    finally:
        prontos.fechar()


def test_fechar_logo_depois_de_adiantar_nao_deixa_nada(tmp_path, em_spawn, monkeypatch):  # noqa: F811
    monkeypatch.setenv(CONTAGEM, str(tmp_path / "contagem.txt"))
    monkeypatch.setattr("tempfile.tempdir", str(tmp_path))
    projeto, e = _com_formas()
    prontos = emt.processos_prontos(e, 2)
    prontos.adiantar(projeto, e, desenho_contado, _entrada)
    prontos.fechar()
    assert not prontos._adianta.is_alive()
    assert not [p for p in tmp_path.iterdir() if p.name.startswith("estructo-")]


def test_a_estrutura_vale_entre_memorias_ate_um_comando_mudar_o_modelo():
    _projeto, e = _com_formas()
    guardado, contas = {}, []

    def pedir():
        with fl.memoria(estrutura=guardado):
            return fl.da_estrutura("teste", e, lambda: contas.append(1) or len(contas))
    assert (pedir(), pedir()) == (1, 1)
    with fl.memoria(estrutura=guardado):
        planta = next(d for d in e.documentos if plf.e_planta(d))
        cm.aplicar(e, plf.trocar_dxf(e, planta.id, _retangulo(12000, 6000, "FORMA-NOVA")))      # só desenho: vale
    assert pedir() == 1
    with fl.memoria(estrutura=guardado):
        pav = e.pavimentos[0]
        cm.aplicar(e, cm.criar(e, Viga(nome="V900", pontos=[(0.0, 0.0), (5.0, 0.0)]), pav.id))
    assert pedir() == 2


def test_assinatura_ja_contada_grava_o_mesmo_documento():
    _projeto, e = _com_formas()
    planta = next(d for d in e.documentos if plf.e_planta(d))
    novo, contada = _retangulo(12000, 6000, "FORMA-NOVA"), []
    assert not plf.mesmo_desenho(planta, novo, contada=contada) and len(contada) == 1
    com = plf.trocar_dxf(e, planta.id, novo, assinatura=contada[0]).alterados[0].depois.aplicacao
    sem = plf.trocar_dxf(e, planta.id, novo).alterados[0].depois.aplicacao
    assert com["assinatura"][1:] == sem["assinatura"][1:]


def test_texto_do_atributo_igual_ao_da_conta_de_antes():
    from ezdxf.math import Vec2, Vec3
    for v in ("a'b", 3, -0.0, 1e-9, 33474.99999999999, True, None, Vec3(1.23456789, -0.0, 2), Vec2(1, 2), (1, 2.5), [Vec3(1, 2, 3)]):
        assert plf._repr_arred(v) == repr(plf._arred(v)), v


def test_pegada_do_vazio_igual_a_conta_ponto_a_ponto():
    from types import SimpleNamespace
    forma = FormaNervura("F", "bidirecional", 0.80, 0.80, 0.65, 0.68, 0.65, 0.69, 0.25)
    for angulo in (0.0, 30.0, 47.3, 90.0):
        v = SimpleNamespace(centro=(12.345, -6.789), medida_x=0.0, medida_y=0.0)
        (xi, xs), (yi, ys) = en.extensoes_do_vazio(forma)
        ex, ey, a = max(xi, xs), max(yi, ys), math.radians(angulo)
        esperado = [(v.centro[0] + (math.cos(a) * x - math.sin(a) * y), v.centro[1] + (math.sin(a) * x + math.cos(a) * y))
                    for x, y in ((-ex / 2, -ey / 2), (ex / 2, -ey / 2), (ex / 2, ey / 2), (-ex / 2, ey / 2))]
        assert en.contorno_da_cubeta(forma, angulo, v) == esperado
