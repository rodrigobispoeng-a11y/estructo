"""GD.23 (22/12/2026): as folhas de fôrmas montadas em processos de trabalho. Oráculo: o `gerar` de antes, um pavimento
de cada vez no processo principal; as mesmas folhas, desenhos, vistas, cotas, índices, resumo e a mesma ordem."""
from __future__ import annotations

import re
from concurrent.futures import Future
from concurrent.futures.process import BrokenProcessPool
from dataclasses import asdict

import pytest

from estructo.desenho import formas_em_processos as fp
from estructo.desenho import gerar_folhas as gf
from estructo.desenho import planta_folha as plf
from estructo.modelo.emissao import TIPO_FUNDACAO
from estructo.modelo.pranchas import CriteriosPranchas
from estructo.vigas import processamento as vpr
from tests.test_planta_corte_na_folha_27_11 import _edificio, _retangulo

ID = re.compile(r"[0-9a-f]{32}|[0-9a-f]{8}-[0-9a-f-]{27}|\b[0-9a-f]{12}\b")


def _desenhos(projeto, edificio):
    """A planta muda com o pavimento (tamanhos que pedem formatos diferentes) e com as cotas já lançadas nele."""
    def planta(pid, escala=None, locacao=""):
        k = next(i for i, p in enumerate(edificio.pavimentos) if p.id == pid)
        n = len(edificio.pavimentos[k].desenhos)
        return _retangulo(12000 + 14000 * k + 1000 * n + (500 if locacao else 0), 8000 + 3000 * k), escala or 50

    def corte(pid, escala=None):
        return _retangulo(20000, 30000, "CORTE")
    return planta, corte


def _obra(fundacao=False, base=None):
    import copy
    projeto, ed, pav = base or _edificio()[:3]
    modelo = copy.deepcopy(pav)
    for k in range(1, 5):
        novo = copy.deepcopy(modelo)
        novo.id, novo.nome, novo.cota = f"pav{k}", f"Pavimento {k}", pav.cota + 3.0 * k
        for lista in ("vigas", "lajes", "desenhos"):
            for x in getattr(novo, lista):
                x.id = f"{x.id}-{k}"
        ed.pavimentos.append(novo)
    if fundacao:
        pav.tipo = TIPO_FUNDACAO
    return projeto, ed


def _retrato(ed, r):
    ordem = {}

    def entrada(e):
        o = asdict(e.objeto) if e.objeto is not None else (asdict(e.antes), asdict(e.depois))
        if isinstance(o, dict) and "dxf" in (o.get("aplicacao") or {}):      # o texto traz a data e o GUID do arquivo
            o["aplicacao"].update(dxf=None, assinatura=o["aplicacao"]["assinatura"][1])
            o["aplicacao"].pop("entrada", None)                 # a marca leva os ids sorteados da folha e da vista
        return e.tipo, e.pavimento_id, e.indice, o
    d = r.diferenca
    return ID.sub(lambda m: f"#{ordem.setdefault(m[0], len(ordem))}", repr(
        [[asdict(f) for f in r.novas], [asdict(f) for f in r.alteradas],
         [[entrada(e) for e in lista] for lista in (d.criados, d.alterados, d.apagados)], r.resumo, r.nao_couberam]))


def _gerar(ed, processos=None, avisos=None):
    planta, corte = _desenhos(None, ed)
    return gf.gerar(ed, {"formas"}, None, CriteriosPranchas(), planta=planta, corte=corte, processos=processos,
                    aviso=None if avisos is None else (lambda *a: avisos.append(a)))


class _NaLinha:
    """Um executor aberto por quem chama: roda a tarefa num edifício separado (o do «processo») ao ser pedida. `falha`:
    o erro de cada tarefa; `ate`: quantos pedidos aceita antes de cair."""
    def __init__(self, projeto, falha=None, ate=999):
        import copy
        self.projeto, self.falha, self.feitas, self.ate = copy.deepcopy(projeto), falha, 0, ate

    def submit(self, f, *a):
        import pickle
        if self.feitas == self.ate:
            raise BrokenProcessPool("um processo já caiu")
        futuro = Future()
        futuro.set_running_or_notify_cancel()
        self.feitas += 1
        if self.falha is not None:
            futuro.set_exception(self.falha)
            return futuro
        antes = vpr._PROJETO_DO_PROCESSO
        vpr._PROJETO_DO_PROCESSO = self.projeto
        try:
            futuro.set_result(pickle.loads(pickle.dumps(f(*pickle.loads(pickle.dumps(a))))))
        finally:
            vpr._PROJETO_DO_PROCESSO = antes
        return futuro


@pytest.mark.parametrize("fundacao", [False, True])
def test_folhas_iguais_em_processos_novos(fundacao):
    projeto, ed = _obra(fundacao)
    esperado = _retrato(ed, _gerar(ed))
    assert esperado.count("'Formas'") >= 5
    avisos = []
    r = _gerar(ed, fp.Processos(projeto, _desenhos, 2), avisos)
    assert _retrato(ed, r) == esperado
    assert not ed.folhas and not ed.documentos and not ed.vistas_folha         # o edifício volta como estava
    assert not any(p.desenhos for p in ed.pavimentos)
    assert [a[:2] for a in avisos] == [(k, len(ed.pavimentos)) for k in range(len(ed.pavimentos))]


def test_folhas_iguais_nos_processos_de_quem_chama_e_estado_de_la_intacto():
    projeto, ed = _obra(True)
    esperado = _retrato(ed, _gerar(ed))
    executor = _NaLinha(projeto)
    la = executor.projeto.edificios[0]
    listas = la.documentos, la.vistas_folha, la.cortes, la.folhas
    r = _gerar(ed, fp.Processos(projeto, _desenhos, executor=executor))
    assert _retrato(ed, r) == esperado and executor.feitas == len(ed.pavimentos) - 1      # as duas Fundações juntas
    assert all(a is b for a, b in zip(listas, (la.documentos, la.vistas_folha, la.cortes, la.folhas)))
    assert not any(p.desenhos for p in la.pavimentos)


def test_com_folhas_ja_na_obra_os_indices_continuam_os_de_agora():
    """Gerar um pavimento, confirmar e gerar os outros: os desenhos novos entram depois dos que já existem."""
    from estructo.modelo import comandos as cm
    projeto, ed = _obra()
    planta, corte = _desenhos(None, ed)
    r = gf.gerar(ed, {"formas"}, [ed.pavimentos[0].id], CriteriosPranchas(), planta=planta, corte=corte)
    ed.folhas.extend(r.novas)
    cm.aplicar(ed, r.diferenca)
    esperado = _retrato(ed, _gerar(ed))
    r = _gerar(ed, fp.Processos(projeto, _desenhos, executor=_NaLinha(projeto)))
    assert _retrato(ed, r) == esperado
    assert min(e.indice for e in r.diferenca.criados if e.tipo == "DocumentoDesenho") == len(ed.documentos) > 0


@pytest.mark.parametrize("como", [{"falha": BrokenProcessPool("caiu")}, {"falha": MemoryError()}, {"ate": 0}, {"ate": 2}])
def test_processo_que_cai_a_folha_sai_no_principal(como):
    projeto, ed = _obra()
    esperado = _retrato(ed, _gerar(ed))
    executor = _NaLinha(projeto, **como)
    assert _retrato(ed, _gerar(ed, fp.Processos(projeto, _desenhos, executor=executor))) == esperado


def test_duas_fundacoes_sem_repetir_o_documento_livre():
    """O documento do edifício (sem pavimento) entra só na folha da 1ª Fundação, como no laço de sempre."""
    projeto, ed = _obra(True)
    assert [ed.pavimentos.index(p) for p in fp._grupos(ed, ed.pavimentos)[0]] == [0, 3]
    doc = plf.documento(plf.TIPO_CORTE, "Detalhe das estacas", _retangulo(4000, 3000), 50)
    ed.documentos.append(doc)
    esperado = _retrato(ed, _gerar(ed))
    r = _gerar(ed, fp.Processos(projeto, _desenhos, executor=_NaLinha(projeto)))
    assert _retrato(ed, r) == esperado


def _desenhos_do_estado(projeto, edificio):
    """A planta de `_desenhos` com o que muda com o estado da janela: um texto na romans.shx na borda (a largura dele é
    a da fonte achada pelo ezdxf) e um retângulo maior quando a biblioteca do escritório é conhecida."""
    from estructo import unidades as un
    from estructo.desenho import detalhes_tipicos as dt
    planta, corte = _desenhos(projeto, edificio)

    def do_estado(pid, escala=None, locacao=""):
        dxf, n = planta(pid, escala, locacao)
        bib = dt.biblioteca_do_escritorio()
        x = 100.0 * (len(bib.detalhes) if bib is not None else 0) + un.casas_de_apresentacao("comprimento", 0)
        dxf.modelspace().add_line((0, -10 - x), (10, -10 - x))
        dxf.styles.add("ROMANS_T", font="romans.shx")
        dxf.modelspace().add_text("TEXTO NA BORDA DA PLANTA WWW", height=900, dxfattribs={
            "style": "ROMANS_T", "insert": (30000, 0)})
        return dxf, n
    return do_estado, corte


def test_no_inicio_do_windows_o_processo_recebe_o_estado_da_janela(monkeypatch, tmp_path):
    """Por «spawn» o processo começa do zero: sem a biblioteca do escritório, a apresentação e as fontes ligadas no
    principal, a caixa da planta sai outra."""
    import multiprocessing

    from estructo import unidades as un
    from estructo.desenho import detalhes_tipicos as dt
    from estructo.desenho import fonte_romans as fr
    fr.registrar_no_ezdxf()
    arquivo = tmp_path / ("tipicos" + dt.EXTENSAO)
    linha = dt.Primitiva("Linha", [(0.0, 0.0), (1.0, 0.0)])
    dt.gravar(dt.BibliotecaDetalhes(detalhes=[dt.DetalheTipico(nome="Um", primitivas=[linha])]), arquivo)
    dt.definir_biblioteca_do_escritorio(arquivo)
    monkeypatch.setattr(un, "_CASAS_ATIVAS", {"comprimento": 4})
    projeto, ed = _obra()
    planta, corte = _desenhos_do_estado(None, ed)
    antes = multiprocessing.get_start_method()
    try:
        assert len(dt.biblioteca_do_escritorio().detalhes) == 1

        def gerar(processos=None):
            return _retrato(ed, gf.gerar(ed, {"formas"}, None, CriteriosPranchas(), planta=planta, corte=corte,
                                         processos=processos))
        esperado = gerar()
        multiprocessing.set_start_method("spawn", force=True)
        assert gerar(fp.Processos(projeto, _desenhos_do_estado, 2)) == esperado
        biblioteca, unidades, casas, fontes = fp._estado_da_janela()
        # o teste vê a falta de cada um; a das fontes depende do que a sessão já leu: `_sessao_nova`, num processo do zero
        for sem in ((None, unidades, casas, fontes), (biblioteca, unidades, {}, fontes)):
            monkeypatch.setattr(fp, "_estado_da_janela", lambda sem=sem: sem)
            assert gerar(fp.Processos(projeto, _desenhos_do_estado, 2)) != esperado
    finally:
        multiprocessing.set_start_method(antes, force=True)
        dt.definir_biblioteca_do_escritorio(None)


def _ler_a_txt():
    """Como o desenho dos cabos (`protensao_no_processo`), que mede textos no processo antes das fôrmas."""
    from ezdxf.fonts import fonts
    fonts.make_font(fonts.map_shx_to_ttf("txt"), 1.0)
    fonts.make_font("arial.ttf", 1.0)


def _sessao_nova(caso):
    """Uma sessão do programa, num processo do zero: o tema e o tamanho do texto trocados nas Configurações e as fontes
    do programa registradas, em «ja medida» só depois de gerar um pavimento (os textos dele ficam lidos de antes).
    Devolve se as folhas dos processos saem iguais às da linha e se saem iguais sem a fonte da janela ou sem as fontes
    lidas. «processo usado»: nos processos de outra conta, que já leu fontes."""
    import functools
    import multiprocessing

    from estructo.desenho import fonte_romans as fr
    from estructo_ui.principal import desenhos_da_folha as ddf
    from estructo_ui.tema.qt import aplicar_tema
    from tests.test_eo2_emissao_obra_real import _edificio_com_cortes
    app = ddf._aplicacao()
    aplicar_tema(app, "escuro", "Grande")
    multiprocessing.set_start_method("spawn", force=True)
    projeto, ed, _hist = _edificio_com_cortes()
    planta, corte = ddf.do_gerar(projeto, ed)

    def gerar(processos=None, so=None):
        return _retrato(ed, gf.gerar(ed, {"formas"}, so, CriteriosPranchas(), planta=planta, corte=corte,
                                     processos=processos))
    if caso == "ja medida":
        gerar(so=[ed.pavimentos[-1].id])
    fr.registrar_no_ezdxf()
    esperado = gerar()
    do_gerar = functools.partial(ddf.do_gerar, fonte=app.font().toString())
    if caso == "processo usado":
        from concurrent.futures import ProcessPoolExecutor
        from contextlib import ExitStack
        with ExitStack() as pilha:
            inicio, args = vpr.iniciadores(projeto, pilha)
            executor = pilha.enter_context(ProcessPoolExecutor(1, initializer=inicio, initargs=args))
            executor.submit(_ler_a_txt).result()
            return gerar(fp.Processos(projeto, do_gerar, executor=executor)) == esperado, False
    igual = gerar(fp.Processos(projeto, do_gerar, 2)) == esperado
    if caso == "ja medida":
        fr._lidas_antes = ()
    else:
        do_gerar = ddf.do_gerar
    return igual, gerar(fp.Processos(projeto, do_gerar, 2)) == esperado


@pytest.mark.parametrize("caso", ["nova", "ja medida", "processo usado"])
def test_plantas_e_cortes_de_verdade_no_inicio_do_windows(caso):
    """As plantas e os cortes da janela em processos que começam do zero."""
    import multiprocessing
    from concurrent.futures import ProcessPoolExecutor
    with ProcessPoolExecutor(1, mp_context=multiprocessing.get_context("spawn")) as executor:
        assert executor.submit(_sessao_nova, caso).result() == (True, False)


def test_poucas_plantas_seguem_no_principal():
    projeto, ed = _obra()
    ed.pavimentos[:] = ed.pavimentos[:2]
    executor = _NaLinha(projeto)
    r = _gerar(ed, fp.Processos(projeto, _desenhos, executor=executor))
    assert executor.feitas == 0 and len(r.novas) == 2


def test_cancelar_deixa_o_edificio_como_estava():
    class Cancelado(Exception):
        pass

    def avisar(*_a):
        raise Cancelado
    projeto, ed = _obra()
    planta, corte = _desenhos(None, ed)
    with pytest.raises(Cancelado):
        gf.gerar(ed, {"formas"}, None, CriteriosPranchas(), planta=planta, corte=corte, aviso=avisar,
                 processos=fp.Processos(projeto, _desenhos, 2))
    assert not ed.folhas and not ed.documentos and not ed.vistas_folha
    assert not any(p.desenhos for p in ed.pavimentos)


def test_pavimentos_que_se_leem_na_mesma_tarefa(monkeypatch):
    from estructo.desenho import formas_entrega as fe
    from estructo.desenho import locacao_estacas as le
    _projeto, ed = _obra()
    p = ed.pavimentos
    monkeypatch.setattr(le, "outras_fundacoes", lambda e, x: [p[1]] if x is p[0] else [])
    monkeypatch.setattr(fe, "destino_do_encarte", lambda e, x: p[3] if x is p[4] else None)
    grupos = [[p.index(x) for x in g] for g in fp._grupos(ed, p[4::-1])]
    assert grupos == [[4, 3], [2], [1, 0]]


def test_desenhos_da_janela_vao_em_pickle():
    import functools
    import pickle

    from estructo_ui.principal import desenhos_da_folha as ddf
    f = pickle.loads(pickle.dumps(functools.partial(ddf.do_gerar, tabela={"a": 1})))
    planta, corte = f(*_obra())
    assert isinstance(planta.marca(), plf.MarcaDoModelo) and callable(corte)


def test_cortes_do_edificio_nos_processos(monkeypatch):
    """Os cortes automáticos feitos nos processos entram nas folhas como os feitos aqui, também com as fôrmas prontas
    antes (GD.10)."""
    from estructo.desenho import cortes_edificio as ce
    from tests.test_eo2_emissao_obra_real import _edificio_com_cortes
    p, e, _hist = _edificio_com_cortes()
    projeto, ed = _obra(base=(p, e, e.pavimentos[0]))
    planta, corte = _desenhos(None, ed)
    pedido = (ed, {"formas", "cortes"}, None, CriteriosPranchas())
    r = gf.gerar(*pedido, planta=planta, corte=corte)
    assert r.cortes and any(f.conteudo == ce.CONTEUDO for f in r.novas)
    esperado = _retrato(ed, r)
    executor = _NaLinha(projeto)
    processos = fp.Processos(projeto, _desenhos, executor=executor)
    formas = gf.gerar(*pedido, planta=planta, corte=corte, so_formas=True, processos=processos)
    assert executor.feitas == len(fp._grupos(ed, ed.pavimentos)) + len(r.cortes)
    with monkeypatch.context() as m:
        m.setattr(ce, "documento", None)                # nenhum corte refeito aqui
        assert _retrato(ed, gf.gerar(*pedido, planta=planta, corte=corte, formas=formas)) == esperado
    assert _retrato(ed, gf.gerar(*pedido, planta=planta, corte=corte, processos=processos)) == esperado


def test_caixa_sem_as_insercoes_de_dentro_igual_a_de_todas():
    """Oráculo: a caixa do ezdxf com todas as inserções, em blocos girados, escalados e espelhados."""
    import random

    import ezdxf
    from ezdxf import bbox
    sorteio = random.Random(23)
    dxf = ezdxf.new()
    for nome in "AB":
        b = dxf.blocks.new(nome, base_point=(sorteio.uniform(-9, 9), sorteio.uniform(-9, 9)))
        for _ in range(3):
            b.add_lwpolyline([(sorteio.uniform(-50, 50), sorteio.uniform(-50, 50)) for _ in range(4)], close=True)
    msp = dxf.modelspace()
    msp.add_line((0, 0), (10, 10))
    for _ in range(300):
        msp.add_blockref(sorteio.choice("AB"), (sorteio.uniform(-9e3, 9e3), sorteio.uniform(-9e3, 9e3)), {
            "rotation": sorteio.choice((0, 90, -88.15238973399863)), "xscale": sorteio.choice((1, -1, 2.5))})
    for _ in range(40):                                 # fora do plano xy: a caixa anda com o ponto noutros eixos
        msp.add_blockref("A", (sorteio.uniform(-2e4, 2e4), sorteio.uniform(-2e4, 2e4)), {"extrusion": (1, 0, 0)})
    e = bbox.extents(msp, fast=True)
    assert plf._caixa_mm(dxf) == (e.extmin.x, e.extmin.y, e.extmax.x, e.extmax.y)
    assert len(plf._que_dao_a_caixa(msp)) <= 41 + 4 * 18
